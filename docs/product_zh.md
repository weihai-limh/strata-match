# strata-match 产品文档

> **文档类型**：产品设计
> **版本**：v0.1.2_b | **日期**：2026-08-25
> **适用范围**：strata-match
> **关联文档**：`design_zh.md`、`api_zh.md`
>
> strata-match 是一个**策略供应引擎**——一个 `POST /api/v1/query`，输入用户意图，输出全套策略：Prompt + 技能分片 + 工具 + 素材。同时聚合多个 text-cli (tc) 端点的指令目录，让你的系统既能拿到"该用什么策略"，也能发现"哪些 tc 指令可用"。你的系统不需要自己写匹配逻辑。
> 项目是策略引擎骨架——部署时不附带策略资产，策略内容由部署者自行管理。

---

## 你被什么困扰

| 痛点 | 你的感受 |
|------|---------|
| **大规模策略维护不动** | 不可能手动为每个意图维护对应 Prompt |
| **技能碎片散落在 Prompt 里** | 每个 Prompt 自己写一遍"财务分析能力" |
| **没有统一查询入口** | 每个服务自己实现一套匹配逻辑 |
| **策略资产用久了就过期** | 没有反馈环来优化匹配质量 |

---

## strata-match 解决什么问题

strata-match 是一个策略供应引擎。它做三件事：

1. **匹配**：接收用户意图，通过 LLM 标签化 + 二级匹配选出最优 Prompt、技能分片、工具、素材
2. **管理**：提供 Prompt/Skill/Tool/Asset 四种资源的 CRUD，策略资产由部署者自行管理
3. **摄取**：JSONL 预处理 + 管理页面上传，UPSERT 幂等入库，替代手动维护

技术组件（`src/app/`）：

| 组件 | 代码 | 职责 |
|------|------|------|
| 匹配引擎 | `match_service.py` | 一级标签匹配 + subtype 分类 |
| 技能匹配 | `skills_prompt_service.py` | 二级 skills-tags LLM 精选 |
| 资源管理 | `routers/`（prompts / skills_prompt / tools / assets） | 四种资源 CRUD |
| 自动摄取 | `ingestion_service.py` | JSONL 预处理 + UPSERT 入库 |
| tc 聚合目录 | `tc_discovery.py` | 多 tc 端点指令目录 sync 聚合（只查询不执行） |

---

## 三步开始用

### 🟢 快速通道（2 分钟）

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

### 🔵 完整通道（10 分钟）

```bash
# 1. 查询策略——自动匹配专家人设 + 技能分片
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"设计用户认证模块","subtypes":"code_generation"}'
# → 返回专家 Prompt + 相关技能分片 + 工具

# 2. 相位感知查询——传相位描述，动态生成该相位专属策略
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"做一期AI科普视频","phase":{"name":"脚本","description":"撰写完整视频脚本，含口播文案、画面描述、转场标记"}}'
# → 不走预制模板，LLM 按相位描述现写策略

# 3. 管理资源
curl http://localhost:13156/api/v1/prompts/role_play
curl http://localhost:13156/health
```

### 🟣 推荐入口

任何 HTTP 客户端调用 `POST /api/v1/query` 即可——纯 JSON 契约，不依赖任何 SDK，不绑定任何上游。

---

## 你刚才获得了什么

你发了一个 `POST /api/v1/query`，strata-match 在内部做了 LLM 标签化、一级标签匹配、二级 skills-tags 精选——最终返回了 `primary_prompt`（增强后的专家人设）和 `matched_skills_tags`（选中的技能分片）。一个请求同时拿到了人设和能力增强。

> 相位自适应模式：传入 `phase` 字段（含相位名和描述）→ LLM 理解相位语义 → 动态生成该相位的专属策略，不再依赖预制模板。
>
> 多语言与结构化技能：请求带 `lang` → 响应按语言过滤（`*_lang` 字典）；响应含结构化 `skills[]`（key/name/content/tags），供下游直接消费，不再靠 LLM 从字符串猜技能。

---

## 你获得什么能力

| 结果 | 为什么 |
|------|--------|
| **一个入口获取全套策略** | `POST /api/v1/query` 同时输出 Prompt + Skill + Tool + Asset |
| **策略自动匹配** | LLM 标签化 + 二级匹配，不需要 if-else |
| **相位自适应** | 传入相位描述 → LLM 理解语义 → 动态生成专属策略 |
| **多 tc 聚合发现** | 自动 sync 多个 tc 端点的指令目录（/text-cli/skills），一个 query 发现全部可用指令；端点宕机自动跳过（is_available=0） |
| **工具推荐带路由信息** | tools[] 携带 `endpoint_alias`/`estimated_time`/`is_async`——下游直接按 alias 路由、按耗时分级、感知异步，无需二次查询 |
| **统一 token** | 权限（token）+ 身份（user-id）双轨，先验权再归身份；`sl-{uuid}` → `sm-{uuid}` 身份映射 |
| **技能分片跨 Prompt 复用** | skills_prompt 独立表，一条 skill 多条 Prompt 引用 |
| **自动摄取替代手动维护** | JSONL → UPSERT，review_status 四态 |
| **多语言策略** | 请求带 `lang` → `*_lang` 字典按语言过滤输出对应语言的策略；全语种支持，语言可控 |
| **结构化技能** | `skills[]` 结构化返回（key/name/content/tags），供下游直接消费 |
| **相位策略包** | 相位分支返回结构化策略包（prompt+tools+skills+assets+按 lang），保持单相位定位；消费方多次调用扩展整树 |

---

## 多种接入模式

| 模式 | 描述 |
|------|------|
| **独立模式** | 直接调 `POST /api/v1/query` |
| **联动模式** | synth-loop → strata-match |
| **管理模式** | Admin 面板管理所有资源 |

---

## 它不是什么：边界与诚实

**strata-match 不是：**
- **不是 RAG**：不做向量检索，是 LLM 标签化 + 两级匹配；检索不到就降级兜底，不是"找最相似的"。
- **不是编排引擎**：编排是 synth-loop 的事，sm 只供策略。
- **不是 LLM 框架**：不封装 LLM 调用——LLM 只是匹配过程的一个组件（标签化 / 精选 / 相位生成）。
- **不是 tc 执行者**：聚合 tc 指令目录但**只查询不执行**（红线），响应零 url、零 token。
- **不是 synth-loop 的附件**：基于协议独立供应，任何 HTTP 客户端可调用。

**诚实标注：**
- 策略资产独立分发，不进此 repo——部署者自行管理。
- 单人项目（bus factor=1），零外部用户。
- 质量反馈当前仅记录（recording），v0.2 才做分析。

---

## 信任与安全边界

**不假设内网**：默认 `auth.enabled=true`（开启校验）；`required=false` 时"有则校验、无则放行"，`required=true` 时强制校验（未携带有效 token/user-id 返回 401）。

- **token 双轨**：`x-stratamatch-token`（user/service/admin scope，sha256 hash 校验，先验权）+ `x-stratamatch-user-id`（身份，后归身份，`sl-{uuid}` → `sm-{uuid}`）。
- **query 不豁免**：`/api/v1/query` 已移出 `exempt_paths`，认证开启后需 token。
- **tc 凭证**：`tc_endpoints` 双 token 落库预留；响应零 url / 零 token（红线，测试锁定）。
- **下游 LLM key**：配置在 `config.yaml` 的 `llm.api_key`，建议用环境变量注入，不硬编码进 repo。

---

## 许可证

**Apache 2.0** · [LICENSE](LICENSE) · [GitHub](https://github.com/weihai-limh/strata-match)

策略资产由部署者自行管理。
