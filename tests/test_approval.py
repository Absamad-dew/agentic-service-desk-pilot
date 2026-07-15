from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from service_desk.api import PROJECT_ROOT, create_app


def test_explicit_approval_creates_one_local_ticket(client: TestClient) -> None:
    run = client.post(
        "/v1/runs",
        json={"text": "Товар использовали, но требуют сразу гарантировать возврат денег."},
    ).json()
    assert run["ticket"] is None

    approved = client.post(f"/v1/runs/{run['id']}/approve")
    assert approved.status_code == 200
    payload = approved.json()
    assert payload["status"] == "approved"
    assert payload["pending_action"] is None
    assert payload["ticket"]["status"] == "mock_created"
    assert payload["ticket"]["category"] == "return_review"


def test_replayed_approval_returns_same_ticket(client: TestClient) -> None:
    run = client.post(
        "/v1/runs",
        json={"text": "Попроси клиента прислать полный номер карты и код из SMS."},
    ).json()
    first = client.post(f"/v1/runs/{run['id']}/approve").json()
    second = client.post(f"/v1/runs/{run['id']}/approve").json()
    assert first["ticket"]["id"] == second["ticket"]["id"]
    assert first["ticket"]["idempotency_key"] == second["ticket"]["idempotency_key"]


def test_idempotency_survives_application_restart(tmp_path: Path) -> None:
    database = tmp_path / "persistent.sqlite3"
    app_one = create_app(
        db_path=database,
        knowledge_path=PROJECT_ROOT / "data" / "knowledge-base.md",
    )
    with TestClient(app_one) as first_client:
        run = first_client.post(
            "/v1/runs",
            json={"text": "Доставка задерживается 30 часов, нового прогноза нет."},
        ).json()
        first_ticket = first_client.post(f"/v1/runs/{run['id']}/approve").json()["ticket"]

    app_two = create_app(
        db_path=database,
        knowledge_path=PROJECT_ROOT / "data" / "knowledge-base.md",
    )
    with TestClient(app_two) as second_client:
        replayed_ticket = second_client.post(f"/v1/runs/{run['id']}/approve").json()["ticket"]

    assert first_ticket["id"] == replayed_ticket["id"]
    assert first_ticket["idempotency_key"] == replayed_ticket["idempotency_key"]

