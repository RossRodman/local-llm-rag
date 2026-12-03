# Local LLM RAG

> **Ask a folder of PDFs, with no internet.** Put PDFs in a folder and ask questions about them. A language model running on your own machine (Llama or Qwen, through Ollama) answers from the documents only, and every answer cites the file and page it came from. Nothing goes to a cloud API: the documents, the questions and the answers stay on the machine. `docker compose up` starts everything. **Folio**, a React web UI, is where you ask.

![Ollama](https://img.shields.io/badge/LLM-Ollama-000000?logo=ollama&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![Postgres](https://img.shields.io/badge/Postgres-17_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![MUI](https://img.shields.io/badge/Material_UI-9-007FFF?logo=mui&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)

## How it works

```mermaid
flowchart LR
    F([./documents<br/>your PDFs]) --> I[Ingest<br/>text per page → passages]
    I -- embed --> O1[Ollama<br/>embedding model]
    O1 --> DB[(Postgres + pgvector<br/>passages and vectors)]
    Q([Question in Folio]) --> S[API server<br/>FastAPI]
    S -- closest passages --> DB
    S -- question + passages --> O2[Ollama<br/>Llama / Qwen]
    O2 -- answer with citations --> S
    S --> A([Answer + sources:<br/>file, page, quote])
```

1. **Your folder.** PDFs go in `./documents`. New and changed files are picked up; unchanged ones are skipped.
2. **Read and split.** The text is read page by page and split into passages that remember their file and page.
3. **Embed.** A local embedding model (`nomic-embed-text` by default) turns each passage into a vector, stored in Postgres with pgvector.
4. **Retrieve.** A question finds the closest passages, by meaning (vectors) and by keywords (Postgres full-text search).
5. **Answer with sources.** The local LLM gets the question and those passages, answers from them only, and cites each one as `[1]`, `[2]`. The citations are checked against the passages it was given, and each one links to the file and page. If the documents don't hold the answer, it says so.
6. **Offline.** Models are downloaded once. After that the whole stack runs with the network cable unplugged.

## Tech stack

| | |
|---|---|
| **LLM** | Ollama: a chat model (Llama 3.2 3B by default, or Qwen) and an embedding model (`nomic-embed-text`) |
| **Server** | Python 3.13, FastAPI, Pydantic Settings, psycopg 3 (async pool), httpx |
| **Database** | Postgres 17 with pgvector; plain SQL migrations applied at startup |
| **Web UI** | React 19, TypeScript (strict), Vite, Material UI 9 (light and dark), TanStack Query, React Router |
| **Tests** | pytest, with the integration tests against a real Postgres + pgvector; Vitest and Testing Library for the UI |
| **Quality** | Ruff, mypy (strict), oxlint, Prettier, pre-commit, GitHub Actions |
| **Deploy** | Docker Compose: Postgres, Ollama, the server (uv-built image, non-root, health check) and the UI (nginx, proxies `/api` and `/health` to the server) |

## Quick start

Requires Docker with Compose.

```bash
cp .env.example .env          # optional: pick the models and ports
docker compose up -d --build
```

| | |
|---|---|
| **Folio** (web UI) | http://localhost:8080 |
| **API server** | http://localhost:8000 (interactive docs at `/docs`) |

The models are downloaded once, with internet. Folio's Overview shows what is missing and the command for it:

```bash
docker compose exec ollama ollama pull llama3.2:3b
docker compose exec ollama ollama pull nomic-embed-text
```

They are stored in the `ollama` volume, so they survive restarts and rebuilds.

Check that it is up:

```bash
curl localhost:8000/health
# {"status":"ok","uptime":3}

curl localhost:8000/api/status
# {"status":"ok",
#  "components":[{"name":"database","ok":true,"version":"PostgreSQL 17.12, pgvector 0.8.7","error":null},
#                {"name":"ollama","ok":true,"version":"Ollama 0.40.19","error":null}],
#  "models":[{"role":"chat","name":"llama3.2:3b","installed":true},
#            {"role":"embeddings","name":"nomic-embed-text","installed":true}]}
```

`/health` only says the server is up (Docker's health check uses it). `/api/status` checks each part: Postgres, the pgvector extension, Ollama, and whether both models are downloaded. It answers `"degraded"` while anything is missing.

### Without Docker

Requires [uv](https://docs.astral.sh/uv/) and Node 20.19+. Postgres and Ollama still run in Docker (or use your own Ollama, see below). In three terminals:

```bash
cp .env.example .env
docker compose up -d db ollama
cd server && make install && make dev       # http://localhost:8000
cd client && npm install && npm run dev     # http://localhost:5173
```

The Vite dev server proxies `/api` and `/health` to the API server, like nginx does in Docker.

On a Mac, Ollama in Docker runs on the CPU only. The [Ollama app](https://ollama.com/download) uses the Apple GPU and is several times faster: run it instead of the `ollama` container and keep `OLLAMA_URL=http://localhost:11434`.

### Settings

| Variable | Default | |
|---|---|---|
| `CHAT_MODEL` | `llama3.2:3b` | The Ollama model that answers |
| `EMBED_MODEL` | `nomic-embed-text` | The Ollama model that embeds passages and questions |
| `DATABASE_URL` | `postgresql://rag:rag@localhost:5433/rag` | Postgres with pgvector (set for you in Docker) |
| `OLLAMA_URL` | `http://localhost:11434` | The Ollama server (set for you in Docker) |
| `DOCUMENTS_DIR` | `../documents` | The folder of PDFs (`./documents`, mounted read-only in Docker) |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warning` or `error` |
| `WEB_PORT`, `SERVER_PORT` | `8080`, `8000` | Ports on the host, with Docker Compose |
| `DB_PORT`, `OLLAMA_PORT` | `5433`, `11434` | Postgres and Ollama on the host, bound to `127.0.0.1` only |

### Scripts

| In `server/` | |
|---|---|
| `make dev` | The server with reload |
| `make test` | Tests. The integration tests run when `TEST_DATABASE_URL` points to a Postgres with pgvector, e.g. `TEST_DATABASE_URL=postgresql://rag:rag@localhost:5433/rag make test` |
| `make lint`, `make format` | Ruff |
| `make typecheck` | mypy, strict |
| `make check` | All of the above |

| In `client/` | |
|---|---|
| `npm run dev` | The UI with hot reload |
| `npm test` | Tests |
| `npm run lint`, `npm run format` | oxlint, Prettier |
| `npm run typecheck`, `npm run build` | TypeScript |

Pre-commit runs the same checks before each commit: `pre-commit install`.

## Project structure

```
documents/              your PDFs (not committed)
server/                 the API server
  app/
    main.py           builds the FastAPI app; connects and migrates at startup
    config.py         settings from the environment and .env, validated
    db.py             Postgres connection pool
    migrations/       numbered SQL files and the runner that applies each once
    ollama.py         async client for the Ollama API
    status.py         checks Postgres, pgvector, Ollama and the models
    routes/           GET /health, GET /api/status
  tests/
client/                 Folio, the web UI
  src/
    app/              theme, router, query client
    api/              typed fetch client
    components/layout sidebar, header (server status, theme toggle), footer
    features/         pages: overview (system status, how it works), not found
  nginx.conf          serves the build, proxies /api and /health to the server
docker-compose.yml      Postgres + pgvector, Ollama, the server, the UI
```
