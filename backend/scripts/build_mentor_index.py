"""Build, verify, and evaluate the curated career knowledge base vector index for Career Bhaiya.

Usage (from repository root):
    python backend/scripts/build_mentor_index.py
    python backend/scripts/build_mentor_index.py --verify --evaluate
    python backend/scripts/build_mentor_index.py --knowledge-dir backend/knowledge --index-dir backend/artifacts/mentor_index
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

import faiss
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import (  # noqa: E402
    DEFAULT_FASTEMBED_MODEL,
    DEFAULT_LOCAL_EMBEDDING_MODEL,
    default_knowledge_dir,
    default_mentor_index_dir,
    resolve_chunk_settings,
    resolve_embedding_model,
    resolve_embedding_provider,
)
from app.mentor.knowledge_loader import (  # noqa: E402
    compute_corpus_hash,
    load_knowledge_documents,
    split_knowledge_documents,
)
from app.mentor.retriever import (  # noqa: E402
    DOCSTORE_FILENAME,
    FAISS_INDEX_FILENAME,
    FAISS_INDEX_SCHEMA_VERSION,
    LEGACY_INDEX_SCHEMA_VERSION,
    MANIFEST_FILENAME,
    VECTORIZER_FILENAME,
    VECTORSTORE_FILENAME,
    KnowledgeRetriever,
    LocalTfidfEmbeddings,
    _normalize_vectors,
    build_embeddings_provider,
    validate_persisted_index,
)

from app.core.config import read_merged_env  # noqa: E402
from app.mentor.pipeline import retrieval_query  # noqa: E402
from app.mentor.session_store import ChatTurn  # noqa: E402

DEFAULT_EVAL_QUERIES: tuple[tuple[str, str], ...] = (
    ("What distinguishes a data scientist from a machine learning engineer?", "kb-career-data-roles"),
    ("How do I prepare for technical and behavioural campus placement interviews?", "kb-prep-interviews"),
    ("What skills should I put on a machine learning roadmap?", "kb-skills-roadmap"),
    (retrieval_query("Explain the second milestone", [ChatTurn("user", "Build a generative AI RAG project with embeddings")]),
     "kb-skills-generative-ai"),
    ("How do I explore product management vs UI/UX design roles?", "kb-career-exploration-and-product"),
    ("How do I prepare SQL and Python for Data Analyst interviews?", "kb-skills-roadmap"),
    ("How should a BCom or BBA graduate break into software or analytics?", "kb-career-backgrounds"),
    ("How do I build an honest RAG pipeline with FAISS and evaluation?", "kb-skills-generative-ai"),
    ("How do I write clean unit tests and master Python data structures?", "kb-skills-programming-fundamentals"),
    ("What makes a multi-stage Docker build slim and production safe?", "kb-skills-cloud-devops"),
    ("How can I balance semester CGPA with project-based active recall?", "kb-learning-academic-strategies"),
    ("How do I structure a one-page fresher resume for internships?", "kb-prep-resume-internships"),
    ("How do I explain technical trade-offs calmly in interviews?", "kb-learning-communication-skills"),
)


def build_knowledge_index(
    knowledge_dir: Path,
    index_dir: Path,
    *,
    chunk_size: int = 750,
    chunk_overlap: int = 120,
    embedding_provider: str = "fastembed",
    embedding_model: str | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Load, chunk, embed, and persist the FAISS or legacy TF-IDF mentor index offline."""
    raw_docs = load_knowledge_documents(knowledge_dir)
    if not raw_docs:
        raise ValueError(f"No valid knowledge documents found in {knowledge_dir}")

    chunks = split_knowledge_documents(
        raw_docs,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    if not chunks:
        raise ValueError(f"Knowledge documents in {knowledge_dir} produced zero chunks")

    provider = (embedding_provider or "fastembed").strip().lower()
    resolved_model = embedding_model or (
        DEFAULT_LOCAL_EMBEDDING_MODEL
        if provider == "local"
        else (
            DEFAULT_FASTEMBED_MODEL
            if provider == "fastembed"
            else resolve_embedding_model(environ, provider=provider)
        )
    )

    target_dir = Path(index_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    corpus_hash = compute_corpus_hash(raw_docs)
    source_ids = sorted({str(d.metadata.get("source_id", "")) for d in raw_docs if d.metadata.get("source_id")})
    categories = sorted({str(d.metadata.get("category", "")) for d in raw_docs if d.metadata.get("category")})
    topics = sorted({str(d.metadata.get("topic", "")) for d in raw_docs if d.metadata.get("topic")})

    if provider == "local":
        texts_for_fit = [
            f"{doc.metadata.get('title', '')} {doc.metadata.get('section', '')} {doc.page_content}"
            for doc in chunks
        ]
        embeddings: Embeddings = LocalTfidfEmbeddings.fit_texts(
            texts_for_fit,
            model_name=resolved_model,
        )
        vector_store = InMemoryVectorStore(embedding=embeddings)
        vector_store.add_documents(chunks)
        vector_store.dump(str(target_dir / VECTORSTORE_FILENAME))
        (target_dir / VECTORIZER_FILENAME).write_text(
            json.dumps(embeddings.to_dict(), indent=2),
            encoding="utf-8",
        )
        for stale_file in (FAISS_INDEX_FILENAME, DOCSTORE_FILENAME):
            (target_dir / stale_file).unlink(missing_ok=True)
        schema_version = LEGACY_INDEX_SCHEMA_VERSION
        index_backend = "inmemory-tfidf"
        embedding_dim = len(embeddings.vocabulary)
    else:
        embeddings = build_embeddings_provider(
            provider=provider,
            model_name=resolved_model,
            environ=environ,
        )
        embed_texts = [
            f"{doc.metadata.get('title', '')} — {doc.metadata.get('section', '')}\n{doc.page_content}".strip()
            for doc in chunks
        ]
        vectors = _normalize_vectors(embeddings.embed_documents(embed_texts))
        embedding_dim = int(vectors.shape[1])
        faiss_index = faiss.IndexFlatIP(embedding_dim)
        faiss_index.add(vectors)
        faiss.write_index(faiss_index, str(target_dir / FAISS_INDEX_FILENAME))

        docstore_payload = [
            {
                "id": doc.id,
                "page_content": doc.page_content,
                "metadata": dict(doc.metadata),
            }
            for doc in chunks
        ]
        (target_dir / DOCSTORE_FILENAME).write_text(
            json.dumps(docstore_payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        for stale_file in (VECTORSTORE_FILENAME, VECTORIZER_FILENAME):
            (target_dir / stale_file).unlink(missing_ok=True)
        schema_version = FAISS_INDEX_SCHEMA_VERSION
        index_backend = "faiss-flatip"

    manifest = {
        "index_schema_version": schema_version,
        "index_backend": index_backend,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "embedding_provider": provider,
        "embedding_model": resolved_model,
        "embedding_dimension": embedding_dim,
        "document_count": len(raw_docs),
        "chunk_count": len(chunks),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "corpus_hash": corpus_hash,
        "source_ids": source_ids,
        "categories": categories,
        "topics": topics,
    }
    (target_dir / MANIFEST_FILENAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def evaluate_index(index_dir: Path, *, offline: bool = False) -> dict[str, Any]:
    """Run benchmark queries against the built index and summarize hit quality."""
    retriever = KnowledgeRetriever.from_index_dir(index_dir, top_k=4, environ={**read_merged_env(), "CAREER_BHAIYA_DEMO_MODE": "true"} if offline else None)
    hits = 0
    results: list[dict[str, Any]] = []
    for query, expected_source in DEFAULT_EVAL_QUERIES:
        res = retriever.retrieve(query)
        matched_ids = [src.source_id for src in res.sources]
        hit = expected_source in matched_ids
        if hit:
            hits += 1
        results.append({
            "query": query,
            "expected_source": expected_source,
            "hit": hit,
            "top_source": matched_ids[0] if matched_ids else None,
            "top_score": res.sources[0].score if res.sources else 0.0,
        })
    return {
        "backend": retriever.manifest.get("index_backend"),
        "total_queries": len(DEFAULT_EVAL_QUERIES),
        "hits": hits,
        "hit_rate": round(hits / max(1, len(DEFAULT_EVAL_QUERIES)), 4),
        "cases": results,
    }


def parse_args() -> argparse.Namespace:
    chunk_size, chunk_overlap = resolve_chunk_settings()
    provider = resolve_embedding_provider()
    model = resolve_embedding_model(provider=provider)
    parser = argparse.ArgumentParser(description="Build the Career Bhaiya AI Career Assistant FAISS RAG index.")
    parser.add_argument("--knowledge-dir", type=Path, default=default_knowledge_dir())
    parser.add_argument("--index-dir", type=Path, default=default_mentor_index_dir())
    parser.add_argument("--chunk-size", type=int, default=chunk_size)
    parser.add_argument("--chunk-overlap", type=int, default=chunk_overlap)
    parser.add_argument("--embedding-provider", type=str, default=provider, choices=["fastembed", "local", "google_genai"])
    parser.add_argument("--embedding-model", type=str, default=model)
    parser.add_argument("--check-only", action="store_true", help="Check existing files without building or writing embeddings.")
    parser.add_argument("--verify", action="store_true", help="Validate generated artifacts and live corpus hash.")
    parser.add_argument("--evaluate", action="store_true", help="Evaluate retrieval quality against benchmark queries.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manifest = {} if args.check_only else build_knowledge_index(
        args.knowledge_dir,
        args.index_dir,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        embedding_provider=args.embedding_provider,
        embedding_model=args.embedding_model,
    )
    output: dict[str, Any] = {"manifest": manifest}

    if args.verify or args.check_only:
        ok, reason, _ = validate_persisted_index(
            args.index_dir,
            knowledge_dir=args.knowledge_dir,
            expected_provider=args.embedding_provider,
            expected_model=args.embedding_model,
        )
        output["verification"] = {"ok": ok, "reason": reason}
        if not ok:
            print(json.dumps(output, indent=2))
            return 1

    if args.evaluate:
        output["evaluation"] = evaluate_index(args.index_dir, offline=args.check_only)
        if output["evaluation"]["backend"] == "bm25" or output["evaluation"]["hit_rate"] < 0.85:
            print(json.dumps(output, indent=2))
            return 1

    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
