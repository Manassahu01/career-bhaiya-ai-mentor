# Curated Career Knowledge Base & Hybrid Semantic RAG Guide

The Career Bhaiya AI Career Assistant retrieves practical academic, skill-building, career exploration, project, and interview guidance from a curated, version-controlled Markdown corpus located in `backend/knowledge/`.

## 1. Curated Corpus Contents (12 Guides Across 14 Career & Growth Areas)

| Directory | Files & Scope | Source IDs |
|---|---|---|
| `backend/knowledge/career_paths/` | Entry-level Data/AI roles (`data_roles_overview.md`), Software & non-CS transitions (`software_and_non_cs_transitions.md`), Career exploration & Product/UX/Business paths (`career_exploration_guide.md`) | `kb-career-data-roles`, `kb-career-backgrounds`, `kb-career-exploration-and-product` |
| `backend/knowledge/skills/` | Analytics & ML roadmap (`analytics_and_ml_roadmap.md`), Portfolio project standards (`portfolio_projects_guide.md`), Programming fundamentals & DSA (`programming_fundamentals_guide.md`), Generative AI & RAG (`generative_ai_foundations.md`), Cloud, Linux & Docker (`cloud_and_devops_foundations.md`) | `kb-skills-roadmap`, `kb-skills-projects`, `kb-skills-programming-fundamentals`, `kb-skills-generative-ai`, `kb-skills-cloud-devops` |
| `backend/knowledge/interview_preparation/` | Resume/ATS & internships (`resume_and_internship_readiness.md`), Technical/HR interviews (`technical_and_hr_interviews.md`) | `kb-prep-resume-internships`, `kb-prep-interviews` |
| `backend/knowledge/learning/` | Academic study strategies & CGPA balance (`academic_learning_strategies.md`), Communication & workplace habits (`communication_and_professional_skills.md`) | `kb-learning-academic-strategies`, `kb-learning-communication-skills` |

## 2. Document Format & Governance

Each `.md` document opens with versioned metadata frontmatter (`title`, `category`, `topic`, `source_id`, `audience`, `document_version`, `last_updated`, `source_type`) plus deterministic SHA-256 `content_hash` tracked at index build time.

Governance rules:
- **No fabricated statistics:** Documents omit invented placement rates, unverified salary figures, or live hiring guarantees.
- **Controlled ingestion only:** Runtime requests never fetch external web URLs or ingest untrusted user files; `knowledge_loader.py` resolves only `.md`/`.txt` files inside `CAREER_BHAIYA_KNOWLEDGE_DIR`.

## 3. Hybrid Vector & Lexical Retrieval (`retriever.py`)

1. **Heading-Aware Semantic Chunking (`knowledge_loader.py`):**
   - `MarkdownHeaderTextSplitter` preserves `#`, `##`, and `###` section hierarchy (`section` metadata).
   - `RecursiveCharacterTextSplitter` enforces bounded chunks (`MENTOR_CHUNK_SIZE=750`, `MENTOR_CHUNK_OVERLAP=120`) with normalized chunk deduplication and plain-text snippet excerpts.
2. **Quantized ONNX Neural Embeddings (`FastEmbedEmbeddings`):**
   - **Default (`fastembed`):** `BAAI/bge-small-en-v1.5` (384-dim L2-normalized vectors via ONNX Runtime, cached locally at build time for zero runtime downloads and lightweight Docker memory footprint).
   - **Optional (`local` / `google_genai`):** Deterministic `local-tfidf-v1` for isolated unit tests or `GoogleGenerativeAIEmbeddings`.
3. **Persistent FAISS Index & Hybrid Scoring (`faiss.IndexFlatIP` + BM25):**
   - Persisted into `backend/artifacts/mentor_index/` (`faiss.index`, `docstore.json`, `manifest.json` schema `v2` with `corpus_hash`).
   - Query scoring combines dense cosine similarity (`IndexFlatIP`) with BM25 lexical scoring, optional `category`/`topic` metadata filters, max-per-source diversity caps, context character budgeting, and automatic stale-corpus recovery.

## 4. Rebuilding, Verifying & Evaluating the Index

Use `python backend/scripts/build_mentor_index.py --check-only --evaluate` to check the existing index offline with cached weights. An incompatible index falls back to BM25 over current guides. Inspect `/api/health` for the reason.

After editing files under `backend/knowledge/`, rebuild and benchmark the FAISS index:

```bash
python backend/scripts/build_mentor_index.py --verify --evaluate
```

## 5. Thresholding & Honest Uncertainty

- Queries scoring below `MENTOR_RETRIEVAL_MIN_SCORE` (`0.42` for dense neural retrieval) abstain cleanly with `chunks=[]`, `sources=[]`, and `grounding_mode="general_guidance"`.
- Out-of-domain prompts do not receive irrelevant career snippets, and the assistant explicitly discloses when curated references do not cover an external institutional policy or statistic.
