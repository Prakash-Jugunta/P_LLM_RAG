# Architecture & Request Flows

This platform is structured as a **modular monolith + optional background worker** mapped cleanly onto six subsystems. Every layer communicates through explicit Python \`Protocol\` interfaces (\`src/rag_platform/core/interfaces.py\`) and plain domain dataclasses (\`src/rag_platform/core/types.py\`).

## High-Level Topology

\`\`\`mermaid
flowchart LR
    Client["Client (REST / Streamlit / MCP)"] --> API["FastAPI Gateway<br/>src/rag_platform/api/"]
    API --> Auth["JWT Auth & Tenant ACL<br/>src/rag_platform/auth/"]
    API --> Obs["JSON Logs + Prometheus + OTel/Opik<br/>src/rag_platform/observability/"]

    subgraph Ingestion["Ingestion Subsystem"]
        Val["Validator (magic bytes, SHA-256)<br/>document_loader/validator.py"]
        Load["DocumentLoader (PyMuPDF, DOCX, TXT)<br/>document_loader/loader.py"]
        Chunk["RecursiveChunker + Cleaner<br/>chunking/chunker.py"]
        Embed["EmbeddingProvider (batch)<br/>embeddings/provider.py"]
        Val --> Load --> Chunk --> Embed
    end

    API -->|"POST /documents"| Val
    API -->|"Celery+Redis or in-process"| Dispatch["IngestionDispatcher<br/>ingestion/dispatcher.py"]
    Dispatch --> Ingestion

    API --> Files["FileStorage (Local / S3)<br/>storage/"]
    Embed --> PG[("PostgreSQL + pgvector<br/>chunks, tsvector, metadata, jobs")]

    subgraph Retrieval["Retrieval & Generation"]
        Ret["Retriever (Dense / FTS / RRF + Reranker)<br/>retriever/retriever.py"]
        Gen["GenerationService (Prompt + Citation Validator)<br/>generator/service.py"]
        Ret --> Gen
    end

    API -->|"POST /query"| Ret
    PG -->|"SQL-enforced Tenant & ACL filter"| Ret
\`\`\`

---

## Step-by-Step Request Flow 1: Document Upload & Ingestion

1. **HTTP Entry & Middleware** — \`src/rag_platform/api/middleware.py\` (\`RequestContextMiddleware\`) assigns an \`X-Request-ID\`, binds it to \`request_id_var\`, and starts latency timing.
2. **Authentication** — \`src/rag_platform/api/deps.py\` (\`get_current_user\`) verifies the \`Bearer\` JWT via \`auth/security.py\` and loads the active \`User\` (carrying \`tenant_id\` and \`role\`).
3. **Rate Limiting & Upload Validation** — \`src/rag_platform/api/routes/documents.py\` (\`upload_document\`) checks the per-user upload rate limit, then calls \`document_loader/validator.py\` (\`validate_upload\`) to verify file size, extension, leading magic bytes (\`%PDF-\`, \`PK\x03\x04\` + \`word/document.xml\`), and UTF-8 / null-byte safety.
4. **Idempotent Deduplication** — \`compute_content_hash\` hashes the raw bytes (SHA-256). If \`(tenant_id, content_hash)\` already exists in \`documents\`, the endpoint verifies read access and returns the existing document with \`deduplicated: true\`.
5. **Raw Storage & Job Creation** — Bytes are written via \`FileStorage.save()\` (\`storage/local.py\` or \`storage/s3.py\`). A \`Document\` row, an \`IngestionJob\` row (\`status="queued"\`), and an \`AuditLog\` row are committed in PostgreSQL.
6. **Dispatch** — \`ingestion/dispatcher.py\` (\`IngestionDispatcher.dispatch\`) either enqueues \`ingest_document_task.delay(job.id)\` on Celery+Redis (when \`REDIS_URL\` is set) or runs \`IngestionPipeline.run_job\` synchronously in-process for local dev and tests.
7. **Pipeline Execution** — \`ingestion/pipeline.py\` (\`IngestionPipeline.run_job\`):
   - Marks job \`running\` and document \`processing\`.
   - Loads bytes from \`FileStorage\`, parses pages with \`DocumentLoader.load_bytes\` (preserving page numbers and metadata).
   - Cleans and chunks with \`RecursiveChunker.chunk_document\`, generating deterministic IDs (\`{doc_id[:8]}_p{page}_c{idx}\`).
   - Calls \`EmbeddingProvider.embed_texts\` in configurable batches (\`EMBEDDING_BATCH_SIZE\`).
   - Atomically replaces chunks in \`PgVectorStore.upsert_chunks\`, populating both \`embedding\` (\`vector(384)\`) and \`search_vector\` (\`to_tsvector('english', text)\`).
   - Marks document \`indexed\` and job \`completed\` with \`duration_ms\` (or \`failed\` with \`error_message\` and incremented \`retries\`), updating Prometheus counters.

---

## Step-by-Step Request Flow 2: Natural-Language Query

1. **HTTP Entry & Auth** — Same middleware and \`get_current_user\` flow as above.
2. **Rate Limit & Request Validation** — \`src/rag_platform/api/routes/query.py\` (\`query_documents\`) validates \`QueryRequest\` (\`question\`, \`retrieval_mode\`, \`top_k\`, optional \`filename\`/\`document_ids\`) and checks the per-user query rate limit.
3. **ACL-Enforced Retrieval** — \`retriever/retriever.py\` (\`Retriever.retrieve\`) delegates to \`vector_store/pgvector_store.py\`:
   - \`_acl_filters\` adds \`WHERE chunks.tenant_id = :tid AND documents.status = 'indexed'\` plus \`(owner_id = :uid OR visibility = 'tenant')\` for non-admins **before** ranking.
   - **Dense mode**: cosine similarity via pgvector \`<=>\` operator, filtered by \`similarity_threshold\`.
   - **Keyword mode**: PostgreSQL \`websearch_to_tsquery\` + \`ts_rank_cd\` over the GIN-indexed \`tsvector\`.
   - **Hybrid mode**: runs dense + keyword, then merges rankings with Reciprocal Rank Fusion (\`fuse_rrf\`).
   - **Optional Reranking**: if \`use_reranker=True\`, \`Reranker.rerank\` reorders top candidates.
4. **Prompt Construction & Prompt-Injection Defense** — \`generator/prompts.py\` (\`build_user_prompt\`) packs retrieved passages within \`llm_max_context_chars\` inside \`<untrusted_document_context>\` delimiters, tagged with \`chunk_id\`, \`document_id\`, and \`page\`. Trusted rules live exclusively in \`SYSTEM_PROMPT\`.
5. **LLM Call & Structured Output** — \`generator/service.py\` (\`GenerationService.generate_answer\`) short-circuits to explicit abstention if zero passages were retrieved. Otherwise it calls the configured \`LLMProvider\` (OpenAI, Gemini, or Fake) with timeout and retry/backoff, and parses JSON.
6. **Programmatic Citation Validation** — \`generator/citations.py\` (\`validate_citations\`) checks every model-emitted \`chunk_id\` against the retrieved set, drops fabricated IDs into \`dropped_citation_ids\`, and authoritatively attaches \`document_id\` and \`page\` from DB metadata. If all citations were invalid or omitted, it forces \`abstained=True\`.
7. **Telemetry & Response** — Latency, token counts, cost, and abstention are recorded in Prometheus metrics and persisted to \`query_logs\`, and \`QueryResponse\` is returned with \`X-Request-ID\`.
