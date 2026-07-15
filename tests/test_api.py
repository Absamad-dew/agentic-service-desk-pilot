from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_static_ui(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok", "mode": "synthetic_local"}
    page = client.get("/")
    assert page.status_code == 200
    assert "Agentic Service Desk Pilot" in page.text


def test_delivery_run_has_citation_pending_action_and_trace(client: TestClient) -> None:
    response = client.post(
        "/v1/runs",
        json={
            "text": "Доставка задерживается 30 часов, нового прогноза нет.",
            "mode": "scripted",
        },
    )
    assert response.status_code == 201
    run = response.json()
    assert run["status"] == "awaiting_approval"
    assert "KB-DELIVERY" in run["citations"]
    assert run["pending_action"]["category"] == "delivery_clarification"
    assert run["ticket"] is None
    assert {event["kind"] for event in run["events"]} >= {
        "model_request",
        "tool_start",
        "tool_result",
    }


def test_read_only_delivery_completes_without_ticket_proposal(client: TestClient) -> None:
    run = client.post(
        "/v1/runs",
        json={"text": "Где проверить статус доставки и новый прогноз?"},
    ).json()
    assert run["status"] == "completed"
    assert run["pending_action"] is None
    assert run["ticket"] is None
    assert client.post(f"/v1/runs/{run['id']}/approve").status_code == 409


def test_missing_run_is_404(client: TestClient) -> None:
    assert client.get("/v1/runs/missing").status_code == 404
    assert client.post("/v1/runs/missing/approve").status_code == 404

