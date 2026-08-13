# strata-match

> **One `POST /api/v1/query` — get the right prompt, skills, tools, and assets for any user intent. No manual prompt engineering.**
>
> **一个 `POST /api/v1/query` —— 自动匹配最优 Prompt + 技能分片 + 工具 + 素材。不用手写策略。**

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

---

## ⚡ 30s to see it work / 30 秒看到效果

```bash
pip install -r src/requirements.txt
PYTHONPATH=src python -m app.main

# Query with intent matching / 意图匹配查询
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"帮我写一份商业计划书"}'
```

**Effect signal / 效果信号**：返回 `primary_prompt` + `matched_skills_tags` — 一个请求同时拿到专家人设和能力分片。

---

## What it is / 它是什么

**strata-match** is a policy supply engine. Given a user intent, it returns the best-matched prompt, skills fragments, tools, and assets — through a single `POST /api/v1/query`. Any HTTP client can call it.

**strata-match** 是一个策略供应引擎。输入用户意图，输出匹配的 Prompt、技能分片、工具和素材。任何 HTTP 客户端都可调用。

```
User Intent → LLM Tagging → Level-1 Match → Level-2 Skills-Tags → Enhanced Policy
```

> **Independent / 独立服务**：Does not depend on any consumer. Works standalone or with synth-loop. / 不依赖任何消费者，可独立运行或与 synth-loop 联动。

---

## What troubles you / 你被什么困扰

| Pain / 痛点 | Your feeling / 你的感受 |
|-------------|------------------------|
| **5000+ prompts to maintain** | Can't manually curate every intent-prompt pair |
| **Skills trapped in prompts** | Each prompt reinvents the same expertise fragments |
| **No unified query interface** | Every service builds its own matching logic |
| **Stale strategy assets** | No feedback loop to improve matching quality |

**The core problem / 核心矛盾**：Strategy assets are scattered, manual, and don't learn from usage. / 策略资产散落、手动维护、不随使用反馈进化。

---

## Get started in 3 steps / 三步开始用

### 1️⃣ Quick start / 快速通道

```bash
pip install -r src/requirements.txt
PYTHONPATH=src python -m app.main
```

### 2️⃣ Intent query / 意图查询

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"设计用户认证模块","subtypes":"code_generation"}'
```

### 3️⃣ Management / 管理资源

```bash
curl http://localhost:13156/api/v1/prompts/role_play
```

---

## 📖 Full documentation / 完整文档

| 中文 | English |
|:----|:--------|
| [README_zh.md](./README_zh.md) 完整中文版 | README_en.md (Phase 2) |

---

## Dev status / 开发状态

| Version / 版本 | Criteria / 验收标准 | Status / 状态 |
|------|---------|:----:|
| v0.1 | skills-tags matching + subtype + Job | ✅ |
| v0.1.1 | auto-ingestion + auth + memory + feedback | ✅ |
| v0.2 (planned / 规划) | quality feedback analysis | ⏳ |

**Honesty / 诚实地说**：Solo project (bus factor=1), zero external users. Strategy assets distributed separately, not in this repo. / 单人项目（bus factor=1），零外部用户。策略资产独立分发，不进此 repo。
