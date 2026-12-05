"""Curated knowledge indexing and hybrid semantic+lexical retrieval using FastEmbed, FAISS, and LangChain.

Supports three embedding backends configured via ``MENTOR_EMBEDDING_PROVIDER``:
  * ``fastembed`` (default): Quantized local neural embeddings (``BAAI/bge-small-en-v1.5``,
    384-dim via ONNX Runtime) backed by persisted ``faiss.IndexFlatIP`` vectors.
  * ``local``: Deterministic offline TF-IDF embeddings (``local-tfidf-v1``) with JSON
    persistence, useful for isolated unit tests or air-gapped micro-corpora.
  * ``google_genai`` (optional): ``langchain_google_genai.GoogleGenerativeAIEmbeddings``.

At serving time, the retriever opens persisted index artifacts strictly read-only
and combines vector cosine similarity with BM25 lexical scoring, metadata filtering,
chunk deduplication, and bounded context budgets.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

import threading

import faiss
import numpy as np
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore, VectorStore, VectorStoreRetriever
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.core.config import (
    DEFAULT_FASTEMBED_MODEL,
    DEFAULT_LOCAL_EMBEDDING_MODEL,
    DEFAULT_RETRIEVAL_MIN_SCORE,
    DEFAULT_RETRIEVAL_TOP_K,
    demo_mode,
    resolve_api_key,
    resolve_chunk_settings,
    resolve_embedding_local_only,
    resolve_embedding_model,
    resolve_embedding_provider,
    resolve_fastembed_cache_dir,
    resolve_retrieval_min_score,
    resolve_retrieval_top_k,
)
from app.core.logging import get_logger
from app.mentor.knowledge_loader import (
    compute_corpus_hash,
    load_knowledge_documents,
    make_chunk_excerpt,
    split_knowledge_documents,
)

log = get_logger("placement.mentor.retriever")

LEGACY_INDEX_SCHEMA_VERSION = 1
FAISS_INDEX_SCHEMA_VERSION = 2
INDEX_SCHEMA_VERSION = FAISS_INDEX_SCHEMA_VERSION
FAISS_INDEX_FILENAME = "faiss.index"
DOCSTORE_FILENAME = "docstore.json"
VECTORSTORE_FILENAME = "vectorstore.json"
VECTORIZER_FILENAME = "vectorizer.json"
MANIFEST_FILENAME = "manifest.json"
DEFAULT_CONTEXT_CHAR_BUDGET = 2600
TOKEN_PATTERN = re.compile(r"[a-z0-9_+#.-]{2,}")

# Process-level lazy cache for ONNX FastEmbed sessions keyed by (model_name, cache_dir, local_only).
_FASTEMBED_INIT_LOCK = threading.Lock()
_FASTEMBED_MODEL_CACHE: dict[tuple[str, str, bool, int | None], Any] = {}

STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "can", "could", "did", "do", "does", "doing", "done", "each", "for", "from",
    "get", "had", "has", "have", "having", "he", "her", "here", "hers", "herself",
    "him", "himself", "his", "how", "if", "in", "into", "is", "it", "its", "itself",
    "just", "me", "more", "most", "my", "myself", "no", "nor", "not", "of", "on",
    "once", "only", "or", "other", "our", "ours", "out", "over", "own", "same",
    "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those",
    "through", "to", "too", "under", "until", "up", "very", "was", "we", "were",
    "what", "when", "where", "which", "while", "who", "whom", "why", "will", "with",
    "would", "you", "your", "yours", "yourself",
})


@dataclass(frozen=True)
class RetrievedSource:
    """Traceable curated source metadata returned with retrieval results."""

    source_id: str
    title: str
    category: str
    section: str
    source_path: str
    score: float
    topic: str = ""
    excerpt: str = ""
    document_version: str = "2.0"

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "title": self.title,
            "category": self.category,
            "topic": self.topic or self.category,
            "section": self.section,
            "source_path": self.source_path,
            "excerpt": self.excerpt,
            "document_version": self.document_version,
            "score": round(float(self.score), 4),
        }


@dataclass(frozen=True)
class RetrievedChunk:
    """One retrieved document chunk plus its fused relevance score."""

    content: str
    metadata: dict[str, Any]
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    """Outcome of a single hybrid retrieval pass."""

    chunks: list[RetrievedChunk] = field(default_factory=list)
    sources: list[RetrievedSource] = field(default_factory=list)
    index_available: bool = False
    grounding_mode: str = "general_guidance"
    retrieval_backend: str = "none"


def _tokenize_with_bigrams(text: str) -> list[str]:
    """Tokenize into normalized unigrams and bigrams cleanly for technical career queries."""
    cleaned = str(text or "").lower()
    raw_tokens = TOKEN_PATTERN.findall(cleaned)
    unigrams = [tok.strip(".-") for tok in raw_tokens if len(tok.strip(".-")) >= 2]
    filtered = [tok for tok in unigrams if tok not in STOPWORDS]
    bigrams = [f"{filtered[i]} {filtered[i + 1]}" for i in range(len(filtered) - 1)]
    return filtered + bigrams


def _normalize_vectors(vectors: list[list[float]] | np.ndarray) -> np.ndarray:
    """Convert embeddings into L2-normalized float32 arrays suitable for ``IndexFlatIP``."""
    arr = np.asarray(vectors, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.size == 0:
        return arr
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms > 1e-12, norms, 1.0)
    return (arr / norms).astype(np.float32)


class FastEmbedEmbeddings(Embeddings):
    """Quantized ONNX neural embeddings via ``fastembed`` implementing LangChain ``Embeddings``."""

    def __init__(
        self,
        model_name: str = DEFAULT_FASTEMBED_MODEL,
        *,
        cache_dir: Path | str | None = None,
        local_files_only: bool = False,
        threads: int | None = None,
    ):
        self.model_name = model_name or DEFAULT_FASTEMBED_MODEL
        self.cache_dir = str(cache_dir) if cache_dir else None
        self.local_files_only = bool(local_files_only)
        self.threads = threads

    def _get_client(self) -> Any:
        key = (self.model_name, self.cache_dir or "", self.local_files_only, self.threads)
        with _FASTEMBED_INIT_LOCK:
            client = _FASTEMBED_MODEL_CACHE.get(key)
            if client is None:
                from fastembed import TextEmbedding

                kwargs: dict[str, Any] = {"model_name": self.model_name}
                if self.threads is not None:
                    kwargs["threads"] = self.threads
                if self.cache_dir:
                    kwargs["cache_dir"] = self.cache_dir
                if self.local_files_only:
                    kwargs["local_files_only"] = True
                client = TextEmbedding(**kwargs)
                _FASTEMBED_MODEL_CACHE[key] = client
        return client

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._get_client()
        raw = [vec.tolist() if hasattr(vec, "tolist") else list(vec) for vec in client.embed(texts)]
        normalized = _normalize_vectors(raw)
        return normalized.tolist()

    def embed_query(self, text: str) -> list[float]:
        client = self._get_client()
        raw = [vec.tolist() if hasattr(vec, "tolist") else list(vec) for vec in client.query_embed(text)]
        if not raw:
            return []
        normalized = _normalize_vectors(raw[0])
        return normalized[0].tolist()


class LocalTfidfEmbeddings(Embeddings):
    """Deterministic L2-normalized sublinear TF-IDF embeddings implementing LangChain ``Embeddings``."""

    def __init__(
        self,
        vocabulary: dict[str, int] | None = None,
        idf: list[float] | None = None,
        model_name: str = DEFAULT_LOCAL_EMBEDDING_MODEL,
    ):
        self.vocabulary: dict[str, int] = dict(vocabulary or {})
        self.idf: list[float] = list(idf or [])
        self.model_name = model_name

    @classmethod
    def fit_texts(
        cls,
        texts: Iterable[str],
        *,
        max_features: int = 2048,
        model_name: str = DEFAULT_LOCAL_EMBEDDING_MODEL,
    ) -> LocalTfidfEmbeddings:
        doc_list = list(texts)
        n_docs = len(doc_list)
        if n_docs == 0:
            return cls(vocabulary={}, idf=[], model_name=model_name)

        df_counts: Counter[str] = Counter()
        total_counts: Counter[str] = Counter()
        for doc in doc_list:
            terms = _tokenize_with_bigrams(doc)
            total_counts.update(terms)
            for term in set(terms):
                df_counts[term] += 1

        ranked_terms = sorted(
            df_counts.keys(),
            key=lambda t: (-df_counts[t], -total_counts[t], t),
        )[:max_features]
        ranked_terms.sort()

        vocabulary = {term: idx for idx, term in enumerate(ranked_terms)}
        idf = [
            math.log((1.0 + n_docs) / (1.0 + df_counts[term])) + 1.0
            for term in ranked_terms
        ]
        return cls(vocabulary=vocabulary, idf=idf, model_name=model_name)

    def _vectorize(self, text: str) -> list[float]:
        dim = len(self.vocabulary)
        if dim == 0:
            return [0.0]

        counts = Counter(tok for tok in _tokenize_with_bigrams(text) if tok in self.vocabulary)
        vec = [0.0] * dim
        if not counts:
            return vec

        norm_sq = 0.0
        for term, tf in counts.items():
            idx = self.vocabulary[term]
            weight = (1.0 + math.log(tf)) * self.idf[idx]
            vec[idx] = weight
            norm_sq += weight * weight

        if norm_sq > 0.0:
            inv_norm = 1.0 / math.sqrt(norm_sq)
            vec = [val * inv_norm for val in vec]
        return vec

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vectorize(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vectorize(text)

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_name": self.model_name,
            "vocabulary": self.vocabulary,
            "idf": self.idf,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> LocalTfidfEmbeddings:
        return cls(
            vocabulary={str(k): int(v) for k, v in payload.get("vocabulary", {}).items()},
            idf=[float(x) for x in payload.get("idf", [])],
            model_name=str(payload.get("model_name") or DEFAULT_LOCAL_EMBEDDING_MODEL),
        )


def build_embeddings_provider(
    *,
    provider: str = "fastembed",
    model_name: str | None = None,
    vectorizer_payload: Mapping[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
) -> Embeddings:
    """Create the configured LangChain ``Embeddings`` implementation."""
    selected = (provider or "fastembed").strip().lower()
    if selected == "google_genai":
        api_key = resolve_api_key(environ)
        resolved_model = model_name or resolve_embedding_model(environ, provider="google_genai")
        return GoogleGenerativeAIEmbeddings(model=resolved_model, api_key=api_key)

    if selected == "fastembed":
        resolved_model = model_name or resolve_embedding_model(environ, provider="fastembed")
        cache_dir = resolve_fastembed_cache_dir(environ)
        local_only = resolve_embedding_local_only(environ)
        return FastEmbedEmbeddings(
            model_name=resolved_model,
            cache_dir=cache_dir,
            local_files_only=local_only or demo_mode(environ),
            threads=1 if demo_mode(environ) else None,
        )

    if vectorizer_payload is not None:
        return LocalTfidfEmbeddings.from_dict(vectorizer_payload)
    return LocalTfidfEmbeddings(model_name=model_name or DEFAULT_LOCAL_EMBEDDING_MODEL)


class _FaissVectorStoreAdapter(VectorStore):
    """Read-only LangChain ``VectorStore`` wrapper over a FAISS ``IndexFlatIP`` and doc list."""

    def __init__(
        self,
        index: faiss.Index,
        documents: list[Document],
        embedding: Embeddings,
    ):
        self._index = index
        self._documents = list(documents)
        self._embedding = embedding

    @property
    def embeddings(self) -> Embeddings:
        return self._embedding

    def add_texts(
        self,
        texts: Iterable[str],
        metadatas: list[dict[str, Any]] | None = None,
        *,
        ids: list[str] | None = None,
        **kwargs: Any,
    ) -> list[str]:
        raise NotImplementedError("Runtime FAISS store is read-only; rebuild via build_mentor_index.py.")

    @classmethod
    def from_texts(
        cls,
        texts: list[str],
        embedding: Embeddings,
        metadatas: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> _FaissVectorStoreAdapter:
        docs = [
            Document(
                page_content=text,
                metadata=dict(metadatas[idx]) if metadatas and idx < len(metadatas) else {},
            )
            for idx, text in enumerate(texts)
        ]
        vecs = _normalize_vectors(embedding.embed_documents(texts))
        dim = int(vecs.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(vecs)
        return cls(index=index, documents=docs, embedding=embedding)

    def similarity_search_with_score_by_vector(
        self,
        embedding: list[float],
        k: int = 4,
    ) -> list[tuple[Document, float]]:
        if not self._documents or self._index.ntotal <= 0:
            return []
        limit = min(max(1, int(k)), len(self._documents))
        q_vec = _normalize_vectors(embedding)
        scores, indices = self._index.search(q_vec, limit)
        results: list[tuple[Document, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if 0 <= int(idx) < len(self._documents):
                results.append((self._documents[int(idx)], float(score)))
        return results

    def similarity_search_with_score(
        self,
        query: str,
        k: int = 4,
        **kwargs: Any,
    ) -> list[tuple[Document, float]]:
        q_vec = self._embedding.embed_query(query)
        return self.similarity_search_with_score_by_vector(q_vec, k=k)

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        **kwargs: Any,
    ) -> list[Document]:
        return [doc for doc, _ in self.similarity_search_with_score(query, k=k, **kwargs)]


class _LexicalScorer:
    """Lightweight BM25-style lexical scorer over indexed chunks for hybrid fusion."""

    def __init__(self, documents: list[Document]):
        self._doc_tokens: list[Counter[str]] = []
        self._doc_lengths: list[int] = []
        df: Counter[str] = Counter()

        for doc in documents:
            meta = doc.metadata or {}
            boosted_text = " ".join([
                str(meta.get("title", "")),
                str(meta.get("title", "")),
                str(meta.get("section", "")),
                str(meta.get("topic", "")),
                doc.page_content,
            ])
            tokens = _tokenize_with_bigrams(boosted_text)
            counts = Counter(tokens)
            self._doc_tokens.append(counts)
            self._doc_lengths.append(max(1, len(tokens)))
            for tok in counts:
                df[tok] += 1

        n_docs = max(1, len(documents))
        self._avg_dl = sum(self._doc_lengths) / n_docs
        self._idf: dict[str, float] = {
            tok: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
            for tok, freq in df.items()
        }

    def score_indices(self, query: str, indices: Iterable[int]) -> dict[int, float]:
        q_tokens = _tokenize_with_bigrams(query)
        if not q_tokens or not self._doc_tokens:
            return {}

        k1 = 1.5
        b = 0.75
        raw_scores: dict[int, float] = {}
        max_theoretical = sum(self._idf.get(tok, 0.5) for tok in set(q_tokens))
        denom_scale = max(1.0, max_theoretical * 1.45)

        for idx in indices:
            if idx < 0 or idx >= len(self._doc_tokens):
                continue
            tf_map = self._doc_tokens[idx]
            dl = self._doc_lengths[idx]
            score = 0.0
            for tok in set(q_tokens):
                tf = tf_map.get(tok, 0)
                if tf <= 0:
                    continue
                idf = self._idf.get(tok, 0.25)
                num = tf * (k1 + 1.0)
                den = tf + k1 * (1.0 - b + b * (dl / max(1.0, self._avg_dl)))
                score += idf * (num / den)
            if score > 0.0:
                raw_scores[idx] = min(1.0, score / denom_scale)
        return raw_scores


def validate_persisted_index(
    index_dir: Path,
    knowledge_dir: Path | None = None,
    *,
    expected_provider: str | None = None,
    expected_model: str | None = None,
) -> tuple[bool, str, dict[str, Any]]:
    """Verify persisted index completeness, schema version, and optional live corpus hash."""
    base = Path(index_dir)
    manifest_path = base / MANIFEST_FILENAME
    if not base.is_dir() or not manifest_path.is_file():
        return False, "index_missing", {}

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return False, "manifest_corrupt", {}

    if not isinstance(manifest, dict):
        return False, "manifest_corrupt", {}
    schema_version = manifest.get("index_schema_version")
    provider = str(manifest.get("embedding_provider") or "").lower()
    model_name = str(manifest.get("embedding_model") or "")

    if schema_version == FAISS_INDEX_SCHEMA_VERSION:
        faiss_path = base / FAISS_INDEX_FILENAME
        docstore_path = base / DOCSTORE_FILENAME
        if not faiss_path.is_file() or not docstore_path.is_file():
            return False, "faiss_artifacts_missing", manifest
        try:
            docs_raw = json.loads(docstore_path.read_text(encoding="utf-8"))
            idx = faiss.read_index(str(faiss_path))
            if (not isinstance(idx, faiss.IndexFlatIP) or idx.d != manifest.get("embedding_dimension")
                    or (model_name == "BAAI/bge-small-en-v1.5" and idx.d != 384)):
                return False, "dimension_or_backend_mismatch", manifest
            if idx.ntotal != manifest.get("chunk_count") or not manifest.get("corpus_hash"):
                return False, "manifest_mismatch", manifest
            if not isinstance(docs_raw, list) or idx.ntotal != len(docs_raw) or idx.ntotal <= 0:
                return False, "faiss_docstore_mismatch", manifest
        except Exception:
            return False, "faiss_corrupt", manifest
    elif schema_version == LEGACY_INDEX_SCHEMA_VERSION:
        store_path = base / VECTORSTORE_FILENAME
        if not store_path.is_file():
            return False, "legacy_vectorstore_missing", manifest
        if provider == "local" and not (base / VECTORIZER_FILENAME).is_file():
            return False, "vectorizer_missing", manifest
    else:
        return False, "index_schema_unsupported", manifest

    if expected_provider and provider != expected_provider.lower():
        return False, "provider_mismatch", manifest
    if expected_model and model_name != expected_model:
        return False, "model_mismatch", manifest

    if knowledge_dir is not None and Path(knowledge_dir).is_dir() and manifest.get("corpus_hash"):
        live_docs = load_knowledge_documents(Path(knowledge_dir))
        live_hash = compute_corpus_hash(live_docs)
        if live_hash != manifest.get("corpus_hash"):
            return False, "corpus_stale", manifest
        if schema_version == FAISS_INDEX_SCHEMA_VERSION:
            try:
                chunks = split_knowledge_documents(live_docs, chunk_size=manifest["chunk_size"], chunk_overlap=manifest["chunk_overlap"])
                expected = [{"id": doc.id, "page_content": doc.page_content, "metadata": doc.metadata} for doc in chunks]
                if expected != docs_raw or manifest.get("document_count") != len(live_docs):
                    return False, "content_mismatch", manifest
            except (TypeError, KeyError, ValueError):
                return False, "manifest_corrupt", manifest

    return True, "ok", manifest


class KnowledgeRetriever:
    """Read-only hybrid retriever combining vector similarity and BM25 lexical scoring."""

    def __init__(
        self,
        vector_store: VectorStore | None,
        *,
        documents: list[Document] | None = None,
        manifest: Mapping[str, Any] | None = None,
        top_k: int = DEFAULT_RETRIEVAL_TOP_K,
        min_score: float = DEFAULT_RETRIEVAL_MIN_SCORE,
        status_note: str = "",
        context_char_budget: int = DEFAULT_CONTEXT_CHAR_BUDGET,
    ):
        self._vector_store = vector_store
        self._documents = list(documents or [])
        if not self._documents and isinstance(vector_store, InMemoryVectorStore):
            self._documents = [
                Document(
                    id=item.get("id"),
                    page_content=str(item.get("text", "")),
                    metadata=dict(item.get("metadata") or {}),
                )
                for item in vector_store.store.values()
            ]
        self._document_indices = {(str(doc.id or ""), doc.page_content): i for i, doc in enumerate(self._documents)}
        self._lexical = _LexicalScorer(self._documents) if self._documents else None
        self.manifest = dict(manifest or {})
        self.top_k = max(0, int(top_k))
        self.min_score = float(min_score)
        self.status_note = status_note
        self.context_char_budget = max(400, int(context_char_budget))

    @property
    def available(self) -> bool:
        return self._lexical is not None

    def source_chunk_counts(self) -> dict[str, int]:
        """Return indexed chunk counts keyed by ``source_id``."""
        counts: dict[str, int] = {}
        for doc in self._documents:
            sid = str((doc.metadata or {}).get("source_id") or "")
            if sid:
                counts[sid] = counts.get(sid, 0) + 1
        return counts

    def available_filters(self) -> dict[str, list[str]]:
        """Return available categories and topics for diagnostic or client filtering."""
        categories = sorted({str((d.metadata or {}).get("category") or "") for d in self._documents} - {""})
        topics = sorted({str((d.metadata or {}).get("topic") or "") for d in self._documents} - {""})
        return {"categories": categories, "topics": topics}

    @classmethod
    def empty(cls, reason: str = "index_unavailable") -> KnowledgeRetriever:
        return cls(vector_store=None, documents=[], manifest={}, status_note=reason)

    @classmethod
    def from_documents(
        cls,
        documents: Iterable[Document],
        *,
        chunk_size: int = 750,
        chunk_overlap: int = 120,
        top_k: int = DEFAULT_RETRIEVAL_TOP_K,
        min_score: float | None = None,
        embedding_provider: str = "local",
        embedding_model: str | None = None,
        environ: Mapping[str, str] | None = None,
    ) -> KnowledgeRetriever:
        """Build an ephemeral in-memory retriever directly from ``Document`` objects."""
        raw = list(documents)
        if not raw:
            return cls.empty("no_documents")

        chunks = split_knowledge_documents(raw, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        if not chunks:
            return cls.empty("no_chunks")

        provider = (embedding_provider or "local").strip().lower()
        resolved_min = (
            resolve_retrieval_min_score(environ, provider=provider)
            if min_score is None
            else float(min_score)
        )

        if provider == "local":
            texts_for_fit = [
                f"{c.metadata.get('title', '')} {c.metadata.get('section', '')} {c.page_content}"
                for c in chunks
            ]
            embeddings: Embeddings = LocalTfidfEmbeddings.fit_texts(
                texts_for_fit,
                model_name=embedding_model or DEFAULT_LOCAL_EMBEDDING_MODEL,
            )
            store: VectorStore = InMemoryVectorStore(embedding=embeddings)
            store.add_documents(chunks)
            backend_name = "inmemory-tfidf"
        else:
            embeddings = build_embeddings_provider(
                provider=provider,
                model_name=embedding_model,
                environ=environ,
            )
            embed_texts = [
                f"{c.metadata.get('title', '')} — {c.metadata.get('section', '')}\n{c.page_content}".strip()
                for c in chunks
            ]
            vecs = _normalize_vectors(embeddings.embed_documents(embed_texts))
            index = faiss.IndexFlatIP(int(vecs.shape[1]))
            index.add(vecs)
            store = _FaissVectorStoreAdapter(index=index, documents=chunks, embedding=embeddings)
            backend_name = "faiss-flatip"

        return cls(
            vector_store=store,
            documents=chunks,
            manifest={
                "index_schema_version": FAISS_INDEX_SCHEMA_VERSION if backend_name == "faiss-flatip" else LEGACY_INDEX_SCHEMA_VERSION,
                "index_backend": backend_name,
                "document_count": len(raw),
                "chunk_count": len(chunks),
                "embedding_provider": provider,
                "embedding_model": embedding_model or (
                    DEFAULT_FASTEMBED_MODEL if provider == "fastembed" else DEFAULT_LOCAL_EMBEDDING_MODEL
                ),
                "corpus_hash": compute_corpus_hash(raw),
            },
            top_k=top_k,
            min_score=resolved_min,
            status_note="ok",
        )

    @classmethod
    def from_index_dir(
        cls,
        index_dir: Path,
        *,
        environ: Mapping[str, str] | None = None,
        top_k: int | None = None,
        min_score: float | None = None,
    ) -> KnowledgeRetriever:
        """Load persisted FAISS or legacy index read-only, failing safely if absent or corrupt."""
        base = Path(index_dir)
        ok, reason, manifest = validate_persisted_index(base)
        if not ok:
            if reason == "index_missing":
                log.info("Mentor knowledge index unavailable at %s; falling back to general guidance.", base)
            else:
                log.warning("Mentor knowledge index validation failed (%s) at %s.", reason, base)
            return cls.empty(reason)

        provider = str(manifest.get("embedding_provider") or "local").lower()
        model_name = str(manifest.get("embedding_model") or DEFAULT_LOCAL_EMBEDDING_MODEL)
        resolved_top_k = resolve_retrieval_top_k(environ) if top_k is None else top_k
        resolved_min_score = (
            resolve_retrieval_min_score(environ, provider=provider)
            if min_score is None
            else float(min_score)
        )

        try:
            schema_version = manifest.get("index_schema_version")
            if schema_version == FAISS_INDEX_SCHEMA_VERSION:
                embeddings = build_embeddings_provider(
                    provider=provider,
                    model_name=model_name,
                    environ=environ,
                )
                faiss_index = faiss.read_index(str(base / FAISS_INDEX_FILENAME))
                raw_docs = json.loads((base / DOCSTORE_FILENAME).read_text(encoding="utf-8"))
                docs = [
                    Document(
                        id=item.get("id"),
                        page_content=str(item.get("page_content", "")),
                        metadata=dict(item.get("metadata") or {}),
                    )
                    for item in raw_docs
                ]
                store: VectorStore = _FaissVectorStoreAdapter(
                    index=faiss_index,
                    documents=docs,
                    embedding=embeddings,
                )
                log.info(
                    "Loaded FAISS mentor knowledge index chunks=%s provider=%s model=%s",
                    manifest.get("chunk_count", len(docs)),
                    provider,
                    model_name,
                )
                return cls(
                    vector_store=store,
                    documents=docs,
                    manifest=manifest,
                    top_k=resolved_top_k,
                    min_score=resolved_min_score,
                    status_note="ok",
                )

            # Legacy schema v1 InMemoryVectorStore fallback
            vectorizer_payload: Mapping[str, Any] | None = None
            if provider == "local":
                vectorizer_payload = json.loads((base / VECTORIZER_FILENAME).read_text(encoding="utf-8"))
            embeddings = build_embeddings_provider(
                provider=provider,
                model_name=model_name,
                vectorizer_payload=vectorizer_payload,
                environ=environ,
            )
            legacy_store = InMemoryVectorStore.load(str(base / VECTORSTORE_FILENAME), embeddings)
            docs = [
                Document(
                    id=item.get("id"),
                    page_content=str(item.get("text", "")),
                    metadata=dict(item.get("metadata") or {}),
                )
                for item in legacy_store.store.values()
            ]
            log.info(
                "Loaded legacy mentor knowledge index chunks=%s provider=%s model=%s",
                manifest.get("chunk_count", len(docs)),
                provider,
                model_name,
            )
            return cls(
                vector_store=legacy_store,
                documents=docs,
                manifest=manifest,
                top_k=resolved_top_k,
                min_score=resolved_min_score,
                status_note="ok",
            )
        except Exception as exc:
            log.warning("Failed to load mentor knowledge index (%s); continuing without retrieval.", type(exc).__name__)
            return cls.empty("index_load_failed")

    def as_langchain_retriever(self, k: int | None = None) -> VectorStoreRetriever | None:
        """Expose standard LangChain ``VectorStoreRetriever`` for chain inspection or LCEL composition."""
        if self._vector_store is None:
            return None
        return self._vector_store.as_retriever(
            search_type="similarity",
            search_kwargs={"k": k if k is not None else max(1, self.top_k)},
        )

    def retrieve(
        self,
        query: str,
        *,
        top_k: int | None = None,
        category: str | None = None,
        topic: str | None = None,
    ) -> RetrievalResult:
        """Run hybrid semantic + BM25 retrieval with optional metadata filters and deduplication."""
        if not self.available:
            return RetrievalResult(chunks=[], sources=[], index_available=False, grounding_mode="general_guidance")

        limit = self.top_k if top_k is None else max(0, int(top_k))
        cleaned_query = " ".join(str(query or "").split())
        if not cleaned_query or limit <= 0:
            return RetrievalResult(
                chunks=[],
                sources=[],
                index_available=True,
                grounding_mode="general_guidance",
                retrieval_backend=str(self.manifest.get("index_backend") or "vector"),
            )

        cat_filter = (category or "").strip().lower()
        topic_filter = (topic or "").strip().lower()

        eligible_indices: list[int] = []
        for idx, doc in enumerate(self._documents):
            meta = doc.metadata or {}
            if cat_filter and str(meta.get("category", "")).strip().lower() != cat_filter:
                continue
            if topic_filter and str(meta.get("topic", "")).strip().lower() != topic_filter:
                continue
            eligible_indices.append(idx)

        if not eligible_indices:
            return RetrievalResult(
                chunks=[],
                sources=[],
                index_available=True,
                grounding_mode="general_guidance",
                retrieval_backend=str(self.manifest.get("index_backend") or "vector"),
            )

        try:
            embedding_fn = getattr(self._vector_store, "embeddings", None) or getattr(self._vector_store, "embedding", None)
            # Filtering follows the FAISS search. Include all vectors when a filter
            # is active so matching guides cannot disappear below the global cutoff.
            fetch_k = len(self._documents) if cat_filter or topic_filter else min(len(self._documents), max(limit * 6, 20))
            if self._vector_store is None:
                raw_matches = []
            elif embedding_fn is not None:
                query_vec = embedding_fn.embed_query(cleaned_query)
                if len(query_vec) != self.manifest.get("embedding_dimension", len(query_vec)):
                    raise ValueError("query_dimension_mismatch")
                if not any(val != 0.0 for val in query_vec):
                    return RetrievalResult(chunks=[], sources=[], index_available=True, grounding_mode="general_guidance")
                raw_matches = self._vector_store.similarity_search_with_score_by_vector(
                    query_vec,
                    k=fetch_k,
                )
            else:
                raw_matches = self._vector_store.similarity_search_with_score(cleaned_query, k=fetch_k)
        except Exception as exc:
            log.warning("Vector retrieval unavailable (%s); using BM25.", type(exc).__name__)
            self._vector_store = None
            self.manifest["index_backend"] = "bm25"
            self.status_note = "query_embedding_unavailable"
            raw_matches = []

        semantic_by_idx: dict[int, float] = {}
        eligible_set = set(eligible_indices)
        for doc, raw_score in raw_matches:
            idx = self._document_indices.get((str(doc.id or ""), doc.page_content))
            if idx is None or idx not in eligible_set:
                continue
            semantic_by_idx[idx] = max(0.0, min(1.0, float(raw_score)))

        lexical_by_idx = (
            self._lexical.score_indices(cleaned_query, eligible_indices)
            if self._lexical is not None
            else {}
        )

        provider = str(self.manifest.get("embedding_provider") or "local").lower()
        candidate_pool = set(semantic_by_idx.keys()) | {
            idx for idx, lex in lexical_by_idx.items() if lex >= 0.35
        }
        if not candidate_pool:
            candidate_pool = set(semantic_by_idx.keys())

        scored_candidates: list[tuple[float, int]] = []
        for idx in candidate_pool:
            sem = semantic_by_idx.get(idx, 0.0)
            lex = lexical_by_idx.get(idx, 0.0)
            if self._vector_store is None:
                fused = lex
            elif provider == "local":
                fused = max(sem, 0.72 * sem + 0.28 * lex)
            else:
                fused = min(1.0, 0.80 * sem + 0.20 * lex) if sem > 0.0 else 0.35 * lex
            if fused >= self.min_score:
                scored_candidates.append((fused, idx))

        scored_candidates.sort(key=lambda pair: (-pair[0], pair[1]))

        selected_chunks: list[RetrievedChunk] = []
        per_source_counts: Counter[str] = Counter()
        best_source_by_id: dict[str, RetrievedSource] = {}
        seen_excerpts: set[str] = set()
        used_chars = 0

        for fused_score, idx in scored_candidates:
            doc = self._documents[idx]
            meta = dict(doc.metadata or {})
            source_id = str(meta.get("source_id") or meta.get("source_path") or "kb-unknown")
            if per_source_counts[source_id] >= 2:
                continue
            normalized_key = re.sub(r"\s+", " ", doc.page_content[:180]).strip().lower()
            if normalized_key in seen_excerpts:
                continue

            chunk_len = len(doc.page_content)
            if selected_chunks and used_chars + chunk_len > self.context_char_budget:
                continue

            seen_excerpts.add(normalized_key)
            per_source_counts[source_id] += 1
            used_chars += chunk_len
            rounded_score = round(fused_score, 4)

            selected_chunks.append(RetrievedChunk(content=doc.page_content, metadata=meta, score=rounded_score))

            excerpt = str(meta.get("excerpt") or make_chunk_excerpt(doc.page_content))
            if source_id not in best_source_by_id or rounded_score > best_source_by_id[source_id].score:
                best_source_by_id[source_id] = RetrievedSource(
                    source_id=source_id,
                    title=str(meta.get("title") or source_id),
                    category=str(meta.get("category") or "general"),
                    topic=str(meta.get("topic") or meta.get("category") or "general"),
                    section=str(meta.get("section") or ""),
                    source_path=str(meta.get("source_path") or ""),
                    excerpt=excerpt,
                    document_version=str(meta.get("document_version") or "2.0"),
                    score=rounded_score,
                )

            if len(selected_chunks) >= limit:
                break

        sources = sorted(best_source_by_id.values(), key=lambda s: (-s.score, s.source_id))
        mode = "knowledge_grounded" if selected_chunks else "general_guidance"
        return RetrievalResult(
            chunks=selected_chunks,
            sources=sources,
            index_available=True,
            grounding_mode=mode,
            retrieval_backend=str(self.manifest.get("index_backend") or "faiss-flatip"),
        )


def create_default_retriever(environ: Mapping[str, str] | None = None) -> KnowledgeRetriever:
    """Resolve config paths and load a compatible persisted index or BM25 from current guides."""
    from app.core.config import default_knowledge_dir, default_mentor_index_dir

    index_dir = default_mentor_index_dir(environ)
    knowledge_dir = default_knowledge_dir(environ)
    expected_provider = resolve_embedding_provider(environ)
    expected_model = resolve_embedding_model(environ, provider=expected_provider)

    if not knowledge_dir.is_dir():
        return KnowledgeRetriever.empty("knowledge_missing")
    ok, reason, _ = validate_persisted_index(
        index_dir, knowledge_dir=knowledge_dir, expected_provider=expected_provider, expected_model=expected_model,
    )
    if ok:
        retriever = KnowledgeRetriever.from_index_dir(index_dir, environ=environ)
        if retriever.available:
            return retriever
        reason = retriever.status_note

    log.warning("Mentor vector index unavailable (%s); using BM25 from current guides.", reason)
    docs = load_knowledge_documents(knowledge_dir)
    size, overlap = resolve_chunk_settings(environ)
    chunks = split_knowledge_documents(docs, chunk_size=size, chunk_overlap=overlap)
    return KnowledgeRetriever(
        vector_store=None, documents=chunks, status_note=reason,
        top_k=resolve_retrieval_top_k(environ), min_score=0.35,
        manifest={"index_backend": "bm25", "document_count": len(docs), "chunk_count": len(chunks),
                  "corpus_hash": compute_corpus_hash(docs)},
    )
