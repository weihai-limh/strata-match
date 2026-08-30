# 分发脚本说明：scripts/release/

本文件说明 `strata-match/scripts/release/` 下的三平台分发脚本（对标 `text-cli/scripts/release`）。
**只覆盖 release/ 部分**；其它脚本（含数据摄取）不在本文档范围内。

> 本文是 release/ 的权威参考。如果行为与文档不一致，以脚本源码为准，并请更新此文档。

---

## 1. 分发全景图

与 text-cli 的"真源 → deploy 产物 → 多平台分发"两段链不同，strata-match 没有「骨架运行时」转换：
`src/` 本身就是自包含运行时（FastAPI 应用 + `config.yaml` + `requirements.txt`）。
分发脚本直接把 `src/` 组装成多平台制品，**无需 `build-all.py` 中间产物**。

```text
                          ┌──────────────────────────────┐
                          │  src/  (自包含运行时)          │
                          │  app/ + config.yaml           │
                          │  + requirements.txt + data/   │
                          └───┬─────────┬─────────┬──────┘
                              │         │         │
            ┌─────────────────┘         │         └──────────────────┐
            ▼                           ▼                           ▼
  ┌─────────────────┐         ┌─────────────────┐         ┌──────────────────────┐
  │ release/win/     │         │ release/linux/   │         │ release/container/    │
  │ build.py         │         │ build.py         │         │ build.py              │
  └────────┬────────┘         └────────┬────────┘         └──────────┬───────────┘
           ▼                           ▼                           ▼
  deploy/win/                  deploy/linux/                docker compose build
  strata-match-v{V}/           strata-match-v{V}/           → 镜像 strata-match:{V}
  + .zip + .sha256             + .tar.gz + .sha256          (deploy/container/compose)
```

**关键差异（对比 text-cli）**：
- 没有 `--layer` 概念——strata-match 只有单一运行时，分发脚本整目录拷贝 `src/`。
- 没有 `build-all.py` 前置步骤——`src/` 即制品源。
- 容器构建按你的选择走 `docker compose build`，而非"装配 `.build/` 上下文 + `docker build`"。

---

## 2. 主构建脚本：win/build.py 与 linux/build.py

两个脚本逻辑对称，仅打包格式不同（Win→`.zip`、Linux→`.tar.gz`）。它们把 `src/` 拷贝为自包含运行时，附文档、附启动脚本，再压缩并生成 `.sha256`。

```text
scripts/release/{win,linux}/build.py [--version x.y.z]
  ┌── _assemble_src():   src/                 → output/src/        (排除 db/cache/venv)
  ├── _assemble_docs():   docs/               → output/docs/       (替换 {VERSION} 占位符)
  ├── _assemble_root_docs(): README/LICENSE/CHANGELOG → output/    (随包说明)
  ├── _generate_start_{bat,sh}()  (真实入口：cd src && pip install && python -m app.main)
  ├── _clean_descriptors(__pycache__)
  └── _package_zip/tar() + .sha256
```

### 2.1 启动脚本里的真实入口

旧 `.dev/release-script/` 的入口写错了（见 §7）。新脚本修正为：

```text
Win   start.bat :  cd /d "%~dp0src"  &&  pip install -r src\requirements.txt  &&  python -m app.main
Linux start.sh  :  cd "$DIR/src"      &&  pip3 install -r src/requirements.txt &&  python3 -m app.main
```

`config.yaml` 位于 `src/` 根，因此 `cd src` 后 `python -m app.main` 既能以 `app` 为包导入，也能读到同目录的 `config.yaml`。

### 2.2 版本号

默认读取仓库根 `VERSION`（当前 `0.1.2`）。`--version x.y.z` 可覆盖。
产物命名保留点号（与 text-cli 的下划线风格不同）：`strata-match-v0.1.2`。

### 2.3 排除规则（运行时库不随包分发）

`shutil.ignore_patterns` 统一排除：

| 排除项 | 原因 |
|--------|------|
| `__pycache__`、`*.pyc` | Python 缓存，目标机重启生成 |
| `.venv`、`venv` | 本地虚拟环境，不进包 |
| `*.db`、`*.db-shm`、`*.db-wal` | 运行时 SQLite，由首次启动 `init_db()` 自动生成 |

> 注意：`src/data/` 目录本身会被保留为**空目录**（copytree 仍会创建它），以便应用在首次运行时建库。核对：产物里 `src/data/` 应为空。

### 2.4 产物路径

| 平台 | 运行时目录 | 压缩包 |
|------|-----------|--------|
| Win | `deploy/win/strata-match-v{V}/` | `deploy/win/strata-match-v{V}.zip` |
| Linux | `deploy/linux/strata-match-v{V}/` | `deploy/linux/strata-match-v{V}.tar.gz` |

两组均附带同名 `.sha256`（zip/tar.gz 的 SHA-256 十六进制）。

---

## 3. 容器构建脚本：container/build.py

按你的选择，容器构建**直接走 `docker compose build`**，绑定 `deploy/container/docker-compose.yml`，不再像 text-cli 那样"装配 `.build/` 上下文"。

```text
scripts/release/container/build.py [--version x.y.z] [--no-tag]
  ┌── find_compose():   探测 docker compose (v2) → 回退 docker-compose (v1)
  ├── check_docker_running():  docker info 探活，未运行则清晰报错退出
  ├── docker compose -f deploy/container/docker-compose.yml build
  │       (context = 仓库根, dockerfile = deploy/container/Dockerfile)
  └── docker tag strata-match:latest strata-match:{V}   (--no-tag 时跳过)
```

**产物**：`strata-match:latest`，并默认额外打 `strata-match:{V}` 版本 tag。

**运行约束**（沿用 `deploy/container/docker-compose.yml`）：

```bash
docker run -d -p 13156:13156 -e OPENAI_API_KEY=sk-xxx \
  -v <host_path>:/app/src/data strata-match:{V}
# 或
docker compose -f deploy/container/docker-compose.yml up -d
```

**设计铁律**：
1. 本脚本【只读】`deploy/container/` —— **绝不修改**它。
2. 真实 API Key 只通过环境变量 `OPENAI_API_KEY` 注入（compose 已声明 `${OPENAI_API_KEY:-}`）。
3. 运行时库（`src/data/*.db`）由容器内 `init_db()` 在首次启动生成，并经 compose 的 `strata-match-data` 卷持久化，**不进镜像**。
4. 镜像构建上下文的排除由仓库根 `.dockerignore` 统一控制（与 §2.3 排除项一致）。

---

## 4. 统一入口：build_all.py

一键触发三平台构建，对标 text-cli 的 build-all 思路，但更轻（无需"源码→运行时"转换）。

```text
scripts/release/build_all.py [--version x.y.z] [--skip-container] [--only {win,linux,container}]
  ┌── 读取 VERSION（或被 --version 覆盖）
  ├── 依次 subprocess 调用 win / linux / container 的 build.py
  └── 汇总：任一平台非零退出码 → 整体退出非零
```

| 参数 | 作用 |
|------|------|
| `--skip-container` | 跳过容器构建（本机无 docker 时常用） |
| `--only win` / `linux` / `container` | 只构建单个平台 |
| `--version x.y.z` | 覆盖版本号，透传给各平台脚本 |

> 容器平台在缺 Docker 环境下会优雅报错（`[ERR] 未找到 docker compose` 或 `docker info` 探活失败），不会卡死；`build_all.py` 会把它计入失败汇总。

---

## 5. 核心约定速查

| 约定 | 取值 / 示例 | 说明 |
|------|------------|------|
| 版本来源 | 仓库根 `VERSION` | `0.1.2`；`--version` 覆盖 |
| 分发形态 | 源码分发 | 拷 `src/` + 目标机 `pip install`，不做 PyInstaller |
| 平台范围 | win / linux / container | mac 暂未做（linux 脚本改 shebang 即可平移） |
| 启动入口 | `python -m app.main`（cwd=`src`） | 修正自旧脚本的错误路径 |
| 排除项 | `__pycache__ *.pyc .venv venv *.db *.db-shm *.db-wal` | 运行时库不随包 |
| 随包文档 | `docs/` + 根 `README/LICENSE/CHANGELOG` | 中文手册 api/design/product |
| API Key | 环境变量 `OPENAI_API_KEY`（兼容 `DEEPSEEK_API_KEY` 透传） | 不进包、不进镜像 |

---

## 6. 用法

```bash
# 全平台（容器需本机有 docker）
python scripts/release/build_all.py
python scripts/release/build_all.py --version 0.2.0
python scripts/release/build_all.py --skip-container        # 只打 win/linux 离线包
python scripts/release/build_all.py --only win              # 只打单平台

# 单平台
python scripts/release/win/build.py
python scripts/release/linux/build.py
python scripts/release/container/build.py                   # docker compose build（打版本 tag）
python scripts/release/container/build.py --no-tag          # 只构建 :latest
```

解包后启动（以 Linux 为例）：

```bash
tar -xzf strata-match-v0.1.2.tar.gz
cd strata-match-v0.1.2
bash start.sh                       # 内部已含 pip install + python -m app.main
```

---

## 7. 与旧 `.dev/release-script/` 的差异（历史踩坑）

旧脚本已删除。它的两处错误是本套脚本的修正重点：

| 旧 `.dev/release-script/` | 问题 | 新 `scripts/release/` |
|------|------|------|
| `python -m strata-match.main` | 包名错误——真实包是 `app.main` | `python -m app.main` |
| `pip install -r src\strata-match\requirements.txt` | 路径错误——requirements 在 `src/requirements.txt` | `pip install -r src/requirements.txt` |
| 无 db/cache 排除 | 会把运行时 `.db` 随包分发 | 统一 `ignore_patterns` 排除 |
| 要求 `--project-root` 参数 | 使用繁琐 | 自动从 `__file__` 推导仓库根（`parents[3]`），仍可被覆盖 |
| 容器需"装配 `.build/` 上下文" | 复杂、偏离你选择 | 直接 `docker compose build` |

---

## 8. 典型症状排查

| 症状 | 根因 | 排查方向 |
|------|------|---------|
| `[ERR] 源码目录不存在` | `src/` 缺失或路径被改 | 确认仓库根 `src/` 存在；脚本自动推导 `parents[3]` |
| `[ERR] 版本号格式非法` | `VERSION` 内容非 `x.y.z` | 检查仓库根 `VERSION` 文件 |
| `[WARN] zip/tar 失败` | 压缩工具不可用（Win 侧 PowerShell `Compress-Archive` 缺失） | 在 Win 上确认 PowerShell 可用 |
| `[ERR] 未找到 docker compose` | 本机未装 Docker | 装 Docker，或用 `--skip-container` 只打离线包 |
| 包里仍含 `.db` | 排除规则未生效 | 核对 `IGNORE` 是否含 `*.db`；确认运行的是新脚本 |
| 启动报 `No module named app` | 没在 `src/` 下启动 | 确认 `start.{bat,sh}` 已 `cd src` |
| 启动报 `config.yaml not found` | 同上，cwd 不对 | 同上；`config.yaml` 在 `src/` 根 |

---

*本文档是 `scripts/release/` 分发链的权威参考。如果行为和文档描述不一致，以脚本源码为准——并请更新此文档。*
