"""LangChain-powered AI Student Mentor package with curated career RAG and dual-provider failover."""

from app.mentor.model_factory import ProviderModelFactory
from app.mentor.pipeline import MentorPipeline, MentorPipelineResult
from app.mentor.provider_router import ProviderRouter
from app.mentor.retriever import KnowledgeRetriever, RetrievedSource
from app.mentor.session_store import SessionHistoryStore

__all__ = [
    "KnowledgeRetriever",
    "MentorPipeline",
    "MentorPipelineResult",
    "ProviderModelFactory",
    "ProviderRouter",
    "RetrievedSource",
    "SessionHistoryStore",
]
