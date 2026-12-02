"""Tests for POST /edges, GET /edges, DELETE /edges/{id}."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _make_nodes(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    client.post("/nodes", json={"name": "ServerB"})


def test_create_edge_success(client: TestClient) -> None:
    _make_nodes(client)
    response = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 12.5}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["source"] == "ServerA"
    assert body["destination"] == "ServerB"
    assert body["latency"] == 12.5
    assert isinstance(body["id"], int)


def test_create_edge_missing_source(client: TestClient) -> None:
    _make_nodes(client)
    response = client.post("/edges", json={"destination": "ServerB", "latency": 1})
    assert response.status_code == 400


def test_create_edge_missing_destination(client: TestClient) -> None:
    _make_nodes(client)
    response = client.post("/edges", json={"source": "ServerA", "latency": 1})
    assert response.status_code == 400


def test_create_edge_nonpositive_latency(client: TestClient) -> None:
    _make_nodes(client)
    zero = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 0}
    )
    assert zero.status_code == 400

    negative = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": -5}
    )
    assert negative.status_code == 400


def test_create_edge_unknown_source_node(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerB"})
    response = client.post(
        "/edges", json={"source": "Ghost", "destination": "ServerB", "latency": 1}
    )
    assert response.status_code == 400


def test_create_edge_unknown_destination_node(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    response = client.post(
        "/edges", json={"source": "ServerA", "destination": "Ghost", "latency": 1}
    )
    assert response.status_code == 400


def test_create_edge_duplicate(client: TestClient) -> None:
    _make_nodes(client)
    first = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 5}
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 99}
    )
    assert duplicate.status_code == 400


def test_edges_are_directed(client: TestClient) -> None:
    _make_nodes(client)
    client.post("/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 5})

    # The reverse direction is a different edge and must be creatable.
    reverse = client.post(
        "/edges", json={"source": "ServerB", "destination": "ServerA", "latency": 7}
    )
    assert reverse.status_code == 201


def test_list_edges(client: TestClient) -> None:
    _make_nodes(client)
    client.post("/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 5})

    response = client.get("/edges")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["source"] == "ServerA"
    assert body[0]["destination"] == "ServerB"


def test_create_edge_self_loop_allowed(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})

    response = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerA", "latency": 4.2}
    )
    assert response.status_code == 201
    body = response.json()
    assert body["source"] == "ServerA"
    assert body["destination"] == "ServerA"
    assert body["latency"] == 4.2


def test_delete_edge(client: TestClient) -> None:
    _make_nodes(client)
    created = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 5}
    ).json()

    response = client.delete(f"/edges/{created['id']}")
    assert response.status_code == 204
    assert client.get("/edges").json() == []


def test_delete_edge_not_found(client: TestClient) -> None:
    response = client.delete("/edges/9999")
    assert response.status_code == 404
