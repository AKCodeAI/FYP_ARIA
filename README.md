# ARIA — AI-Powered Smart Research Assistant

ARIA searches scientific literature across **arXiv**, **Crossref**, and **OpenAlex**,
merges duplicate results into a single normalized record, and (optionally) summarizes
papers with an LLM. It ships with a FastAPI backend and a Streamlit frontend.

## Features

| Feature | Status |
|---|---|
| Multi-source paper search (arXiv, Crossref, OpenAlex) | ✅ Implemented |
| Deduplication + field-level merge across sources | ✅ Implemented |
| Bounded TTL result cache, retries, partial-failure handling | ✅ Implemented |
| Paper summarization via OpenAI | ✅ Implemented (`/papers/summarize`) |
| Streamlit search + summarize UI | ✅ Implemented |
| Paper comparison | 🚧 Roadmap |
| LangGraph agent workflow (`app/graph.py`, `app/state.py`, `app/agents/`) | 🚧 Roadmap |
| Model fine-tuning (`finetune/`) | 🚧 Roadmap |

> Only the **search + summarize** slice is functional today. The `graph.py`,
> `state.py`, `agents/`, and `finetune/` folders are placeholders for planned work.

## Tech stack

- **Backend:** Python 3.11, FastAPI, Pydantic, httpx
- **Frontend:** Streamlit
- **Tooling:** [uv](https://docs.astral.sh/uv/) for dependencies, pytest for tests

## Project layout

```
backend/
  app/
    main.py            # FastAPI app, routes, CORS, lifespan
    config.py          # env-driven settings
    schemas.py         # Paper / SearchResponse / SummaryResponse
    tools/             # one connector per source + orchestrator
      arxiv.py
      crossref.py
      openalex.py
      paper_search.py  # concurrent search, cache, partial failures
    services/
      dedupe.py        # deduplicate + merge results
      http.py          # shared pooled client + retries
    graph.py           # (roadmap) agent workflow
    state.py           # (roadmap) workflow state
    agents/            # (roadmap) agent nodes
  tests/               # parser, dedupe, orchestration, API tests
frontend/
  app.py               # Streamlit UI
  api.py               # backend HTTP client
  components/sidebar.py
finetune/              # (roadmap) fine-tuning experiments
src/aria/              # package metadata / console entry point
```

## Setup

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --extra frontend          # install backend + frontend deps (+ dev deps)
cp backend/.env.example backend/.env
# then edit backend/.env and fill in CONTACT_EMAIL / OPENAI_API_KEY
```

### Environment variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `CONTACT_EMAIL` | recommended | — | Contact address for API User-Agent headers |
| `OPENAI_API_KEY` | for summarize | — | Enables `/papers/summarize` |
| `OPENAI_MODEL` | no | `gpt-4o-mini` | Chat model for summaries |
| `ALLOWED_ORIGINS` | no | `localhost:8501,...` | CORS origins (comma-separated) |
| `SOURCE_TIMEOUT` | no | `15` | Per-source timeout (seconds) |
| `CACHE_TTL` | no | `3600` | Result cache TTL (seconds) |
| `CACHE_MAX` | no | `256` | Max cached queries |
| `MAX_PER_SOURCE` | no | `20` | Max results per source |

## Running

Start the backend (from the repo root):

```bash
uv run uvicorn app.main:app --app-dir backend --reload
# API docs: http://127.0.0.1:8000/docs
```

Start the frontend in a second terminal:

```bash
uv run streamlit run frontend/app.py
# UI: http://localhost:8501
```

If the backend is not on the default URL, set `ARIA_BACKEND_URL`.

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Welcome / status |
| `GET` | `/health` | Health check |
| `GET` | `/papers/search/all?query=...&per_source=5` | Search all sources |
| `POST` | `/papers/summarize?max_words=120` | Summarize a `Paper` body |

Example:

```bash
curl "http://127.0.0.1:8000/papers/search/all?query=large%20language%20models&per_source=5"
```

## Tests

```bash
uv run pytest backend/tests -q
```

## Notes

- `.env` is git-ignored. Never commit real secrets; use `.env.example` as a template.
- If a source is temporarily down, the other sources still return results and the
  failed source name appears in `failed_sources`.
