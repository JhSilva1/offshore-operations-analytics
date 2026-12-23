# Assistant (phase 6, optional)

> SIMULATED DATA. The assistant answers questions about a fictitious fleet.

The assistant is being built in steps (ROADMAP, phase 6 plan; ADR-0012). This page grows with it.

| Step | What exists |
| --- | --- |
| 6.3 | A client for any OpenAI-compatible chat endpoint (`backend/app/integrations/llm.py`), its settings, a fake model for tests, and `python -m app.cli check-llm` |
| 6.4 | Six read-only tools and the guardrails (`backend/app/modules/assistant/`) |
| 6.5 | `POST /api/v1/assistant/ask`, `GET /api/v1/assistant/status`, audit, rate limit, `python -m app.cli ask` |
| 6.6 | Portal page **Assistant** (`/assistant`, every signed-in user) |
| 6.7 | Executive summary on the dashboard (`POST /api/v1/assistant/summary`) |

## Rules it is built on

- The model never gets a database connection and never writes SQL. It can only ask for one of a fixed list of read-only tools; the backend runs the tool and gives back the result (D18).
- Numbers never come from the model: each answer carries citations built by the backend, and every number in the text is checked against the tool results (D19).
- With no `LLM_BASE_URL` the assistant is off. Tests and CI use `FakeLlm`, never a real model.

## How a question is answered

`POST /api/v1/assistant/ask` with `{"question": "..."}`, for any signed-in user:

1. The question check runs first. A request to change data or SQL gets a fixed refusal (`refused: true`); the model is never called.
2. The model gets a short system prompt (today's date, how periods work, "figures only from tools", "you can only read") and the tools of the user's role. For the original `qwen3` models, which think before answering, the prompt adds the `/no_think` switch; the instruct models need none.
3. When the model asks for tools, the backend runs each call (at most 3 a round, 3 rounds), each in its own read-only savepoint, and sends back the result or the refusal. After the last round the model gets no tools and must answer.
4. Every number in the final text is checked against the tool results and the question. If one does not match, or the model wrote figures without using any tool, the answer is replaced by a fixed template listing what the tools returned (`fallback: true`, `unsupported_numbers`).
5. The response carries the citations from the tools, the tools called (with refusals), the model and the time taken.
6. One `AI_QUERY` row goes to `audit_logs`: the user, the question, the tools called and the outcome (`answered`, `template`, `refused:...`, `model_error`). Never the answer or tool data.

`GET /api/v1/assistant/status` says whether the assistant is on, the model, and the tools of your role. The endpoint is limited to `ASSISTANT_RATE_LIMIT` questions per minute per client IP (default 10). It answers 503 when the assistant is off or the model cannot be reached, 502 when the model answers something unusable.

From the command line, the same path as the API (useful to check a model):

```powershell
docker compose exec backend python -m app.cli ask --email demo.viewer@ooad.example "Which vessel burned the most fuel from Dec 2025 to Nov 2026?"
```

## Portal page

**Assistant** in the menu, for every signed-in user. Type a question (Enter to ask) or click one of the seven sample questions. While the model works, the page shows the seconds elapsed. Each answer shows:

- the text, and a note when the question was refused before the model or when the template replaced the model's wording (with the numbers that came from no tool);
- **Sources**: each tool's citation, the period shown with its last day (the API's end is exclusive) or the "as of" date, and the source;
- **Tools called**: each call with its arguments, `ok` or why it was refused;
- the model and the seconds taken.

Answers stay on the page until you leave it; nothing is stored in the browser. When the assistant is off, the page says so, and write requests are still refused.

## Executive summary (dashboard)

On the dashboard, **Write a summary** under the KPI cards asks `POST /api/v1/assistant/summary` with the period and vessel shown (permission `dashboard:read`):

1. The backend runs `get_kpis` for that period: the same values as the cards, cost KPIs hidden from roles without `costs:read`.
2. Fixed sentences are always built from those values (the template).
3. If a model is configured, it gets only those values, no tools, and words two or three sentences. Its text is kept only when every number in it matches the KPIs (rounding allowed).
4. Otherwise, or if the model fails or is off, the template is returned. `source` says which (`model` or `template`) and `reason` says why.

The page says how the text was made: "Worded by <model>; every figure checked against the KPIs" or "Built from the KPIs with fixed sentences (<reason>)". Each summary is logged as an `AI_QUERY` with outcome `summary:model` or `summary:template`. The summary always answers, so the dashboard works the same with the assistant off.

In Docker, nginx forwards `/api/v1/assistant/` with a 600 s read timeout instead of its default 60 s, which a local model on a CPU exceeds (`frontend/nginx.conf`).

## Acceptance (phase 6 gate)

`python -m app.cli sample-questions --email <user>` asks the seven sample questions of the gate through the same path as the API and writes a Markdown report: each answer, its sources, the tools called, the time taken, a **reference** and whether it passed. The reference is what a right answer must contain, from the same tools run with the right period without the model (the vessel, the figure, every vessel over budget, every overdue equipment...). An answer passes when it cites a tool, is the model's own wording with every number checked, and contains every item of the reference (rounding and thousands separators allowed). The report of the owner's run with the local model is [assistant-acceptance.md](assistant-acceptance.md); the refusals (write requests, SQL, unknown tools, forbidden tools, writing tools) are proven by the tests in CI.

```powershell
docker compose exec backend python -m app.cli sample-questions --email demo.admin@ooad.example --output /tmp/assistant-acceptance.md
docker compose cp backend:/tmp/assistant-acceptance.md docs/assistant-acceptance.md
```

### What the first run taught

The first run (2026-12-23, `qwen3:4b-instruct`, without the reference check) marked 7 of 7 as passed, but reading it showed three problems the number check cannot see, because no figure was invented:

- question 3 named 8 of the 11 vessels over budget;
- question 6 chose its own 10-day window after the last reading and answered "no anomalies" (the default window has 16 flags);
- question 7 ended 2026 on December 31 instead of January 1, 2027.

Fixes: the reference check above; the cost tool returns the list and count of vessels over budget; the anomaly tool says when its window has no readings and gives the latest reading; the prompt tells the model to leave dates out for "now", "recent" or "last N days", to name every item with the count, and how "in 2026" ends.

## Tools

The model is told only about the tools the user's role may run, and can only ask for one of them by name. The backend checks the call and runs it.

| Tool | What it returns | Permission | Same numbers as |
| --- | --- | --- | --- |
| `get_kpis` | The eight KPIs for a period, fleet or one vessel; cost KPIs restricted for roles without `costs:read` | `dashboard:read` | Dashboard cards |
| `fuel_by_vessel` | Fuel burned by each vessel, most first, and fuel per operating hour | `fuel:read` | Dashboard vessel table |
| `cost_vs_budget` | Cost against budget by vessel, most over budget first, and the fleet total | `costs:read` | Dashboard vessel table, cost page |
| `overdue_orders` | Open orders past their due date today, for the fleet, a vessel or a piece of equipment (up to 50 listed) | `maintenance:read` | Maintenance list, "Overdue" filter |
| `equipment_anomalies` | Flags of the anomaly detection for one piece of equipment in a window | `equipment:read` | Equipment page |
| `list_vessels` | Code, name, type and status of every vessel | `vessels:read` | Fleet list |

Each result carries a citation built by the backend: the tool, the source, the period (or the date for "today" questions) and the vessel or equipment asked about. Periods follow the dashboard rules: `start` inclusive, `end` exclusive, default the last 12 complete months.

## Guardrails

Checked in code, before and after the model, never left to the prompt (`guardrails.py`, `tools.py`):

| Check | What happens |
| --- | --- |
| The question asks to change data ("delete order ...", "please close ...", "can you update ...") | Refused with a fixed answer before any model call |
| The question carries SQL (`SELECT ... FROM`, `DROP TABLE`, `; --`, `pg_` catalogs) | Refused with a fixed answer |
| Empty question, or over 500 characters | Refused |
| A tool name that is not on the list (`run_sql`, ...) | Refused; nothing runs |
| A tool the role may not use (a Viewer asking for costs) | Refused as forbidden |
| Unknown argument fields, free text where a code is expected, an end before the start | Refused by validation before the database is reached |
| A tool's code that tries to write | Stopped by the database: tools run in a `READ ONLY` transaction |
| A number in the answer that no tool result (or the question) supports | Reported; the endpoint answers from a fixed template instead (step 6.5) |

Rounding ("55.5%" for 55.53) and scale words ("14.5 million") are accepted; a number that matches nothing is not.

## Choose a model

| Option | Cost | Setting in `.env` |
| --- | --- | --- |
| Ollama on your computer (default) | Free; nothing leaves the machine | `LLM_BASE_URL=http://localhost:11434/v1` for the API run with uv, `http://host.docker.internal:11434/v1` for the API in Docker; `LLM_MODEL=qwen3:4b-instruct` |
| A hosted free tier (Groq, Gemini and others with an OpenAI-compatible endpoint) | Free with daily limits; the provider may keep the prompts | The provider's base URL, model name and `LLM_API_KEY` |

`qwen3:4b-instruct` (Qwen3-4B-Instruct-2507, 2.5 GB) is a small model that calls tools well and runs on a CPU with about 8 GB of free memory. It never "thinks" before answering. The original `qwen3:4b` was tried first and dropped: on a CPU its thinking used the whole reply budget and it answered nothing. On the owner's Ryzen 5 4600G (CPU only) a question takes about 85 s for two model calls (choose the tool, then write the answer), hence `LLM_TIMEOUT_SECONDS=300`; the timeout applies to each call, and `LLM_MAX_TOKENS=600` caps each reply. Free tiers change their limits and models often: check the provider's page before relying on one. No paid service is used without the owner's approval.

Install Ollama from <https://ollama.com/download>, then:

```powershell
ollama pull qwen3:4b-instruct
```

The Compose file maps `host.docker.internal` for the backend container, so the API in Docker reaches Ollama on the host. Ollama runs outside Docker: on Windows it is simpler, and it keeps the model download out of the project's volumes (a change from the `ai` Compose profile in the first plan).

## Check the connection

With the stack running and `LLM_BASE_URL=http://host.docker.internal:11434/v1` in `.env`, run the check inside the backend container, the same path the API will use:

```powershell
docker compose up -d --build
docker compose exec backend python -m app.cli check-llm
```

To check from the host instead (API run with uv), set `LLM_BASE_URL=http://localhost:11434/v1` and run `uv run python -m app.cli check-llm` from `backend/`.

It sends two small requests, a plain one and one that must call a dummy tool, and prints the time each took. It uses no database. It fails if the endpoint cannot be reached, answers something unreadable, or replies without calling the tool, which the assistant needs. The first request also loads the model into memory, so it is the slowest.
