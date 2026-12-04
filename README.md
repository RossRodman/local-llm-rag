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
| **Server** | Python 3.13, FastAPI, Pydantic Settings, psycopg 3 (async pool, `COPY` for passages), httpx, pypdf |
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

The first `up` needs the internet once: the `models` service downloads the chat model and the embedding model (about 2.3 GB for the defaults), then exits. They are stored in the `ollama` volume, so they survive restarts and rebuilds, and a model that is already there is not checked again. Follow the download with `docker compose logs -f models`; Folio's Overview shows each model as missing until it is done.

After changing `CHAT_MODEL` or `EMBED_MODEL`, download the new one the same way:

```bash
docker compose run --rm models
```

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

### Adding documents

Copy PDFs into `documents/`, next to `docker-compose.yml`. Subfolders work too.

```bash
cp ~/Downloads/*.pdf documents/
```

The server checks the folder at startup and then every 30 seconds (**Scan now** on the Documents page checks right away):

- **New and changed files** are read page by page, split into passages of about 1,200 characters (each repeating the last ~200 characters of the one before, so nothing is cut in half) and embedded. A file's old passages are replaced in one transaction, so a search never sees half a file.
- **Unchanged files** are skipped without being opened: the size and modification time match. A file that was only touched (same SHA-256) is not indexed again either.
- **Deleted files** leave the index.
- **Files that can't be indexed** are listed with the reason: a scanned PDF without a text layer (OCR is not supported), a password, a damaged file. They are tried again when they change.
- **Changing the embedding model or the passage size** re-indexes every file, since the old vectors no longer compare.

The Documents page lists every file with its pages, passages and status, and shows the progress while indexing. Each document's page shows the exact passages the model reads, with links that open the PDF at that page.

To index from the terminal instead, and see what happened:

```bash
docker compose exec server python -m app.ingest
# 2 added, 0 updated, 0 unchanged, 0 removed, 1 failed
```

| API | |
|---|---|
| `GET /api/documents` | Every document, and what the indexer is doing (progress, last check) |
| `POST /api/documents/sync` | Check the folder now |
| `GET /api/documents/{id}` | One document, with its SHA-256 and how it was indexed |
| `GET /api/documents/{id}/passages?offset=0&limit=20` | Its passages, in order, with their pages |
| `GET /api/documents/{id}/file` | The PDF itself, shown in the browser (`#page=4` opens page 4) |

### Asking

Ask on the **Ask** page. The answer streams in as the model writes it, and each `[n]` in it is a link to the passage it came from: the file, the pages, the text, and a link that opens the PDF on that page.

What happens to a question:

1. **Search.** The question is embedded and two searches run in one SQL query: the closest passages by meaning (pgvector, cosine distance) and by keywords (Postgres full-text search, stemmed, any of the words). The two rankings are merged with [Reciprocal Rank Fusion](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf), so a passage both searches find comes first, and a name or number that embeddings blur is still found by its exact words. Each source shows where it ranked in each search.
2. **Answer.** The best 6 passages are numbered and given to the chat model, with instructions to answer from them only, cite each statement as `[n]`, and say *"I couldn't find this in the documents."* when they don't hold the answer.
3. **Check.** When the answer is complete, its citations are checked against the passages it was given. A number that matches none (a small model sometimes invents `[7]` out of 6) is struck through and flagged, never linked. An answer that cites nothing gets a warning. The passages it read but didn't cite are folded away.

From the terminal, the whole answer at once:

```bash
curl -s localhost:8000/api/ask -H 'Content-Type: application/json' \
  -d '{"question": "How many layers does the encoder have?", "stream": false}'
# For example:
# {"question": "How many layers does the encoder have?",
#  "answer": "The encoder is a stack of 6 identical layers [2].",
#  "model": "llama3.2:3b",
#  "sources": [{"n": 1, "path": "attention-is-all-you-need.pdf", "page_start": 2, "page_end": 2,
#               "text": "...", "vector_rank": 1, "keyword_rank": 2, "similarity": 0.74}, ...],
#  "citations": [2], "invalid_citations": [], "not_found": false,
#  "timings": {"retrieval_ms": 180, "first_token_ms": 2900, "total_ms": 4100,
#              "prompt_tokens": 1650, "answer_tokens": 15, "tokens_per_second": 21.4}}
```

Without `"stream": false`, the answer streams as newline-delimited JSON: a `sources` event, then `token` events as it is written, then `done` with the checked citations (or `error`). Stopping the request stops the model.

| API | |
|---|---|
| `POST /api/ask` | `{"question": "...", "stream": true, "model": null}`: the answer with its sources and citations |
| `GET /api/models` | The downloaded models: which chat, which embed, their size and quantization |

The model needs memory for its weights and for its context window: about 3 GB for `llama3.2:3b` with the default `CHAT_CONTEXT=8192`. If Ollama's process is killed while answering, the model ran out of memory: give Docker more memory, lower `CHAT_CONTEXT`, or pick a smaller model.

### Offline

Once the models are downloaded, nothing in the stack needs the internet: the documents, the index, the models and the UI (its fonts included) are all local, and nothing is sent anywhere. Unplug the cable and it keeps answering.

To make sure of it, run the stack **sealed**:

```bash
docker compose -f docker-compose.yml -f docker-compose.offline.yml up -d
```

Postgres, Ollama and the server are then on an [internal Docker network](https://docs.docker.com/reference/compose-file/networks/#internal): it has no gateway, so a DNS lookup or a connection to anything outside it fails. Only nginx is also on a second network, to publish Folio on `127.0.0.1:8080`, and it serves the built UI and passes `/api` to the server. In this mode the API is at http://localhost:8080/api (Postgres, Ollama and port 8000 are not published), and the `models` service doesn't start, since downloading needs the internet.

**The check**: `scripts/offline-check.sh` starts the sealed stack and proves it:

```text
No way out
  ✓ server: DNS lookups of internet names fail
  ✓ server: connections to internet addresses fail
  ✓ db: connections to internet addresses fail
  ✓ ollama: the model registry is unreachable
  ✓ browser: Folio's scripts, styles and fonts all come from nginx, nothing from another site

Models
  ✓ Postgres, Ollama and both models are ready, offline

Indexing ./documents
  ✓ 2 documents indexed

Asking: What is this document about?
  ...
```

Then it asks the question through nginx and prints the answer with the passages it cites. It passes when there is an answer, from passages it found, with no citation naming a passage it wasn't given, and, with `EXPECT`, containing that text. The same probes succeed against the usual stack, so a pass means the network is sealed, not that the probe is broken. CI runs the whole check on every push: it downloads `qwen2.5:0.5b` and `nomic-embed-text` online, makes a PDF, then runs the check sealed (`QUESTION="When is lunch served?" EXPECT="12:30"`). Run it on your own documents with `QUESTION="..." scripts/offline-check.sh`; go back to the usual stack with `docker compose up -d`.

### Models: Llama or Qwen

`CHAT_MODEL` answers by default; `EMBED_MODEL` embeds. Any [Ollama model](https://ollama.com/library) works. Chat models that do well here:

| | Llama | Qwen |
|---|---|---|
| **Small** | `llama3.2:1b` (1.3 GB) | `qwen2.5:1.5b` (1.0 GB) |
| **Default size** | `llama3.2:3b` (2.0 GB, the default) | `qwen2.5:3b` (1.9 GB) |
| **Larger** | `llama3.1:8b` (4.9 GB) | `qwen2.5:7b` (4.7 GB), `qwen2.5:14b` (9.0 GB) |

Qwen 2.5 is also strong in languages other than English. Any number of chat models can be downloaded side by side:

```bash
docker compose exec ollama ollama pull qwen2.5:7b
```

Then the **Model** menu on the Ask page picks which one answers, per question (it remembers the choice), and each answer says which model wrote it, so the same question can be compared across models. Through the API, pass `"model": "qwen2.5:7b"` to `/api/ask`; `GET /api/models` lists what is downloaded. The passages don't depend on the chat model, so switching needs no re-indexing; changing `EMBED_MODEL` does re-index everything.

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
| `CHAT_MODEL` | `llama3.2:3b` | The Ollama model that answers, unless a question picks another |
| `EMBED_MODEL` | `nomic-embed-text` | The Ollama model that embeds passages and questions |
| `DATABASE_URL` | `postgresql://rag:rag@localhost:55432/rag` | Postgres with pgvector (set for you in Docker) |
| `OLLAMA_URL` | `http://localhost:11434` | The Ollama server (set for you in Docker) |
| `DOCUMENTS_DIR` | `../documents` | The folder of PDFs (`./documents`, mounted read-only in Docker) |
| `WATCH_INTERVAL` | `30` | Seconds between checks of the folder; `0` checks only at startup and on **Scan now** |
| `CHUNK_SIZE`, `CHUNK_OVERLAP` | `1200`, `200` | Passage length and how much of the passage before it repeats, in characters |
| `ANSWER_PASSAGES` | `6` | Passages the chat model reads for each question |
| `CHAT_CONTEXT` | `8192` | The chat model's context window in tokens: the passages, the question and the answer must fit. More needs more memory |
| `CHAT_TEMPERATURE` | `0.1` | How freely the model words its answer; `0` gives the same answer every time |
| `LOG_LEVEL` | `info` | `debug`, `info`, `warning` or `error` |
| `WEB_PORT`, `SERVER_PORT` | `8080`, `8000` | Ports on the host, with Docker Compose |
| `DB_PORT`, `OLLAMA_PORT` | `55432`, `11434` | Postgres and Ollama on the host, bound to `127.0.0.1` only |

### Scripts

| In `server/` | |
|---|---|
| `make dev` | The server with reload |
| `make test` | Tests. The integration tests are skipped without a test database |
| `make test-db`, `make test-all` | Create the `rag_test` database in the Compose Postgres once; then run every test, the integration tests included. `TEST_DATABASE_URL` must name a database ending in `_test`, since the tests empty its tables |
| `make lint`, `make format` | Ruff |
| `make typecheck` | mypy, strict |
| `make check` | All of the above |
| `uv run python -m app.ingest` | Index the documents folder once |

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
    documents.py      documents and passages in Postgres
    retrieval.py      hybrid search: pgvector + full-text, fused by rank
    answers.py        the prompt, the streamed answer, the citation check
    ingest/
      pdf.py          text out of a PDF, page by page, cleaned up
      chunking.py     pages into passages that remember their pages
      embeddings.py   the prefixes some embedding models expect
      indexer.py      keeps the index in step with the folder; the watcher
      __main__.py     python -m app.ingest
    routes/           /health, /api/status, /api/documents, /api/ask, /api/models
  tests/
client/                 Folio, the web UI
  src/
    app/              theme, router, query client
    api/              typed fetch client; reads the streamed answer
    components/layout sidebar, header (server status, theme toggle), footer
    features/         pages: overview (system status, how it works), ask (streamed
                      answers with linked citations and sources), documents,
                      a document with its passages, not found
  nginx.conf          serves the build, proxies /api and /health to the server
scripts/
  offline-check.sh      proves the sealed stack has no way out, and still answers
docker-compose.yml      Postgres + pgvector, Ollama, the models download, the server, the UI
docker-compose.offline.yml   the sealed mode: an internal network, no route out
```
