# strata-match 产品文档

> **文档类型**：产品设计
> **版本**：v0.1.2_a | **日期**：2026-08-14
> **适用范围**：strata-match
> **关联文档**：`design_zh.md`、`api_zh.md`
>
> strata-match 是一个**策略供应引擎 + 多 tc 聚合目录**——一个 `POST /api/v1/query`，输入用户意图，输出全套策略：Prompt + 技能分片 + 工具 + 素材。同时聚合多个 text-cli (tc) 端点的指令目录，让你的系统既能拿到"该用什么策略"，也能发现"哪些 tc 指令可用"。你的系统不需要自己写匹配逻辑。
> 项目是策略引擎骨架——部署时不附带策略资产，策略内容由部署者自行管理。

---

## 一、你被什么困扰

| 痛点 | 你的感受 |
|------|---------|
| **大规模策略维护不动** | 不可能手动为每个意图维护对应 Prompt |
| **技能碎片散落在 Prompt 里** | 每个 Prompt 自己写一遍"财务分析能力" |
| **没有统一查询入口** | 每个服务自己实现一套匹配逻辑 |
| **策略资产用久了就过期** | 没有反馈环来优化匹配质量 |

---

## 二、strata-match 解决什么问题

strata-match 是一个策略供应引擎。它做三件事：

1. **匹配**：接收用户意图，通过 LLM 标签化 + 二级匹配选出最优 Prompt、技能分片、工具、素材
2. **管理**：提供 Prompt/Skill/Tool/Asset 四种资源的 CRUD，策略资产由部署者自行管理
3. **摄取**：JSONL 预处理 + 管理页面上传，UPSERT 幂等入库，替代手动维护

技术组件：

| 组件 | 代码 | 职责 |
|------|------|------|
| 匹配引擎 | `match_service.py` | 一级标签匹配 + subtype 分类 |
| 技能匹配 | `skills_prompt_service.py` | 二级 skills-tags LLM 精选 |
| 资源管理 | `routers/`（prompts / skills_prompt / tools / assets） | 四种资源 CRUD |
| 自动摄取 | `ingestion_service.py` | JSONL 预处理 + UPSERT 入库 |

---

## 三、三步开始用

### 1️⃣ 快速通道

```bash
pip install -r src/requirements.txt
PYTHONPATH=src python -m app.main
```

### 2️⃣ 查询策略

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"帮我写一份商业计划书"}'
```

### 3️⃣ 管理资源

```bash
curl http://localhost:13156/api/v1/prompts/role_play
curl http://localhost:13156/health
```

---

## 三.五、你刚才获得了什么

你发了一个 `POST /api/v1/query`，strata-match 在内部做了 LLM 标签化、一级标签匹配、二级 skills-tags 精选——最终返回了 `primary_prompt`（增强后的专家人设）和 `matched_skills_tags`（选中的技能分片）。一个请求同时拿到了人设和能力增强。

> v0.1.2 新增相位自适应模式：传入 `phase` 字段（含相位名和描述）→ LLM 理解相位语义 → 动态生成该相位的专属策略，不再依赖预制模板。

---

## 四、你获得什么能力

| 结果 | 为什么 |
|------|--------|
| **一个入口获取全套策略** | `POST /api/v1/query` 同时输出 Prompt + Skill + Tool + Asset |
| **策略自动匹配** | LLM 标签化 + 二级匹配，不需要 if-else |
| **相位自适应（v0.1.2）** | 传入相位描述 → LLM 理解语义 → 动态生成专属策略 |
| **多 tc 聚合发现（v0.1.2_a）** | 自动 sync 多个 tc 端点的指令目录（/text-cli/skills），一个 query 发现全部可用指令；端点宕机自动跳过（is_available=0） |
| **工具推荐带路由信息（v0.1.2_a）** | tools[] 携带 `endpoint_alias`/`estimated_time`/`is_async`——下游直接按 alias 路由、按耗时分级、感知异步，无需二次查询 |
| **指令优先 + 纯净 usage（v0.1.2_a）** | `command` 原样透传、`usage` 纯净无前缀——LLM 拼 `AI:` 指令，杜绝双前缀 |
| **统一 token（v0.1.2_a）** | 权限（token）+ 身份（user-id）双轨，先验权再归身份；`sl-{uuid}` → `sm-{uuid}` 身份映射 |
| **技能分片跨 Prompt 复用** | skills_prompt 独立表，一条 skill 多条 Prompt 引用 |
| **自动摄取替代手动维护** | JSONL → UPSERT，review_status 四态 |
| **反馈驱动持续改进** | quality feedback 记录，v0.2 分析 |

---

## 五、与同类方案对比

| 能力 | 传统 Prompt 管理 | RAG | **strata-match** |
|------|:--------------:|:---:|:----------------:|
| 意图匹配 | ❌ 手动 | ❌ 检索 | ✅ 二级匹配 |
| 技能复用 | ❌ | ❌ | ✅ skills-tags |
| 工具联动 | ❌ | ❌ | ✅ 统一返回 |
| 自动摄取 | ❌ | 部分 | ✅ JSONL + UPSERT |
| 质量反馈 | ❌ | ❌ | ✅ recording |
| 独立服务 | ❌ | ✅ | ✅ |

---

## 六、2 条媒介轴

| 轴 | 赋能能力 | 场景 |
|----|---------|------|
| **策略查询** | 任何 HTTP 客户端获取策略 | synth-loop 调用或独立 cURL |
| **管理面板** | Prompt/Tool/Asset/User 可视化 | 运维管理 |

---

## 七、三种接入模式

| 模式 | 描述 |
|------|------|
| **独立模式** | 直接调 `POST /api/v1/query` |
| **联动模式** | synth-loop → strata-match |
| **管理模式** | Admin 面板管理所有资源 |

---

## 八、预设

| 主题 | 说明 |
|------|------|
| **开箱即用** | `auth.enabled=false`，无需认证 |
| **生产模式** | `auth.enabled=true`，`auth.required=true` |
| **联动模式** | `auth.exempt_paths` 豁免 synth-loop 内部路径 |

---

## 九、项目愿景

> 让每个 AI 应用都有一个自动匹配最优策略的引擎——不是靠手写，不是靠运气，是靠一二级匹配；也让每个应用都能"看见"整个 text-cli 能力生态，而不必逐端点接线。

---

## 十、下一步

| 角色 | 建议的第一件事 |
|------|--------------|
| **开发者** | `curl POST /api/v1/query` 体验策略匹配 |
| **架构师** | 阅读 `design_zh.md` 了解匹配引擎设计 |
| **运维者** | `docker compose -f deploy/container/docker-compose.yml up -d` |

---

## 许可证

| 代码目录 | 协议 |
|----------|------|
| `src/app/` | Apache 2.0 |

策略资产由部署者自行管理。

---

_文档版本：v1.0｜2026-08-14｜移除"魔杖"隐喻，补元数据块 + 验证时刻节 + V0.1.2_a（多 tc 聚合目录 / tools[] 增强 / 统一 token）_
