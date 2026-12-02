"""``/routes/shortest`` and ``/routes/history`` endpoints."""
from __future__ import annotations

import json
import sqlite3
from typing import Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_db
from app.pathfinding import dijkstra
from app.schemas import RouteHistoryOut, RouteRequest, RouteResult
from app.timeutils import parse_history_boundary, utc_now_iso

router = APIRouter(tags=["routes"])


def _find_node_id(db: sqlite3.Connection, name: str) -> Optional[int]:
    row = db.execute("SELECT id FROM nodes WHERE name = ?", (name,)).fetchone()
    return row["id"] if row is not None else None


def _build_graph(db: sqlite3.Connection) -> Dict[int, List[Tuple[int, float]]]:
    graph: Dict[int, List[Tuple[int, float]]] = {}
    for row in db.execute("SELECT source_id, destination_id, latency FROM edges"):
        graph.setdefault(row["source_id"], []).append((row["destination_id"], row["latency"]))
    return graph


@router.post("/routes/shortest", response_model=RouteResult)
def shortest_route(payload: RouteRequest, db: sqlite3.Connection = Depends(get_db)) -> RouteResult:
    source_id = _find_node_id(db, payload.source)
    if source_id is None:
        raise HTTPException(status_code=400, detail=f"Source node '{payload.source}' does not exist")

    destination_id = _find_node_id(db, payload.destination)
    if destination_id is None:
        raise HTTPException(status_code=400, detail=f"Destination node '{payload.destination}' does not exist")

    graph = _build_graph(db)
    result = dijkstra(graph, source_id, destination_id)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"No route found from '{payload.source}' to '{payload.destination}'",
        )

    total_latency, id_path = result

    placeholders = ",".join("?" * len(id_path))
    name_rows = db.execute(
        f"SELECT id, name FROM nodes WHERE id IN ({placeholders})", id_path
    ).fetchall()
    id_to_name = {row["id"]: row["name"] for row in name_rows}
    name_path = [id_to_name[node_id] for node_id in id_path]

    db.execute(
        """
        INSERT INTO route_history (source, destination, total_latency, path, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (payload.source, payload.destination, total_latency, json.dumps(name_path), utc_now_iso()),
    )
    db.commit()

    return RouteResult(total_latency=total_latency, path=name_path)


@router.get("/routes/history", response_model=List[RouteHistoryOut])
def route_history(
    source: Optional[str] = Query(default=None, description="Filter by exact source node name"),
    destination: Optional[str] = Query(default=None, description="Filter by exact destination node name"),
    limit: int = Query(default=100, gt=0, description="Maximum number of records to return"),
    date_from: Optional[str] = Query(
        default=None, description="Inclusive lower bound, 'YYYY-MM-DD' or ISO 8601 datetime"
    ),
    date_to: Optional[str] = Query(
        default=None, description="Inclusive upper bound, 'YYYY-MM-DD' or ISO 8601 datetime"
    ),
    db: sqlite3.Connection = Depends(get_db),
) -> List[RouteHistoryOut]:
    conditions: List[str] = []
    params: List[object] = []

    if source is not None:
        stripped = source.strip()
        if not stripped:
            raise HTTPException(status_code=400, detail="source filter must not be empty")
        conditions.append("source = ?")
        params.append(stripped)

    if destination is not None:
        stripped = destination.strip()
        if not stripped:
            raise HTTPException(status_code=400, detail="destination filter must not be empty")
        conditions.append("destination = ?")
        params.append(stripped)

    if date_from is not None:
        try:
            parsed_from = parse_history_boundary(date_from, end_of_day=False)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid date_from: {exc}")
        conditions.append("created_at >= ?")
        params.append(parsed_from)

    if date_to is not None:
        try:
            parsed_to = parse_history_boundary(date_to, end_of_day=True)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid date_to: {exc}")
        conditions.append("created_at <= ?")
        params.append(parsed_to)

    query = "SELECT id, source, destination, total_latency, path, created_at FROM route_history"
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    rows = db.execute(query, params).fetchall()
    return [
        RouteHistoryOut(
            id=row["id"],
            source=row["source"],
            destination=row["destination"],
            total_latency=row["total_latency"],
            path=json.loads(row["path"]),
            created_at=row["created_at"],
        )
        for row in rows
    ]
