# strata-match

> One `POST /api/v1/query` — automatically match the best prompt, skills, tools, and assets within the project.

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

---

## ⚡ 30 seconds to see it work

Use the prebuilt artifacts — unpack and run (want to build yourself? see `scripts/release/build_all.py`):

```bash
# After unpacking on Windows
deploy/win/strata-match-v0.1.2/start.bat

# After unpacking on Linux
bash deploy/linux/strata-match-v0.1.2/start.sh

# Container (on a machine with Docker)
python scripts/release/container/build.py
docker run -d -p 13156:13156 strata-match:latest
```

Verify after the service is up:

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"Help me write a business plan"}'
```

**Effect signal**: the response contains `primary_prompt` (enhanced system prompt) + `matched_skills_tags` (selected skills fragments). One request gets both the expert persona and capability enhancement in one shot.

---

## What it is

strata-match is a **policy supply engine** — it takes a user intent and automatically matches the best Prompt + skills fragments + tool definitions + Assets. Any HTTP system can call it; it is not bound to synth-loop.

```
User Intent → LLM Tagging → Level-1 Tag Match → Level-2 Skills-Tags Match → Enhanced Policy Output
```

**What it is / is not**:

| Is | Is not |
|------|------|
| Policy supply service (`match_service.py`) | Orchestration engine (that is synth-loop) |
| Multi-tc aggregation directory (`tc_directives` sync cold path) | LLM framework |
| Unified management platform for four resource types (CRUD routers) | Knowledge retrieval (RAG) |
| Skills-tags two-level matching engine (`skills_prompt_service.py`) | tc executor (**query-only, never executes** — red line) |
| Standalone HTTP API (`POST /api/v1/query`) | An accessory of synth-loop |

> **Standalone**: does not depend on any consumer; runs standalone or degrades gracefully alongside synth-loop.

---

## What troubles you

| Pain | Your feeling |
|------|---------|
| **Large-scale policy maintenance** | Impossible to hand-curate a Prompt for every intent |
| **Skills fragments trapped in Prompts** | Every Prompt rewrites "financial analysis capability" — duplicated |
| **No unified query entry** | Every service implements its own matching logic |
| **Strategy assets go stale** | No feedback loop to improve matching quality |

**The core problem**: strategy assets are scattered, manually maintained, and don't evolve with usage feedback.

---

## Get started in 3 steps

### 1️⃣ Quick start

```bash
# After unpacking on Windows
deploy/win/strata-match-v0.1.2/start.bat

# After unpacking on Linux
bash deploy/linux/strata-match-v0.1.2/start.sh

# Container (on a machine with Docker)
python scripts/release/container/build.py
docker run -d -p 13156:13156 strata-match:latest
```

### 2️⃣ Intent query

```bash
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"Design a user authentication module","subtypes":"code_generation"}'
# → returns expert Prompt + related skills fragments + tools
```

```bash
# Phase-aware query
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"Create an AI-science video","phase":{"name":"Script","description":"Write a complete video script with voiceover copy, scene descriptions, and transition markers"}}'
```

### 3️⃣ Manage resources

```bash
curl http://localhost:13156/api/v1/prompts/role_play
curl http://localhost:13156/health
```

---

## How it works

```
Request → LLM tagging → Level-1 tag match → Level-2 skills-tags selection → Enhanced policy output
```

**Two-level matching (level-1 coarse + level-2 fine)**:

```
Level 1: LLM tagging (tag_user_intent) → match Prompt / Tool / Asset by tags (Jaccard score + weight ranking)
Level 2: from the Prompt's associated skills_tags, LLM selects the most relevant skills fragments → query skills_prompt table → append to enhance the primary Prompt → structured skills[] returned
```

- **Phase branch**: a request with `phase` (name/description) skips prebuilt templates — `fill_template` + LLM **writes** the phase strategy on the fly, with **single-phase positioning**: never produces a whole phase tree; the tree is assembled by the consumer.
- **tc aggregation directory**: the sync cold path aggregates instruction catalogs from multiple text-cli endpoints (`GET /text-cli/skills` → UPSERT `tc_directives`) — `tools[]` carry routing info (`endpoint_alias` / `estimated_time` / `is_async`); **query-only, never executes**.
- **Degradation chain**: LLM unavailable → keyword matching; no match → fallback Prompt + empty arrays — every level guarantees a policy output, never throws failures at the caller.

> Architecture details: see `docs/design_zh.md`

---

## What it can do for you

| Result | Why |
|------|--------|
| **Full policy set from one entry** | One `POST /api/v1/query` returns Prompt + Skills + Tools + Assets |
| **Automatic policy matching** | LLM tagging + two-level matching, no hand-written if-else |
| **Phase adaptation** | Pass a phase description → LLM understands the semantics → dynamically generates the phase's dedicated strategy, no prebuilt templates |
| **Multilingual contract** | Request with `lang` → `*_lang` dictionaries filter output by language; all languages supported, language is controllable |
| **Structured skills** | `skills[]` returned structurally (key/name/content/tags) for direct downstream consumption, no more guessing by LLM |
| **Phase strategy pack** | Phase branch returns a structured strategy pack (prompt+tools+skills+assets+per lang), keeping single-phase positioning; consumers call multiple times to extend the whole tree |
| **Skills fragments reused across Prompts** | skills_prompt is an independent table; one skill can be referenced by many Prompts |

---

## Three access modes

| Mode | Description | Use case |
|------|------|---------|
| **Standalone** | Call `POST /api/v1/query` directly | Any HTTP service needing policy matching |
| **Linked** | synth-loop → strata-match → orchestration enhancement | Full synth-loop pipeline |
| **Management** | Admin panel to manage Prompt/Skill/Tool/Asset | Content maintenance |

---

## Project structure

```
strata-match/
├── src/                   # source
│   ├── app/               #   Python package (routers/ services/ models/ middleware/)
│   ├── data/              #   runtime DB
│   └── config.yaml        #   service config
├── deploy/                # deployment
│   └── container/         #   Docker image
├── docs/en/                  # docs
│   ├── product_en.md      #     product doc
│   └── design_en.md       #     architecture design
├── examples/              # examples
└── scripts/               # scripts
```

---

## Document map

> Chinese is authoritative; English is derived from the Chinese docs. Product/design English docs are derived and maintained by AI; the API reference currently lives in Chinese (`api_zh.md`), with the English version to be derived.

| You are | Go here |
|:---|:---|
| Full English | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/en/README_en.md) or [relative](docs/en/README_en.md) |
| Project intro / full Chinese | [online](https://github.com/weihai-limh/strata-match/blob/main/README_zh.md) or [relative](README_zh.md) |
| Product doc | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/en/product_en.md) or [relative](docs/en/product_en.md) |
| Architecture & implementation details | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/en/design_en.md) or [relative](docs/en/design_en.md) |
| API reference | [online](https://github.com/weihai-limh/strata-match/blob/main/docs/api_zh.md) or [relative](docs/api_zh.md) |

---

## Development status & versioning

| Version | Criteria | Status |
|------|---------|:----:|
| v0.1 | Two-level matching + four resource CRUD + Job collaboration | ✅ Baseline |
| v0.1.1 | Auth + ingestion + memory + feedback | ✅ Infrastructure |
| v0.1.2 | Phase-driven dynamic policy + fill_template generalization + four-project contract alignment | ✅ Innovation |
| v0.1.2_a | tc consumption pipeline (B-line aggregation directory + C-line tools[] enhancement + unified token) + 5 cross-verification items with sl passed | ✅ Correction (no version bump) |
| v0.1.2_b | Multilingual contract (lang/*_lang dict / lang_type) + phase supply structured policy pack (skills[]) + admin `_cn`→`_lang` | ✅ Reinforcement (no version bump) |

---

## License

| Code directory | License | Note |
|----------|------|------|
| `src/app/` | Apache 2.0 | core matching engine, free to use |

Strategy assets are managed by the deployer; they are not in this repo.

**Apache 2.0** · [LICENSE](LICENSE) · [GitHub](https://github.com/weihai-limh/strata-match)
