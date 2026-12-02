"""Tests for GET /routes/history (recording + filtering)."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient


def _seed(client: TestClient) -> None:
    for name in ["ServerA", "ServerB", "ServerC"]:
        client.post("/nodes", json={"name": name})
    client.post("/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 5})
    client.post("/edges", json={"source": "ServerB", "destination": "ServerC", "latency": 5})
    client.post("/edges", json={"source": "ServerA", "destination": "ServerC", "latency": 1})


def test_history_records_successful_query(client: TestClient) -> None:
    _seed(client)
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerC"})

    history = client.get("/routes/history").json()
    assert len(history) == 1
    record = history[0]
    assert record["source"] == "ServerA"
    assert record["destination"] == "ServerC"
    assert record["total_latency"] == 1.0
    assert record["path"] == ["ServerA", "ServerC"]
    assert "created_at" in record and record["created_at"]


def test_history_does_not_record_failed_query(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    client.post("/nodes", json={"name": "ServerB"})
    # Disconnected -> 404, should not be recorded.
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerB"})

    history = client.get("/routes/history").json()
    assert history == []


def test_history_filter_by_source_and_destination(client: TestClient) -> None:
    _seed(client)
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerC"})
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerB"})
    client.post("/routes/shortest", json={"source": "ServerB", "destination": "ServerC"})

    by_source = client.get("/routes/history", params={"source": "ServerA"}).json()
    assert len(by_source) == 2
    assert all(record["source"] == "ServerA" for record in by_source)

    by_destination = client.get("/routes/history", params={"destination": "ServerC"}).json()
    assert len(by_destination) == 2
    assert all(record["destination"] == "ServerC" for record in by_destination)


def test_history_filter_by_limit(client: TestClient) -> None:
    _seed(client)
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerC"})
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerB"})
    client.post("/routes/shortest", json={"source": "ServerB", "destination": "ServerC"})

    limited = client.get("/routes/history", params={"limit": 1}).json()
    assert len(limited) == 1


def test_history_invalid_limit(client: TestClient) -> None:
    response = client.get("/routes/history", params={"limit": 0})
    assert response.status_code == 400

    response = client.get("/routes/history", params={"limit": -1})
    assert response.status_code == 400

    response = client.get("/routes/history", params={"limit": "abc"})
    assert response.status_code == 400


def test_history_filter_by_date_range(client: TestClient) -> None:
    _seed(client)
    client.post("/routes/shortest", json={"source": "ServerA", "destination": "ServerC"})

    far_future = client.get(
        "/routes/history", params={"date_from": "2999-01-01", "date_to": "2999-12-31"}
    ).json()
    assert far_future == []

    far_past = client.get(
        "/routes/history", params={"date_from": "1900-01-01", "date_to": "1900-12-31"}
    ).json()
    assert far_past == []

    wide_range = client.get(
        "/routes/history", params={"date_from": "1900-01-01", "date_to": "2999-12-31"}
    ).json()
    assert len(wide_range) == 1


def test_history_records_same_node_route(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})

    response = client.post(
        "/routes/shortest", json={"source": "ServerA", "destination": "ServerA"}
    )
    assert response.status_code == 200

    history = client.get("/routes/history").json()
    assert len(history) == 1
    record = history[0]
    assert record["source"] == "ServerA"
    assert record["destination"] == "ServerA"
    assert record["total_latency"] == 0.0
    assert record["path"] == ["ServerA"]
    assert "created_at" in record and record["created_at"]


def test_history_invalid_date_format(client: TestClient) -> None:
    response = client.get("/routes/history", params={"date_from": "not-a-date"})
    assert response.status_code == 400

    response = client.get("/routes/history", params={"date_to": "2026-13-40"})
    assert response.status_code == 400
