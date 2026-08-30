# strata-match

> 一个 `POST /api/v1/query` —— 自动匹配项目内最优 Prompt + 技能分片 + 工具 + 素材。

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

---

## ⚡ 30 秒看到效果

用预构建制品，解包即起（想自构建？见 `scripts/release/build_all.py`）：

```bash
# Windows 解包后
deploy/win/strata-match-v0.1.2/start.bat

# Linux 解包后
bash deploy/linux/strata-match-v0.1.2/start.sh

# 容器（装有 Docker 的机器）
python scripts/release/container/build.py
docker run -d -p 13156:13156 strata-match:latest
```

起服务后验证：

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"帮我写一份商业计划书"}'
```

**效果信号**：响应含 `primary_prompt`（增强后的系统提示词）+ `matched_skills_tags`（选中的技能分片）。一个请求同时拿到专家人设和能力增强。

---

## 它是什么

strata-match 是一个**策略供应引擎**——根据用户意图自动匹配最优 Prompt + skills 技能分片 + 工具定义 + Assets。任何 HTTP 系统都可调用，不绑定 synth-loop。

```
用户意图 → LLM 标签化 → 一级标签匹配 → 二级 skills-tags 匹配 → 增强策略输出
```

**是什么 / 不是什么**：

| 是 | 不是 |
|------|------|
| 策略供应服务（`match_service.py`） | 编排引擎（那是 synth-loop） |
| 多 tc 聚合目录（`tc_directives` sync 冷路径） | LLM 框架 |
| 四种资源统一管理平台（CRUD 路由） | 知识检索（RAG） |
| skills-tags 二级匹配引擎（`skills_prompt_service.py`） | tc 执行者（**只查询不执行**，红线） |
| 独立可服务的 HTTP API（`POST /api/v1/query`） | synth-loop 的附件 |

> **独立可服务**：不依赖任何消费者，可独立运行或与 synth-loop 联动降级。

---

## 你被什么困扰

| 痛点 | 你的感受 |
|------|---------|
| **大规模策略维护不动** | 不可能手动为每个意图维护 Prompt |
| **技能碎片散落在 Prompt 里** | 每个 Prompt 自己写一遍"财务分析能力"——重复 |
| **没有统一查询入口** | 每个服务自己实现一套匹配逻辑 |
| **策略资产用久了就过期** | 没有反馈环来优化匹配质量 |

**核心矛盾**：策略资产散落、手动维护、不随使用反馈进化。

---

## 三步开始用

### 1️⃣ 快速通道

```bash
# Windows 解包后
deploy/win/strata-match-v0.1.2/start.bat

# Linux 解包后
bash deploy/linux/strata-match-v0.1.2/start.sh

# 容器（装有 Docker 的机器）
python scripts/release/container/build.py
docker run -d -p 13156:13156 strata-match:latest
```

### 2️⃣ 意图查询

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"设计用户认证模块","subtypes":"code_generation"}'
# → 返回专家 Prompt + 相关技能分片 + 工具
```

```bash
# 相位感知查询
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"做一期AI科普视频","phase":{"name":"脚本","description":"撰写完整视频脚本，含口播文案、画面描述、转场标记"}}'
```

### 3️⃣ 管理资源

```bash
curl http://localhost:13156/api/v1/prompts/role_play
curl http://localhost:13156/health
```

---

## 它怎么工作

```
请求 → LLM 标签化 → 一级标签匹配 → 二级 skills-tags 精选 → 增强策略输出
```

**两级匹配（一级粗筛 + 二级精选）**：

```
一级：LLM 标签化（tag_user_intent）→ 按标签匹配 Prompt / Tool / Asset（Jaccard 得分 + 权重排序）
二级：从 Prompt 关联的 skills_tags 中，LLM 选出最相关的技能分片 → 查 skills_prompt 表 → 拼接增强主 Prompt → 结构化 skills[] 返回
```

- **相位分支**：请求带 `phase`（含相位名/描述）→ 不走预制模板，`fill_template` + LLM 按相位描述**现写**该相位策略——**单相位定位**，不产整棵相位树，树由消费方自己组装。
- **tc 聚合目录**：sync 冷路径聚合多个 text-cli 端点的指令目录（`GET /text-cli/skills` → UPSERT `tc_directives`）——`tools[]` 带路由信息（`endpoint_alias` / `estimated_time` / `is_async`）；**只查询不执行**。
- **降级链**：LLM 不可用 → 关键词匹配；无匹配 → 兜底 Prompt + 空数组——每一级都保证有策略输出，不把故障抛给调用方。

> 架构细节详见 `docs/design_zh.md`

---

## 它能为你做什么

| 结果 | 为什么 |
|------|--------|
| **一个入口获取全套策略** | 一个 `POST /api/v1/query` 同时拿到 Prompt + 技能 + 工具 + 素材 |
| **策略自动匹配** | LLM 标签化 + 二级匹配，不需要手写 if-else |
| **相位自适应** | 传入相位描述 → LLM 理解语义 → 动态生成该相位的专属策略，不再依赖预制模板 |
| **多语言契约** | 请求带 `lang` → `*_lang` 字典按语言过滤输出；全语种支持，语言可控 |
| **结构化技能** | `skills[]` 结构化返回（key/name/content/tags），供下游直接消费，不再靠 LLM 猜 |
| **相位策略包** | 相位分支返回结构化策略包（prompt+tools+skills+assets+按 lang），保持单相位定位，供消费方多次调用扩展整树 |
| **技能分片跨 Prompt 复用** | skills_prompt 独立表，一条 skill 可被多条 Prompt 引用 |


---

## 三种接入模式

| 模式 | 描述 | 适用场景 |
|------|------|---------|
| **独立模式** | 直接调 `POST /api/v1/query` | 任何需要策略匹配的 HTTP 服务 |
| **联动模式** | synth-loop → strata-match → 编排增强 | synth-loop 全链路 |
| **管理模式** | Admin 面板管理 Prompt/Skill/Tool/Asset | 内容维护 |

---

## 项目结构

```
strata-match/
├── src/                   # 源码
│   ├── app/               #   Python 包（routers/ services/ models/ middleware/）
│   ├── data/              #   运行时 DB
│   └── config.yaml        #   服务配置
├── deploy/                # 部署
│   └── container/         #   Docker 镜像
├── docs/                  # 文档
│   ├── product_zh.md      #     产品文档
│   ├── design_zh.md       #     架构设计
│   └── api_zh.md          #     API 参考
├── examples/              # 使用示例
└── scripts/               # 脚本
```

---

## 文档地图

| 你是 | 去这里 |
|:---|:---|
| 项目介绍 / 完整中文 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/README_zh.md) 或者 [相对地址](README_zh.md) |
| 产品文档 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/docs/product_zh.md) 或者 [相对地址](docs/product_zh.md) |
| 了解技术架构与实现细节 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/docs/design_zh.md) 或者 [相对地址](docs/design_zh.md) |
| API 参考 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/docs/api_zh.md) 或者 [相对地址](docs/api_zh.md) |

---

## 开发状态与版本模型

| 版本 | 验收标准 | 状态 |
|------|---------|:----:|
| v0.1 | 二级匹配 + 四种资源 CRUD + Job 协同 | ✅ 基线版本 |
| v0.1.1 | 认证 + 摄取 + 记忆 + 反馈 | ✅ 基础设施版本 |
| v0.1.2 | 相位驱动动态策略 + fill_template 泛化 + 四项目契约对齐 | ✅ 创新版本 |
| v0.1.2_a | tc 消费链路收敛（B 线聚合目录 + C 线 tools[] 增强 + 统一 token）+ 与 sl 交叉验证 5 项全通过 | ✅ 纠偏（不升版本号） |
| v0.1.2_b | 多语言契约（lang/*_lang 字典 / lang_type）+ 相位供应结构化策略包（skills[]）+ 管理面 `_cn`→`_lang` | ✅ 补强（不升版本号） |

---

## 许可证

| 代码目录 | 协议 | 说明 |
|----------|------|------|
| `src/app/` | Apache 2.0 | 核心匹配引擎，自由使用 |

策略资产由部署者自行管理，不进此 repo。

**Apache 2.0** · [LICENSE](LICENSE) · [GitHub](https://github.com/weihai-limh/strata-match)
