# strata-match 设计文档

> **文档类型**：技术设计
> **版本**：v0.1.2 | **日期**：2026-07-23
> **适用范围**：strata-match
> **关联文档**：`product_zh.md`、`api_zh.md`
>
> 本文档回答「工程上怎么做」。所有设计以代码真相为依据。

---

## 一、核心定位

strata-match 是一个**策略供应引擎**——输入用户意图，输出匹配的 Prompt、技能分片、工具和素材。

### 是什么 / 不是什么

| 是 | 不是 |
|------|------|
| 策略供应服务（`src/app/services/match_service.py`） | 编排引擎（那是 synth-loop） |
| 四种资源统一管理平台（`src/app/routers/` CRUD 路由） | LLM 框架 |
| skills-tags 二级匹配引擎（`src/app/services/skills_prompt_service.py`） | 知识检索（RAG） |
| 独立可服务的 HTTP API（`POST /api/v1/query`） | synth-loop 的附件 |

---

## 二、系统架构

### 2.1 部署拓扑

```
┌──────────────┐     POST /api/v1/query    ┌──────────────────┐
│  synth-loop  │ ───────────────────────→  │   strata-match   │
│  （编排层）  │                           │   localhost:13156 │
└──────────────┘                           └────────┬─────────┘
                                                    │
                          ┌─────────────────────────┼──────────────────┐
                          ▼                         ▼                  ▼
              ┌──────────────────┐      ┌──────────────────┐  ┌────────────────┐
              │   Prompt 表      │      │  skills_prompt   │  │  Tools/Assets  │
              │  role_play/tool/ │      │  技能分片独立表   │  │  按 subtype    │
              │  multimodal      │      │  tag 唯一键       │  │  精简返回       │
              └──────────────────┘      └──────────────────┘  └────────────────┘
```

**设计依据**（`src/app/config.py` `SRC_DIR` 常量）：三层数据独立存储，通过 `tags` 字段关联，不共享外键。

### 2.2 平面/分层

| 平面 | 组件 | 职责 | 代码位置 |
|------|------|------|---------|
| **用户面** | 外部客户端 | 通过 `POST /api/v1/query` 查询策略 | 外部 |
| **匹配面** | 匹配引擎 | 一级标签匹配 + 二级 skills-tags 精选 | `src/app/services/match_service.py` |
| **资源面** | 资源管理器 | Prompt/Tool/Asset/Skills-Prompt CRUD | `src/app/routers/` |
| **管理面** | 管理面板 | 用户管理、数据摄取、审核 | `src/app/routers/admin.py` |

### 2.3 外部依赖接口

| 外部服务 | 调用方式 | 代码引用 |
|---------|---------|---------|
| 下游 LLM（标签化/技能选择） | `src/app/services/llm_service.py` | HTTP 调用 |
| synth-loop（被调用方） | `POST /api/v1/query` | `src/app/routers/query.py` |

---

## 三、主线服务设计

### 3.1 路由层（`src/app/routers/` — 12 个模块）

| 能力 | 实现 | 端点 |
|------|------|------|
| 策略查询 | `query.py` | `POST /api/v1/query` |
| Prompt CRUD | `prompts.py`、`skills_prompt.py` | `/api/v1/prompts/{type}`、`/api/v1/skills-prompt` |
| 工具管理 | `tools.py` | `/api/v1/tools` |
| 资产管理 | `assets.py` | `/api/v1/assets` |
| 标签管理 | `tags.py` | `/api/v1/tags` |
| Job 协同 | `jobs.py` | `/api/v1/jobs` |
| 记忆管理 | `memories.py` | `/api/v1/memories` |
| 反馈 | `feedback.py` | `POST /api/v1/feedback` |
| 数据摄取 | `ingest.py` | `POST /api/v1/ingest` |
| 用户管理 | `users.py` | `/api/v1/users` |
| 管理面板 | `admin.py` | `/admin/*` |

### 3.2 服务层（`src/app/services/` — 10 个模块）

| 能力 | 实现 | 说明 |
|------|------|------|
| 匹配引擎 | `match_service.py` | 一级标签匹配 + subtype 分类 |
| 技能匹配 | `skills_prompt_service.py` | 二级 skills-tags LLM 精选 |
| Prompt 服务 | `prompt_service.py` | Prompt 增删改查 |
| 工具服务 | `tool_service.py` | 工具 CRUD + subtype 过滤 |
| 资产服务 | `asset_service.py` | Assets CRUD |
| 标签服务 | `tag_service.py` | 标签管理 |
| 摄取服务 | `ingestion_service.py` | JSONL 预处理入库 |
| LLM 调用 | `llm_service.py` | 下游 LLM HTTP 调用 |
| Job 服务 | `job_service.py` | Job 记录 + step_history |
| 记忆服务 | `memory_service.py` | 用户记忆 CRUD |

### 3.3 工具系统

| subtype | 返回格式 | 说明 |
|---------|---------|------|
| textcli | `name + command + description + usage` | 精简，command 模板含 `{param}` 占位符。`usage` 为 `domain;action` 格式（v0.1.2 新增），与 text-cli 协议对齐 |
| mcp | 完整 `definition` | 需要 JSON Schema ��用 MCP Server |
| api | 完整 `definition` | 需要 HTTP 参数定义 |
| sdk | 完整 `definition` | 需要 SDK 参数定义 |

> v0.1.2 新增 `available_tools` 双源协调：工具存在性由 text-cli 静态目录发现，工具推荐由 strata-match 动态匹配。QueryRequest 新增 `available_tools: Optional[List[str]]` 字段——调用方传入当前可用工具列表，strata-match 在推荐时据此过滤。

---

## 四、数据流设计

### 4.1 请求流（热路径）

```
客户端 → POST /api/v1/query
  │
  ├── [可选] auth 中间件 → x-stratamatch-user-id 校验
  │    代码: src/app/middleware/auth.py
  │
  ├── 意图分类
  │     ├── LLM 标签化（llm_service.py → 下游 LLM）
  │     └── subtype 判定
  │
  ├── [v0.1.2] 相位路由
  │     ├── phase is not None → fill_template 动态策略生成
  │     └── phase is null → 检索式匹配（向下兼容）
  │
  ├── 一级匹配
  │     ├── 按标签匹配 Prompt（prompt_service.py）
  │     ├── 按标签匹配 Tool（tool_service.py）
  │     └── 按标签匹配 Asset（asset_service.py）
  │
  ├── 二级 skills-tags 匹配
  │     ├── LLM 从 Prompt.skills_tags 选出最相关项
  │     ├── 查 skills_prompt 表获取内容
  │     └── 拼接至主 Prompt 末尾
  │    代码: src/app/services/match_service.py (_apply_skills_enhancement)
  │
  └── 返回增强后的策略响应
```

### 4.1.1 错误与降级路径

| 场景 | 行为 |
|------|------|
| 无匹配 Prompt | 返回默认 Prompt |
| 无匹配工具 | 返回空数组 |
| 无匹配 Asset | 返回空数组 |
| LLM 标签化失败 | 使用原始 user_ask 关键词匹配 |
| 下游 LLM 不可用 | 降级到关键词匹配（无 LLM 标签化） |

### 4.2 配置流

```
src/config.yaml → Settings 模型（Pydantic）
  ├── ServerSettings → host, port
  ├── DatabaseSettings → path（SRC_DIR 解析）
  ├── LLMSettings → api_base, api_key
  ├── MatchingSettings → top_n, fallback_strategy
  ├── CacheSettings → ttl, max_size
  └── AuthSettings → enabled, required, exempt_paths
```

---

## 五、统一终端契约

### 对外 API

| 端点 | 方法 | 说明 | 鉴权 |
|------|------|------|:----:|
| `/api/v1/query` | POST | 策略查询（核心入口） | 可选 |
| `/api/v1/prompts/{type}` | GET/POST/PATCH/DELETE | Prompt CRUD | 可选 |
| `/api/v1/skills-prompt` | GET/POST/PATCH/DELETE | 技能分片 CRUD | 可选 |
| `/api/v1/tools` | GET/POST/PATCH/DELETE | 工具管理 | 可选 |
| `/api/v1/assets` | GET/POST/PATCH/DELETE | 资产管理 | 可选 |
| `/api/v1/tags` | GET/POST/PATCH/DELETE | 标签管理 | 可选 |
| `/api/v1/jobs` | GET/POST | Job 管理 | 可选 |
| `/api/v1/users` | GET/POST/PUT/DELETE | 用户管理 | 可选 |
| `/api/v1/memories` | GET/POST/PATCH/DELETE | 记忆 CRUD | 可选 |
| `/api/v1/feedback` | POST | 质量反馈 | 可选 |
| `/api/v1/ingest` | POST | 数据摄取 | 可选 |
| `/health` | GET | 健康检查 | 无 |

### 服务间契约（synth-loop ↔ strata-match）

| 调用方 | 接口 | 协议 | 超时 |
|--------|------|:----:|:----:|
| synth-loop → strata-match | `POST /api/v1/query` | HTTP | 5s |
| synth-loop → strata-match | `POST /api/v1/users` | HTTP | 5s |
| synth-loop → strata-match | `GET /api/v1/memories` | HTTP | 5s |

> 完整契约见 `docs/product/api_zh.md`

---

## 六、媒介层设计

| 媒介 | 入口 | 赋能能力 |
|------|------|---------|
| 策略查询 | `POST /api/v1/query` | 任何 HTTP 客户端获取策略 |
| 管理面板 | `http://localhost:13156/admin/*` | Prompt/Tool/Asset/User 可视化 |
| 摄取管理 | `POST /api/v1/ingest` | JSONL 批量入库 |

---

## 七、配置与持久化设计

### 7.1 配置

| 配置段 | 文件 | 默认值 | 代码消费方 |
|--------|------|--------|-----------|
| `server` | `config.yaml` | host=0.0.0.0, port=13156 | `main.py` |
| `database` | `config.yaml` | path=data/strata_match.db | `database.py` |
| `llm` | `config.yaml` | api_base, api_key, model | `llm_service.py` |
| `matching` | `config.yaml` | top_n=3 | `match_service.py` |
| `cache` | `config.yaml` | enabled=true, ttl=3600 | `match_service.py` |
| `auth` | `config.yaml` | enabled=false | `middleware/auth.py` |

### 7.2 持久化

| 表 | 数据库 | 用途 |
|----|--------|------|
| `prompts_all` | SQLite | Prompt 统一表（含 type 字段区分 role_play/tool/multimodal） |
| `skills_prompt` | SQLite | 技能分片（key 唯一键） |
| `tools` + `tool_tags` | SQLite | 工具定义 + 标签关联 |
| `assets` | SQLite | 创作素材 |
| `tags` | SQLite | 标签（含同义词） |
| `users` | SQLite | 用户认证（sm-{uuid}） |
| `user_memories` | SQLite | 用户持久化记忆 |
| `feedback` | SQLite | 质量反馈 |
| `ingestion_jobs` | SQLite | 导入任务 |
| `jobs` | SQLite | Job 记录 |

---

## 八、安全设计

### 8.0 威胁假设

| 假设 | 影响 | 当前措施 |
|------|------|---------|
| 部署在内网 | 低 | `auth.enabled=false` |
| 恶意调用 query | 中 | `auth.enabled=true` + `required=true` 时强制认证 |
| synth-loop 内部调用 | 低 | `exempt_paths` 豁免 9 条路径 |
| 策略资产泄露 | 高 | 资产独立分发，代码不含 5000+ Prompt |

### 8.1 认证三层行为

| enabled | required | 行为 |
|---------|----------|------|
| `false` | 忽略 | 完全无视 user-id |
| `true` | `false` | 有则校验，无则放行 |
| `true` | `true` | 必须携带有效 user-id，否则 401（`exempt_paths` 除外） |

---

## 九、非功能性设计

### 9.1 可观测性

| 能力 | 实现 |
|------|------|
| 日志 | structlog（json 格式） |
| 健康检查 | `/health` 端点 |
| 缓存 | cachetools TTL 缓存（`match_service.py`） |

### 9.2 降级策略

| 级别 | 条件 | 行为 |
|:----:|------|------|
| L1 | 完整匹配 | 一级 + 二级 + LLM 标签化 |
| L2 | LLM 不可用 | 关键词匹配，无标签化 |
| L3 | 无匹配 | 返回默认 Prompt + 空数组 |

### 9.3 可靠性

- 下游 LLM 调用有超时配置（5s）
- 缓存 TTL 可配置（默认 1h）
- UPSERT 幂等入库（`ingestion_service.py`）

---

## 十、乘数效应结构

| 基础设施 | 乘数产品 |
|---------|---------|
| 一级标签匹配 | 自动匹配策略 |
| 二级 skills-tags | 技能分片跨 Prompt 复用 |
| 自动摄取管道 | 从人工管理转为 JSONL 自动入库 |
| quality feedback | v0.2 分析后优化匹配质量 |

---

## 十一、版本契约

| 版本 | 验收标准 | 里程碑定位 |
|------|---------|-----------|
| v0.1 | 二级匹配 + 四种资源 CRUD + Job 协同 | 基线版本 |
| v0.1.1 | 认证 + 摄取 + 记忆 + 反馈 | 基础设施版本 |
| v0.1.2 | 相位驱动动态策略 + fill_template 泛化 + 四项目契约对齐 | 创新版本 |
| v0.2（规划） | 质量反馈分析 + 路由优化 | 闭环版本 |

---

## 十二、已知偏差与技术债

| 偏差 | 影响 |
|------|------|
| 质量反馈仅记录不分析 | 数据在堆积，v0.2 需分析逻辑 |
| three Prompt tables 维护成本 | 分表字段差异大，但查询需 VIEW |
| 预处理脚本 argparse 无配置文件 | 批量处理需手动传参 |

---

## 十三、测试架构

### 测试分层

| 层 | 位置 | 运行条件 | 覆盖内容 |
|----|------|---------|---------|
| 静态测试 | 离线 pytest | 匹配逻辑、CRUD、认证、迁移 |
| 动态测试 | 需服务运行 | API 端到端、管理页面 |

### 冒烟测试

```bash
PYTHONPATH=src python -m app.main
curl http://localhost:13156/health
# → {"status": "ok", "service": "strata-match"}
```

---

## 十五、架构预留

以下能力已在架构中定义设计位，当前版本未实现，计划在后续版本交付。

| 能力 | 架构中的设计位 | 涉及的组件 | 计划版本 |
|------|------|------|:---:|
| 质量反馈分析 | feedback 表的数据分析逻辑，用于优化匹配准确率 | `src/app/services/`（新增分析服务） | v0.2 |
| 路由准确率可观测 | 匹配准确率的量化监控指标与可视化 | `src/app/services/match_service.py`（扩展） | v0.2 |

---

## 十六、设计原则

| 原则 | 含义 | 体现 |
|------|------|------|
| **独立可服务** | 不依赖任何消费者 | RESTful API，标准 JSON |
| **策略与消费者解耦** | 只通过 API 契约通信 | synth-loop 可降级运行 |
| **二级匹配提升精度** | 一级粗筛 + LLM 精选 | `skills_prompt_service.py` |
| **内容与代码分离** | 策略资产不进 repo | 独立分发，scripts/ingest/ 管道 |
| **自动摄取优于手动** | JSONL 预处理 + 管理页面上传 | `ingestion_service.py` UPSERT |
| **精简返回** | textcli 工具只返回 name+command+description | 无需 JSON Schema |

---

_文档版本：v1.0｜2026-07-15｜补元数据块 + 架构预留节_
