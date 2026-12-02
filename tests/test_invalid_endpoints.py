"""Tests for invalid/nonexistent endpoints and malformed request bodies."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_nonexistent_route_path_returns_404(client: TestClient) -> None:
    response = client.get("/routes/this-does-not-exist")
    assert response.status_code == 404


def test_wrong_method_on_known_path_returns_405(client: TestClient) -> None:
    response = client.get("/routes/shortest")
    assert response.status_code == 405


def test_shortest_route_malformed_body_missing_fields(client: TestClient) -> None:
    response = client.post("/routes/shortest", json={})
    assert response.status_code == 400


def test_shortest_route_non_json_body(client: TestClient) -> None:
    response = client.post(
        "/routes/shortest",
        content="not json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400


def test_shortest_route_wrong_field_types(client: TestClient) -> None:
    response = client.post("/routes/shortest", json={"source": 1, "destination": 2})
    assert response.status_code == 400
