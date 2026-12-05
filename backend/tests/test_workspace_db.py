"""Tests for SQLite schema migrations, PBKDF2 auth, cross-user workspace isolation, and account deletion."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.database import MIGRATIONS, WorkspaceDatabase
from app.main import create_app

MODELS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def _make_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "workspace_test.db"
    env = {
        "CAREER_BHAIYA_DEMO_MODE": "false",
        "CAREER_BHAIYA_DB_PATH": str(db_file),
        "GEMINI_API_KEY": "AIza-fake-key-for-workspace-tests",
        "MENTOR_EMBEDDING_PROVIDER": "local",
    }
    return TestClient(create_app(MODELS_DIR, environ=env))


def test_sqlite_migrations_are_idempotent(tmp_path):
    db_file = tmp_path / "migrations.db"
    db = WorkspaceDatabase(db_file)
    assert db.current_schema_version() == MIGRATIONS[-1][0]
    assert db.apply_migrations() == []

    with sqlite3.connect(db_file) as conn:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
    assert {
        "schema_migrations",
        "users",
        "auth_sessions",
        "workspace_profiles",
        "roadmap_tasks",
        "saved_resources",
        "saved_insights",
        "chat_conversations",
        "placement_snapshots",
    } <= tables


def test_auth_workspace_sync_isolation_and_account_deletion(tmp_path):
    client_a = _make_client(tmp_path)
    client_b = _make_client(tmp_path)

    # Unauthenticated workspace endpoints enforce 401 cleanly
    assert client_a.get("/api/auth/me").json()["authenticated"] is False
    assert client_a.get("/api/workspace/state").status_code == 401

    # Register student A
    reg_a = client_a.post(
        "/api/auth/register",
        json={"email": "alice@college.edu", "password": "StrongPassword!1", "display_name": "Alice"},
    )
    assert reg_a.status_code == 200
    assert reg_a.json()["authenticated"] is True
    assert reg_a.json()["user"]["email"] == "alice@college.edu"

    # Duplicate email returns 409
    dup = client_b.post(
        "/api/auth/register",
        json={"email": "alice@college.edu", "password": "StrongPassword!1"},
    )
    assert dup.status_code == 409

    # Register student B in isolated session
    reg_b = client_b.post(
        "/api/auth/register",
        json={"email": "bob@college.edu", "password": "StrongPassword!2", "display_name": "Bob"},
    )
    assert reg_b.status_code == 200
    partial_profile = client_a.put("/api/workspace/profile", json={"target_role": "Designer"})
    assert partial_profile.status_code == 200
    assert client_a.get("/api/workspace/state").json()["profile"]["include_profile_in_chat"] is False

    # Student A writes profile, roadmap task, and saved insight
    prof_res = client_a.put(
        "/api/workspace/profile",
        json={
            "education_level": "BTech 3rd Year",
            "target_role": "Applied AI Engineer",
            "current_skills": "Python, FastAPI",
            "career_goals": "Build RAG system",
            "preferred_learning_style": "Hands-on projects",
            "include_profile_in_chat": True,
            "theme": "dark",
            "selected_role": "ml_engineer",
        },
    )
    assert prof_res.status_code == 200

    road_res = client_a.put(
        "/api/workspace/roadmap",
        json={
            "tasks": [
                {
                    "id": "t-alice-1",
                    "role": "ml_engineer",
                    "source_id": "kb-skills-projects",
                    "category": "projects",
                    "milestone": "Phase 1",
                    "title": "Build FAISS RAG benchmark",
                    "status": "in_progress",
                    "priority": "high",
                }
            ]
        },
    )
    assert road_res.status_code == 200

    saved_res = client_a.put(
        "/api/workspace/saved",
        json={
            "resource_ids": ["kb-skills-generative-ai"],
            "insights": [
                {
                    "id": "ins-1",
                    "title": "RAG Chunking Tip",
                    "item_type": "conversation",
                    "category": "skills",
                    "summary": "Split by Markdown headings before character bounds.",
                }
            ],
        },
    )
    assert saved_res.status_code == 200

    # Verify Student A state reads back persisted rows; Student B sees ONLY empty state
    state_a = client_a.get("/api/workspace/state").json()
    assert state_a["profile"]["target_role"] == "Applied AI Engineer"
    assert state_a["profile"]["preferred_learning_style"] == "Hands-on projects"
    assert len(state_a["tasks"]) == 1 and state_a["tasks"][0]["title"] == "Build FAISS RAG benchmark"
    assert state_a["profile"]["selected_role"] == "ml_engineer"
    assert state_a["tasks"][0]["role"] == "ml_engineer"
    assert state_a["tasks"][0]["source_id"] == "kb-skills-projects"
    assert state_a["saved_insights"][0]["item_type"] == "conversation"
    assert client_a.put("/api/workspace/roadmap", json={"tasks": []}, headers={"X-Workspace-Owner": "different-user"}).status_code == 409
    assert state_a["saved_resource_ids"] == ["kb-skills-generative-ai"]
    assert state_a["saved_insights"][0]["id"] == "ins-1"

    state_b = client_b.get("/api/workspace/state").json()
    assert state_b["profile"]["target_role"] == ""
    assert state_b["tasks"] == []
    assert state_b["saved_resource_ids"] == []
    assert state_b["saved_insights"] == []

    # Logout and verify login restores access
    assert client_a.post("/api/auth/logout").status_code == 200
    assert client_a.get("/api/workspace/state").status_code == 401
    login_a = client_a.post("/api/auth/login", json={"email": "alice@college.edu", "password": "StrongPassword!1"})
    assert login_a.status_code == 200
    assert client_a.get("/api/workspace/state").json()["profile"]["target_role"] == "Applied AI Engineer"

    # Explicit clear & account deletion removes user + cascaded workspace rows cleanly
    assert client_a.delete("/api/workspace/data").status_code == 200
    assert client_a.get("/api/workspace/state").json()["tasks"] == []
    assert client_a.delete("/api/workspace/account").status_code == 200
    assert client_a.get("/api/workspace/state").status_code == 401
    assert client_a.post("/api/auth/login", json={"email": "alice@college.edu", "password": "StrongPassword!1"}).status_code == 401
