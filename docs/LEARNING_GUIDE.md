# Codebase Learning Guide & Interview Prep

This guide is designed for reading the entire codebase end-to-end and connecting each module to the core AI Engineering and Backend Engineering concepts tested in AI/LLM Engineer interviews.

## Suggested Reading Order

Start with the domain contracts, follow data from upload to storage, then trace a query back out:

1. **Contracts & Config (10 min)**
   - \`src/rag_platform/config.py\` — Typed environment settings via Pydantic Settings.
   - \`src/rag_platform/core/types.py\` — Plain dataclasses (\`LoadedDocument\`, \`ChunkData\`, \`RetrievedChunk\`, \`Citation\`, \`GenerationResult\`).
   - \`src/rag_platform/core/interfaces.py\` — \`Protocol\` boundaries (\`EmbeddingProvider\`, \`LLMProvider\`, \`Reranker\`, \`FileStorage\`).
   - \`src/rag_platform/core/exceptions.py\` — Domain exceptions mapped cleanly to HTTP status codes.
2. **Database & Security (15 min)**
   - \`src/rag_platform/db/models.py\` and \`alembic/versions/0001_initial_schema.py\` — Multi-tenant schema, \`pgvector\` HNSW index, GIN \`tsvector\` index, cascading deletes.
   - \`src/rag_platform/auth/security.py\` & \`auth/dependencies.py\` — bcrypt hashing, JWTs, tenant + document ACL checks.
3. **Ingestion Pipeline (15 min)**
   - \`src/rag_platform/document_loader/validator.py\` & \`loader.py\` — Magic-byte validation, SHA-256 hashing, PyMuPDF/DOCX/TXT extraction with page numbers.
   - \`src/rag_platform/chunking/cleaner.py\` & \`chunker.py\` — Structure-aware recursive chunking with overlap and deterministic chunk IDs.
   - \`src/rag_platform/embeddings/provider.py\` & \`factory.py\` — Swappable embedding providers (SentenceTransformers, OpenAI, offline Fake).
   - \`src/rag_platform/ingestion/pipeline.py\`, \`tasks.py\`, \`dispatcher.py\` — Idempotent pipeline, job state machine, Celery + in-process fallback.
4. **Retrieval & Generation (20 min)**
   - \`src/rag_platform/vector_store/pgvector_store.py\` — SQL-enforced ACL filtering, pgvector cosine search, Postgres FTS, and Reciprocal Rank Fusion (RRF).
   - \`src/rag_platform/retriever/retriever.py\` & \`reranker.py\` — Dense/keyword/hybrid orchestration and optional cross-encoder reranking.
   - \`src/rag_platform/generator/prompts.py\`, \`citations.py\`, \`providers.py\`, \`service.py\` — Prompt-injection delimiters, structured JSON output, programmatic citation validation, abstention, retries.
5. **API, Interfaces & Observability (15 min)**
   - \`src/rag_platform/api/deps.py\` & \`api/app.py\` — Explicit \`AppContainer\` dependency injection and lifespan shutdown.
   - \`src/rag_platform/api/routes/{auth,documents,query,health}.py\` — Thin route handlers.
   - \`src/rag_platform/observability/{logging,metrics,tracing}.py\` — JSON logs with \`request_id\`, Prometheus histograms/counters, optional OTel/Opik.
   - \`src/rag_platform/mcp_server/server.py\` & \`ui/streamlit_app.py\` — Thin clients built on top of the authenticated API.
6. **Evaluation & Tests (15 min)**
   - \`eval/metrics.py\` & \`eval/runner.py\` — Recall@k, Precision@k, MRR, nDCG@k, abstention accuracy, regression gate.
   - \`tests/unit/\` & \`tests/integration/\` — How every failure mode (cross-tenant leaks, fabricated citations, prompt injection, dedupe, deletion) is proven.

---

## Key RAG Concepts Demonstrated per Module

| Module | Core Concept |
|---|---|
| \`document_loader/validator.py\` | Defense-in-depth upload validation (magic bytes, null-byte check, size cap) & SHA-256 content-hash idempotency. |
| \`chunking/chunker.py\` | Why paragraph/sentence-aware chunking with overlap preserves semantic boundaries better than naive fixed word slices. |
| \`vector_store/pgvector_store.py\` | Pre-filtering ACLs in SQL before top-k search; combining dense semantic similarity with sparse BM25-like FTS via RRF. |
| \`retriever/reranker.py\` | Two-stage retrieval (bi-encoder recall -> cross-encoder precision) and why reranking is gated behind evaluation. |
| \`generator/prompts.py\` | Separating trusted instructions from untrusted retrieved text to mitigate indirect prompt injection. |
| \`generator/citations.py\` | Post-generation programmatic verification — never trusting the LLM not to hallucinate source IDs. |
| \`eval/runner.py\` | Measuring retrieval and generation separately, tracking abstention on unanswerable queries, and gating CI on regression thresholds. |

---

## Likely Interview Questions (Tied Directly to This Code)

1. **Q: Why did you move from FAISS to PostgreSQL + pgvector?**
   *A:* In-memory FAISS has no ACID transactions, no relational ACL joins, and loses state on restart. In \`vector_store/pgvector_store.py\`, storing chunks alongside \`documents\` in PostgreSQL lets us enforce \`tenant_id\`, \`owner_id\`, and \`visibility\` in the SQL \`WHERE\` clause *before* top-k ranking, run hybrid full-text search with \`tsvector\` in the same database, and cascade deletes atomically.

2. **Q: Why use Reciprocal Rank Fusion (RRF) instead of averaging cosine and keyword scores?**
   *A:* Cosine similarity is bounded in \`[-1, 1]\` while PostgreSQL \`ts_rank_cd\` is an unbounded positive float. Combining raw scores requires fragile normalization. \`PgVectorStore.fuse_rrf\` uses rank positions (\`1 / (60 + rank)\`), which is scale-invariant and needs no tuning.

3. **Q: How do you prevent an LLM from hallucinating citations or answering when it has no evidence?**
   *A:* Three layers in \`generator/\`: (1) \`GenerationService.generate_answer\` abstains immediately if retrieval returns zero chunks; (2) \`SYSTEM_PROMPT\` requires structured JSON with explicit \`abstained\` and \`citations\` fields; (3) \`validate_citations\` checks every \`chunk_id\` against the retrieved set, drops fabricated IDs, sources \`document_id\` and \`page\` authoritatively from DB metadata, and forces abstention if zero valid citations remain.

4. **Q: How does your system defend against indirect prompt injection hidden inside an uploaded PDF?**
   *A:* \`generator/prompts.py\` places rules strictly in the \`system\` role and wraps retrieved text in \`<untrusted_document_context>\` delimiters with explicit instructions to treat document contents as data only. In addition, ACL filtering happens in SQL before the LLM ever sees any text, so an injected prompt cannot cause the retriever to pull unauthorized tenant documents.

5. **Q: How do you evaluate whether a retrieval change actually improved the system?**
   *A:* \`eval/runner.py\` runs the same question set (including unanswerable questions) across \`dense\`, \`keyword\`, \`hybrid\`, and \`hybrid+rerank\`, computing Recall@k, Precision@k, MRR, nDCG@k, citation accuracy, groundedness, abstention accuracy, and p50/p95 latency, then fails CI if Recall@k or abstention accuracy drops below the regression threshold.
