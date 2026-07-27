# AI-Powered Todo

A staged, production-minded implementation of the **AI-Powered Todo** intern build project.

- **Phase 1 — Plain Todo App:** a clean, layered CRUD application (REST API + React UI + PostgreSQL).
- **Phase 2 — RAG Over Your Todos:** "chat with your tasks" powered by embeddings + pgvector similarity search, with grounded answers that cite their source todos.

The stack: **FastAPI** (Python) · **PostgreSQL + pgvector** · **React + TypeScript (Vite)** · **Docker Compose**.

AI is split by capability, since no single provider does both well here:

- **Generation** (chat answers, `/ai/generate`) → **Groq** running **Llama** (`llama-3.1-8b-instant`).
- **Embeddings** (retrieval) → a **local** `sentence-transformers` model (`all-MiniLM-L6-v2`, 384-dim). No API key, runs offline.

> Groq has no embeddings endpoint, so retrieval uses a local model while Groq handles text generation.

---

## Architecture

```
ai_todo/
├── backend/                 # FastAPI application (layered)
│   ├── app/
│   │   ├── api/             # Routing / HTTP handlers (thin)
│   │   ├── services/        # Business logic
│   │   ├── repositories/    # Data access (SQLAlchemy)
│   │   ├── models/          # ORM models
│   │   ├── schemas/         # Pydantic request/response models
│   │   ├── core/            # Config, DB, logging, errors
│   │   └── main.py          # App factory + wiring
│   ├── alembic/             # Database migrations
│   └── tests/               # pytest suite
├── frontend/                # React + TypeScript (Vite)
│   └── src/
│       ├── api/             # Typed API client
│       ├── components/      # UI components (todos + chat)
│       ├── hooks/           # Data hooks
│       └── types/           # Shared TS types
└── docker-compose.yml       # db + backend + frontend, one command
```

The backend keeps **three layers cleanly separated**:

1. **API layer** (`app/api`) — parses/validates HTTP, calls a service, maps results to responses. No business logic, no SQL.
2. **Service layer** (`app/services`) — business rules, orchestration, RAG loop, embedding sync. No HTTP, no raw SQL details leaking out.
3. **Repository layer** (`app/repositories`) — all database access. No HTTP, no business rules.

Phase 2 layers onto this without disturbing Phase 1: embeddings are kept in sync by the `TodoService` calling the `EmbeddingService` on every write, and the `RagService` composes retrieval + generation.

---

## Quick start (Docker — recommended)

Prerequisites: Docker + Docker Compose.

```bash
# 1. Copy env template and add your Groq key (needed for generation)
cp .env.example .env
#   edit .env -> set GROQ_API_KEY=gsk_...   (get one at https://console.groq.com/keys)

# 2. Bring up database + backend + frontend
docker compose up --build
```

Then open:

- Frontend: <http://localhost:5173>
- API docs (OpenAPI/Swagger): <http://localhost:8000/docs>
- Health check: <http://localhost:8000/api/v1/health>

The database schema (including the `pgvector` extension) is applied automatically via Alembic on backend startup.

> **Phase 1 works with no API key**, and so does **retrieval** (embeddings are local). Only **generation** — the chat answer and `/ai/generate` — needs `GROQ_API_KEY`. Without it, todos still get embedded and similarity search works; generation returns a clean `503`.

---

## Running locally without Docker

### Database

You need PostgreSQL 16 with the `pgvector` extension available. The easiest path is the bundled db service:

```bash
docker compose up -d db
```

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt   # includes torch (CPU) + sentence-transformers
cp .env.example .env        # adjust DATABASE_URL / GROQ_API_KEY as needed
alembic upgrade head        # apply migrations
uvicorn app.main:app --reload --port 8000
```

> The first embedding call downloads the `all-MiniLM-L6-v2` model (~90 MB) once and caches it. In Docker this is baked into the image at build time. `pip install` on a laptop pulls the default PyPI torch wheel; to force the smaller CPU build use
> `pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1` first.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_BASE_URL defaults to http://localhost:8000
npm run dev                 # http://localhost:5173
```

---

## API

Base path: `/api/v1`

### Phase 1 — Todos

| Method | Path                | Purpose                                   |
|--------|---------------------|-------------------------------------------|
| GET    | `/api/v1/todos`     | List (`?status=&priority=&tag=&sort=&page=&page_size=`) |
| POST   | `/api/v1/todos`     | Create (**201**)                          |
| GET    | `/api/v1/todos/{id}`| Fetch one (**404** if missing)            |
| PATCH  | `/api/v1/todos/{id}`| Partial update                            |
| DELETE | `/api/v1/todos/{id}`| Delete (**204**)                          |

Validation errors return **422** with detail; missing resources return **404**. Input is validated server-side — the client is never trusted.

### Phase 2 — Chat (RAG)

```
POST /api/v1/chat
  body:    { "question": "What is overdue related to the client demo?" }
  returns: { "answer": "...", "sources": [ { "todo_id": "...", "title": "..." } ] }
```

The answer is grounded strictly in retrieved todos, and the `sources` array makes retrieval visible and debuggable. If nothing relevant is found (below the relevance threshold), the app says so instead of guessing.

### Generic AI generation

```
POST /api/v1/ai/generate
  body:    { "prompt": "Generate a productivity plan" }
  returns: { "response": "..." }
```

A plain prompt-in / text-out endpoint powered by Groq/Llama (no retrieval). Errors map cleanly: `503` if `GROQ_API_KEY` is unset/invalid, `429` on rate limits, `504` on timeout, `502` for other upstream failures.

---

## The RAG loop (Phase 2)

| Step      | Where                                             |
|-----------|---------------------------------------------------|
| Chunk     | `EmbeddingService.build_document()` turns a todo into text |
| Embed     | `EmbeddingService.embed()` → **local** sentence-transformers model |
| Store     | `TodoEmbedding` row in pgvector, keyed to the todo |
| Retrieve  | `TodoEmbeddingRepository.search()` cosine similarity |
| Augment   | `RagService._build_prompt()` injects context      |
| Generate  | `LlmService.complete()` → **Groq / Llama**, answers from context only |

Embeddings are kept **in sync automatically**: creating or editing a todo re-embeds it; deleting a todo cascades to its embedding row.

---

## Configuration

See [`.env.example`](.env.example). Key variables:

| Variable | Default | Purpose |
|----------|---------|---------|
| `DATABASE_URL` | postgres in compose | Async SQLAlchemy URL |
| `GROQ_API_KEY` | _(empty)_ | Enables generation (chat answers + `/ai/generate`) |
| `GROQ_MODEL` | `llama-3.1-8b-instant` | Groq/Llama generation model |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Local embedding model |
| `EMBEDDING_DIM` | `384` | Vector dimension (must match the model) |
| `RAG_TOP_K` | `5` | Todos retrieved per query |
| `RAG_RELEVANCE_THRESHOLD` | `0.25` | Min cosine similarity to include a source |

> Changing `EMBEDDING_MODEL` to one with a different dimension requires updating `EMBEDDING_DIM` to match and recreating the `todo_embeddings` table (the vector column is fixed-width).

---

## Phase gate checklist

**Phase 1**
- [x] All five endpoints work (verify via Swagger UI at `/docs`)
- [x] Data persists across restart (real PostgreSQL)
- [x] Clean layer separation (api / service / repository)
- [x] Server-side validation → 4xx, never 500
- [x] Frontend can create, list, edit, complete, delete
- [x] README explains how to run everything

**Phase 2**
- [x] Create/edit updates the stored embedding automatically (local model)
- [x] Chat retrieves by semantic similarity, not keyword match
- [x] Answers cite their source todos
- [x] Prompt constrains the model (Groq/Llama) to retrieved context (hallucination control)
- [x] Relevance threshold → "I don't have anything on that"
- [x] Generic `POST /ai/generate` (Groq) with rate-limit / timeout / upstream error handling
