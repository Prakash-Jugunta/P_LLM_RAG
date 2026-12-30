"""Natural-language RAG query endpoint with retrieval, grounded generation, and telemetry."""

import time

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from rag_platform.api.deps import AppContainer, get_container, get_current_user, get_db
from rag_platform.api.schemas import (
    CitationResponse,
    QueryRequest,
    QueryResponse,
    RetrievedPassageResponse,
)
from rag_platform.db.models import QueryLog, User
from rag_platform.observability.metrics import (
    LLM_COST_USD_TOTAL,
    LLM_TOKENS_TOTAL,
    QUERY_LATENCY_SECONDS,
)
from rag_platform.observability.tracing import trace_span

router = APIRouter(prefix="/query", tags=["query"])


@router.post("", response_model=QueryResponse)
def query_documents(
    body: QueryRequest,
    request: Request,
    container: AppContainer = Depends(get_container),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QueryResponse:
    """Retrieve authorized passages, generate a cited answer, and log latency/cost telemetry."""
    container.rate_limiter.check(f"query:{user.id}", container.settings.query_rate_limit_per_minute)

    started = time.perf_counter()
    request_id = getattr(request.state, "request_id", "-")

    with trace_span("rag.retrieve", {"mode": body.retrieval_mode, "top_k": body.top_k}):
        passages = container.retriever.retrieve(
            db,
            query=body.question,
            tenant_id=user.tenant_id,
            user_id=user.id,
            is_admin=user.role == "admin",
            mode=body.retrieval_mode,
            top_k=body.top_k,
            similarity_threshold=body.similarity_threshold,
            use_reranker=body.use_reranker,
            document_ids=body.document_ids,
            filename=body.filename,
        )

    with trace_span("rag.generate", {"passage_count": len(passages)}):
        result = container.generation_service.generate_answer(body.question, passages)

    elapsed_s = time.perf_counter() - started
    latency_ms = round(elapsed_s * 1000.0, 2)

    QUERY_LATENCY_SECONDS.labels(retrieval_mode=body.retrieval_mode).observe(elapsed_s)
    LLM_TOKENS_TOTAL.labels(model=result.model, token_type="prompt").inc(result.prompt_tokens)
    LLM_TOKENS_TOTAL.labels(model=result.model, token_type="completion").inc(
        result.completion_tokens
    )
    if result.estimated_cost_usd > 0:
        LLM_COST_USD_TOTAL.labels(model=result.model).inc(result.estimated_cost_usd)

    db.add(
        QueryLog(
            tenant_id=user.tenant_id,
            user_id=user.id,
            request_id=request_id,
            query_text=body.question,
            retrieval_mode=body.retrieval_mode,
            retrieved_count=len(passages),
            abstained=result.abstained,
            latency_ms=latency_ms,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            estimated_cost_usd=result.estimated_cost_usd,
        )
    )
    db.commit()

    return QueryResponse(
        request_id=request_id,
        answer=result.answer,
        citations=[
            CitationResponse(chunk_id=c.chunk_id, document_id=c.document_id, page=c.page)
            for c in result.citations
        ],
        abstained=result.abstained,
        reason=result.reason,
        dropped_citation_ids=result.dropped_citation_ids,
        passages=[
            RetrievedPassageResponse(
                chunk_id=p.chunk_id,
                document_id=p.document_id,
                filename=p.filename,
                page_number=p.page_number,
                score=round(p.score, 4),
                retrieval_source=p.retrieval_source,
                excerpt=p.text[:300],
            )
            for p in passages
        ],
        model=result.model,
        prompt_tokens=result.prompt_tokens,
        completion_tokens=result.completion_tokens,
        estimated_cost_usd=result.estimated_cost_usd,
        latency_ms=latency_ms,
    )
