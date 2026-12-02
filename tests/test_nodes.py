"""Tests for POST /nodes, GET /nodes, DELETE /nodes/{id}."""
from __future__ import annotations

from fastapi.testclient import TestClient


def test_create_node_success(client: TestClient) -> None:
    response = client.post("/nodes", json={"name": "ServerA"})
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "ServerA"
    assert isinstance(body["id"], int)


def test_create_node_missing_name(client: TestClient) -> None:
    response = client.post("/nodes", json={})
    assert response.status_code == 400


def test_create_node_empty_name(client: TestClient) -> None:
    response = client.post("/nodes", json={"name": "   "})
    assert response.status_code == 400


def test_create_node_wrong_type_name(client: TestClient) -> None:
    response = client.post("/nodes", json={"name": 123})
    assert response.status_code == 400


def test_create_node_duplicate(client: TestClient) -> None:
    first = client.post("/nodes", json={"name": "ServerA"})
    assert first.status_code == 201

    duplicate = client.post("/nodes", json={"name": "ServerA"})
    assert duplicate.status_code == 400


def test_list_nodes(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    client.post("/nodes", json={"name": "ServerB"})

    response = client.get("/nodes")
    assert response.status_code == 200
    names = {node["name"] for node in response.json()}
    assert names == {"ServerA", "ServerB"}


def test_delete_node(client: TestClient) -> None:
    created = client.post("/nodes", json={"name": "ServerA"}).json()

    response = client.delete(f"/nodes/{created['id']}")
    assert response.status_code == 204

    listed = client.get("/nodes").json()
    assert listed == []


def test_delete_node_not_found(client: TestClient) -> None:
    response = client.delete("/nodes/9999")
    assert response.status_code == 404


def test_delete_node_cascades_connected_edges(client: TestClient) -> None:
    client.post("/nodes", json={"name": "ServerA"})
    client.post("/nodes", json={"name": "ServerB"})
    client.post("/nodes", json={"name": "ServerC"})

    edge_a_to_b = client.post(
        "/edges", json={"source": "ServerA", "destination": "ServerB", "latency": 5}
    ).json()
    edge_b_to_a = client.post(
        "/edges", json={"source": "ServerB", "destination": "ServerA", "latency": 7}
    ).json()
    # Unrelated edge between two nodes not being deleted; must survive.
    edge_b_to_c = client.post(
        "/edges", json={"source": "ServerB", "destination": "ServerC", "latency": 3}
    ).json()

    node_a_id = client.get("/nodes").json()[0]["id"]
    response = client.delete(f"/nodes/{node_a_id}")
    assert response.status_code == 204

    remaining_nodes = {node["name"] for node in client.get("/nodes").json()}
    assert remaining_nodes == {"ServerB", "ServerC"}

    remaining_edges = client.get("/edges").json()
    remaining_edge_ids = {edge["id"] for edge in remaining_edges}
    assert edge_a_to_b["id"] not in remaining_edge_ids
    assert edge_b_to_a["id"] not in remaining_edge_ids
    assert edge_b_to_c["id"] in remaining_edge_ids
    assert remaining_edges == [
        {"id": edge_b_to_c["id"], "source": "ServerB", "destination": "ServerC", "latency": 3.0}
    ]
