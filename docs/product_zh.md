# strata-match 产品文档

> **文档类型**：产品设计
> **版本**：v1.0 | **日期**：2026-07-15
> **适用范围**：strata-match
> **关联文档**：`design_zh.md`、`api_zh.md`
>
> strata-match 是一个策略供应引擎——一个 `POST /api/v1/query`，输入用户意图，输出全套策略：Prompt + 技能分片 + 工具 + 素材。你的系统不需要自己写匹配逻辑。

---

## 我们是怎么做产品的（诚实基线）

| 数据点 | 口径 | 对外措辞 |
|--------|------|---------|
| 5000+ 策略 | 含 Prompt + skills_prompt + 工具 | "5000+ 策略资产" |
| 二级匹配 | 一级标签 + LLM 精选 | "skills-tags 二级匹配" |
| 自动摄取 | JSONL 预处理 + 管理页面上传 | "自动摄取管道" |
| 质量反馈 | v0_1_1 仅记录 | "质量反馈环（recording phase）" |

> **底座风险说明**：单人项目（bus factor=1），零外部用户。策略资产独立分发，代码中不包含 5000+ Prompt 内容。**可信比好看重要。**

---

## 一、你被什么困扰

| 痛点 | 你的感受 |
|------|---------|
| **5000+ 策略维护不动** | 不可能手动为每个意图维护对应 Prompt |
| **技能碎片散落在 Prompt 里** | 每个 Prompt 自己写一遍"财务分析能力" |
| **没有统一查询入口** | 每个服务自己实现一套匹配逻辑 |
| **策略资产用久了就过期** | 没有反馈环来优化匹配质量 |

---

## 二、strata-match 解决什么问题

strata-match 是一个策略供应引擎。它做三件事：

1. **匹配**：接收用户意图，通过 LLM 标签化 + 二级匹配选出最优 Prompt、技能分片、工具、素材
2. **管理**：提供 Prompt/Skill/Tool/Asset 四种资源的 CRUD，5000+ 策略资产统一管理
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
pip install -r requirements.txt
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

你发了一个 `POST /api/v1/query`，strata-match 在内部做了 LLM 标签化、一级标签匹配、二级 skills-tags 精选——最终返回了 `primary_prompt`（增强后的专家人设）和 `matched_skills_tags`（选中的技能分片）。一个请求同时拿到了人设和能力增强，不需要你手写 Prompt。

---

## 四、你获得什么能力

| 结果 | 为什么 |
|------|--------|
| **一个入口获取全套策略** | `POST /api/v1/query` 同时输出 Prompt + Skill + Tool + Asset |
| **5000+ 策略自动匹配** | LLM 标签化 + 二级匹配，不需要 if-else |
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

> 让每个 AI 应用都有一个自动匹配最优策略的引擎——不是靠手写，不是靠运气，是靠一二级匹配。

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

策略资产独立分发，遵循商业授权。

---

_文档版本：v1.0｜2026-07-15｜移除"魔杖"隐喻，补元数据块 + 验证时刻节_
