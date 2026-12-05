"""Curated career knowledge base loader and semantic text chunker.

Only loads controlled, versioned Markdown/text files inside ``knowledge_dir``.
Never reads external URLs or arbitrary user-uploaded files.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Iterable

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

ALLOWED_KNOWLEDGE_SUFFIXES = frozenset({".md", ".txt"})
HEADERS_TO_SPLIT_ON = [
    ("#", "h1"),
    ("##", "section"),
    ("###", "subsection"),
]

DEFAULT_DOCUMENT_VERSION = "2.0"
DEFAULT_LAST_UPDATED = "2026-04-01"
DEFAULT_SOURCE_TYPE = "curated_guide"


def parse_frontmatter(raw_text: str) -> tuple[dict[str, str], str]:
    """Parse lightweight YAML-like ``---`` frontmatter without requiring PyYAML at runtime."""
    text = raw_text.lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text.strip()

    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return {}, text.strip()

    meta: dict[str, str] = {}
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        line = lines[idx]
        if line.strip() == "---":
            end_idx = idx
            break
        if ":" in line:
            key, value = line.split(":", 1)
            k = key.strip().lower()
            v = value.strip().strip('"').strip("'")
            if k:
                meta[k] = v

    if end_idx is None:
        return {}, text.strip()

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def _derive_source_id(rel_path: Path) -> str:
    stem = rel_path.with_suffix("").as_posix().replace("/", "-")
    return f"kb-{stem}"


def compute_text_hash(text: str) -> str:
    """Return a deterministic SHA-256 hex digest for text normalization checks."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def compute_corpus_hash(documents: Iterable[Document]) -> str:
    """Return a stable SHA-256 hash across loaded documents to detect stale indexes."""
    entries: list[str] = []
    for doc in documents:
        meta = doc.metadata or {}
        entries.append(
            "|".join([
                str(meta.get("source_id", "")),
                str(meta.get("source_path", "")),
                str(meta.get("document_version", DEFAULT_DOCUMENT_VERSION)),
                str(meta.get("content_hash") or compute_text_hash(doc.page_content)),
            ])
        )
    entries.sort()
    return hashlib.sha256("\n".join(entries).encode("utf-8")).hexdigest()


def make_chunk_excerpt(text: str, max_len: int = 220) -> str:
    """Create a concise plain-text excerpt from a Markdown chunk without truncating mid-word."""
    cleaned_lines: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        stripped = re.sub(r"^#{1,6}\s+", "", stripped)
        stripped = re.sub(r"^[-*+]\s+", "", stripped)
        stripped = re.sub(r"`([^`]+)`", r"\1", stripped)
        stripped = re.sub(r"\*\*([^*]+)\*\*", r"\1", stripped)
        if stripped:
            cleaned_lines.append(stripped)
    collapsed = re.sub(r"\s+", " ", " ".join(cleaned_lines)).strip()
    if len(collapsed) <= max_len:
        return collapsed
    cutoff = collapsed[: max_len - 3].rsplit(" ", 1)[0].strip()
    return f"{cutoff or collapsed[: max_len - 3]}..."


def load_knowledge_documents(knowledge_dir: Path) -> list[Document]:
    """Load curated career knowledge documents from ``knowledge_dir`` with normalized metadata."""
    root = Path(knowledge_dir).resolve()
    if not root.is_dir():
        return []

    documents: list[Document] = []
    for file_path in sorted(root.rglob("*")):
        if not file_path.is_file():
            continue
        if file_path.suffix.lower() not in ALLOWED_KNOWLEDGE_SUFFIXES:
            continue
        resolved_file = file_path.resolve()
        try:
            rel_path = resolved_file.relative_to(root)
        except ValueError:
            # Skip symlinks escaping knowledge_dir
            continue

        raw_text = resolved_file.read_text(encoding="utf-8")
        meta, body = parse_frontmatter(raw_text)
        if not body:
            continue

        default_category = rel_path.parts[0] if len(rel_path.parts) > 1 else "general"
        title = meta.get("title") or rel_path.stem.replace("_", " ").title()
        category = (meta.get("category") or default_category).strip().lower()
        topic = (meta.get("topic") or category).strip().lower()
        source_id = meta.get("source_id") or _derive_source_id(rel_path)

        documents.append(
            Document(
                page_content=body,
                metadata={
                    "title": title,
                    "category": category,
                    "topic": topic,
                    "source_id": source_id,
                    "source_path": rel_path.as_posix(),
                    "audience": meta.get("audience", "Students and early-career learners"),
                    "document_version": meta.get("document_version", DEFAULT_DOCUMENT_VERSION),
                    "last_updated": meta.get("last_updated", DEFAULT_LAST_UPDATED),
                    "source_type": meta.get("source_type", DEFAULT_SOURCE_TYPE),
                    "content_hash": compute_text_hash(body),
                },
            )
        )
    return documents


def split_knowledge_documents(
    documents: Iterable[Document],
    *,
    chunk_size: int = 750,
    chunk_overlap: int = 120,
) -> list[Document]:
    """Split curated documents cleanly by Markdown headings and bounded character chunks."""
    if chunk_size < 100:
        raise ValueError("chunk_size must be at least 100 characters.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size.")

    md_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=HEADERS_TO_SPLIT_ON,
        strip_headers=False,
    )
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[Document] = []
    seen_digests: set[str] = set()
    for doc in documents:
        base_meta = dict(doc.metadata)
        header_docs = md_splitter.split_text(doc.page_content) or [
            Document(page_content=doc.page_content, metadata={})
        ]
        for h_doc in header_docs:
            section = str(
                h_doc.metadata.get("subsection")
                or h_doc.metadata.get("section")
                or h_doc.metadata.get("h1")
                or ""
            ).strip()
            combined_meta = {**base_meta, "section": section}
            sub_chunks = char_splitter.split_documents(
                [Document(page_content=h_doc.page_content, metadata=combined_meta)]
            )
            for idx, chunk in enumerate(sub_chunks):
                cleaned = chunk.page_content.strip()
                if not cleaned:
                    continue
                normalized_digest = compute_text_hash(
                    re.sub(r"\s+", " ", cleaned).strip().lower()
                )
                if normalized_digest in seen_digests:
                    continue
                seen_digests.add(normalized_digest)
                chunk_index = len(chunks)
                chunks.append(
                    Document(
                        id=f"{base_meta.get('source_id', 'kb')}-{chunk_index}",
                        page_content=cleaned,
                        metadata={
                            **chunk.metadata,
                            "chunk_index": chunk_index,
                            "local_chunk_offset": idx,
                            "excerpt": make_chunk_excerpt(cleaned),
                        },
                    )
                )
    return chunks
