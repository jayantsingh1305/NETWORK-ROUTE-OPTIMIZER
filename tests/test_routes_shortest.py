"""Tests for POST /routes/shortest."""
from __future__ import annotations

from fastapi.testclient import TestClient


def _build_sample_graph(client: TestClient) -> None:
    for name in ["ServerA", "ServerB", "ServerC", "ServerD"]:
        client.post("/nodes", json={"name": name})

    # Direct A->D is expensive; the A->B->D path is cheaper.
    client.post("/edges", json={"source": "ServerA", "destination": "ServerD", "latency": 100})
    client.post("/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 10})
    client.post("/edges", json={"source": "ServerB", "destination": "ServerD", "latency": 13.4})
    client.post("/edges", json={"source": "ServerA", "destination": "ServerC", "latency": 1})
    client.post("/edges", json={"source": "ServerC", "destination": "ServerD", "latency": 1})


def test_shortest_route_success(client: TestClient) -> None:
    _build_sample_graph(client)

    response = client.post(
        "/routes/shortest", json={"source": "ServerA", "destination": "ServerD"}
    )
    assert response.status_code == 200
    body = response.json()
    # A->C->D costs 2, which is the minimum among all available paths.
    assert body["path"] == ["ServerA", "ServerC", "ServerD"]
    assert body["total_latency"] == 2.0


def test_shortest_route_same_node(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})

    response = client.post(
        "/routes/shortest", json={"source": "ServerA", "destination": "ServerA"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["path"] == ["ServerA"]
    assert body["total_latency"] == 0.0


def test_shortest_route_disconnected(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    client.post("/nodes", json={"name": "ServerB"})

    response = client.post(
        "/routes/shortest", json={"source": "ServerA", "destination": "ServerB"}
    )
    assert response.status_code == 404


def test_shortest_route_missing_source_field(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerB"})
    response = client.post("/routes/shortest", json={"destination": "ServerB"})
    assert response.status_code == 400


def test_shortest_route_nonexistent_source_node(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerB"})
    response = client.post(
        "/routes/shortest", json={"source": "Ghost", "destination": "ServerB"}
    )
    assert response.status_code == 400


def test_shortest_route_nonexistent_destination_node(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    response = client.post(
        "/routes/shortest", json={"source": "ServerA", "destination": "Ghost"}
    )
    assert response.status_code == 400


def test_shortest_route_path_latency_agree(client: TestClient) -> None:
    _build_sample_graph(client)
    response = client.post(
        "/routes/shortest", json={"source": "ServerA", "destination": "ServerD"}
    )
    body = response.json()

    edges = client.get("/edges").json()
    lookup = {(edge["source"], edge["destination"]): edge["latency"] for edge in edges}

    recomputed_total = sum(
        lookup[(body["path"][i], body["path"][i + 1])] for i in range(len(body["path"]) - 1)
    )
    assert round(recomputed_total, 9) == round(body["total_latency"], 9)
