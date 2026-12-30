# Engineering Decisions, Trade-offs & Operational Notes

## Key Architectural Decisions

### 1. Modular Monolith + Optional Worker (vs. Microservices)
- **Choice:** One Python package (\`rag_platform\`) deployed as an API process and an optional Celery worker sharing the same codebase and PostgreSQL database.
- **Why:** Keeps local development, debugging, and reading the codebase simple while still isolating slow ingestion work from API request threads when \`REDIS_URL\` is configured.
- **Trade-off:** Embedding/reranker scaling is coupled to worker replicas; if GPU-heavy local models are needed at high volume, extract the embedding/reranker behind an HTTP microservice implementing the same \`EmbeddingProvider\` / \`Reranker\` protocol.

### 2. PostgreSQL + pgvector + FTS (vs. Separate Vector DB + Search Engine)
- **Choice:** Single PostgreSQL 16/17 database with \`pgvector\` (HNSW cosine index) and native \`tsvector\` (GIN index).
- **Why:** Eliminates dual-write consistency bugs between metadata and vectors, makes cascading deletes atomic, and allows SQL-level tenant/ACL pre-filtering.
- **Trade-off:** At tens of millions of vectors, a dedicated vector engine (e.g., Qdrant, Milvus, or partitioned pgvector) may offer lower p99 latency and better memory efficiency.

### 3. In-Process Ingestion Fallback When Redis Is Absent
- **Choice:** \`IngestionDispatcher\` uses Celery+Redis when \`REDIS_URL\` is set, and runs \`IngestionPipeline.run_job\` synchronously otherwise.
- **Why:** Developers and CI can run the complete upload -> index -> query loop locally without needing a Redis broker, while production uses asynchronous Celery workers.

### 4. In-Memory Rate Limiter (Minimal Implementation)
- **Choice:** \`SlidingWindowRateLimiter\` in \`api/middleware.py\` uses an in-memory \`deque\` per user/endpoint.
- **Why:** Zero extra dependencies and trivial to read and test.
- **Limitation:** Not shared across multiple API replicas. For horizontal scaling behind a load balancer, replace with a Redis-backed sliding window or API Gateway throttling.

### 5. Lightweight Offline Providers vs. Heavy Optional Extras
- **Choice:** Core install excludes PyTorch/SentenceTransformers/RAGAS/Streamlit/MCP; those are declared as optional extras in \`pyproject.toml\`.
- **Why:** Keeps CI fast, Docker builds lean when using API-based embeddings/LLMs, and lets the full test suite and offline evaluation run deterministically with zero API cost.

---

## Cost Analysis Notes
- **Embeddings:** Batching (\`EMBEDDING_BATCH_SIZE=32\`) reduces HTTP round trips. Using \`text-embedding-3-small\` (~$0.02 / 1M tokens) makes indexing 1,000 average 5-page PDFs cost under $0.10.
- **LLM Generation:** \`LLM_MAX_CONTEXT_CHARS=12000\` (~3,000 tokens) caps worst-case prompt cost per query. With \`gpt-4o-mini\` or \`gemini-2.5-flash\` (~$0.15/1M input, ~$0.60/1M output), 1,000 queries cost roughly $0.50–$1.00.
- **Cost Tracking:** Every query logs \`prompt_tokens\`, \`completion_tokens\`, and \`estimated_cost_usd\` to \`query_logs\` and exposes \`rag_llm_cost_usd_total\` on \`/metrics\`.

## Known Limitations
1. **Scanned / Image-only PDFs:** PyMuPDF extracts embedded text only; OCR (e.g., Tesseract or Textract) is not included.
2. **DOCX Page Numbers:** \`python-docx\` does not compute layout pagination, so DOCX chunks report \`page_number=1\`.
3. **Evaluation with Fake Providers:** Offline evaluation numbers validate the pipeline, SQL retrieval, RRF fusion, citation verification, and abstention logic, but do not substitute for benchmarking with real semantic embeddings and an LLM judge (RAGAS/DeepEval) on domain data.
4. **Terraform Skeleton:** \`deploy/terraform/\` is a starting-point skeleton and omits VPC/subnets, ALB/TLS, and remote state configuration.

## Backup & Restore Notes
- **PostgreSQL:** Schedule daily \`pg_dump --format=custom rag_platform > backup.dump\` (or automated RDS snapshots with point-in-time recovery). Restore with \`pg_restore --clean --if-exists -d rag_platform backup.dump\`.
- **Raw Documents:** Local disk (\`data/uploads\`) should be backed up with rsync/snapshots; in production, enable S3 bucket versioning and server-side encryption (SSE-S3 / KMS).
- **Re-indexing:** Because raw documents are preserved in \`FileStorage\`, changing chunk size or switching embedding models only requires calling \`POST /documents/{id}/reindex\` (or running a batch re-index script) without re-uploading files.
