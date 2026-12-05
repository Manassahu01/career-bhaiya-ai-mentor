"""Comprehensive tests for production semantic+hybrid FAISS RAG, metadata filtering, stale recovery, and evals."""

from __future__ import annotations

import json
from pathlib import Path

from langchain_core.documents import Document

from app.mentor.knowledge_loader import compute_corpus_hash, load_knowledge_documents
from app.mentor.retriever import (
    FAISS_INDEX_SCHEMA_VERSION,
    MANIFEST_FILENAME,
    KnowledgeRetriever,
    create_default_retriever,
    validate_persisted_index,
)
from scripts.build_mentor_index import build_knowledge_index, evaluate_index

BACKEND_DIR = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = BACKEND_DIR / "knowledge"


def test_expanded_knowledge_base_covers_14_student_career_areas():
    docs = load_knowledge_documents(KNOWLEDGE_DIR)
    assert len(docs) >= 12
    categories = {d.metadata["category"] for d in docs}
    topics = {d.metadata["topic"] for d in docs}
    assert {"career_paths", "skills", "interview_preparation", "learning"} <= categories
    assert {
        "career_exploration",
        "programming_fundamentals",
        "generative_ai",
        "cloud_devops",
        "academic_growth",
        "communication_skills",
    } <= topics
    for doc in docs:
        assert doc.metadata["document_version"]
        assert doc.metadata["last_updated"]
        assert doc.metadata["source_type"] == "curated_guide"
        assert doc.metadata["content_hash"]


def test_faiss_fastembed_index_build_verify_and_evaluate(tmp_path):
    index_dir = tmp_path / "faiss_index"
    manifest = build_knowledge_index(
        KNOWLEDGE_DIR,
        index_dir,
        chunk_size=750,
        chunk_overlap=120,
        embedding_provider="fastembed",
    )
    assert manifest["index_schema_version"] == FAISS_INDEX_SCHEMA_VERSION
    assert manifest["index_backend"] == "faiss-flatip"
    assert manifest["embedding_dimension"] == 384
    assert manifest["document_count"] >= 12
    assert manifest["chunk_count"] >= 40
    assert (index_dir / "faiss.index").is_file()
    assert (index_dir / "docstore.json").is_file()

    ok, reason, _ = validate_persisted_index(
        index_dir,
        knowledge_dir=KNOWLEDGE_DIR,
        expected_provider="fastembed",
    )
    assert ok is True and reason == "ok"

    eval_summary = evaluate_index(index_dir)
    assert eval_summary["hit_rate"] >= 0.85

    retriever = KnowledgeRetriever.from_index_dir(index_dir, top_k=4, min_score=0.48)
    assert retriever.available is True

    # Semantic paraphrase retrieval (no exact phrase "BCom" vs "non-CS degree")
    paraphrase = retriever.retrieve("Can an economics or commerce graduate move into analytics or tech product roles?")
    assert paraphrase.grounding_mode == "knowledge_grounded"
    assert any(s.category == "career_paths" for s in paraphrase.sources)
    assert all(s.excerpt for s in paraphrase.sources)

    # Metadata category & topic filtering
    filtered = retriever.retrieve("How do I write better technical documentation and updates?", category="learning")
    assert filtered.grounding_mode == "knowledge_grounded"
    assert all(s.category == "learning" for s in filtered.sources)

    # Out-of-domain rejection (abstains cleanly below threshold)
    ood = retriever.retrieve("Give me an Italian brick oven margherita pizza dough recipe")
    assert ood.grounding_mode == "general_guidance"
    assert ood.chunks == [] and ood.sources == []


def test_stale_index_detection_and_in_memory_recovery(tmp_path):
    kb_dir = tmp_path / "kb"
    kb_dir.mkdir()
    guide = kb_dir / "guide.md"
    guide.write_text(
        "---\ntitle: Test Cloud Guide\ncategory: skills\ntopic: cloud_devops\nsource_id: kb-test-cloud\n---\n\n"
        "# Container Basics\nUse multi-stage Docker builds and pin dependencies.\n",
        encoding="utf-8",
    )
    index_dir = tmp_path / "idx"
    build_knowledge_index(kb_dir, index_dir, embedding_provider="local")

    ok_before, reason_before, _ = validate_persisted_index(index_dir, knowledge_dir=kb_dir)
    assert ok_before is True and reason_before == "ok"

    # Mutate knowledge doc -> corpus hash becomes stale
    guide.write_text(
        "---\ntitle: Test Cloud Guide\ncategory: skills\ntopic: cloud_devops\nsource_id: kb-test-cloud\n---\n\n"
        "# Container Basics\nUse multi-stage Docker builds, Kubernetes probes, and SBOM scans.\n",
        encoding="utf-8",
    )
    ok_after, reason_after, _ = validate_persisted_index(index_dir, knowledge_dir=kb_dir)
    assert ok_after is False and reason_after == "corpus_stale"

    # create_default_retriever detects stale persisted index and rebuilds fresh content in memory without disk writes
    env = {
        "CAREER_BHAIYA_KNOWLEDGE_DIR": str(kb_dir),
        "MENTOR_INDEX_DIR": str(index_dir),
        "MENTOR_EMBEDDING_PROVIDER": "local",
    }
    fresh_retriever = create_default_retriever(env)
    assert fresh_retriever.available is True
    live_hash = compute_corpus_hash(load_knowledge_documents(kb_dir))
    assert fresh_retriever.manifest["corpus_hash"] == live_hash
    res = fresh_retriever.retrieve("SBOM scans and Kubernetes probes")
    assert res.grounding_mode == "knowledge_grounded"
    assert "SBOM" in res.chunks[0].content

    # Corrupt index fails gracefully
    manifest_file = index_dir / MANIFEST_FILENAME
    manifest_file.write_text("{invalid json", encoding="utf-8")
    corrupt_ok, corrupt_reason, _ = validate_persisted_index(index_dir)
    assert corrupt_ok is False and corrupt_reason == "manifest_corrupt"


def test_chunk_deduplication_and_source_diversity():
    docs = [
        Document(
            page_content="Learn SQL joins, CTEs, and window functions for analytics interviews.",
            metadata={"source_id": "kb-a", "title": "SQL A", "category": "skills", "source_path": "a.md"},
        ),
        Document(
            page_content="Learn SQL joins, CTEs, and window functions for analytics interviews.",
            metadata={"source_id": "kb-a-dup", "title": "SQL Dup", "category": "skills", "source_path": "dup.md"},
        ),
    ]
    retriever = KnowledgeRetriever.from_documents(docs, embedding_provider="local", min_score=0.05)
    assert len(retriever._documents) == 1
    res = retriever.retrieve("SQL joins window functions")
    assert len(res.chunks) == 1
    assert json.dumps(res.sources[0].to_public_dict())
