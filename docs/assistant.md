# Assistant (phase 6, optional)

> SIMULATED DATA. The assistant answers questions about a fictitious fleet.

The assistant is being built in steps (ROADMAP, phase 6 plan; ADR-0012). This page grows with it.

| Step | What exists |
| --- | --- |
| 6.3 | A client for any OpenAI-compatible chat endpoint (`backend/app/integrations/llm.py`), its settings, a fake model for tests, and `python -m app.cli check-llm` |
| 6.4 | Six read-only tools and the guardrails (`backend/app/modules/assistant/`) |
| 6.5 to 6.7 | The endpoint, the portal page and the executive summary (planned) |

## Rules it is built on

- The model never gets a database connection and never writes SQL. It can only ask for one of a fixed list of read-only tools; the backend runs the tool and gives back the result (D18).
- Numbers never come from the model: each answer carries citations built by the backend, and every number in the text is checked against the tool results (D19).
- With no `LLM_BASE_URL` the assistant is off. Tests and CI use `FakeLlm`, never a real model.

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
| Ollama on your computer (default) | Free; nothing leaves the machine | `LLM_BASE_URL=http://localhost:11434/v1` for the API run with uv, `http://host.docker.internal:11434/v1` for the API in Docker; `LLM_MODEL=qwen3:4b` |
| A hosted free tier (Groq, Gemini and others with an OpenAI-compatible endpoint) | Free with daily limits; the provider may keep the prompts | The provider's base URL, model name and `LLM_API_KEY` |

`qwen3:4b` is a small model that can call tools and runs on a CPU with about 8 GB of free memory. On a CPU an answer can take a minute or more, hence `LLM_TIMEOUT_SECONDS=120`. Free tiers change their limits and models often: check the provider's page before relying on one. No paid service is used without the owner's approval.

Install Ollama from <https://ollama.com/download>, then:

```powershell
ollama pull qwen3:4b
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
