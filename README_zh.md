# strata-match

> **版本标记**：当前文档内容基于 `v0.1.1` 验收完成的场景进行表述。当前阶段：`0.1.1 → 0.1.2`。

**策略供应引擎** — 标签匹配 + LLM 精选 + 自动摄取 + 用户记忆 + 质量反馈

> 一个 `POST /api/v1/query` —— 自动匹配最优 Prompt + 技能分片 + 工具 + 素材。不用手写策略。

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

---

## ⚡ 30 秒看到效果

```bash
pip install -r src/requirements.txt
PYTHONPATH=src python -m app.main

# 意图匹配查询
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
pip install -r src/requirements.txt
PYTHONPATH=src python -m app.main
# 服务运行在 http://localhost:13156
```

### 2️⃣ 意图查询

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"设计用户认证模块","subtypes":"code_generation"}'
# → 返回专家 Prompt + 相关技能分片 + 工具
```

> v0.1.2 新增相位驱动模式：传入 `phase` 字段 → LLM 理解相位语义 → 动态生成该相位的专属策略，不依赖预制模板。

```bash
# 相位感知查询（v0.1.2）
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

## 它能为你做什么

| 结果 | 为什么 |
|------|--------|
| **一个入口获取全套策略** | 一个 `POST /api/v1/query` 同时拿到 Prompt + 技能 + 工具 + 素材 |
| **策略自动匹配** | LLM 标签化 + 二级匹配，不需要手写 if-else |
| **相位自适应（v0.1.2）** | 传入相位描述 → LLM 理解语义 → 动态生成该相位的专属策略，不再依赖预制模板 |
| **技能分片跨 Prompt 复用** | skills_prompt 独立表，一条 skill 可被多条 Prompt 引用 |
| **自动摄取替代手动维护** | JSONL 预处理 + 管理页面上传，UPSERT 幂等入库 |
| **反馈驱动持续改进** | quality feedback 记录，v0.2 分析优化匹配 |
| **独立可服务** | 不绑定 synth-loop，���何 HTTP 客户端都可调用 |

---

## 与同类方案对比

| 能力 | 传统 Prompt 管理 | RAG | **strata-match** |
|------|:--------------:|:---:|:----------------:|
| 意图→Prompt 自动匹配 | ❌ 手动 | ❌ 检索 | ✅ 二级匹配 |
| 技能分片复用 | ❌ | ❌ | ✅ skills-tags |
| 工具+Assets 联动 | ❌ | ❌ | ✅ 统一返回 |
| 自动摄取管道 | ❌ | 部分 | ✅ JSONL + UPSERT |
| 质量反馈环 | ❌ | ❌ | ✅ recording phase |
| 独立可服务 HTTP | ❌ | ✅ | ✅ |

---

## 2 条媒介轴

| 轴 | 媒介 | 赋能能力 | 场景 |
|----|------|---------|------|
| **策略查询** | `POST /api/v1/query` | 任意 HTTP 客户端获取专家策略 | synth-loop 调用或独立 cURL |
| **管理面板** | `http://localhost:13156/admin/*` | Prompt/Tool/Asset/User 可视化 | 运维管理 |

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
└── scripts/ingest/        # 数据摄取脚本
```

## 文档地图

| 类别 | 文件 | 说明 |
|------|------|------|
| 📖 产品文档 | [docs/product_zh.md](docs/product_zh.md) | 产品定位、能力、上手 |
| 🏗️ 设计文档 | [docs/design_zh.md](docs/design_zh.md) | 系统架构、数据流、匹配引擎 |
| 📡 API 参考 | [docs/api_zh.md](docs/api_zh.md) | 端点定义 |

## 开发状态

| 版本 | 验收标准 | 状态 |
|------|---------|:----:|
| v0.1 | skills-tags 二级匹配 + subtype 分类 + Job 协同 | ✅ 已发布 |
| v0.1.1 | 自动摄取 + 用户认证 + 记忆 + 质量反馈 | ✅ 已发布 |
| v0.1.2 | 相位驱动动态策略 + 四项目契约对齐 + 测试基建 | 🔧 代码完成，待联调 |
| v0.2（规划） | 质量反馈分析 + 路由准确率可观测 | ⏳ |

**诚实地说**：单人项目（bus factor=1），零外部用户。项目是策略引擎骨架——部署时不附带策略资产，策略内容由部署者自行管理。

## 参与

| 你想做什么 | 去这里 |
|-----------|--------|
| 快速上手 | 看上面的「三步开始用」 |
| 了解架构 | [docs/design_zh.md](docs/design_zh.md) |

## 四件套

每个项目都可以单独部署、单独提供价值。它们原生解耦——
只在管道场景中组合，且 synth-loop 在 strata-match / text-cli 不可用时自动降级运行。

| 项��� | 独立做什么 | 在管道中的角色 |
|------|-----------|---------------|
| [text-cli](https://github.com/weihai-limh/text-cli) | 分布式指令执行——`AI:域;动作` 协议，10 个工具包随运行时附带，A0-A9 渐进式部署 | 执行引擎——计划编译器输出 path JSON → `--async` 异步委托 |
| strata-match | 策略供应——`POST /api/v1/query` 返回 Prompt+技能+工具，相位驱动动态策略生成（v0.1.2） | 策略供应——每相位动态匹配最优 Prompt + 技能分片 |
| [synth-loop](https://github.com/weihai-limh/synth-loop) | LLM 编排——OpenAI/Anthropic 兼容端点，分形路由+任务链+多相位管道（v0.1.2） | 管道大脑——PipelineSession + 计划编译器 + 三闸推进 |
| [drive-magic](https://github.com/weihai-limh/drive-magic) | 融合镜像——一条 docker 命令拉起全栈，Web 管理面+六媒介触达，Chrome 插件管道仪表盘（v0.1.1） | 管道界面——相位进度条、路径编辑器、制品预览 |

## 许可证

| 代码目录 | 协议 | 说明 |
|----------|------|------|
| `src/app/` | Apache 2.0 | 核心匹配引擎，自由使用 |

策略资产由部署者自行管理，不进此 repo。
