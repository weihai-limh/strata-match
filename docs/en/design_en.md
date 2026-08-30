# strata-match Design Document

> **Doc type**: Technical design
> **Version**: v0.1.2_b | **Date**: 2026-08-25
> **Scope**: strata-match
> **Related docs**: `product_zh.md`, `api_zh.md`
>
> This document answers "how it is built". All designs are grounded in the code as truth.

---

## 1. Core positioning

strata-match is a **policy supply engine** — it takes a user intent and returns the matched Prompt, skills fragments, tools, and assets; it also aggregates the instruction catalogs of multiple text-cli (tc) endpoints (`tc_directives`), providing downstream systems a discovery surface of "one endpoint recommendation, many tc available".

### What it is / is not

| Is | Is not |
|------|------|
| Policy supply service (`src/app/services/match_service.py`) | Orchestration engine (that is synth-loop) |
| Multi-tc aggregation directory (`tc_endpoints`/`tc_directives` + sync cold path, v0.1.2_a) | LLM framework |
| Unified management platform for four resource types (`src/app/routers/` CRUD) | Knowledge retrieval (RAG) |
| Skills-tags two-level matching engine (`src/app/services/skills_prompt_service.py`) | tc executor (**query-only, never executes** — red line) |
| Standalone HTTP API (`POST /api/v1/query`) | An accessory of synth-loop |

---

## 2. System architecture

### 2.1 Deployment topology

```
┌──────────────┐     POST /api/v1/query    ┌──────────────────┐
│  synth-loop  │ ───────────────────────→  │   strata-match   │
│  (orchestration)│                        │   localhost:13156 │
└──────────────┘                           └────────┬─────────┘
                                                    │
                          ┌─────────────────────────┼──────────────────┐
                          ▼                         ▼                  ▼
              ┌──────────────────┐      ┌──────────────────┐  ┌────────────────┐
              │   Prompt table   │      │   skills_prompt  │  │  Tools/Assets  │
              │  role_play/tool/ │      │  independent     │  │  by subtype    │
              │  multimodal      │      │  skills table    │  │  compact return│
              └──────────────────┘      └──────────────────┘  └────────────────┘
                          │
                          ▼   GET /text-cli/skills（sync cold path, v0.1.2_a）
              ┌──────────────────┐
              │  tc endpoints    │  ← tc_endpoints (credential proxy) / tc_directives (execution binding)
              │  (multiple text-cli)│   sm only queries & aggregates, never executes (red line)
              └──────────────────┘
```

**Design basis** (`src/app/config.py` `SRC_DIR` constant): three data layers are stored independently and linked via the `tags` field — no shared foreign keys. Since v0.1.2_a, the tc aggregation directory is the fourth data line (`tc_endpoints`/`tc_directives`), orthogonal to policy resources.

### 2.2 Planes / layers

| Plane | Component | Responsibility | Code location |
|------|------|------|---------|
| **User plane** | External clients | Query policy via `POST /api/v1/query` | External |
| **Matching plane** | Matching engine | Level-1 tag match + level-2 skills-tags selection | `src/app/services/match_service.py` |
| **Resource plane** | Resource manager | Prompt/Tool/Asset/Skills-Prompt CRUD | `src/app/routers/` |
| **Management plane** | Admin panel | User management, data ingestion, review | `src/app/routers/admin.py` |

### 2.3 External dependency interfaces

| External service | Invocation | Code reference |
|---------|---------|---------|
| Downstream LLM (tagging / skill selection) | `src/app/services/llm_service.py` | HTTP call |
| synth-loop (callee) | `POST /api/v1/query` | `src/app/routers/query.py` |

---

## 3. Main service design

### 3.1 Router layer (`src/app/routers/` — 12 modules)

| Capability | Implementation | Endpoint |
|------|------|------|
| Policy query | `query.py` | `POST /api/v1/query` |
| Prompt CRUD | `prompts.py`, `skills_prompt.py` | `/api/v1/prompts/{type}`, `/api/v1/skills-prompt` |
| Tool management | `tools.py` | `/api/v1/tools` |
| Asset management | `assets.py` | `/api/v1/assets` |
| Tag management | `tags.py` | `/api/v1/tags` |
| Job collaboration | `jobs.py` | `/api/v1/jobs` |
| Memory management | `memories.py` | `/api/v1/memories` |
| Feedback | `feedback.py` | `POST /api/v1/feedback` |
| Data ingestion | `ingest.py` | `POST /api/v1/ingest` |
| User management | `users.py` | `/api/v1/users` |
| Admin panel | `admin.py` | `/admin/*` |

### 3.2 Service layer (`src/app/services/` — 10 modules)

| Capability | Implementation | Notes |
|------|------|------|
| Matching engine | `match_service.py` | level-1 tag match + subtype classification |
| Skills matching | `skills_prompt_service.py` | level-2 skills-tags LLM selection |
| Prompt service | `prompt_service.py` | Prompt CRUD |
| Tool service | `tool_service.py` | Tool CRUD + subtype filtering |
| Asset service | `asset_service.py` | Assets CRUD |
| Tag service | `tag_service.py` | Tag management |
| Ingestion service | `ingestion_service.py` | JSONL preprocessing into DB |
| LLM calls | `llm_service.py` | downstream LLM HTTP calls |
| Job service | `job_service.py` | Job records + step_history |
| Memory service | `memory_service.py` | user memory CRUD |

### 3.3 Tool system

| subtype | Return format | Notes |
|---------|---------|------|
| textcli | `name + command + usage + endpoint_alias + estimated_time + is_async` | compact; command template contains `{param}` placeholders. `usage` is `domain;action` format (new in v0.1.2), aligned with the text-cli protocol; `endpoint_alias`/`estimated_time`/`is_async` are new in v0.1.2_a (from the tc aggregation directory, for downstream routing/grading/async awareness) |
| mcp | full `definition` | use when MCP Server requires JSON Schema |
| api | full `definition` | use when HTTP parameter definitions are needed |
| sdk | full `definition` | use when SDK parameter definitions are needed |

> Multilingual (`_lang`): `tools[]`/`assets[]` compact responses carry `name_lang`/`description_lang`/`described_lang` (single values filtered by `lang`); full models (`ToolResponse`/`AssetResponse`) carry `name_lang`/`description_lang`/`described_lang` (**full dictionaries**, for the admin view). DB resource tables gained `lang_type` (semicolon-declared language set) + `*_lang` (string dictionary) columns; `_cn` columns are kept after migration backfill. Resolution logic: `lang` as key filters from `*_lang` dicts, falling back to `*`.

> `available_tools` dual-source coordination: tool existence is discovered from the text-cli static catalog; tool recommendations are dynamically matched by strata-match. `QueryRequest` gained `available_tools: Optional[List[str]]` — the caller passes the currently available tool list, and strata-match filters recommendations accordingly.
>
> **Truth-source priority**: aggregated discovery value (`tc_directives`) → local `tools` table (`usage` column) → command degradation (definition stripped of `AI:` prefix). The aggregated row's `endpoint_alias`/`estimated_time`/`is_async` override local values and pass through to `tools[]`.

### 3.4 tc aggregation directory

| Table | Role | Key fields |
|----|------|---------|
| `tc_endpoints` | credential proxy (registered endpoints) | `alias`/`url`/`service_token`/`access_token` (dual-token reserved)/`bind_priority`/`is_active` |
| `tc_directives` | execution binding (aggregation result) | `domain`+`action` (`UNIQUE`)/`usage`/`estimated_time`/`is_async`/`endpoint_alias`/`is_available`/`last_synced_at` |

- **sync cold path** (`services/tc_discovery.py`): iterate `is_active=1` endpoints → prefer `GET /text-cli/skills` (static catalog) → UPSERT `tc_directives` (idempotent)
- **Conflict resolution**: same `(domain, action)` multi-candidates → higher `bind_priority` wins, unique after selection
- **Degradation**: unreachable endpoint → skip it, its rows `is_available=0` (**no cross-provider switching**); cache TTL (`tc.cache_ttl`, lazy refresh)
- **Management form (R6)**: direct DB/config seeds, **no management API** (deliberately asymmetric with sl's runtime-endpoint management API)
- **Red line**: sm only queries and aggregates, never issues outbound execution requests; responses carry zero url / zero token

---

## 4. Data flow design

### 4.1 Request flow (hot path)

```
Client → POST /api/v1/query
  │
  ├── [optional] auth middleware (dual-track token: validate authority first, then attribute identity)
  │     ├── x-stratamatch-token (user/service/admin scope, sha256 hash)
  │     └── x-stratamatch-user-id (identity → map_user_id: sl-{uuid} → sm-{uuid})
  │    code: src/app/middleware/auth.py + services/token_service.py
  │
  ├── Intent classification
  │     ├── LLM tagging (llm_service.py → downstream LLM)
  │     └── subtype determination
  │
  ├── Phase routing
  │     ├── phase is not None → fill_template dynamic policy generation
  │     │     └──   active pull: available_tools=None + tc.discovery=true
  │     │           → auto-inject aggregated tool subset (Top-N 200); fall back to empty list on failure
  │     └── phase is null → retrieval matching (backward compatible)
  │
  ├── Multilingual
  │     ├── QueryRequest carries lang (default en)
  │     ├── retrieval path: primary_prompt/candidates/skills/fallback/multimodal filter by lang from *_lang dicts
  │     ├── phase path: PHASE_STRATEGY_TEMPLATE with lang placeholder → LLM generates by lang
  │     └── 5 phase fallbacks (incl. 2 `_get_fallback_response`) pass lang through
  │
  ├── Level-1 match
  │     ├── match Prompt by tag (prompt_service.py)
  │     ├── match Tool by tag (tool_service.py)
  │     │     └──  tc_directives aggregated values override usage/alias/estimated_time/is_async
  │     └── match Asset by tag (asset_service.py)
  │
  ├── Level-2 skills-tags match
  │     ├── LLM picks the most relevant items from Prompt.skills_tags
  │     ├── query skills_prompt table for content
  │     ├── append to the end of the primary Prompt (backward-compatible string)
  │     └── structured skills[] returned (key/name/content/tags, resolved by lang) — for pk SmSeam upgraded consumption
  │    code: src/app/services/match_service.py (_apply_skills_enhancement → _skills_to_compact)
  │
  └── Return enhanced policy response (incl. tool_tasks async-property expression; structured skills[])
```

### 4.1.1 Phase supply of structured policy packs

> **Core positioning**: sm keeps **single-phase positioning** (cognitive isolation + P_ctrl, tc-system framework), supplying structured policy packs to the phase mechanism (pk). The phase tree is generated/extended by pk's `PhasePlanPlanner` calling sm multiple times.

**sm's three hard constraints on phase supply (why)**:

| Constraint | Meaning | Code |
|------|------|------|
| **Single phase** (no full tree) | sm returns **one phase's** policy pack per phase intent; pk calls multiple times to extend the tree | `query_with_phase` (`match_service.py:402`) |
| **Structured** | returns prompt + tools[] + skills[] + assets[] (structured assets, injected into pk `PhaseDef`, no more guessing by LLM) | `QueryResponse.skills` (schemas.py) |
| **Multilingual** | phase branch LLM generates by `lang` (`PHASE_STRATEGY_TEMPLATE` with `lang` placeholder) | `query_with_phase` fill_template |

**5 phase fallbacks pass lang through** (degradation paths keep language consistent):

| Fallback point | Call |
|---|---|
| Vague phase fallback | `find_best_prompt` |
| Tagging empty | `_get_fallback_response` |
| No matching Prompt | `_get_fallback_response` |
| LLM generation failure | `find_best_prompt` |
| Exception fallback | `find_best_prompt` |

### 4.1.2 Error & degradation paths

| Scenario | Behavior |
|------|------|
| No matching Prompt | return default Prompt |
| No matching tool | return empty array |
| No matching Asset | return empty array |
| LLM tagging failure | keyword match on raw user_ask |
| Downstream LLM unavailable | degrade to keyword matching (no LLM tagging) |
| [v0.1.2_a] tc endpoint unreachable | skip that endpoint (is_available=0), others normal, no cross-provider |
| [v0.1.2_a] C1 auto-injection failure | fall back to empty tool list, does not block policy generation |

### 4.2 Configuration flow

```
src/config.yaml → Settings models (Pydantic)
  ├── ServerSettings → host, port
  ├── DatabaseSettings → path (SRC_DIR resolved)
  ├── LLMSettings → api_base, api_key
  ├── MatchingSettings → top_n, fallback_strategy
  ├── CacheSettings → ttl, max_size
  ├── AuthSettings → enabled, required, exempt_paths (v0.1.2_a: query removed from exemption)
  └── TCSettings → endpoints (list), discovery (bool), cache_ttl (default 60)
```

---

## 5. Unified API contract

### External API

| Endpoint | Method | Description | Auth |
|------|------|------|:----:|
| `/api/v1/query` | POST | policy query (core entry) | optional |
| `/api/v1/prompts/{type}` | GET/POST/PATCH/DELETE | Prompt CRUD | optional |
| `/api/v1/skills-prompt` | GET/POST/PATCH/DELETE | skills fragment CRUD | optional |
| `/api/v1/tools` | GET/POST/PATCH/DELETE | tool management | optional |
| `/api/v1/assets` | GET/POST/PATCH/DELETE | asset management | optional |
| `/api/v1/tags` | GET/POST/PATCH/DELETE | tag management | optional |
| `/api/v1/jobs` | GET/POST | Job management | optional |
| `/api/v1/users` | GET/POST/PUT/DELETE | user management | optional |
| `/api/v1/memories` | GET/POST/PATCH/DELETE | memory CRUD | optional |
| `/api/v1/feedback` | POST | quality feedback | optional |
| `/api/v1/ingest` | POST | data ingestion | optional |
| `/health` | GET | health check | none |

### Inter-service contract (synth-loop ↔ strata-match)

| Caller | Interface | Protocol | Timeout |
|--------|------|:----:|:----:|
| synth-loop → strata-match | `POST /api/v1/query` | HTTP | 5s |
| synth-loop → strata-match | `POST /api/v1/users` | HTTP | 5s |
| synth-loop → strata-match | `GET /api/v1/memories` | HTTP | 5s |

> Full contract: see `docs/api_zh.md`

---

## 6. Media layer design

| Medium | Entry | Capability |
|------|------|---------|
| Policy query | `POST /api/v1/query` | any HTTP client gets policy |
| Admin panel | `http://localhost:13156/admin/*` | Prompt/Tool/Asset/User visualization |
| Ingestion management | `POST /api/v1/ingest` | JSONL batch ingestion |

---

## 7. Configuration & persistence design

### 7.1 Configuration

| Section | File | Default | Consumer |
|--------|------|--------|-----------|
| `server` | `config.yaml` | host=0.0.0.0, port=13156 | `main.py` |
| `database` | `config.yaml` | path=data/strata_match.db | `database.py` |
| `llm` | `config.yaml` | api_base, api_key, model | `llm_service.py` |
| `matching` | `config.yaml` | top_n=3 | `match_service.py` |
| `cache` | `config.yaml` | enabled=true, ttl=3600 | `match_service.py` |
| `auth` | `config.yaml` | enabled=true (no internal-network assumption, default on), required=false | `middleware/auth.py` |
| `tc` (v0.1.2_a) | `config.yaml` | discovery=false, cache_ttl=60 | `services/tc_discovery.py` |

### 7.2 Persistence

| Table | DB | Purpose |
|----|--------|------|
| `prompts_all` | SQLite | unified Prompt table (type field distinguishes role_play/tool/multimodal; v0.1.2_b: + `*_lang`/`lang_type` columns) |
| `skills_prompt` | SQLite | skills fragments (key unique; v0.1.2_b: + `content_lang`/`name_lang`/`lang_type` columns) |
| `tools` + `tool_tags` | SQLite | tool definitions + tag links (v0.1.2_a: + `usage` column; v0.1.2_b: + `name_lang`/`description_lang`/`lang_type`) |
| `assets` | SQLite | creative assets (v0.1.2_b: + `name_lang`/`described_lang`/`lang_type`) |
| `tags` | SQLite | tags (incl. synonyms) |
| `users` | SQLite | user auth (sm-{uuid}) |
| `user_memories` | SQLite | persistent user memories |
| `feedback` | SQLite | quality feedback |
| `ingestion_jobs` | SQLite | import jobs |
| `jobs` | SQLite | Job records |
| `tc_endpoints` (v0.1.2_a) | SQLite | tc endpoint credential proxy (alias/url/dual-token reserved/bind_priority) |
| `tc_directives` (v0.1.2_a) | SQLite | tc execution binding (UNIQUE(domain,action) + estimated_time/is_async) |
| `tokens` (v0.1.2_a) | SQLite | unified token (sha256 hash + scope tiers + reserved expiry/revoke columns) |

---

## 8. Security design

### 8.0 Threat assumptions

| Assumption | Impact | Current measure |
|------|------|---------|
| Deployed on internal network | Low | **No internal-network assumption** — default `auth.enabled=true`; with `required=false`, "validate if present, pass if absent"; with `required=true`, mandatory validation |
| Malicious query calls | Medium | `auth.enabled=true` + `required=true` forces auth (v0.1.2_a: query removed from exemption, requires token) |
| synth-loop internal calls | Low | service-scope token + user-id pass-through (v0.1.2_a dual-track token) |
| tc credential leak (v0.1.2_a) | High | `tc_endpoints` dual-token storage reserved; responses carry zero url / zero token (red line, locked by tests) |

### 8.1 Three-layer auth behavior + dual-track token

**No internal-network assumption**: default `auth.enabled=true` (validation on); with `required=false`, "validate if present, pass if absent"; with `required=true`, mandatory validation (401 without a valid token/user-id).

**Identity layer (x-stratamatch-user-id)**:

| enabled | required | Behavior |
|---------|----------|------|
| `false` | ignored | user-id completely ignored |
| `true` | `false` | validate if present, pass if absent |
| `true` | `true` | valid user-id mandatory, else 401 (except `exempt_paths`) |

**Authority layer (x-stratamatch-token)**: validate authority first, then attribute identity.
- `tokens` table stored as sha256 hash; scope tiers `user | service | admin`
- `verify_token(service, token, scope)` single-function abstraction (future management-service seam); `map_user_id`: `sl-{uuid}` → `sm-{uuid}`
- query removed from `exempt_paths` (config.py defaults + config.yaml synced)

---

## 9. Non-functional design

### 9.1 Observability

| Capability | Implementation |
|------|------|
| Logging | structlog (json format) |
| Health check | `/health` endpoint |
| Cache | cachetools TTL cache (`match_service.py`) |

### 9.2 Degradation strategy

| Level | Condition | Behavior |
|:----:|------|------|
| L1 | full match | level-1 + level-2 + LLM tagging |
| L2 | LLM unavailable | keyword matching, no tagging |
| L3 | no match | default Prompt + empty arrays |

### 9.3 Reliability

- downstream LLM calls have timeout config (5s)
- cache TTL configurable (default 1h)
- idempotent UPSERT ingestion (`ingestion_service.py`)

---

## 10. Multiplier structure

| Infrastructure | Multiplier product |
|---------|---------|
| Level-1 tag match | automatic policy matching |
| Level-2 skills-tags | skills fragments reused across Prompts |
| Auto-ingestion pipeline | from manual management to JSONL auto-ingestion |
| quality feedback | optimize matching quality after v0.2 analysis |

---

## 11. Version contract

| Version | Acceptance criteria | Milestone |
|------|---------|-----------|
| v0.1 | two-level matching + four resource CRUD + Job collaboration | baseline |
| v0.1.1 | auth + ingestion + memory + feedback | infrastructure |
| v0.1.2 | phase-driven dynamic policy + fill_template generalization + four-project contract alignment | innovation |
| v0.1.2_a | tc consumption pipeline (B-line aggregation directory + C-line tools[] enhancement + unified token) + 5 cross-verification items with sl passed | correction (no version bump) |
| v0.1.2_b | multilingual contract (lang/*_lang dict / lang_type) + phase supply structured policy pack (skills[]) + admin `_cn`→`_lang` | reinforcement (no version bump) |

---

## 12. Known deviations & technical debt

| Deviation | Impact |
|------|------|
| Preprocessing script argparse has no config file | batch processing requires manual args |
| tc endpoint `query` content completeness depends on each runtime (v0.1.2_a) | a /skills endpoint may return empty; sync empty result degrades to "no entries from that source", not fatal |
| `tool_tasks` only expresses async attributes, does not trigger orchestration (v0.1.2_a) | async consumption is downstream's (sl enhanced client) responsibility; sm does not overstep |

---

## 13. Test architecture

### Test layers

| Layer | Location | Run condition | Coverage |
|----|------|---------|---------|
| Static tests | offline pytest | matching logic, CRUD, auth, migrations |
| Dynamic tests | requires running service | API end-to-end, admin pages |

### Smoke test

```bash
PYTHONPATH=src python -m app.main
curl http://localhost:13156/health
# → {"status": "ok", "service": "strata-match"}
```

---

## Design principles

| Principle | Meaning | Evidence |
|------|------|------|
| **Standalone** | does not depend on any consumer | RESTful API, standard JSON |
| **Policy-consumer decoupling** | communicate only via API contract | synth-loop can degrade-run |
| **Two-level matching for precision** | level-1 coarse + LLM selection | `skills_prompt_service.py` |
| **Content-code separation** | policy assets not in repo | separate distribution; ingestion pipeline is managed by the deployer |
| **Auto-ingestion over manual** | JSONL preprocessing + admin-panel upload | `ingestion_service.py` UPSERT |
| **Compact returns** | textcli tools return only name+command+description | no JSON Schema needed |
| **Query-only, never executes (v0.1.2_a red line)** | sm aggregates tc catalog but issues no execution requests | zero url / zero token in responses; locked by tests |
| **Deliberately asymmetric management (v0.1.2_a)** | aggregation directory changes DB directly, no management API | asymmetry with sl's runtime-endpoint management API is intentional (R6) |
| **Language data-driven (v0.1.2_b)** | `lang` as key filters from `*_lang` dicts; language declared by data, not naming | `_lang` all-language support; `lang_type` declares language sets |
| **Structured policy pack (v0.1.2_b)** | sm keeps single-phase positioning (cognitive isolation + P_ctrl), structured skills[] for pk consumption | `QueryResponse.skills`; never produces a full phase tree |
