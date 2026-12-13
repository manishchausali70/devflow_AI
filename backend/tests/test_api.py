from __future__ import annotations

import asyncio
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import execution_engine
from backend.app.agents import get_optional_provider, get_provider, run_agent
from backend.app.config import get_settings
from backend.app.database import Base, get_db
from backend.app.main import app


class FakeProvider:
    model = "test-model"

    async def generate(self, prompt: str) -> str:
        return "Generated result"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(execution_engine, "SessionLocal", test_session)
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_provider] = lambda: FakeProvider()
    app.dependency_overrides[get_optional_provider] = lambda: FakeProvider()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def register(client: TestClient, email: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert response.status_code == 201, response.text


def create_project(client: TestClient) -> str:
    response = client.post("/api/v1/projects", json={"name": "Test project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def workflow_payload() -> dict[str, object]:
    return {
        "name": "Test workflow",
        "description": "",
        "nodes": [
            {"id": "trigger", "kind": "trigger", "label": "Input", "position": {"x": 0, "y": 0}, "config": {}},
            {"id": "agent", "kind": "agent", "label": "Planner", "position": {"x": 200, "y": 0}, "config": {"agent_type": "planning"}},
            {"id": "output", "kind": "output", "label": "Output", "position": {"x": 400, "y": 0}, "config": {}},
        ],
        "edges": [
            {"id": "edge-a", "source": "trigger", "target": "agent"},
            {"id": "edge-b", "source": "agent", "target": "output"},
        ],
    }


def test_projects_are_isolated_by_owner(client: TestClient) -> None:
    register(client, "owner@example.com")
    project_id = create_project(client)
    client.post("/api/v1/auth/logout")
    register(client, "other@example.com")

    response = client.get(f"/api/v1/projects/{project_id}")

    assert response.status_code == 404


def test_workflow_graph_validation_and_queued_execution(client: TestClient) -> None:
    register(client, "workflow@example.com")
    project_id = create_project(client)
    payload = workflow_payload()
    created = client.post(f"/api/v1/projects/{project_id}/workflows", json=payload)
    assert created.status_code == 201, created.text
    workflow_id = created.json()["id"]

    cycle = workflow_payload()
    cycle["edges"] = cycle["edges"] + [
        {"id": "edge-c", "source": "output", "target": "trigger"}
    ]
    invalid = client.post(f"/api/v1/projects/{project_id}/workflows", json=cycle)
    assert invalid.status_code == 422

    queued = client.post(
        f"/api/v1/workflows/{workflow_id}/execute",
        json={"input": "Plan a test"},
    )
    assert queued.status_code == 202, queued.text
    execution = client.get(f"/api/v1/executions/{queued.json()['id']}")

    assert execution.status_code == 200
    assert execution.json()["status"] == "completed"
    assert execution.json()["result"]["output"] == "Generated result"


@pytest.mark.parametrize(
    "agent_type",
    ["research", "coding", "planning", "analysis", "documentation", "testing"],
)
def test_each_specialist_agent_can_run(client: TestClient, agent_type: str) -> None:
    register(client, f"{agent_type}@example.com")

    response = client.post(
        f"/api/v1/agents/{agent_type}/run",
        json={"task": "Complete a focused project task", "context": "Project context"},
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "agent_type": agent_type,
        "output": "Generated result",
        "model": "test-model",
    }


def test_coding_agent_prompt_requests_complete_project_files() -> None:
    class PromptCaptureProvider:
        prompt = ""

        async def generate(self, prompt: str) -> str:
            self.prompt = prompt
            return "Generated result"

    provider = PromptCaptureProvider()
    asyncio.run(
        run_agent(
            provider,
            "coding",
            "Build a project",
            "Preferred programming language: Python\nRequested scope: Full project",
        )
    )

    assert "## File tree" in provider.prompt
    assert "a ### relative/path heading" in provider.prompt
    assert "frontend, backend, configuration" in provider.prompt
    assert "Preferred programming language: Python" in provider.prompt


def test_document_upload_is_private_and_searchable(client: TestClient) -> None:
    register(client, "knowledge@example.com")
    project_id = create_project(client)
    uploaded = client.post(
        f"/api/v1/projects/{project_id}/documents",
        files={"file": ("notes.txt", b"Private launch checklist", "text/plain")},
    )
    assert uploaded.status_code == 201, uploaded.text
    document_id = uploaded.json()["id"]

    results = client.get(
        f"/api/v1/projects/{project_id}/knowledge/search",
        params={"q": "launch"},
    )
    document = client.get(f"/api/v1/documents/{document_id}")

    assert results.status_code == 200
    assert results.json()[0]["document_id"] == document_id
    assert document.status_code == 200
    assert document.json()["content"] == "Private launch checklist"

    client.post("/api/v1/auth/logout")
    register(client, "another@example.com")
    assert client.get(f"/api/v1/documents/{document_id}").status_code == 404
