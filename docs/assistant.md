# Assistant (phase 6, optional)

> SIMULATED DATA. The assistant answers questions about a fictitious fleet.

The assistant is being built in steps (ROADMAP, phase 6 plan; ADR-0012). This page grows with it.

| Step | What exists |
| --- | --- |
| 6.3 | A client for any OpenAI-compatible chat endpoint (`backend/app/integrations/llm.py`), its settings, a fake model for tests, and `python -m app.cli check-llm` |
| 6.4 to 6.7 | Read-only tools, guardrails, the endpoint, the portal page and the executive summary (planned) |

## Rules it is built on

- The model never gets a database connection and never writes SQL. It can only ask for one of a fixed list of read-only tools; the backend runs the tool and gives back the result (D18).
- Numbers never come from the model: each answer carries citations built by the backend, and every number in the text is checked against the tool results (D19).
- With no `LLM_BASE_URL` the assistant is off. Tests and CI use `FakeLlm`, never a real model.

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
