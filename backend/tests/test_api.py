"""Contract tests for the Day 1 API surface."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_reports_loaded_model(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["model_name"]
    assert body["demo"] is True
    assert isinstance(body["threshold"], float)
    assert body["artifacts_dir"]


def test_model_info_matches_artifacts(client: TestClient) -> None:
    response = client.get("/api/model")
    assert response.status_code == 200
    body = response.json()

    assert len(body["feature_columns"]) == 29
    assert body["feature_columns"][0] == "E1"
    assert body["block_id_column"] == "BlockId"
    assert body["threshold"] == 0.5
    assert body["demo"] is True
    assert body["metrics"]["demo"] is True
    assert body["metrics"]["test"] is None
    assert body["event_templates"]["E1"]
    assert body["score_definition"]


def test_docs_is_available(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
