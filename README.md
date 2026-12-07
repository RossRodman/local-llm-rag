# Local LLM RAG

> **Ask a folder of PDFs, with no internet.** Put PDFs in a folder and ask questions about them. A language model running on your own machine (Llama or Qwen, through Ollama) answers from the documents only, and every answer cites the file and page it came from. Nothing goes to a cloud API: the documents, the questions and the answers stay on the machine. `docker compose up` starts everything. **Folio**, a React web UI, is where you ask.

![Ollama](https://img.shields.io/badge/LLM-Ollama-000000?logo=ollama&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![Postgres](https://img.shields.io/badge/Postgres-17_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![MUI](https://img.shields.io/badge/Material_UI-9-007FFF?logo=mui&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)

## See it in action

Folio with the three [sample PDFs](#try-it-with-the-sample-pdfs) indexed (a company handbook, an apartment lease, a kettle manual) and `llama3.2:3b` answering, on a MacBook Air M3.

### 1. An answer, and the page it came from

![The Ask page: "Can the tenant keep a dog?" answered from the lease, with the cited passage below it](docs/screenshots/ask.png)

*Can the tenant keep a dog?* The answer streams in as the model writes it. The **1** after it is the citation: it links to the passage below, from the lease, which the search ranked first by meaning and second by keywords. **Pages 2–4** opens the PDF on that page. The five passages the model read but didn't cite are folded away. Under the answer: the model that wrote it, and how long the search, the first word and the whole answer took. The **Model** menu switches between the downloaded models.

### 2. When the documents don't say

![The Ask page: "What is the Wi-Fi password at the office?" answered with "I couldn't find this in the documents."](docs/screenshots/not-found.png)

*What is the Wi-Fi password at the office?* None of the documents say, so the model answers *"I couldn't find this in the documents."* instead of making one up, and the closest passages it was given are shown, to check for yourself.

### 3. The documents, and what the model reads

![The Documents page: three PDFs with their pages, passages, size and status](docs/screenshots/documents.png)

The Documents page lists every PDF in `./documents` with its pages, passages and status, and notices new, changed and deleted files on its own. A document's page shows its passages exactly as the model reads them, each with the pages it spans:

![A document's page: the lease and its four passages, with their pages](docs/screenshots/document.png)

### 4. The system at a glance

![The Overview: Postgres, Ollama and both models ready, and how a question is answered](docs/screenshots/overview.png)

The Overview checks every part every 10 seconds (Postgres with pgvector, Ollama, the chat and embedding models) and says what is missing, such as a model still downloading.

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

## Which model on which hardware

Measured with the [benchmark](#benchmark-your-machine): 19 questions about the sample PDFs, 16 that they answer and 3 that they don't, asked through the API exactly as Folio asks them ([every answer](benchmarks/2026-12-07-macbook-air-apple-m3-16-gb.md)).

**MacBook Air M3, 16 GB**, Ollama app (Apple GPU), 8,192-token context:

| Model | Download | In memory | Correct | Cites the page | Says when it can't answer | Speed | First word |
|---|---|---|---|---|---|---|---|
| **`llama3.2:3b`** (default) | 2.0 GB | 3.1 GB | **16/16** | **15/16** | **3/3** | 21 tokens/s | 9.3 s |
| **`qwen2.5:3b`** | 1.9 GB | 2.4 GB | **16/16** | 14/16 | **3/3** | 20 tokens/s | 8.1 s |
| `qwen2.5:1.5b` | 1.0 GB | 1.4 GB | 7/16 | 10/16 | 2/3 | 61 tokens/s | 3.6 s |
| `llama3.2:1b` | 1.3 GB | 1.7 GB | 5/16 | 9/16 | 2/3 | 42 tokens/s | 2.0 s |

The 3B models are the smallest that are right every time: they answer all 16, cite the page, say so when the documents don't answer, and never cite a passage they weren't given. The 1–1.5B models are two to three times faster but get most answers wrong, or invent citations (62 from `llama3.2:1b`). The search is not the problem: the passage with the answer was ranked first for all 16 questions. **First word** is mostly the model reading the prompt, about 2,000 tokens of passages; the first answer after a model loads takes 2 to 3.5 seconds longer. These numbers are on the slow side: the Mac was busy with other work during the run, with a 6 GB Docker VM beside it.

For other hardware, what fits. In memory: the measured numbers above, and for the larger models their download plus the context window, about 0.5–1.5 GB at 8,192 tokens:

| Hardware | Chat model | |
|---|---|---|
| 8 GB RAM, no GPU (an older laptop, a small server) | `llama3.2:3b` or `qwen2.5:3b`, with `CHAT_CONTEXT=4096` | Fits in about 3 GB. On a CPU, expect a few tokens per second and tens of seconds before the first word: usable, not quick. The smaller models are faster but often wrong |
| 16 GB Apple Silicon | `llama3.2:3b` or `qwen2.5:3b` (measured above); `qwen2.5:7b` or `llama3.1:8b` fit too (about 6 GB) | Run the [Ollama app](https://ollama.com/download), not the `ollama` container: Docker on a Mac has no access to the GPU |
| 32 GB+ Apple Silicon | `qwen2.5:7b`, `llama3.1:8b`, or `qwen2.5:14b` (about 11 GB) | |
| NVIDIA GPU, 6–8 GB | `llama3.2:3b` or `qwen2.5:3b`, all on the GPU; `qwen2.5:7b` fits 8 GB with `CHAT_CONTEXT=4096` | With [`docker-compose.gpu.yml`](docker-compose.gpu.yml) |
| NVIDIA GPU, 12 GB+ | `qwen2.5:7b` or `llama3.1:8b`; `qwen2.5:14b` from 16 GB | With [`docker-compose.gpu.yml`](docker-compose.gpu.yml) |

Ollama runs a model on the GPU when it fits there, and splits it between GPU and CPU when it doesn't. The benchmark reports which (`GPU`, `CPU`, or the share on the GPU).

### Benchmark your machine

With the stack running and the [sample PDFs](#try-it-with-the-sample-pdfs) indexed, on the machine itself (not in a container, so it can tell the hardware):

```bash
cp samples/*.pdf documents/
cd server
uv run python -m app.bench                                   # every downloaded chat model
uv run python -m app.bench --models llama3.2:3b,qwen2.5:7b   # or some of them
```

```text
MacBook Air, Apple M3, 16 GB: 19 questions

llama3.2:3b
  ✓  14.8 s  How many days of paid vacation do employees get per year?
  ✓   2.6 s  How many unused vacation days can I carry over to next year?
  ...
```

For each model, it unloads the others, asks every question in [samples/questions.toml](samples/questions.toml) through the API (the same search, prompt and settings as Folio) and scores each answer:

- **Correct**: it contains the expected facts (`"1,850|1850"` accepts either; a number must stand alone, so `25` doesn't match `250`), or, for the 3 questions the documents don't answer, it says so.
- **Cites the page**: one of its citations is the passage from the page that holds the answer.
- **Invented citations**: numbers that match none of the passages it was given.
- **Speed**, **first word**, the first answer (which loads the model), and the **memory** the loaded model takes and where it runs, from Ollama (`/api/ps`).

The results go to `benchmarks/<date>-<machine>.md`, a summary and then every answer, so a score can be checked against what the model actually wrote, and the same as JSON. `--machine "Desktop, RTX 4070 12 GB"` names the hardware when it can't be detected; `--api` and `--ollama` point it at another server.

The benchmark already changed the project twice:

- **The prompt.** `llama3.2:3b` answered all 16 questions right but cited the page in only 5: it read the citation rule in the system prompt, then the long passages, and forgot the rule. Repeating it after the question raised that to 15 of 16. The same reminder makes the 1B models worse, but they were unreliable here either way.
- **The answer length limit.** `llama3.2:1b` once repeated itself for 31,000 tokens, keeping the machine busy until it was stopped. Answers now stop at `ANSWER_TOKENS` (1,024 by default) and are marked as cut off.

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

### Try it with the sample PDFs

`samples/` has three short made-up documents of different kinds, so a question has to find the right file and page among them: a company handbook ([harbor-lane-employee-handbook.pdf](samples/harbor-lane-employee-handbook.pdf), 5 pages), an apartment lease ([lease-14b-alder-street.pdf](samples/lease-14b-alder-street.pdf), 4 pages) and a kettle manual ([brewline-k2-kettle-manual.pdf](samples/brewline-k2-kettle-manual.pdf), 4 pages). Every fact in them is invented, so a model can't answer from what it already knows.

```bash
cp samples/*.pdf documents/
```

Then ask, for example: *How much is the home office allowance?*, *Can the tenant keep a dog?*, *The kettle shows E3. What does it mean?*, or something they don't say, like *What is the Wi-Fi password at the office?* [samples/questions.toml](samples/questions.toml) has 19 such questions with where each answer is; the [benchmark](#benchmark-your-machine) scores the models with them. `python3 samples/make.py` writes the PDFs again.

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

Then it asks the question through nginx and prints the answer with the passages it cites. It passes when there is an answer, from passages it found, with no citation naming a passage it wasn't given, and, with `EXPECT`, containing that text. The same probes succeed against the usual stack, so a pass means the network is sealed, not that the probe is broken. CI runs the whole check on every push: it downloads `qwen2.5:3b` and `nomic-embed-text` online, copies in the [sample PDFs](#try-it-with-the-sample-pdfs), then runs the check sealed and asks how many vacation days employees get (`EXPECT="25"`). Run it on your own documents with `QUESTION="..." scripts/offline-check.sh`; go back to the usual stack with `docker compose up -d`.

### Models: Llama or Qwen

`CHAT_MODEL` answers by default; `EMBED_MODEL` embeds. Any [Ollama model](https://ollama.com/library) works; [Which model on which hardware](#which-model-on-which-hardware) has how they compare. Chat models to choose from:

| | Llama | Qwen |
|---|---|---|
| **Small** (fast, but often wrong here) | `llama3.2:1b` (1.3 GB) | `qwen2.5:1.5b` (1.0 GB) |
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
| `ANSWER_TOKENS` | `1024` | The longest answer, in tokens. A model that repeats itself is stopped there and the answer is marked as cut off |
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
| `uv run python -m app.bench` | Benchmark the chat models on this machine, see [Benchmark your machine](#benchmark-your-machine) |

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
    bench/            python -m app.bench: asks the sample questions with each model,
                      scores the answers, measures speed and memory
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
samples/                three made-up PDFs, the script that writes them, and
                        questions.toml: questions with where each answer is
benchmarks/             benchmark results: a summary, then every answer (and JSON)
docker-compose.yml      Postgres + pgvector, Ollama, the models download, the server, the UI
docker-compose.offline.yml   the sealed mode: an internal network, no route out
docker-compose.gpu.yml  Ollama on an NVIDIA GPU
docs/screenshots/       the screenshots in this README
```
