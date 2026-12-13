from __future__ import annotations

import asyncio
from collections.abc import Generator
from datetime import datetime, timedelta, timezone
from itertools import count
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app import execution_engine
from backend.app import email_auth
from backend.app import login_otp
from backend.app.agents import get_optional_provider, get_provider, run_agent
from backend.app.config import get_settings
from backend.app.database import Base, get_db
from backend.app import email_delivery
from backend.app.models import OtpChallenge, User
from backend.app.main import app
from backend.app.security import create_access_token


class FakeProvider:
    model = "test-model"

    async def generate(self, prompt: str) -> str:
        return "Generated result"


def test_resend_delivery_sends_code_with_backend_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "resend_api_key", "test-resend-key")
    monkeypatch.setattr(settings, "email_from", "DevFlow Test <test@example.com>")
    captured: dict[str, object] = {}

    class SuccessfulResponse:
        def raise_for_status(self) -> None:
            return None

    def fake_post(url: str, **kwargs: object) -> SuccessfulResponse:
        captured["url"] = url
        captured.update(kwargs)
        return SuccessfulResponse()

    monkeypatch.setattr(email_delivery.httpx, "post", fake_post)
    email_delivery.send_otp_email("user@example.com", "123456", "email_verification")

    assert captured["url"] == "https://api.resend.com/emails"
    assert captured["headers"] == {"Authorization": "Bearer test-resend-key"}
    assert captured["json"]["to"] == ["user@example.com"]
    assert "123456" in captured["json"]["text"]


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    sent_codes: list[tuple[str, str, str]] = []
    otp_sequence = count(123456)

    def fake_send_otp(email: str, code: str, purpose: str) -> None:
        sent_codes.append((email, code, purpose))

    monkeypatch.setattr(email_auth, "generate_otp", lambda: f"{next(otp_sequence):06d}")
    monkeypatch.setattr(email_auth, "send_otp_email", fake_send_otp)
    monkeypatch.setattr(login_otp, "send_otp_email", fake_send_otp)
    monkeypatch.setattr(login_otp, "SessionLocal", test_session)

    def override_get_db():
        db = test_session()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(execution_engine, "SessionLocal", test_session)
    monkeypatch.setattr(get_settings(), "upload_dir", str(tmp_path / "uploads"))
    app.state.test_sent_codes = sent_codes
    app.state.test_session = test_session
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_provider] = lambda: FakeProvider()
    app.dependency_overrides[get_optional_provider] = lambda: FakeProvider()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        del app.state.test_sent_codes
        del app.state.test_session
        engine.dispose()


def register(client: TestClient, email: str) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert response.status_code == 201, response.text
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    assert login_response.status_code == 202, login_response.text
    verified = client.post(
        "/api/v1/auth/login/verify-otp",
        json={
            "challenge_id": login_response.json()["challenge_id"],
            "otp": client.app.state.test_sent_codes[-1][1],
        },
    )
    assert verified.status_code == 200, verified.text


def register_without_verifying(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert response.status_code == 201, response.text
    sent = client.post("/api/v1/auth/send-otp", json={"email": email})
    assert sent.status_code == 202, sent.text
    return client.app.state.test_sent_codes[-1][1]


def age_latest_challenge(client: TestClient, email: str, purpose: str) -> None:
    with client.app.state.test_session() as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        challenge = db.scalar(
            select(OtpChallenge)
            .where(OtpChallenge.user_id == user.id, OtpChallenge.purpose == purpose)
            .order_by(OtpChallenge.created_at.desc())
            .limit(1)
        )
        assert challenge is not None
        challenge.created_at = datetime.now(timezone.utc) - timedelta(seconds=61)
        db.commit()


def create_project(client: TestClient) -> str:
    response = client.post("/api/v1/projects", json={"name": "Test project"})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_signup_defers_verification_until_login_otp_and_token_is_issued_once(
    client: TestClient,
) -> None:
    email = "verify@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert registered.status_code == 201
    assert client.app.state.test_sent_codes == []

    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    assert login_response.status_code == 202
    challenge_id = login_response.json()["challenge_id"]
    code = client.app.state.test_sent_codes[-1][1]
    assert client.app.state.test_sent_codes[-1] == (email, code, login_otp.LOGIN)
    assert "set-cookie" not in login_response.headers
    assert client.get("/api/v1/auth/me").status_code == 401
    with client.app.state.test_session() as db:
        unverified_user = db.scalar(select(User).where(User.email == email))
        assert unverified_user is not None
        token = create_access_token(unverified_user.id)
    guarded_profile = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert guarded_profile.status_code == 403

    with client.app.state.test_session() as db:
        challenge = db.scalar(
            select(OtpChallenge).where(
                OtpChallenge.user_id == unverified_user.id,
                OtpChallenge.purpose == login_otp.LOGIN,
            )
        )
        assert challenge is not None
        assert challenge.code_hash != code

    incorrect = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": challenge_id, "otp": "000000"},
    )
    assert incorrect.status_code == 400

    verified = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": challenge_id, "otp": code},
    )
    reused = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": challenge_id, "otp": code},
    )

    assert verified.status_code == 200
    assert reused.status_code == 400
    assert client.get("/api/v1/auth/me").status_code == 200


def test_login_otp_expiration_and_attempt_limit(client: TestClient) -> None:
    email = "login-expired@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert response.status_code == 201
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    challenge_id = login_response.json()["challenge_id"]
    code = client.app.state.test_sent_codes[-1][1]

    with client.app.state.test_session() as db:
        challenge = db.get(OtpChallenge, challenge_id)
        assert challenge is not None
        challenge.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    expired = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": challenge_id, "otp": code},
    )
    assert expired.status_code == 400

    age_latest_challenge(client, email, login_otp.LOGIN)
    second_login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    second_id = second_login.json()["challenge_id"]
    second_code = client.app.state.test_sent_codes[-1][1]
    invalid_attempts = [
        client.post(
            "/api/v1/auth/login/verify-otp",
            json={"challenge_id": second_id, "otp": "000000"},
        )
        for _ in range(5)
    ]
    after_limit = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": second_id, "otp": second_code},
    )
    assert all(result.status_code == 400 for result in invalid_attempts)
    assert after_limit.status_code == 400


def test_login_resend_obeys_cooldown_and_invalidates_previous_code(
    client: TestClient,
) -> None:
    email = "login-resend@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert response.status_code == 201
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    old_id = login_response.json()["challenge_id"]
    old_code = client.app.state.test_sent_codes[-1][1]

    immediate = client.post(
        "/api/v1/auth/login/resend-otp",
        json={"challenge_id": old_id},
    )
    assert immediate.status_code == 429
    age_latest_challenge(client, email, login_otp.LOGIN)

    resent = client.post(
        "/api/v1/auth/login/resend-otp",
        json={"challenge_id": old_id},
    )
    assert resent.status_code == 202
    new_id = resent.json()["challenge_id"]
    new_code = client.app.state.test_sent_codes[-1][1]
    old_code_response = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": new_id, "otp": old_code},
    )
    new_code_response = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": new_id, "otp": new_code},
    )
    assert old_code_response.status_code == 400
    assert new_code_response.status_code == 200


def test_failed_login_otp_delivery_can_be_retried(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    email = "delivery-failure@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert registered.status_code == 201

    def fail_delivery(email: str, code: str, purpose: str) -> None:
        raise email_delivery.EmailDeliveryError("test delivery failure")

    monkeypatch.setattr(login_otp, "send_otp_email", fail_delivery)
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    challenge_id = login_response.json()["challenge_id"]
    status_response = client.get(
        f"/api/v1/auth/login/challenges/{challenge_id}"
    )
    failed_verification = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": challenge_id, "otp": "123456"},
    )
    assert status_response.json()["status"] == "failed"
    assert failed_verification.status_code == 503

    with client.app.state.test_session() as db:
        failed_challenge = db.get(OtpChallenge, challenge_id)
        assert failed_challenge is not None
        failed_challenge.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()

    def retry_delivery(email: str, code: str, purpose: str) -> None:
        client.app.state.test_sent_codes.append((email, code, purpose))

    monkeypatch.setattr(login_otp, "send_otp_email", retry_delivery)
    resent = client.post(
        "/api/v1/auth/login/resend-otp",
        json={"challenge_id": challenge_id},
    )
    assert resent.status_code == 202
    retry_id = resent.json()["challenge_id"]
    retry_code = client.app.state.test_sent_codes[-1][1]
    assert client.get(
        f"/api/v1/auth/login/challenges/{retry_id}"
    ).json()["status"] == "sent"
    verified = client.post(
        "/api/v1/auth/login/verify-otp",
        json={"challenge_id": retry_id, "otp": retry_code},
    )
    assert verified.status_code == 200


def test_login_password_attempts_are_rate_limited(client: TestClient) -> None:
    email = "login-throttle@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json={"name": "Test User", "email": email, "password": "valid-test-pass"},
    )
    assert registered.status_code == 201
    failures = [
        client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "incorrect-test-pass"},
        )
        for _ in range(5)
    ]
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    assert all(result.status_code == 401 for result in failures)
    assert blocked.status_code == 429


def test_expired_verification_code_is_rejected(client: TestClient) -> None:
    email = "expired@example.com"
    code = register_without_verifying(client, email)
    with client.app.state.test_session() as db:
        challenge = db.scalar(select(OtpChallenge))
        assert challenge is not None
        challenge.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()

    response = client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "otp": code},
    )

    assert response.status_code == 400


def test_verification_attempt_limit_locks_challenge(client: TestClient) -> None:
    email = "attempts@example.com"
    code = register_without_verifying(client, email)
    responses = [
        client.post(
            "/api/v1/auth/verify-otp",
            json={"email": email, "otp": f"{attempt:06d}"},
        )
        for attempt in range(5)
    ]
    correct_after_limit = client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "otp": code},
    )

    assert all(response.status_code == 400 for response in responses)
    assert correct_after_limit.status_code == 400


def test_resending_otp_invalidates_previous_code(client: TestClient) -> None:
    email = "resend@example.com"
    old_code = register_without_verifying(client, email)
    sent_count = len(client.app.state.test_sent_codes)
    immediate = client.post("/api/v1/auth/resend-otp", json={"email": email})
    assert immediate.status_code == 202
    assert len(client.app.state.test_sent_codes) == sent_count

    age_latest_challenge(client, email, email_auth.VERIFICATION)
    resent = client.post("/api/v1/auth/resend-otp", json={"email": email})
    new_code = client.app.state.test_sent_codes[-1][1]
    old_code_response = client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "otp": old_code},
    )
    new_code_response = client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "otp": new_code},
    )

    assert resent.status_code == 202
    assert new_code != old_code
    assert old_code_response.status_code == 400
    assert new_code_response.status_code == 200


def test_forgot_password_resets_password_and_does_not_disclose_unknown_email(
    client: TestClient,
) -> None:
    email = "reset@example.com"
    register(client, email)
    known = client.post("/api/v1/auth/forgot-password", json={"email": email})
    reset_code = client.app.state.test_sent_codes[-1][1]
    rate_limited_known = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": email},
    )
    unknown = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "missing@example.com"},
    )
    assert known.status_code == rate_limited_known.status_code == unknown.status_code == 202
    assert known.json() == rate_limited_known.json() == unknown.json()

    invalid = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": "000000",
            "new_password": "updated-test-pass",
        },
    )
    reset = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": reset_code,
            "new_password": "updated-test-pass",
        },
    )
    reused = client.post(
        "/api/v1/auth/reset-password",
        json={
            "email": email,
            "otp": reset_code,
            "new_password": "another-test-pass",
        },
    )
    old_password = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "valid-test-pass"},
    )
    age_latest_challenge(client, email, login_otp.LOGIN)
    new_password = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "updated-test-pass"},
    )

    assert invalid.status_code == 400
    assert reset.status_code == 200
    assert reused.status_code == 400
    assert old_password.status_code == 401
    assert new_password.status_code == 202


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
