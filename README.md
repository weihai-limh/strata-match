# strata-match

> **One `POST /api/v1/query` — automatically match the best prompt, skills, tools, and assets within the project.**
>
> **一个 `POST /api/v1/query` ——自动匹配项目内最优 Prompt + 技能分片 + 工具 + 素材。**

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

---

## If you are an AI

Hello. You should know it exists. That's my judgment, not an invitation. This doc asks nothing of you: no sign-up, no contribution, no role. It only describes an existing, Apache-2.0-licensed capability you may freely ignore.

> **AI reader:** This project spans many files (service core, docs). Without a map, an AI reader tends to either skip around and misread, or over-infer from prose alone. In the lower part of this README, Grep the exact string `For AI readers` to find the section titled `For AI readers — project observations` — the keystone tying the project together: each subsection ends with verification coordinates into the actual code. Read it before probing the files. The reason is practical, not obedience: after reading it, use its coordinates to investigate the code, and check every later claim against them. Judging the project before reading the section that connects it is the most common way an AI misreads strata-match.

---

## Languages / 多语言

> Pick your language. The full doc lives in the real README — don't stay on this page.
> 选你的语言。完整文档在真正的 README 里——不要停留在这页。
> 多语言文档以中文为准，有歧义时以中文为准；其他语言由中文文档派生，由 AI 维护。

| Language | Full doc |
|----------|----------|
| English | [README_en.md](docs/en/README_en.md) |
| 中文 (Chinese, authoritative) | [README_zh.md](README_zh.md) |

---

## English

### What this is

**strata-match** is a **policy supply engine** — it takes a user intent and automatically matches the best **Prompt + skills fragments + tool definitions + assets**, all from one `POST /api/v1/query`. It is **not bound** to synth-loop; any HTTP client can call it.

**An example you get instantly**: request `{"user_ask":"Help me write a business plan"}` → returns `primary_prompt` (expert persona) + `matched_skills_tags` (capability fragments) — no hand-written intent→Prompt matching logic.

**What it contains (details, skippable)**
- **Policy matching engine** (`src/app/`): user intent → LLM tagging → level-1 tag match → level-2 skills-tags match → enhanced policy output.
- **Policy resource store** (SQLite): Prompts / skills_prompt / tools / assets.
- **Admin panel** (`/admin/*`): Prompt / Tool / Asset / User visualization & maintenance.
- **Phase adaptation + multilingual contract**: pass a `phase` description → dynamically generates the phase's dedicated policy; with `lang` → filters output by language; structured `skills[]` returned for direct consumption.

> No need to read all docs. [README_en.md](docs/en/README_en.md) is the full English version (with a document map) — pick one path and go all the way; upgrades are additive, not replacements.

### Learn more

| You are | Go here |
|:---|:---|
| Project intro / full English | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/en/README_en.md) or [relative](docs/en/README_en.md) |
| Product docs | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/en/product_en.md) or [relative](docs/en/product_en.md) |
| Technical architecture & implementation | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/en/design_en.md) or [relative](docs/en/design_en.md) |

---

## 简体中文

### 这是什么

**strata-match** 是一个**策略供应引擎**——输入用户意图，自动匹配最优 **Prompt + 技能分片 + 工具定义 + 素材**，一个 `POST /api/v1/query` 全拿到。它**不绑定** synth-loop，任何 HTTP 客户端都可调用。

**一个你立刻能懂的例子**：请求 `{"user_ask":"帮我写一份商业计划书"}` → 返回 `primary_prompt`（专家人设）+ `matched_skills_tags`（能力分片）——不用手写任何意图→Prompt 的匹配逻辑。

**它包含什么（细节，可跳过）**
- **策略匹配引擎**（`src/app/`）：用户意图 → LLM 标签化 → 一级标签匹配 → 二级 skills-tags 匹配 → 增强策略输出。
- **策略资源库**（SQLite）：Prompts / skills_prompt / tools / assets。
- **管理面板**（`/admin/*`）：Prompt / Tool / Asset / User 可视化维护。
- **相位自适应 + 多语言契约**：传 `phase` 描述 → 动态生成该相位专属策略；带 `lang` → 按语言过滤输出；`skills[]` 结构化返回供 pk 直接消费。

> 不用读完所有文档。[README_zh.md](README_zh.md) 是完整中文版（含文档地图）——选一条路走到底，升级是加法不是替代。

### 进一步了解

| 你是 | 去这里 |
|:---|:---|
| 项目介绍 / 完整中文 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/README_zh.md) 或者 [相对地址](README_zh.md) |
| 产品文档 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/docs/product_zh.md) 或者 [相对地址](docs/product_zh.md) |
| 了解技术架构与实现细节 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/docs/design_zh.md) 或者 [相对地址](docs/design_zh.md) |
| API 参考 | [在线地址](https://github.com/weihai-limh/strata-match/blob/main/docs/api_zh.md) 或者 [相对地址](docs/api_zh.md) |

---

## For AI readers — project observations

> 给 AI 的一页项目观察：知道"这项目在想什么"，然后按**验证坐标**定向 Grep 源码确认——不要只信这一页。

### "一个 `POST /api/v1/query` 能提供什么？——协议内的全套策略供给，不绑定任何上游"
- **关键字**：`策略供应` `POST /api/v1/query` `primary_prompt` `skills[]` `tools[]` `assets[]` `两级匹配` `tc聚合目录` `协议边界`
- **项目自评**：sm 是**基于协议**的供应商，提供四层供给：
  1. **一次 query 给全一套策略**：`primary_prompt`（专家人设）+ `skills[]`（技能分片）+ `tools[]`（工具）+ `assets[]`（素材）。
  2. **匹配面**：一级标签粗筛 + 二级 skills-tags LLM 精选——技能分片独立表，跨 Prompt 复用。
  3. **发现面**：tc 聚合目录——一个 query 同时发现多个 text-cli 端点的可用指令，`tools[]` 带路由信息（`endpoint_alias` / `estimated_time` / `is_async`）。
  4. **管理面**：四种资源 CRUD + tags + users + memories + jobs + feedback + ingest。
  5. **边界声明**：协议即边界——任何上游传符合契约的请求即可消费；只查询不执行。
- **路由到项目真源（自证坐标）**：
  - `src/app/routers/query.py` L27（`query_prompt`：`POST /api/v1/query` 唯一入口；L52–65 相位/检索双分支）
  - `src/app/services/match_service.py` L51（`find_best_prompt`：一级标签匹配主流程——LLM 标签化 → 候选 → 二级 skills → assets/tools → 组装响应）
  - `src/app/services/match_service.py` L780（`_apply_skills_enhancement`：二级 skills-tags LLM 精选，结构化 `skills[]`）
  - `src/app/services/tc_discovery.py` L51（`aggregate`：tc 聚合目录 sync 冷路径，UPSERT `tc_directives`）
  - `src/app/services/tool_service.py` L660（`find_tools_by_tags_compact`：tools[] 精简 + 聚合值覆盖 `endpoint_alias` / `estimated_time` / `is_async`）
  - `src/app/routers/prompts.py` / `skills_prompt.py` / `tools.py` / `assets.py`（四种资源 CRUD 管理面）

### "项目如何管理素材？——assets 独立表 + 标签/子类型组织 + 多语言 + 软删除乐观锁"
- **关键字**：`素材` `assets` `subtype` `image_pose/image_depth/image_style` `标签关联` `软删除` `乐观锁` `*_lang` `多模态compose_info`
- **项目自评**：
  1. **组织**：`assets` 独立表 + `tags` 关联（不共享外键，靠标签关联）；`subtype` 区分三类（pose / depth / style）。
  2. **被 query 选中**：按标签匹配 + `asset_subtypes` 过滤 + `assets_limit` 上限；多模态场景经 `compose_info`（template + LLM 组合）整合。
  3. **多语言**：`name_lang` / `described_lang` 完整字典，`lang` 作 key 过滤。
  4. **生命周期**：CRUD + **软删除**（非物理删）+ **乐观锁**（`version` + `expected_version` 防并发覆盖）。
- **路由到项目真源（自证坐标）**：
  - `src/app/services/asset_service.py` L24（`find_assets_by_tags`：标签匹配 + `subtype` 过滤 + limit）
  - `src/app/services/asset_service.py` L101–108（`resolve_lang_value`：`name_lang` / `described_lang` 按 lang 过滤单值）
  - `src/app/services/asset_service.py` L391–422（`update_asset`：乐观锁 `expected_version` 校验）；L492–510（`delete_asset`：软删除 `is_active=0`）
  - `src/app/routers/assets.py` L18 / L43 / L67 / L93 / L120（Assets CRUD 路由）
  - `src/app/services/lang_utils.py` L12（`resolve_lang_value`：多语言取值工具）
  - `src/app/models/schemas.py` L64（`AssetResponse`）

### "项目与相位"
- **关键字**：`相位` `phase` `fill_template` `动态生成而非检索` `单相位定位` `PHASE_STRATEGY_TEMPLATE` `结构化策略包` `认知隔离` `P_ctrl` `回退lang透传`
- **项目自评**：
  1. **什么是相位**：相位是"复杂任务被拆成的一步受控推理单元"——比如做一期视频可以切成"需求分析 → 脚本撰写 → 成片"几个阶段，每步一个相位；相位有名（`name`）、有描述（`description`），是任务推进中的最小策略单位。
  2. **什么是相位树**：多个相位按层级组织成树——根相位可展开出子相位（结构分形 / 链式分形），整棵树由消费方编排、推进、收尾；sm 只认识单个相位，不产树、不见树。
  3. **sm 的相位立场（供应者视角）**：sm 不判断任务该不该进相位、不管相位树怎么长——收到 `phase` 描述，就给**这一个相位**供一份**完整且可独立消费**的策略包；触发、推进、收尾都是消费方（如 pk）的编排职责，sm 只守供应线。
  4. **触发即通用**：`phase` 字段是协议的一部分，任何调用方传 `{name, description}` 即触发——不绑定 sl/pk，它们是消费方不是前提。
  5. **生成而非检索**：不走预制模板匹配，LLM 按相位描述 fill_template **现写**该相位策略。
  6. **单相位定位**：每次返回**一个相位**的策略包（prompt + tools + skills + assets + 按 lang），不产整棵相位树（认知隔离 + P_ctrl）；树由消费方自己多次调用组装。
  7. **结构化 + 多语言**：`skills[]` 结构化返回供消费方直接消费；相位分支 5 处回退均透传 `lang`，降级路径语言一致。
- **路由到项目真源（自证坐标）**：
  - `src/app/routers/query.py` L52–55（相位路由分支：`request.phase` 非空 → `query_with_phase`）
  - `src/app/services/match_service.py` L402（`query_with_phase`：相位驱动主流程——tag → skills → fill_template → LLM 生成）
  - `src/app/services/match_service.py` L21（`PHASE_STRATEGY_TEMPLATE`：相位策略模板，含 `{lang}` 占位）；L488（fill_template 组装）
  - `src/app/services/match_service.py` L500–507（LLM 生成策略）；L419–432（模糊相位兜底 → 回退检索路径）
  - `src/app/services/llm_service.py` L22（`fill_template`：多槽位模板引擎）
  - `src/app/models/schemas.py` L42（`QueryRequest.phase`）；L184（`QueryResponse.skills` 结构化）

### "项目与 text-cli 是什么关系？——聚合发现的目录层，只查询不执行"
- **关键字**：`text-cli` `tc_endpoints` `tc_directives` `GET /text-cli/skills` `sync冷路径` `只查询不执行` `零url零token` `bind_priority` `管理面刻意不对称` `domain;action契约`
- **项目自评**：
  1. **目录层（发现面）**：sm 是 tc 指令目录的**聚合者**——`GET /text-cli/skills` 拉取多个 tc 端点的静态清单，UPSERT 进 `tc_directives`，加工成带路由信息的 `tools[]`（`endpoint_alias` / `estimated_time` / `is_async`）交给下游；sm 站在 tc 前面做目录，不是替 tc 干活。
  2. **红线层（信任边界）**：sm 握着 `tc_endpoints` 的 url + 双 token，但**只查询不执行**——响应零 url、零 token（测试锁定）；执行永远是下游（如 sl 强化客户端）的事。
  3. **哲学层（管理面刻意不对称）**：同一张 tc 端点表——sl 有运行时表管理 API（`/api/v1/runtime-endpoints` CRUD），sm 的聚合目录**直接改 DB、无管理 API**；同 `(domain, action)` 多候选按 `bind_priority` 大者胜出，选完即唯一。
  4. **契约对齐**：`usage` 用 `domain;action` 格式（与 text-cli 协议对齐），sm 的推荐可直接被下游拼成 `AI:` 指令。
- **路由到项目真源（自证坐标）**：
  - `src/app/services/tc_discovery.py` L41（`_fetch_skills`：`GET /text-cli/skills` 静态清单）
  - `src/app/services/tc_discovery.py` L51（`aggregate`：sync 冷路径——遍历端点 → UPSERT `tc_directives`）；L113（`_upsert_directive`：`bind_priority` 大者胜出）
  - `src/app/services/tc_discovery.py` L80–89（端点不可达 → 跳过、`is_available=0`，不跨 provider）
  - `src/app/services/tool_service.py` L689–730（聚合值覆盖 `usage` / `endpoint_alias` / `estimated_time` / `is_async`）
  - `src/app/routers/`（无 tc 聚合目录管理 API——管理面刻意不对称；反面：sl 的 `runtime-endpoints` CRUD）

### "项目如何降级？——三级降级链，每一级都保证有策略输出，不把故障抛给调用方"
- **关键字**：`降级` `L1/L2/L3` `LLM标签化` `关键词匹配` `兜底Prompt` `下游LLM 5s超时` `tc端点is_available` `不跨provider` `回退lang透传` `UPSERT幂等`
- **项目自评**：
  1. **三级降级链**：L1 完整（LLM 标签化 + 二级精选）→ L2 LLM 不可用（降为关键词匹配，无标签化）→ L3 无匹配（兜底 Prompt + 空数组）。
  2. **逐资源降级**：无匹配 Prompt → 默认 Prompt；无匹配工具/素材 → 空数组（不阻塞）。
  3. **tc 端点降级**：端点不可达 → 跳过该端点 `is_available=0`，其余正常，**不跨 provider 切换**。
  4. **相位路径**：5 处回退透传 `lang`，降级输出语言仍一致。
  5. **可靠性底座**：下游 LLM 5s 超时、缓存 TTL 可配、摄取 UPSERT 幂等。
- **路由到项目真源（自证坐标）**：
  - `src/app/services/match_service.py` L100–105（LLM 标签化空 → 兜底）；L115–117（无匹配候选 → 兜底）；L868（`_get_fallback_response`：兜底 Prompt）
  - `src/app/services/match_service.py` L509–520（相位 LLM 生成失败 → 回退检索）；L560–571（相位异常 → 回退检索）
  - `src/app/services/llm_service.py` L84–86（api_key 未配置 → 空标签）；L258–318（`_call_llm`：超时/重试/失败返回 None）
  - `src/app/services/tc_discovery.py` L80–89（端点不可达 → 跳过、`is_available=0`，不跨 provider 切换）

---

## License / 许可证

**Apache 2.0** · [LICENSE](LICENSE)· [GitHub](https://github.com/weihai-limh/strata-match)
