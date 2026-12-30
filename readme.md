# Architecture Diagram
![alt text](additional_resources/image.png)
```mermaid
flowchart LR
    U["Users"] --> FE["React + Vite Frontend"]
    FE --> API["FastAPI REST API"]
    IDE["IDE Agents"] --> MCP["MCP Server"] --> API

    API --> AUTH["JWT Auth & Access Control"]
    API --> STORE["File Storage (Local / S3)"]
    API --> JOB["Ingestion Jobs (In-Process / Celery + Redis)"]

    JOB --> ING["Validate, Load, Clean, Chunk, Embed"]
    ING --> DB[("PostgreSQL + pgvector")]

    API --> RET["Retriever: Dense, Keyword, Hybrid, Rerank"]
    DB -->|"Access-filtered passages"| RET
    RET --> GEN["Generator: Gemini / OpenAI + Citation Validation"]

    API -.-> OBS["JSON Logs, Prometheus, OpenTelemetry"]
```

# Document Intelligence Platform

A production-oriented Retrieval-Augmented Generation (RAG) platform built with FastAPI, PostgreSQL + pgvector and React. Users upload documents and ask questions in natural language. The system retrieves relevant passages, generates a grounded answer with verified citations, and abstains when the evidence is insufficient.

It is an upgrade of an earlier FAISS + Gemini prototype and keeps the same modular design.

**Guides:** [Learning Guide](docs/LEARNING_GUIDE.md) · [Architecture](docs/ARCHITECTURE.md) · [Design Decisions](docs/DECISIONS.md)

## 1. Environment Setup

**Requirements:**
- Python 3.11+ (tested on 3.13 and 3.15)
- Docker Desktop (for PostgreSQL + pgvector)
- Node.js 20.19+ or 22.12+

### Clone the repository

```bash
git clone <repository-url>
cd <repository-name>
```

### Create and activate a virtual environment

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source .venv/bin/activate
```

### Install dependencies

```bash
python -m pip install -e ".[dev,local-models]"
```

Leave out `local-models` if you only want to try the offline test providers.

### Configure environment variables

Copy `.env.example` to `.env` in the project root.

```powershell
copy .env.example .env
```

The defaults use offline test providers. For real retrieval and answers, update these values in `.env`:

```env
EMBEDDING_PROVIDER=sentence_transformers
EMBEDDING_MODEL=all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384

LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your_api_key
```

OpenAI is also supported. Set `LLM_PROVIDER=openai` with an OpenAI model and `OPENAI_API_KEY`. For OpenAI embeddings, set `EMBEDDING_PROVIDER=openai` and `EMBEDDING_MODEL=text-embedding-3-small`.

**Security notes:**
- Never commit `.env` files or API keys.
- Keep real keys out of `.env.example`, which is committed.
- Replace `JWT_SECRET_KEY` with a random value before sharing or deploying.
- Never commit virtual environments, `node_modules` or cache files.

### Start the database

```bash
docker compose -f deploy/docker-compose.yml up -d postgres
python -m alembic upgrade head
```

### Run the API

```bash
python -m uvicorn rag_platform.api.app:create_app --factory --reload
```

API documentation: http://127.0.0.1:8000/docs

### Run the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. Vite forwards `/api` requests to the backend.

### Optional services

```bash
# MCP server
python -m pip install -e ".[mcp]"
python -m rag_platform.mcp_server.server

# Streamlit UI (alternative client)
python -m pip install -e ".[ui]"
python -m streamlit run src/rag_platform/ui/streamlit_app.py
```

Run the full backend stack (API, Celery worker, PostgreSQL, Redis) with Docker Compose. This stack reads `.env.example`, so it uses the offline test providers by default.

```bash
docker compose -f deploy/docker-compose.yml up --build
```

## 2. Project Structure

```text
rag-platform/
├── .github/workflows/ci.yml
├── alembic/                    # Database migrations
├── deploy/                     # Dockerfile, Docker Compose, Prometheus, Terraform
├── docs/                       # Architecture, learning guide, decisions
├── eval/                       # Evaluation dataset, metrics and runner
├── frontend/
│   └── src/
│       ├── api/                # API client, types, session
│       ├── components/         # Upload, document list, chat, answer card
│       ├── hooks/              # Auth, documents and chat state
│       └── pages/              # Auth and workspace pages
├── sample_data/                # Sample documents
├── src/rag_platform/
│   ├── api/                    # FastAPI app, routes, schemas, middleware
│   ├── auth/                   # Password hashing, JWT, access checks
│   ├── chunking/               # Text cleaning and chunking
│   ├── core/                   # Interfaces, shared types, exceptions
│   ├── db/                     # SQLAlchemy models and sessions
│   ├── document_loader/        # Upload validation and text extraction
│   ├── embeddings/             # Embedding providers
│   ├── generator/              # Prompts, LLM providers, citation checks
│   ├── ingestion/              # Ingestion pipeline and background jobs
│   ├── mcp_server/             # MCP tools
│   ├── observability/          # Logging, metrics, tracing
│   ├── retriever/              # Retrieval strategies and reranking
│   ├── storage/                # Local and S3 file storage
│   ├── ui/                     # Streamlit client
│   ├── vector_store/           # pgvector and full-text search
│   └── config.py
├── tests/                      # Unit and integration tests
├── .env.example
├── .gitignore
├── Makefile
└── pyproject.toml
```

## 3. Implemented Modules

- **Document Loader:** Validates uploads and extracts text from PDF, DOCX, TXT and Markdown while keeping page numbers.
- **Chunking:** Cleans text and splits it into overlapping chunks with stable IDs.
- **Embeddings:** Generates embeddings in batches with Sentence Transformers, OpenAI or an offline test provider.
- **Ingestion:** Tracks job status, retries and errors, skips duplicate uploads and supports re-indexing. Runs in-process or through Celery + Redis.
- **Vector Store:** Stores vectors in PostgreSQL with pgvector and applies access filters inside the SQL query.
- **Retriever:** Supports dense, keyword and hybrid (Reciprocal Rank Fusion) search, metadata filters, a similarity threshold and optional cross-encoder reranking.
- **Generator:** Uses Gemini or OpenAI with grounded prompts, structured output, retries, citation validation and abstention.
- **Auth:** JWT login, bcrypt password hashing, tenants and private or shared documents.
- **Storage:** Keeps original files locally or in S3. Deleting a document removes the file, metadata, chunks and vectors.
- **API:** FastAPI endpoints for auth, documents, querying, health and metrics, with rate limiting and consistent errors.
- **Frontend:** React + Vite + TypeScript app for login, drag-and-drop uploads, document management and chat with cited sources.
- **MCP Server:** Exposes `search_documents` and `ask_documents` tools to IDE agents.
- **Observability:** JSON logs with request IDs, Prometheus metrics, query logs and optional OpenTelemetry and Opik tracing.
- **Evaluation:** Compares retrieval strategies using Recall@k, Precision@k, MRR, nDCG, citation accuracy, abstention accuracy and latency.

## 4. Testing and Evaluation

Create the test database once:

```bash
docker compose -f deploy/docker-compose.yml exec postgres psql -U raguser -d rag_platform -c "CREATE DATABASE rag_platform_test;"
docker compose -f deploy/docker-compose.yml exec postgres psql -U raguser -d rag_platform_test -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

```bash
python -m ruff check src eval tests
python -m pytest
python -m eval.runner
```

Tests and the evaluation runner use offline test providers, so they need no API key.

### Offline evaluation results

These results come from 12 sample questions (9 answerable, 3 unanswerable) using the offline test providers. They show that the evaluation pipeline works. They do not measure real model quality.

| Strategy | Recall@3 | MRR | nDCG@3 | Citation Accuracy | Abstention Accuracy |
|---|---:|---:|---:|---:|---:|
| Dense | 0.889 | 0.815 | 0.833 | 0.889 | 0.917 |
| Keyword | 0.333 | 0.333 | 0.333 | 0.333 | 0.500 |
| Hybrid (RRF) | 1.000 | 0.870 | 0.903 | 1.000 | 1.000 |
| Hybrid + lexical rerank | 0.889 | 0.815 | 0.833 | 0.889 | 0.917 |

## 5. Commit Convention

Use these commit message prefixes:

| Prefix | Purpose |
|---|---|
| `started:` | Project initialization |
| `module:` | Adding a new module |
| `update:` | Updating existing functionality |
| `fix:` | Bug fixes |
| `test:` | Adding or updating tests |
| `docs:` | Documentation changes |
| `feat:` | Adding a new feature |

Examples:

```text
module: add hybrid retrieval
feat: add React frontend
fix: handle unreachable API in frontend
test: add citation validation tests
docs: update README setup steps
```

## 6. Pending Tasks

- [x] PDF, DOCX, TXT and Markdown ingestion
- [x] Source attribution and metadata preservation
- [x] Similarity score threshold
- [x] Hybrid search
- [x] Re-ranking
- [x] Citation validation and abstention
- [x] Authentication and document access control
- [x] React web interface
- [x] Offline retrieval and answer evaluation
- [x] Dockerization
- [x] GitHub Actions CI
- [ ] Invite-only tenant membership and admin-assigned roles
- [ ] Evaluation with real embedding and LLM providers
- [ ] LLM-as-judge scoring for groundedness and answer correctness
- [ ] Timeout handling for the Gemini provider
- [ ] Conversation history
- [ ] Streaming responses
- [ ] Cloud deployment

## 7. Contribution Guidelines

**All contributors must follow this workflow.**

1. Do not directly modify or push changes to `main`.
2. Create a separate branch for every task.
3. Implement and test changes locally.
4. Commit and push changes to your branch.
5. Open a Pull Request (PR) targeting `main`.
6. Wait for review and approval.
7. Only reviewed and approved PRs may be merged into `main`.

### Branch Naming

```text
feature/conversation-history
feature/live-evaluation
feature/streaming-responses
fix/retriever-bug
```

**No direct commits or unreviewed merges to `main` are allowed.**

## 8. Important Notes

- Always work on a separate feature branch.
- Keep API keys and secrets out of version control.
- Update `pyproject.toml` or `frontend/package.json` whenever dependencies change.
- Add an Alembic migration whenever the database schema changes.
- Re-index existing documents after changing the embedding model.
- Run the tests and `npm run build` before opening a PR.
- Keep commits small and descriptive.
- Do not commit virtual environments, `node_modules`, build output or uploaded files.
- Ensure sample documents do not contain confidential information.
- Registration currently lets anyone join an existing tenant and choose the admin role. Fix this before deploying publicly.
