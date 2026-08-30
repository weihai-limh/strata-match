# strata-match Product Documentation

> **Doc type**: Product design
> **Version**: v0.1.2_b | **Date**: 2026-08-25
> **Scope**: strata-match
> **Related docs**: `design_zh.md`, `api_zh.md`
>
> strata-match is a **policy supply engine** — one `POST /api/v1/query` takes a user intent and returns a full policy set: Prompt + skills fragments + tools + assets. It also aggregates the instruction catalogs of multiple text-cli (tc) endpoints, so your system both gets "which policy to use" and discovers "which tc instructions are available". Your system doesn't need to write matching logic itself.
> The project is a policy-engine skeleton — no policy assets ship with the deployment; policy content is managed by the deployer.

---

## What troubles you

| Pain | Your feeling |
|------|---------|
| **Large-scale policy maintenance** | Impossible to hand-curate a Prompt for every intent |
| **Skills fragments trapped in Prompts** | Every Prompt rewrites "financial analysis capability" |
| **No unified query entry** | Every service implements its own matching logic |
| **Strategy assets go stale** | No feedback loop to improve matching quality |

---

## What problems strata-match solves

strata-match is a policy supply engine. It does three things:

1. **Match**: takes a user intent and selects the best Prompt, skills fragments, tools, and assets via LLM tagging + two-level matching
2. **Manage**: provides CRUD for four resource types (Prompt/Skill/Tool/Asset); policy assets are managed by the deployer
3. **Ingest**: JSONL preprocessing + admin-panel upload, idempotent UPSERT into the DB, replacing manual maintenance

Technical components (`src/app/`):

| Component | Code | Responsibility |
|------|------|------|
| Matching engine | `match_service.py` | level-1 tag match + subtype classification |
| Skills matching | `skills_prompt_service.py` | level-2 skills-tags LLM selection |
| Resource management | `routers/` (prompts / skills_prompt / tools / assets) | CRUD for four resource types |
| Auto ingestion | `ingestion_service.py` | JSONL preprocessing + UPSERT |
| tc aggregation directory | `tc_discovery.py` | sync aggregation of multi-tc endpoint instruction catalogs (query-only, never executes) |

---

## Get started in 3 steps

### 🟢 Quick start (2 minutes)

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

### 🔵 Full walkthrough (10 minutes)

```bash
# 1. Query policy — auto-match expert persona + skills fragments
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"Design a user authentication module","subtypes":"code_generation"}'
# → returns expert Prompt + related skills fragments + tools

# 2. Phase-aware query — pass a phase description, dynamically generate the phase's dedicated policy
curl -X POST http://localhost:13156/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{"user_ask":"Create an AI-science video","phase":{"name":"Script","description":"Write a complete video script with voiceover copy, scene descriptions, and transition markers"}}'
# → no prebuilt templates; LLM writes the strategy on the fly from the phase description

# 3. Manage resources
curl http://localhost:13156/api/v1/prompts/role_play
curl http://localhost:13156/health
```

### 🟣 Recommended entry

Any HTTP client can call `POST /api/v1/query` — pure JSON contract, no SDK required, not bound to any upstream.

---

## What you just got

You sent a `POST /api/v1/query`; strata-match internally performed LLM tagging, level-1 tag matching, and level-2 skills-tags selection — returning `primary_prompt` (enhanced expert persona) and `matched_skills_tags` (selected skills fragments). One request gets both persona and capability enhancement.

> Phase-adaptive mode: pass a `phase` field (name + description) → LLM understands the phase semantics → dynamically generates the phase's dedicated strategy, no prebuilt templates.
>
> Multilingual & structured skills: request with `lang` → response filters by language (`*_lang` dicts); response contains structured `skills[]` (key/name/content/tags) for direct downstream consumption, no more guessing by LLM.

---

## What capabilities you get

| Result | Why |
|------|--------|
| **Full policy set from one entry** | `POST /api/v1/query` returns Prompt + Skill + Tool + Asset in one response |
| **Automatic policy matching** | LLM tagging + two-level matching, no if-else |
| **Phase adaptation** | Pass a phase description → LLM understands the semantics → dynamically generates the dedicated policy |
| **Multi-tc aggregation discovery** | Auto-syncs instruction catalogs of multiple tc endpoints (/text-cli/skills); one query discovers all available instructions; unreachable endpoints are skipped (is_available=0) |
| **Tool recommendations carry routing info** | tools[] carry `endpoint_alias`/`estimated_time`/`is_async` — downstream routes by alias, grades by time cost, and senses async directly, no second query |
| **Unified token** | Dual-track authority (token) + identity (user-id), validate authority first then attribute identity; `sl-{uuid}` → `sm-{uuid}` mapping |
| **Skills fragments reused across Prompts** | skills_prompt is an independent table; one skill is referenced by many Prompts |
| **Auto ingestion over manual maintenance** | JSONL → UPSERT, review_status four states |
| **Multilingual policy** | Request with `lang` → `*_lang` dicts filter output to the corresponding language; all languages supported, language is controllable |
| **Structured skills** | `skills[]` returned structurally (key/name/content/tags) for direct downstream consumption |
| **Phase strategy pack** | Phase branch returns a structured strategy pack (prompt+tools+skills+assets+per lang), keeping single-phase positioning; consumers call multiple times to extend the whole tree |

---

## Multiple access modes

| Mode | Description |
|------|------|
| **Standalone** | Call `POST /api/v1/query` directly |
| **Linked** | synth-loop → strata-match |
| **Management** | Admin panel to manage all resources |

---

## What it is not: boundaries and honesty

**strata-match is not:**
- **Not RAG**: no vector retrieval — LLM tagging + two-level matching; degrades on no match, not "find the most similar".
- **Not an orchestration engine**: orchestration is synth-loop's job; sm only supplies policy.
- **Not an LLM framework**: does not wrap LLM calls — LLM is just one component of matching (tagging / selection / phase generation).
- **Not a tc executor**: aggregates tc instruction catalogs but **only queries, never executes** (red line); responses carry zero url / zero token.
- **Not an accessory of synth-loop**: supplies independently over the protocol; any HTTP client can call it.

**Honesty notes:**
- Policy assets are distributed separately, not in this repo — managed by the deployer.
- Solo project (bus factor=1), zero external users.
- Quality feedback is currently record-only; analysis comes in v0.2.

---

## Trust & security boundary

**No internal-network assumption**: default `auth.enabled=true` (validation on); with `required=false`, "validate if present, pass if absent"; with `required=true`, validation is mandatory (401 without a valid token/user-id).

- **Dual-track token**: `x-stratamatch-token` (user/service/admin scope, sha256 hash, validate authority first) + `x-stratamatch-user-id` (identity, attributed after, `sl-{uuid}` → `sm-{uuid}`).
- **query not exempt**: `/api/v1/query` has been removed from `exempt_paths`; requires a token once auth is on.
- **tc credentials**: `tc_endpoints` reserves dual-token storage; responses carry zero url / zero token (red line, locked by tests).
- **Downstream LLM key**: configured at `llm.api_key` in `config.yaml`; prefer env-var injection, never hardcode into the repo.

---

## License

**Apache 2.0** · [LICENSE](LICENSE) · [GitHub](https://github.com/weihai-limh/strata-match)

Strategy assets are managed by the deployer.
