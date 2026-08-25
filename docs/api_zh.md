# strata-match API 文档

## 目录

- [概述](#概述)
- [认证](#认证)
- [错误处理](#错误处理)
- [API 端点](#api-端点)
  - [智能查询](#智能查询)
  - [Prompt 管理](#prompt-管理)
  - [Skills Prompt 管理](#skills-prompt-管理)
  - [标签管理](#标签管理)
  - [Assets 管理](#assets-管理)
  - [Tools 管理](#tools-管理)
  - [Job 管理](#job-管理)
  - [健康检查](#健康检查)

## 概述

strata-match 提供 RESTful API，所有请求和响应均使用 JSON 格式。

**Base URL**: `http://localhost:13156`

**API 版本**: v1

**Content-Type**: `application/json`

## 认证

v0_1_1 起支持 `x-stratamatch-user-id` Header 认证，三层行为（`auth.enabled` + `auth.required`）。默认关闭（`auth.enabled=false`），开箱即用。

**v0.1.2_a 起 token 双轨（先验权再归身份）**：

| Header | 作用 | 说明 |
|--------|------|------|
| `x-stratamatch-token` | 权限 | 统一 token（user/service/admin scope，sha256 hash 校验），`tokens` 表签发 |
| `x-stratamatch-user-id` | 身份 | `sl-{uuid}` → `map_user_id` → `sm-{uuid}` |

- `/api/v1/query` **已移出** `exempt_paths`（v0.1.2_a）：`auth.enabled=true` 时 query 需带 token
- `enabled=false`（默认）维持开箱即用，行为不变
- 管理面形态（R6）：tc 聚合目录**直接改 DB/配置种子，无管理 API**（与 sl 运行时表管理 API 刻意不对称）

## 错误处理

### 错误响应格式

```json
{
  "error": "错误类型",
  "detail": "详细错误信息",
  "code": "错误代码"
}
```

### HTTP 状态码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 201 | 创建成功 |
| 400 | 请求参数错误 |
| 404 | 资源不存在 |
| 409 | 版本冲突（乐观锁） |
| 422 | 参数校验失败 |
| 500 | 内部服务器错误 |

---

## API 端点

### 智能查询

#### POST /api/v1/query

根据用户意图智能匹配 Prompt、工具定义和 Assets。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| user_ask | string | 是 | 用户原始意图 |
| types | string | 否 | Prompt 类型：role_play/tool/multimodal/assets |
| subtypes | string | 否 | 子类型，如 document_writing、code_generation |
| context | object | 否 | 任务执行上下文，含 job_id 和 step |
| asset_subtypes | array | 否 | Assets 子类型过滤 |
| assets_limit | integer | 否 | Assets 返回数量（默认 3） |
| tool_subtypes | array | 否 | 工具子类型过滤：textcli/mcp/api/sdk |
| tools_limit | integer | 否 | 工具返回数量（默认 5） |
| phase | object | 否 | 相位信息（v0.1.2）：含 name/description 等，触发 fill_template 动态策略生成 |
| available_tools | array | 否 | 当前可用工具列表（v0.1.2）；v0.1.2_a：为空 + `tc.discovery=true` → 自动注入聚合工具相关子集（Top-N 200） |
| lang | string | 否 | 请求语言（v0.1.2_b）：可选，缺省默认 `en`；`lang` 作 key 从 `*_lang` 字典过滤输出对应语言 |

**请求示例**：

```json
{
  "user_ask": "帮我写一份智能家居项目的商业计划书",
  "types": "role_play",
  "subtypes": "document_writing"
}
```

```json
{
  "user_ask": "帮我写一份智能家居项目的商业计划书",
  "subtypes": "document_writing",
  "context": {"job_id": "sg-chain-001", "step": 1}
}
```

```json
{
  "user_ask": "生成一副毕加索风格的人体骨架图",
  "types": "multimodal",
  "asset_subtypes": ["image_style", "image_pose"],
  "assets_limit": 5
}
```

```json
{
  "user_ask": "帮我计算圆的面积，半径是5",
  "types": "tool"
}
```

```json
{
  "user_ask": "在相位模式下规划商业计划",
  "phase": {"name": "需求分析", "description": "分析用户需求并产出需求文档"}
}
```

```json
{
  "user_ask": "在相位模式下撰写视频脚本",
  "lang": "zh",
  "phase": {"name": "脚本", "description": "撰写完整视频脚本，含口播文案、画面描述、转场标记"}
}
```

```json
{
  "user_ask": "帮我写一份智能家居项目的商业计划书",
  "lang": "zh"
}
```

**匹配语义**：

| 调用方式 | 行为 | 返回重点 |
|----------|------|----------|
| `{ "user_ask": "..." }` | 被动匹配 | Prompt + 相关 Assets + 相关 Tools |
| `{ "user_ask": "...", "types": "tool" }` | 主动匹配 | 主要返回工具定义 |
| `{ "user_ask": "...", "types": "assets" }` | 主动匹配 | 主要返回 Assets |
| `{ "user_ask": "...", "types": "role_play" }` | 主动匹配 | 主要返回角色扮演 Prompt |

**响应示例**：

```json
{
  "primary_prompt": "你是一位资深的商业顾问和创业计划专家，擅长撰写专业的商业计划书...",
  "candidates": [
    "你是一位精通商务信函的助理...",
    "你是一位擅长结构化写作的咨询师..."
  ],
  "matched_tags": ["商业", "计划书", "智能家居"],
  "matched_skills_tags": ["financial_projection", "market_analysis"],
  "user_ask": "帮我写一份智能家居项目的商业计划书",
  "category": "role_play",
  "subtype": "document_writing",
  "compose_info": null,
  "assets": [],
  "tools": [],
  "skills": [
    {
      "key": "financial_projection",
      "name": "财务预测",
      "content": "作为财务分析专家，你需要：1. 收入预测...",
      "tags": "financial_projection"
    }
  ]
}
```

```json
{
  "primary_prompt": "A high quality image of a cubist portrait...",
  "candidates": ["..."],
  "matched_tags": ["毕加索", "image_pose", "立体主义"],
  "user_ask": "生成一副毕加索风格的人体骨架图",
  "category": "multimodal",
  "compose_info": {
    "template_id": 42,
    "template_name": "Cubism Generator",
    "composed_by_llm": true
  },
  "assets": [
    {
      "id": 1,
      "name": "picasso_style",
      "name_lang": "毕加索风格",
      "type": "assets",
      "subtype": "image_style",
      "described": "毕加索立体主义风格参考图",
      "described_lang": "毕加索立体主义风格参考图",
      "tags": ["毕加索", "picasso", "立体主义", "style"],
      "url": "https://placeholder.example.com/style/picasso.png",
      "icon": "https://placeholder.example.com/style/picasso_thumb.png",
      "metadata": {"artist": "Pablo Picasso", "movement": "Cubism"},
      "weight": 1.0,
      "version": 1,
      "score": 0.85
    }
  ]
}
```

**相位分支响应示例（v0.1.2 / v0.1.2_b）**：

```json
{
  "primary_prompt": "你是一个视频脚本创作专家，当前处于「脚本」相位。你的任务是：\n1. 撰写口播文案...（按 lang=zh 生成的中文策略）",
  "candidates": [],
  "matched_tags": ["脚本", "视频"],
  "matched_skills_tags": ["script_writing"],
  "user_ask": "在相位模式下撰写视频脚本",
  "category": "role_play",
  "subtype": "document_writing",
  "compose_info": {
    "template_id": null,
    "template_name": null,
    "composed_by_llm": true
  },
  "assets": [],
  "tools": [],
  "skills": [
    {
      "key": "script_writing",
      "name": "脚本写作",
      "content": "视频脚本的结构化写法...",
      "tags": "script_writing"
    }
  ]
}
```

> **相位语义（v0.1.2_b）**：
> - `primary_prompt` 按 `lang` 由 LLM 生成（`PHASE_STRATEGY_TEMPLATE` 加 `lang` 占位）；
> - 响应含结构化 `skills[]`（`query_with_phase` 也返回，供 pk 消费）；
> - **sm 保持单相位定位**（不产整棵相位树，认知隔离+P_ctrl）；pk 的 `PhasePlanPlanner` 多次调用 sm（每相位取一次策略包）生成/扩展整树；
> - **相位回退 lang 透传**：相位分支 5 处回退（3 处 `find_best_prompt` + 2 处 `_get_fallback_response`）均透传 `lang`，保证降级路径语言一致。

**响应字段说明**：

| 字段 | 类型 | 说明 |
|------|------|------|
| primary_prompt | string | 主要推荐的 Prompt |
| candidates | array | 候选 Prompt 列表 |
| matched_tags | array | 匹配到的标签 |
| matched_skills_tags | array | skills-tags 二级匹配结果 |
| user_ask | string | 原始用户意图 |
| category | string | 匹配到的类别 |
| subtype | string | 匹配到的子类型 |
| compose_info | object | 多模态整合信息（可选） |
| assets | array | 匹配的 Assets 资源 |
| tools | array | 匹配的工具资源（精简格式，v0.1.2_a 增强） |
| skills | array | **结构化技能分片（v0.1.2_b 新增）**：`{key, name, content, tags}`——按 lang 解析后的技能内容，供 pk `SmSeam` 升级消费 |
| tool_tasks | array | 异步工具引用（v0.1.2_a，可选）：`{task_id, poll_url}`——仅表达 `is_async` 属性，不触发编排 |

**skills[] 项字段（v0.1.2_b 契约锚，供 pk/sl 消费）**：

| 字段 | 类型 | 说明 |
|------|------|------|
| key | string | 技能唯一标识 |
| name | string | 按 lang 解析后的技能名称（`name_lang` 字典过滤） |
| content | string | 按 lang 解析后的技能内容（`content_lang` 字典过滤） |
| tags | string | 技能标签 |

**tools[] 项字段（v0.1.2_a 契约锚，供 sl 消费）**：

| 字段 | 类型 | 说明 |
|------|------|------|
| id | integer | 工具 ID |
| name | string | 工具名（兜底语言） |
| name_lang | string | **按 lang 过滤后的名称单值（v0.1.2_b）**：`name_lang` 字典按 `lang` 过滤，未命中回退 `name` |
| subtype | string | textcli/mcp/api/sdk |
| command | string | 原样透传的 tc 指令（含 `AI:` 前缀，指令优先） |
| description | string | 描述（兜底语言） |
| description_lang | string | **按 lang 过滤后的描述单值（v0.1.2_b）** |
| usage | string | `domain;action` 规范标识（**纯净无前缀**，供 LLM 拼 AI: 指令）；真相源优先级：聚合发现 → 本地表 → command 降级 |
| endpoint_alias | string | 逻辑端点名（可选，来自 tc 聚合目录，供下游路由） |
| estimated_time | string | 耗时预估（可选，如 `"3s"`；缺失静默跳过，下游按短任务） |
| params | array | 参数占位 |
| definition / examples / tags / weight / score | - | 其余资源字段 |

---

### Prompt 管理

#### GET /api/v1/prompts/{type}

获取 Prompt 列表。

**路径参数**：

| 参数 | 说明 |
|------|------|
| type | Prompt 类型：role_play/tool/multimodal |

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tag | string | 否 | 标签过滤 |
| subtypes | string | 否 | 子类型过滤 |
| page | integer | 否 | 页码（默认 1） |
| page_size | integer | 否 | 每页数量（默认 20） |

**请求示例**：

```
GET /api/v1/prompts/role_play?tag=商业&page=1&page_size=10
```

**响应示例**：

```json
{
  "items": [
    {
      "id": 1,
      "type": "role_play",
      "tag": "商业,计划书",
      "subtypes": "document_writing",
      "name": "Business Plan Expert",
      "name_lang": "商业计划书专家",
      "described": "Professional business plan writer",
      "described_lang": "专业商业计划书撰写助手",
      "prompt": "你是一位专业的商业计划书撰写专家...",
      "prompt_lang": "你是一位专业的商业计划书撰写专家...",
      "user_ask": "Can you help me write a business plan?",
      "user_ask_lang": "你能帮我写一份商业计划书吗？",
      "skills_tags": "financial_projection,market_analysis",
      "weight": 1.0,
      "version": 1,
      "is_fallback": 0,
      "created_at": "2026-06-17T10:00:00",
      "updated_at": "2026-06-17T10:00:00"
    }
  ],
  "total": 15,
  "page": 1,
  "page_size": 10
}
```

#### POST /api/v1/prompts/{type}

创建 Prompt。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tag | string | 是 | 逗号分隔的标签 |
| subtypes | string | 否 | 子类型 |
| name | string | 否 | 名称（兜底语言） |
| name_lang | string | 否 | 语言→内容完整字典（v0.1.2_b，如 `{"zh":"商业计划书专家"}`） |
| described | string | 否 | 简介（兜底语言） |
| described_lang | string | 否 | 语言→内容完整字典（v0.1.2_b） |
| prompt | string | 是 | 提示词正文（兜底语言） |
| prompt_lang | string | 否 | 语言→内容完整字典（v0.1.2_b） |
| user_ask | string | 否 | 使用示例（兜底语言） |
| user_ask_lang | string | 否 | 语言→内容完整字典（v0.1.2_b） |
| skills_tags | string | 否 | 逗号分隔的 skills_tags（v0.3） |
| weight | float | 否 | 权重（默认 1.0） |
| is_fallback | integer | 否 | 是否为兜底 Prompt（默认 0） |

**请求示例**：

```json
{
  "tag": "商业,计划书",
  "subtypes": "document_writing",
  "name": "Business Plan Expert",
  "name_lang": "{\"zh\":\"商业计划书专家\"}",
  "prompt": "你是一位专业的商业计划书撰写专家...",
  "prompt_lang": "{\"zh\":\"你是一位专业的商业计划书撰写专家...\"}",
  "skills_tags": "financial_projection,market_analysis",
  "weight": 1.0
}
```

#### GET /api/v1/prompts/{type}/{id}

获取单条 Prompt。

#### PATCH /api/v1/prompts/{type}/{id}

更新 Prompt（支持乐观锁）。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| expected_version | integer | 否 | 期望版本号 |
| 其他字段 | - | 否 | 需要更新的字段 |

#### DELETE /api/v1/prompts/{type}/{id}

删除 Prompt。

---

### Skills Prompt 管理

> skills_prompt 是独立于 Prompt 的**技能分片**，可被多条 Prompt 关联复用，通过 skills-tags 二级匹配精准组合。

#### GET /api/v1/skills-prompt

获取 Skills Prompt 列表。

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| tag | string | 否 | 按 skills_tags 过滤 |
| page | integer | 否 | 页码（默认 1） |
| page_size | integer | 否 | 每页数量（默认 20） |

**响应示例**：

```json
{
  "items": [
    {
      "id": 1,
      "key": "financial_projection",
      "name_lang": "{\"zh\":\"财务预测技能\"}",
      "name_en": "Financial Projection",
      "content": "作为财务分析专家，你需要：\n1. 收入预测...",
      "content_lang": "{\"zh\":\"作为财务分析专家，你需要：...\"}",
      "applicable_subtypes": "document_writing",
      "tags": "financial_projection",
      "weight": 1.0,
      "version": 1,
      "is_active": 1,
      "created_at": "2026-07-01T10:00:00",
      "updated_at": "2026-07-01T10:00:00"
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 20
}
```

#### POST /api/v1/skills-prompt

创建 Skills Prompt。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| key | string | 是 | Skill 唯一标识（如 financial_projection） |
| name_lang | string | 否 | 语言→内容完整字典（v0.1.2_b，如 `{"zh":"财务预测技能"}`） |
| name_en | string | 否 | 兜底名称（英文） |
| content | string | 是 | 技能分片内容正文（兜底语言） |
| content_lang | string | 否 | 语言→内容完整字典（v0.1.2_b） |
| applicable_subtypes | string | 否 | 适用子类型（逗号分隔） |
| tags | string | 否 | 标签（逗号分隔） |
| weight | float | 否 | 权重（默认 1.0） |

#### GET /api/v1/skills-prompt/{id}

获取单条 Skills Prompt。

#### PATCH /api/v1/skills-prompt/{id}

更新 Skills Prompt。

#### DELETE /api/v1/skills-prompt/{id}

删除 Skills Prompt。

---

### 标签管理

#### GET /api/v1/tags

获取标签列表。

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| category | string | 否 | 类别过滤：role_play/tool/multimodal/assets |
| subcategory | string | 否 | 子类别过滤 |

**响应示例**：

```json
[
  {
    "id": 1,
    "name": "商业",
    "description": "商业相关，如商业计划、市场分析",
    "category": "role_play",
    "subcategory": null,
    "synonyms": "商务,经营,企业",
    "is_active": 1,
    "created_at": "2026-06-17T10:00:00",
    "updated_at": "2026-06-17T10:00:00"
  }
]
```

#### GET /api/v1/tags/{id_or_name}

获取单个标签（name 优先）。

#### POST /api/v1/tags

创建标签。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 是 | 标签名 |
| description | string | 否 | 标签描述 |
| category | string | 是 | 类别 |
| subcategory | string | 否 | 子类别 |
| synonyms | string | 否 | 逗号分隔的同义词 |

#### PATCH /api/v1/tags/{id}

更新标签。

#### DELETE /api/v1/tags/{id}

删除标签（软删除）。

---

### Assets 管理

#### GET /api/v1/assets

获取 Assets 列表。

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| subtype | string | 否 | 子类型过滤：image_pose/image_depth/image_style |
| page | integer | 否 | 页码（默认 1） |
| page_size | integer | 否 | 每页数量（默认 20） |

#### GET /api/v1/assets/{id}

获取单条 Asset。

#### POST /api/v1/assets

创建 Asset。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 是 | 资源名称（兜底语言） |
| name_lang | string | 否 | 语言→内容完整字典（v0.1.2_b，如 `{"zh":"毕加索风格"}`） |
| subtype | string | 是 | 子类型：image_pose/image_depth/image_style |
| described | string | 否 | 描述（兜底语言） |
| described_lang | string | 否 | 语言→内容完整字典（v0.1.2_b） |
| tags | array | 是 | 标签列表 |
| url | string | 是 | 资源 URL |
| icon | string | 否 | 图标/缩略图 URL |
| metadata | object | 否 | 扩展元数据 |
| weight | float | 否 | 权重（默认 1.0） |

#### PATCH /api/v1/assets/{id}

更新 Asset（支持乐观锁）。

#### DELETE /api/v1/assets/{id}

删除 Asset（软删除）。

---

### Tools 管理

#### GET /api/v1/tools

获取工具列表。

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| subtype | string | 否 | 子类型过滤：textcli/mcp/api/sdk |
| page | integer | 否 | 页码（默认 1） |
| page_size | integer | 否 | 每页数量（默认 20） |

#### GET /api/v1/tools/{id}

获取单条工具。

#### POST /api/v1/tools

创建工具。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | string | 是 | 工具名称（唯一，兜底语言） |
| name_lang | string | 否 | 语言→内容完整字典（v0.1.2_b，如 `{"zh":"数学计算"}`） |
| subtype | string | 是 | 子类型：textcli/mcp/api/sdk |
| description | string | 否 | 描述（兜底语言） |
| description_lang | string | 否 | 语言→内容完整字典（v0.1.2_b） |
| definition | object | 是 | 工具定义 |
| examples | array | 否 | 使用示例 |
| tags | array | 是 | 标签列表 |
| weight | float | 否 | 权重（默认 1.0） |

**工具类型说明**：

| subtype | definition 格式 | 说明 |
|---------|-----------------|------|
| textcli | `{"command": "AI:xxx;yyy,{param}"}` | text-cli 指令，精简格式 |
| mcp | `{"type": "function", "function": {...}}` | MCP 工具，完整 JSON Schema |
| api | `{"url": "...", "method": "POST", ...}` | HTTP API |
| sdk | `{"module": "...", "method": "...", ...}` | SDK 调用 |

#### PATCH /api/v1/tools/{id}

更新工具（支持乐观锁）。

#### DELETE /api/v1/tools/{id}

删除工具（软删除）。

---

### Job 管理

> Job 用于 synth-loop 与 strata-match 之间跨组件任务协同。Job ID 前缀 `sg-` 表示 synth-loop 发起，`sm-` 表示 strata-match 内部。

#### GET /api/v1/jobs

获取 Job 列表。

**查询参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| source_type | string | 否 | 来源过滤：sg（Gateway）/ sm（strata-match） |
| status | string | 否 | 状态过滤：active / closed |
| page | integer | 否 | 页码（默认 1） |
| page_size | integer | 否 | 每页数量（默认 20） |

**响应示例**：

```json
{
  "items": [
    {
      "id": "sg-chain-001",
      "source_type": "gateway",
      "status": "active",
      "user_ask": "分析项目认证模块并生成报告",
      "total_steps": 3,
      "step_history": [
        {"step": 1, "query": "分析认证模块", "result": "...", "matched_tags": ["安全", "认证"], "created_at": "2026-07-04T10:00:00"}
      ],
      "created_at": "2026-07-04T10:00:00",
      "updated_at": "2026-07-04T10:01:00"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

#### GET /api/v1/jobs/{job_id}

获取单个 Job 详情。

#### POST /api/v1/jobs

创建 Job。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | string | 是 | Job ID（前缀 sg-/sm-） |
| source_type | string | 是 | 来源：sg / sm |
| total_steps | integer | 是 | 总步骤数 |
| context | object | 否 | 任务上下文 |

#### PATCH /api/v1/jobs/{job_id}

更新 Job 状态。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| status | string | 否 | 状态：active / closed |

#### POST /api/v1/jobs/{job_id}/close

关闭 Job（快捷操作，等价于 `PATCH ... {status: "closed"}`）。

---

### 健康检查

#### GET /health

检查服务健康状态。

**响应示例**：

```json
{
  "status": "ok",
  "service": "strata-match"
}
```

---

### 用户管理（v0_1_1 新增）

#### GET /api/v1/users

获取所有用户列表。

#### POST /api/v1/users

创建用户（内部使用，synth-loop 联动注册时调用）。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | string | 是 | 用户 ID，格式 `sm-{uuid}` |
| display_name | string | 否 | 显示名称 |
| enabled | boolean | 否 | 是否启用（默认 true） |

**响应示例**：

```json
{
  "id": "sm-550e8400-e29b-41d4",
  "enabled": true,
  "display_name": "测试用户"
}
```

#### PUT /api/v1/users/{user_id}/enable

启用用户。

#### PUT /api/v1/users/{user_id}/disable

禁用用户。

#### DELETE /api/v1/users/{user_id}

删除用户。

---

### 记忆管理（v0_1_1 新增）

#### GET /api/v1/memories?user_id=sm-{uuid}

查询用户所有记忆（synth-loop 调用）。

**响应示例**：

```json
[
  {
    "id": "mem-abc123",
    "user_id": "sm-550e8400",
    "content": "用户偏好：简洁回答",
    "tags": "preference",
    "created_at": "2026-07-06T10:00:00"
  }
]
```

不存在的用户返回空数组 `[]`。

#### POST /api/v1/memories

创建记忆。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| user_id | string | 是 | 用户 ID |
| content | string | 是 | 记忆内容 |
| tags | string | 否 | 标签 |

#### GET /api/v1/memories/{id}

查询单条记忆。

#### PATCH /api/v1/memories/{id}

更新记忆内容。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| content | string | 是 | 新内容 |

#### DELETE /api/v1/memories/{id}

删除记忆。

---

### 数据摄取（v0_1_1 新增）

#### POST /api/v1/ingest

上传 JSONL 文件，逐行解析并批量写入 DB。按 key 做 UPSERT（同 key 更新而非新增）。

**请求**：multipart/form-data，字段 `file`（.jsonl 文件）。

**响应示例**：

```json
{
  "job_id": "ingest-a1b2c3d4",
  "total_lines": 3715,
  "imported": 3715,
  "failed": 0,
  "errors": []
}
```

---

### 质量反馈（v0_1_1 新增）

#### POST /api/v1/feedback

非阻塞记录质量反馈。v0_1_1 仅记录，v0.2 分析。

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| prompt_id | integer | 是 | 匹配到的 Prompt ID |
| skills_used | array | 否 | 使用的 skills 列表 |
| task_success | boolean | 是 | 任务是否成功 |
| session_id | string | 否 | 关联的 session ID |

**响应**：201 Created

```json
{
  "id": "fb-a1b2c3d4",
  "status": "recorded"
}
```

---

## 使用示例

### Python 示例

```python
import httpx

# 智能查询（含 skills-tags 二级匹配）
response = httpx.post(
    "http://localhost:13156/api/v1/query",
    json={
        "user_ask": "帮我写一份智能家居项目的商业计划书",
        "types": "role_play",
        "subtypes": "document_writing"
    }
)
result = response.json()
print(result["primary_prompt"])
print(f"Skills tags: {result.get('matched_skills_tags', [])}")

# 带任务上下文的查询（Gateway 任务链场景）
response = httpx.post(
    "http://localhost:13156/api/v1/query",
    json={
        "user_ask": "帮我写一份智能家居项目的商业计划书",
        "subtypes": "document_writing",
        "context": {"job_id": "sg-chain-001", "step": 1}
    }
)
result = response.json()

# 查询 Assets
response = httpx.post(
    "http://localhost:13156/api/v1/query",
    json={
        "user_ask": "生成毕加索风格的人体图",
        "types": "assets",
        "asset_subtypes": ["image_pose"]
    }
)
result = response.json()
for asset in result["assets"]:
    print(f"{asset['name']}: {asset['url']}")

# 查看 Job 状态
response = httpx.get("http://localhost:13156/api/v1/jobs/sg-chain-001")
job = response.json()
print(f"Job {job['id']}: step {job['current_step']}/{job['total_steps']}")
```

### cURL 示例

```bash
# 智能查询
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask": "帮我写一份智能家居项目的商业计划书", "types": "role_play", "subtypes": "document_writing"}'

# 查询 Assets
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask": "生成毕加索风格的人体图", "types": "assets", "asset_subtypes": ["image_pose"]}'

# 获取 Assets 列表
curl http://localhost:13156/api/v1/assets?subtype=image_pose

# 获取 Skills Prompt 列表
curl http://localhost:13156/api/v1/skills-prompt

# 获取 Job 列表
curl "http://localhost:13156/api/v1/jobs?status=active"

# 健康检查
curl http://localhost:13156/health
```

### JavaScript 示例

```javascript
// 智能查询（含 skills-tags）
const response = await fetch('http://localhost:13156/api/v1/query', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    user_ask: '帮我写一份智能家居项目的商业计划书',
    types: 'role_play',
    subtypes: 'document_writing'
  })
});
const result = await response.json();
console.log(result.primary_prompt);
console.log('Skills tags:', result.matched_skills_tags);
```

---

## 最佳实践

### 1. 请求优化

- 使用 `subtypes` 缩小匹配范围，提高精度
- 设置合理的 `assets_limit` / `tools_limit`，避免返回过多数据
- 缓存频繁查询的结果

### 2. 错误处理

```python
import httpx

try:
    response = httpx.post(
        "http://localhost:13156/api/v1/query",
        json={"user_ask": "帮我写一份智能家居项目的商业计划书"},
        timeout=10.0
    )
    response.raise_for_status()
    result = response.json()
except httpx.HTTPStatusError as e:
    print(f"HTTP 错误: {e.response.status_code}")
    print(f"错误详情: {e.response.json()}")
except httpx.RequestError as e:
    print(f"请求错误: {e}")
```

### 3. Skills-tags 使用建议

- **一级匹配**（tags）：粗筛，命中相关 Prompt
- **二级匹配**（skills_tags → skills_prompt）：精筛，从 Prompt 关联的技能中 LLM 选出最相关的组合
- 适合场景：Prompt 覆盖范围广但用户意图偏细分的场景（如"商业计划书"中的"财务预测"）

---

## 常见问题

### Q: Assets 返回空数组？

A: 可能原因：
1. 用户意图不包含 Assets 相关标签
2. Assets 表中没有匹配的数据
3. `asset_subtypes` 过滤条件过严

### Q: matched_skills_tags 返回空？

A: 说明当前 Prompt 未配置 `skills_tags`，或 LLM 判定当前意图不需要技能分片增强。这是正常行为，不影响主 Prompt 返回。

### Q: 如何提高匹配准确度？

A: 建议：
1. 完善标签体系，添加更多同义词
2. 调整 Prompt 和 Assets 的权重
3. 使用更具体的 `subtypes` 缩小匹配范围
4. 为 Prompt 配置合适的 `skills_tags`

### Q: 支持哪些 LLM？

A: 支持 OpenAI API 兼容的所有 LLM（默认使用 DeepSeek），包括：
- DeepSeek（`deepseek-v4-flash`）
- OpenAI GPT-4/GPT-3.5
- 本地部署的 LLM（如 Ollama）

在 `config.yaml` 中配置 `llm.api_base` 和 `llm.api_key` 即可。也可通过环境变量 `DEEPSEEK_API_KEY` 注入。

---

*文档版本：v1.1*
*更新时间：2026-08-25 | v0.1.2_b：lang 参数 / skills[] 结构化 / *_lang 多语言字典 / CRUD 模型 _cn→_lang*
*v0.1.2_a：token 双轨 / query 移出豁免 / tools[] 契约锚增强 / tool_tasks*
