"""Experiment runner comparing dense, keyword, hybrid, and hybrid+rerank retrieval."""

import argparse
import json
import statistics
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete

from eval.dataset import EvalQuestion, load_dataset
from eval.metrics import (
    citation_correctness,
    groundedness_score,
    mrr,
    ndcg_at_k,
    percentile,
    precision_at_k,
    recall_at_k,
    token_overlap_f1,
)
from rag_platform.chunking.chunker import RecursiveChunker
from rag_platform.config import Settings
from rag_platform.db.models import Base, Document, IngestionJob, Tenant, User
from rag_platform.db.session import create_db_engine, create_session_factory
from rag_platform.document_loader.loader import DocumentLoader
from rag_platform.document_loader.validator import compute_content_hash, validate_upload
from rag_platform.embeddings.factory import create_embedding_provider
from rag_platform.generator.factory import create_llm_provider
from rag_platform.generator.service import GenerationService
from rag_platform.ingestion.pipeline import IngestionPipeline
from rag_platform.retriever.reranker import CrossEncoderReranker, LexicalOverlapReranker
from rag_platform.retriever.retriever import RetrievalMode, Retriever
from rag_platform.storage.local import LocalFileStorage
from rag_platform.vector_store.pgvector_store import PgVectorStore


def run_experiment(
    *,
    db_url: str,
    dataset_path: Path,
    sample_dir: Path,
    output_dir: Path,
    top_k: int = 3,
    min_recall: float = 0.70,
    min_abstention_accuracy: float = 0.80,
) -> dict:
    settings = Settings(database_url=db_url, embedding_provider="fake", llm_provider="fake")
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    session_factory = create_session_factory(engine)

    embedder = create_embedding_provider(settings)
    llm = create_llm_provider(settings)
    vector_store = PgVectorStore()
    reranker = (
        CrossEncoderReranker(settings.reranker_model)
        if settings.enable_reranker
        else LexicalOverlapReranker()
    )
    retriever = Retriever(
        embedding_provider=embedder,
        vector_store=vector_store,
        reranker=reranker,
        rrf_k=settings.rrf_k,
        similarity_threshold=settings.similarity_threshold,
    )
    gen_service = GenerationService(llm, max_context_chars=settings.llm_max_context_chars)

    questions = load_dataset(dataset_path)
    experiments: list[tuple[str, RetrievalMode, bool]] = [
        ("dense", "dense", False),
        ("keyword", "keyword", False),
        ("hybrid", "hybrid", False),
        ("hybrid+rerank", "hybrid", True),
    ]

    with tempfile.TemporaryDirectory() as tmpdir:
        storage = LocalFileStorage(Path(tmpdir))
        pipeline = IngestionPipeline(
            file_storage=storage,
            loader=DocumentLoader(),
            chunker=RecursiveChunker(
                chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
            ),
            embedding_provider=embedder,
            vector_store=vector_store,
            batch_size=settings.embedding_batch_size,
        )

        with session_factory() as db:
            db.execute(delete(Tenant).where(Tenant.name == "__eval_tenant__"))
            db.commit()

            tenant = Tenant(name="__eval_tenant__")
            db.add(tenant)
            db.flush()
            user = User(
                tenant_id=tenant.id,
                email="eval@local.test",
                password_hash="not-used-in-eval",
                role="admin",
            )
            db.add(user)
            db.flush()

            for pdf_path in sorted(sample_dir.glob("*.pdf")):
                raw = pdf_path.read_bytes()
                mime = validate_upload(
                    pdf_path.name, raw, max_size_bytes=settings.max_upload_size_bytes
                )
                doc = Document(
                    tenant_id=tenant.id,
                    owner_id=user.id,
                    filename=pdf_path.name,
                    mime_type=mime,
                    size_bytes=len(raw),
                    content_hash=compute_content_hash(raw),
                    storage_key="",
                    visibility="tenant",
                )
                db.add(doc)
                db.flush()
                key = f"{tenant.id}/{doc.id}/{pdf_path.name}"
                storage.save(key, raw)
                doc.storage_key = key
                job = IngestionJob(tenant_id=tenant.id, document_id=doc.id)
                db.add(job)
                db.commit()
                pipeline.run_job(db, job.id)

            summary_rows: list[dict] = []
            for label, mode, use_reranker in experiments:
                row = _evaluate_mode(
                    db=db,
                    retriever=retriever,
                    gen_service=gen_service,
                    questions=questions,
                    tenant_id=tenant.id,
                    user_id=user.id,
                    label=label,
                    mode=mode,
                    use_reranker=use_reranker,
                    top_k=top_k,
                )
                summary_rows.append(row)

            db.execute(delete(Tenant).where(Tenant.id == tenant.id))
            db.commit()

    engine.dispose()

    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "provider_note": "OFFLINE FAKE PROVIDERS (FakeEmbeddingProvider + FakeLLMProvider)",
        "config": {
            "dataset": str(dataset_path),
            "top_k": top_k,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "similarity_threshold": settings.similarity_threshold,
            "rrf_k": settings.rrf_k,
            "embedding_model": embedder.model_name,
            "llm_model": llm.model_name,
            "reranker": type(reranker).__name__,
        },
        "results": summary_rows,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output_dir / "latest.md").write_text(_render_markdown(report), encoding="utf-8")

    hybrid_row = next(r for r in summary_rows if r["experiment"] == "hybrid")
    if hybrid_row["recall_at_k"] < min_recall:
        raise SystemExit(
            f"REGRESSION: hybrid recall@{top_k}={hybrid_row['recall_at_k']:.3f} < {min_recall:.3f}"
        )
    if hybrid_row["abstention_accuracy"] < min_abstention_accuracy:
        raise SystemExit(
            f"REGRESSION: abstention_accuracy={hybrid_row['abstention_accuracy']:.3f} "
            f"< {min_abstention_accuracy:.3f}"
        )
    return report


def _evaluate_mode(
    *,
    db,
    retriever: Retriever,
    gen_service: GenerationService,
    questions: list[EvalQuestion],
    tenant_id: str,
    user_id: str,
    label: str,
    mode: RetrievalMode,
    use_reranker: bool,
    top_k: int,
) -> dict:
    recalls, precisions, mrrs, ndcgs = [], [], [], []
    cit_scores, ground_scores, ans_f1s = [], [], []
    abstention_correct = 0
    latencies_ms: list[float] = []
    costs: list[float] = []

    for q in questions:
        started = time.perf_counter()
        passages = retriever.retrieve(
            db,
            query=q.question,
            tenant_id=tenant_id,
            user_id=user_id,
            is_admin=True,
            mode=mode,
            top_k=top_k,
            use_reranker=use_reranker,
        )
        gen = gen_service.generate_answer(q.question, passages)
        latencies_ms.append((time.perf_counter() - started) * 1000.0)
        costs.append(gen.estimated_cost_usd)

        expected_abstain = not q.answerable
        if gen.abstained == expected_abstain:
            abstention_correct += 1

        if q.answerable:
            recalls.append(recall_at_k(passages, q.expected_evidence, top_k))
            precisions.append(precision_at_k(passages, q.expected_evidence, top_k))
            mrrs.append(mrr(passages, q.expected_evidence))
            ndcgs.append(ndcg_at_k(passages, q.expected_evidence, top_k))
            cit_scores.append(citation_correctness(gen.citations, passages, q.expected_evidence))
            ground_scores.append(groundedness_score(gen.answer, passages))
            ans_f1s.append(token_overlap_f1(gen.answer, q.reference_answer))

    return {
        "experiment": label,
        "recall_at_k": round(statistics.mean(recalls), 4),
        "precision_at_k": round(statistics.mean(precisions), 4),
        "mrr": round(statistics.mean(mrrs), 4),
        "ndcg_at_k": round(statistics.mean(ndcgs), 4),
        "citation_correctness": round(statistics.mean(cit_scores), 4),
        "groundedness": round(statistics.mean(ground_scores), 4),
        "answer_f1": round(statistics.mean(ans_f1s), 4),
        "abstention_accuracy": round(abstention_correct / len(questions), 4),
        "latency_p50_ms": round(percentile(latencies_ms, 50), 2),
        "latency_p95_ms": round(percentile(latencies_ms, 95), 2),
        "avg_cost_usd": round(statistics.mean(costs), 6),
    }


def _render_markdown(report: dict) -> str:
    cfg = report["config"]
    header = (
        "| Experiment | Recall@k | Precision@k | MRR | nDCG@k | Citation Acc | "
        "Groundedness | Answer F1 | Abstention Acc | p50 (ms) | p95 (ms) | Avg Cost ($) |"
    )
    lines = [
        "# Evaluation Results",
        "",
        f"- **Mode:** {report['provider_note']}",
        f"- **Generated:** {report['generated_at']}",
        f"- **Config:** top_k={cfg['top_k']}, chunk_size={cfg['chunk_size']}, "
        f"overlap={cfg['chunk_overlap']}, embedder={cfg['embedding_model']}, "
        f"llm={cfg['llm_model']}, reranker={cfg['reranker']}",
        "",
        header,
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in report["results"]:
        lines.append(
            f"| {r['experiment']} | {r['recall_at_k']:.3f} | {r['precision_at_k']:.3f} | "
            f"{r['mrr']:.3f} | {r['ndcg_at_k']:.3f} | {r['citation_correctness']:.3f} | "
            f"{r['groundedness']:.3f} | {r['answer_f1']:.3f} | {r['abstention_accuracy']:.3f} | "
            f"{r['latency_p50_ms']:.2f} | {r['latency_p95_ms']:.2f} | {r['avg_cost_usd']:.6f} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run RAG evaluation benchmark against Postgres+pgvector."
    )
    parser.add_argument(
        "--db-url",
        default="postgresql+psycopg://raguser:ragpass@localhost:5432/rag_platform_test",
    )
    parser.add_argument("--dataset", default="eval/datasets/sample_eval.json")
    parser.add_argument("--sample-dir", default="sample_data")
    parser.add_argument("--output-dir", default="eval/results")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--min-recall", type=float, default=0.70)
    parser.add_argument("--min-abstention-accuracy", type=float, default=0.80)
    args = parser.parse_args()

    report = run_experiment(
        db_url=args.db_url,
        dataset_path=Path(args.dataset),
        sample_dir=Path(args.sample_dir),
        output_dir=Path(args.output_dir),
        top_k=args.top_k,
        min_recall=args.min_recall,
        min_abstention_accuracy=args.min_abstention_accuracy,
    )
    print(_render_markdown(report))


if __name__ == "__main__":
    main()
