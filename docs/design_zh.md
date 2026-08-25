# strata-match 设计文档

> **文档类型**：技术设计
> **版本**：v0.1.2_b | **日期**：2026-08-25
> **适用范围**：strata-match
> **关联文档**：`product_zh.md`、`api_zh.md`
>
> 本文档回答「工程上怎么做」。所有设计以代码真相为依据。

---

## 一、核心定位

strata-match 是一个**策略供应引擎 + 多 tc 聚合目录**——输入用户意图，输出匹配的 Prompt、技能分片、工具和素材；同时聚合多个 text-cli (tc) 端点的指令目录（`tc_directives`），为下游提供"一个端点推荐、多个 tc 可用"的发现面。

### 是什么 / 不是什么

| 是 | 不是 |
|------|------|
| 策略供应服务（`src/app/services/match_service.py`） | 编排引擎（那是 synth-loop） |
| 多 tc 聚合目录（`tc_endpoints`/`tc_directives` + sync 冷路径，v0.1.2_a） | LLM 框架 |
| 四种资源统一管理平台（`src/app/routers/` CRUD 路由） | 知识检索（RAG） |
| skills-tags 二级匹配引擎（`src/app/services/skills_prompt_service.py`） | tc 执行者（**只查询不执行**，红线） |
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
                          │
                          ▼   GET /text-cli/skills（sync 冷路径，v0.1.2_a）
              ┌──────────────────┐
              │  tc 端点群       │  ← tc_endpoints（凭证代理）/ tc_directives（执行绑定）
              │  (多 text-cli)   │     sm 只查询聚合，不执行（红线）
              └──────────────────┘
```

**设计依据**（`src/app/config.py` `SRC_DIR` 常量）：三层数据独立存储，通过 `tags` 字段关联，不共享外键。v0.1.2_a 起 tc 聚合目录为第四条数据线（`tc_endpoints`/`tc_directives`），与策略资源正交。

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
| textcli | `name + command + usage + endpoint_alias + estimated_time + is_async` | 精简，command 模板含 `{param}` 占位符。`usage` 为 `domain;action` 格式（v0.1.2 新增），与 text-cli 协议对齐；`endpoint_alias`/`estimated_time`/`is_async` 为 v0.1.2_a 新增（来自 tc 聚合目录，供下游路由/分级/异步感知） |
| mcp | 完整 `definition` | 需要 JSON Schema 用 MCP Server |
| api | 完整 `definition` | 需要 HTTP 参数定义 |
| sdk | 完整 `definition` | 需要 SDK 参数定义 |

> **v0.1.2_b 多语言（`_lang`）**：`tools[]`/`assets[]` compact 响应含 `name_lang`/`description_lang`/`described_lang`（按 `lang` 过滤后的单值）；完整模型（`ToolResponse`/`AssetResponse`）含 `name_lang`/`description_lang`/`described_lang`（**完整字典**，供管理端看全量）。DB 层各资源表新增 `lang_type`（分号语种声明）+ `*_lang`（字符串字典）列，`_cn` 列迁移回填后保留。取值逻辑：`lang` 作 key 从 `*_lang` 字典过滤，未命中回退兜底 `*`。

> v0.1.2 新增 `available_tools` 双源协调：工具存在性由 text-cli 静态目录发现，工具推荐由 strata-match 动态匹配。QueryRequest 新增 `available_tools: Optional[List[str]]` 字段——调用方传入当前可用工具列表，strata-match 在推荐时据此过滤。
>
> **v0.1.2_a B4（usage 真相源优先级）**：聚合发现值（`tc_directives`）→ 本地 `tools` 表（`usage` 列）→ command 降级（definition 剥离 `AI:` 前缀）。聚合行的 `endpoint_alias`/`estimated_time`/`is_async` 覆盖本地值后透传至 `tools[]`。

### 3.4 tc 聚合目录（v0.1.2_a B 线）

| 表 | 角色 | 关键字段 |
|----|------|---------|
| `tc_endpoints` | 凭证代理（注册端点） | `alias`/`url`/`service_token`/`access_token`（双 token 预留）/`bind_priority`/`is_active` |
| `tc_directives` | 执行绑定（聚合结果） | `domain`+`action`（`UNIQUE`）/`usage`/`estimated_time`/`is_async`/`endpoint_alias`/`is_available`/`last_synced_at` |

- **sync 冷路径**（`services/tc_discovery.py`）：遍历 `is_active=1` 端点 → 优先 `GET /text-cli/skills`（静态清单）→ UPSERT `tc_directives`（幂等）
- **冲突决胜**：同 `(domain, action)` 多候选 → `bind_priority` 大者胜出，选完即唯一
- **降级**：端点不可达 → 跳过该端点，其行 `is_available=0`（**不跨 provider 切换**）；缓存 TTL（`tc.cache_ttl`，懒刷新）
- **管理面形态（R6）**：直接改 DB/配置种子，**无管理 API**（与 sl 运行时表管理 API 刻意不对称）
- **红线**：sm 只查询聚合、不发起任何出向执行请求；响应零 url / 零 token

---

## 四、数据流设计

### 4.1 请求流（热路径）

```
客户端 → POST /api/v1/query
  │
  ├── [可选] auth 中间件（v0.1.2_a token 双轨：先验权再归身份）
  │     ├── x-stratamatch-token（user/service/admin scope，sha256 hash 校验）
  │     └── x-stratamatch-user-id（身份 → map_user_id：sl-{uuid} → sm-{uuid}）
  │    代码: src/app/middleware/auth.py + services/token_service.py
  │
  ├── 意图分类
  │     ├── LLM 标签化（llm_service.py → 下游 LLM）
  │     └── subtype 判定
  │
  ├── [v0.1.2] 相位路由
  │     ├── phase is not None → fill_template 动态策略生成
  │     │     └── [v0.1.2_a] C1 主动拉取：available_tools=None + tc.discovery=true
  │     │           → 自动注入聚合工具相关子集（Top-N 200）；失败回退空清单
  │     └── phase is null → 检索式匹配（向下兼容）
  │
  ├── [v0.1.2_b] 多语言
  │     ├── QueryRequest 带 lang（缺省默认 en）
  │     ├── 检索路径：primary_prompt/candidates/skills/兜底/多模态按 lang 从 *_lang 字典过滤
  │     ├── 相位路径：PHASE_STRATEGY_TEMPLATE 加 lang 占位 → LLM 按 lang 生成
  │     └── 相位 5 处回退（含 2 处 _get_fallback_response）透传 lang
  │
  ├── 一级匹配
  │     ├── 按标签匹配 Prompt（prompt_service.py）
  │     ├── 按标签匹配 Tool（tool_service.py）
  │     │     └── [v0.1.2_a] B4 合并：tc_directives 聚合值覆盖 usage/alias/estimated_time/is_async
  │     └── 按标签匹配 Asset（asset_service.py）
  │
  ├── 二级 skills-tags 匹配
  │     ├── LLM 从 Prompt.skills_tags 选出最相关项
  │     ├── 查 skills_prompt 表获取内容
  │     ├── 拼接至主 Prompt 末尾（向后兼容字符串）
  │     └── [v0.1.2_b] 结构化返回 skills[]（key/name/content/tags，按 lang 解析）——供 pk SmSeam 升级消费
  │    代码: src/app/services/match_service.py (_apply_skills_enhancement → _skills_to_compact)
  │
  └── 返回增强后的策略响应（含 tool_tasks 异步属性表达，v0.1.2_a；skills[] 结构化，v0.1.2_b）
```

### 4.1.1 相位供应结构化策略包（B 线，v0.1.2_b）

> **核心定位**：sm 保持**单相位定位**（认知隔离+P_ctrl，tc 体系框架），为相位机制（pk）供应结构化策略包。相位树由 pk 的 `PhasePlanPlanner` 多次调用 sm 生成/扩展。

**sm 相位供应的三条硬约束（为什么如此）**：

| 约束 | 含义 | 代码 |
|------|------|------|
| **单相位**（不产整树） | sm 每次按一个相位意图返回**一个相位**的策略包；pk 多次调用扩展整树 | `query_with_phase`（`match_service.py:409`） |
| **结构化** | 返回 prompt + tools[] + skills[] + assets[]（结构化素材，供 pk `PhaseDef` 注入，不再靠 LLM 猜） | `QueryResponse.skills`（schemas.py） |
| **多语言** | 相位分支 LLM 按 `lang` 生成（`PHASE_STRATEGY_TEMPLATE` 加 `lang` 占位） | `query_with_phase` fill_template |

**相位 5 处回退 lang 透传**（降级路径语言一致）：

| 回退点 | 代码位置 | 调用 |
|---|---|---|
| 模糊相位兜底 | `:428` | `find_best_prompt` |
| 标签化空 | `:447` | `_get_fallback_response` |
| 无匹配 Prompt | `:457` | `_get_fallback_response` |
| LLM 生成失败 | `:506` | `find_best_prompt` |
| 异常兜底 | `:553` | `find_best_prompt` |

> 消费方（pk/sl）的 `SmSeam` 升级适配见 `CONSUMER_ADAPT_V0_1_2_b_zh.md`（非本 sm 设计范围）。

### 4.1.2 错误与降级路径

| 场景 | 行为 |
|------|------|
| 无匹配 Prompt | 返回默认 Prompt |
| 无匹配工具 | 返回空数组 |
| 无匹配 Asset | 返回空数组 |
| LLM 标签化失败 | 使用原始 user_ask 关键词匹配 |
| 下游 LLM 不可用 | 降级到关键词匹配（无 LLM 标签化） |
| [v0.1.2_a] tc 端点不可达 | 跳过该端点（is_available=0），其余正常，不跨 provider |
| [v0.1.2_a] C1 自动注入失败 | 回退空工具清单，不阻塞策略生成 |

### 4.2 配置流

```
src/config.yaml → Settings 模型（Pydantic）
  ├── ServerSettings → host, port
  ├── DatabaseSettings → path（SRC_DIR 解析）
  ├── LLMSettings → api_base, api_key
  ├── MatchingSettings → top_n, fallback_strategy
  ├── CacheSettings → ttl, max_size
  ├── AuthSettings → enabled, required, exempt_paths（v0.1.2_a：query 已移出豁免）
  └── TCSettings（v0.1.2_a）→ endpoints（列表）, discovery（bool）, cache_ttl（默认 60）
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
| `tc`（v0.1.2_a） | `config.yaml` | discovery=false, cache_ttl=60 | `services/tc_discovery.py` |

### 7.2 持久化

| 表 | 数据库 | 用途 |
|----|--------|------|
| `prompts_all` | SQLite | Prompt 统一表（含 type 字段区分 role_play/tool/multimodal；v0.1.2_b：+ `*_lang`/`lang_type` 列） |
| `skills_prompt` | SQLite | 技能分片（key 唯一键；v0.1.2_b：+ `content_lang`/`name_lang`/`lang_type` 列） |
| `tools` + `tool_tags` | SQLite | 工具定义 + 标签关联（v0.1.2_a：+ `usage` 列；v0.1.2_b：+ `name_lang`/`description_lang`/`lang_type`） |
| `assets` | SQLite | 创作素材（v0.1.2_b：+ `name_lang`/`described_lang`/`lang_type`） |
| `tags` | SQLite | 标签（含同义词） |
| `users` | SQLite | 用户认证（sm-{uuid}） |
| `user_memories` | SQLite | 用户持久化记忆 |
| `feedback` | SQLite | 质量反馈 |
| `ingestion_jobs` | SQLite | 导入任务 |
| `jobs` | SQLite | Job 记录 |
| `tc_endpoints`（v0.1.2_a） | SQLite | tc 端点凭证代理（alias/url/双 token 预留/bind_priority） |
| `tc_directives`（v0.1.2_a） | SQLite | tc 执行绑定（UNIQUE(domain,action) + estimated_time/is_async） |
| `tokens`（v0.1.2_a） | SQLite | 统一 token（sha256 hash + scope 分层 + 预留过期/撤销列） |

---

## 八、安全设计

### 8.0 威胁假设

| 假设 | 影响 | 当前措施 |
|------|------|---------|
| 部署在内网 | 低 | `auth.enabled=false` |
| 恶意调用 query | 中 | `auth.enabled=true` + `required=true` 时强制认证（v0.1.2_a：query 已移出豁免，需 token） |
| synth-loop 内部调用 | 低 | service scope token + user-id 透传（v0.1.2_a token 双轨） |
| tc 凭证外泄（v0.1.2_a） | 高 | tc_endpoints 双 token 落库预留；响应零 url / 零 token（红线，测试锁定） |

### 8.1 认证三层行为 + token 双轨（v0.1.2_a）

**身份层（x-stratamatch-user-id）**：

| enabled | required | 行为 |
|---------|----------|------|
| `false` | 忽略 | 完全无视 user-id |
| `true` | `false` | 有则校验，无则放行 |
| `true` | `true` | 必须携带有效 user-id，否则 401（`exempt_paths` 除外） |

**权限层（x-stratamatch-token，v0.1.2_a 新增）**：先验权再归身份。
- `tokens` 表 sha256 hash 存储；scope 分层 `user | service | admin`
- `verify_token(service, token, scope)` 单函数抽象（未来管理服务接缝）；`map_user_id`：`sl-{uuid}` → `sm-{uuid}`
- query 已移出 `exempt_paths`（config.py 默认值 + config.yaml 同步）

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
| v0.1.2_a | tc 消费链路收敛（B 线聚合目录 + C 线 tools[] 增强 + 统一 token）+ 与 sl 交叉验证 5 项全通过 | 纠偏版本（不升版本号） |
| v0.1.2_b | 多语言契约（lang/*_lang 字典/lang_type）+ 相位供应结构化策略包（skills[]）+ 管理面 `_cn`→`_lang` | 补强版本（不升版本号） |


---

## 十二、已知偏差与技术债

| 偏差 | 影响 |
|------|------|
| 质量反馈仅记录不分析 | 数据在堆积，v0.2 需分析逻辑 |
| three Prompt tables 维护成本 | 分表字段差异大，但查询需 VIEW |
| 预处理脚本 argparse 无配置文件 | 批量处理需手动传参 |
| tc 端点 `query` 内容齐备度依赖各运行时（v0.1.2_a） | 某端点 /skills 可能返回空；sync 空结果降级为"该源无条目"，不致命 |
| `tool_tasks` 仅表达异步属性不触发编排（v0.1.2_a） | 异步消费由下游（sl 强化客户端）负责，sm 不越界 |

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
| **只查询不执行（v0.1.2_a 红线）** | sm 聚合 tc 目录但不发起任何执行请求 | 响应零 url / 零 token；测试锁定 |
| **管理面刻意不对称（v0.1.2_a）** | 聚合目录直接改 DB，无管理 API | 与 sl 运行时表管理 API 不对称是有意设计（R6） |
| **语言数据驱动（v0.1.2_b）** | `lang` 作 key 从 `*_lang` 字典过滤，语言由数据声明而非命名硬编码 | `_lang` 全语种支持，`lang_type` 分号声明语种集合 |
| **结构化策略包（v0.1.2_b）** | sm 保持单相位定位（认知隔离+P_ctrl），响应含结构化 skills[] 供 pk 消费 | `QueryResponse.skills`；不产整棵相位树 |

---

_文档版本：v1.1｜2026-08-25｜V0.1.2_b（多语言契约 lang/*_lang/lang_type + 结构化 skills[] + 管理面 _cn→_lang）_
