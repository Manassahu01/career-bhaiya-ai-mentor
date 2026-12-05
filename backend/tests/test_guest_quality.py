"""Local guest boundaries. No network, account writes or model re-training."""
import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.mentor.pipeline import retrieval_query
from app.mentor.retriever import KnowledgeRetriever, create_default_retriever
from app.mentor.session_store import ChatTurn
from app.schemas.workspace import ConversationsSyncRequest, RoadmapSyncRequest, SavedResourcesSyncRequest, WorkspaceConversationPayload

INDEX = Path(__file__).resolve().parents[1] / "artifacts" / "mentor_index"
CHAT = {"id": "one", "session_id": "test", "title": "Student"}
MSG = {"id": "m", "role": "user", "content": "Hi"}


def test_guest_health_without_sqlite(tmp_path, monkeypatch):
    monkeypatch.setenv("CAREER_BHAIYA_DEMO_MODE", "false")  # legacy .env cannot enable accounts
    monkeypatch.setenv("CAREER_BHAIYA_DB_PATH", str(tmp_path))
    client = TestClient(create_app())
    health = client.get("/api/health").json()
    assert health["account_storage"] == "disabled"
    assert health["predictor_ready"] and health["process"] == "alive"
    assert client.get("/api/auth/me").status_code == 404
    assert not hasattr(client.app.state, "workspace_db")


@pytest.mark.parametrize("value", [-1, 253402300800000, 10**20, True, "2026"])
def test_invalid_workspace_timestamps(value):
    with pytest.raises(ValidationError):
        WorkspaceConversationPayload(**CHAT, updated_at=value)
    with pytest.raises(ValidationError):
        WorkspaceConversationPayload(**CHAT, messages=[dict(MSG, timestamp=value)])


def test_validation_before_database_write():
    task = dict(id="task", category="learning", milestone="start", title="SQL")
    insight = dict(id="note", category="skills", title="SQL", summary="study")
    for model, data in [
        (ConversationsSyncRequest, dict(conversations=[CHAT, CHAT])),
        (WorkspaceConversationPayload, dict(CHAT, messages=[MSG, MSG])),
        (RoadmapSyncRequest, dict(tasks=[task, task])),
        (SavedResourcesSyncRequest, dict(resource_ids=["book", " book "])),
        (SavedResourcesSyncRequest, dict(insights=[insight, insight])),
    ]:
        with pytest.raises(ValidationError, match="duplicate"):
            model.model_validate(data)


@pytest.mark.parametrize("change", ["none", "missing", "corpus_hash", "embedding_dimension", "embedding_model", "embedding_provider", "passage"])
def test_local_index_never_rebuilds(tmp_path, monkeypatch, change):
    def forbidden(*args, **kwargs):
        pytest.fail("Runtime must never rebuild embeddings")

    monkeypatch.setattr(KnowledgeRetriever, "from_documents", forbidden)
    dest = tmp_path / "index"
    if change != "missing":
        shutil.copytree(INDEX, dest)
        path = dest / "manifest.json"
        data = json.loads(path.read_text())
        if change == "passage":
            path = dest / "docstore.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data[0]["metadata"]["title"] = "Incorrect attribution"
        elif change != "none":
            data[change] = "wrong"
        path.write_text(json.dumps(data))
    retriever = create_default_retriever({"MENTOR_INDEX_DIR": str(dest), "CAREER_BHAIYA_DEMO_MODE": "true"})
    if change == "none":
        assert retriever.status_note == "ok"
        assert retriever.manifest["index_backend"] == "faiss-flatip"
    else:
        assert retriever.status_note != "ok"
        assert retriever.manifest["index_backend"] == "bm25"
        assert retriever.retrieve("SQL joins and window functions").sources


@pytest.mark.parametrize("followup", ["Explain the second milestone.", "Continue the roadmap.",
                                      "What did you recommend earlier?", "Compare those two options.", "Now make it more practical."])
def test_followup_retrieves_with_local_context(followup):
    assert "SQL" in retrieval_query(followup, [ChatTurn("user", "SQL for placements")])
