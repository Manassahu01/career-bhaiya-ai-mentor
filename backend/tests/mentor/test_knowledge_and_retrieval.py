"""Tests for curated knowledge loading, chunking, indexing, retrieval relevance, and edge cases."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from app.mentor.knowledge_loader import load_knowledge_documents, parse_frontmatter, split_knowledge_documents
from app.mentor.retriever import KnowledgeRetriever, LocalTfidfEmbeddings
from scripts.build_mentor_index import build_knowledge_index

BACKEND_DIR = Path(__file__).resolve().parents[2]
KNOWLEDGE_DIR = BACKEND_DIR / "knowledge"


def test_curated_knowledge_loads_and_chunks_with_metadata():
    docs = load_knowledge_documents(KNOWLEDGE_DIR)
    assert len(docs) >= 6
    source_ids = {d.metadata["source_id"] for d in docs}
    assert {
        "kb-career-data-roles",
        "kb-career-backgrounds",
        "kb-skills-roadmap",
        "kb-skills-projects",
        "kb-prep-resume-internships",
        "kb-prep-interviews",
    } <= source_ids

    chunks = split_knowledge_documents(docs, chunk_size=750, chunk_overlap=120)
    assert len(chunks) > len(docs)
    for chunk in chunks:
        assert len(chunk.page_content) <= 750
        assert chunk.metadata["title"]
        assert chunk.metadata["category"]
        assert chunk.metadata["source_id"]
        assert chunk.metadata["source_path"]


def test_parse_frontmatter_handles_present_and_missing_headers():
    meta, body = parse_frontmatter("---\ntitle: Demo Guide\ncategory: skills\nsource_id: kb-demo\n---\n\n# Heading\nBody")
    assert meta["title"] == "Demo Guide"
    assert meta["category"] == "skills"
    assert body.startswith("# Heading")

    empty_meta, plain = parse_frontmatter("# Plain Heading\nOnly markdown text")
    assert empty_meta == {}
    assert plain.startswith("# Plain Heading")


def test_build_index_and_reload_returns_relevant_sources(tmp_path):
    index_dir = tmp_path / "mentor_index"
    manifest = build_knowledge_index(
        KNOWLEDGE_DIR,
        index_dir,
        chunk_size=750,
        chunk_overlap=120,
        embedding_provider="local",
    )
    assert manifest["index_schema_version"] == 1
    assert manifest["document_count"] >= 6
    assert manifest["chunk_count"] >= manifest["document_count"]

    retriever = KnowledgeRetriever.from_index_dir(index_dir, top_k=4, min_score=0.08)
    assert retriever.available is True
    assert retriever.as_langchain_retriever() is not None

    sql_res = retriever.retrieve("How do I prepare SQL and Python for a Data Analyst interview?")
    assert sql_res.grounding_mode == "knowledge_grounded"
    assert sql_res.chunks
    assert any(s.source_id == "kb-skills-roadmap" for s in sql_res.sources)

    resume_res = retriever.retrieve("How should a fresher structure a one-page resume for internships?")
    assert resume_res.grounding_mode == "knowledge_grounded"
    assert any(s.source_id == "kb-prep-resume-internships" for s in resume_res.sources)

    bcom_res = retriever.retrieve("I am a BCom student wanting to transition into Business Analyst")
    assert bcom_res.grounding_mode == "knowledge_grounded"
    assert any(s.source_id == "kb-career-backgrounds" for s in bcom_res.sources)


def test_empty_retrieval_and_unavailable_index_degrade_gracefully(tmp_path):
    missing_retriever = KnowledgeRetriever.from_index_dir(tmp_path / "does_not_exist")
    assert missing_retriever.available is False
    missing_res = missing_retriever.retrieve("How do I prepare for SQL interviews?")
    assert missing_res.chunks == []
    assert missing_res.sources == []
    assert missing_res.grounding_mode == "general_guidance"

    corrupt_dir = tmp_path / "corrupt_index"
    corrupt_dir.mkdir()
    (corrupt_dir / "manifest.json").write_text("{bad json", encoding="utf-8")
    (corrupt_dir / "vectorstore.json").write_text("{}", encoding="utf-8")
    corrupt_retriever = KnowledgeRetriever.from_index_dir(corrupt_dir)
    assert corrupt_retriever.available is False

    in_mem = KnowledgeRetriever.from_documents(
        [
            Document(
                page_content="Focus on SQL joins, CTEs, and pandas data cleaning for Data Analyst roles.",
                metadata={
                    "title": "Data Roles Guide",
                    "category": "career_paths",
                    "source_id": "kb-test-data",
                    "source_path": "career_paths/test.md",
                },
            )
        ],
        min_score=0.08,
    )
    empty_res = in_mem.retrieve("qqqqzzzz unrelated gibberish token")
    assert empty_res.index_available is True
    assert empty_res.chunks == []
    assert empty_res.sources == []
    assert empty_res.grounding_mode == "general_guidance"


def test_local_tfidf_embeddings_produce_unit_vectors():
    emb = LocalTfidfEmbeddings.fit_texts(["sql python analyst", "resume internship project"])
    vecs = emb.embed_documents(["sql analyst", "unknown_term_only"])
    assert len(vecs) == 2
    assert sum(x * x for x in vecs[0]) > 0.99
    assert all(x == 0.0 for x in vecs[1])
