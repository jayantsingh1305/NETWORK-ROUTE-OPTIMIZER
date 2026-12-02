"""``/edges`` endpoints.

Edges are directed: an edge from A to B does not imply a reverse edge from B
to A (see README "Assumptions"). A duplicate edge is defined as another edge
already existing with the same (source, destination) ordered pair,
regardless of latency.
"""
from __future__ import annotations

import sqlite3
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Response

from app.database import get_db
from app.schemas import EdgeCreate, EdgeOut

router = APIRouter(tags=["edges"])


def _find_node_id(db: sqlite3.Connection, name: str) -> Optional[int]:
    row = db.execute("SELECT id FROM nodes WHERE name = ?", (name,)).fetchone()
    return row["id"] if row is not None else None


@router.post("/edges", response_model=EdgeOut, status_code=201)
def create_edge(payload: EdgeCreate, db: sqlite3.Connection = Depends(get_db)) -> EdgeOut:
    source_id = _find_node_id(db, payload.source)
    if source_id is None:
        raise HTTPException(status_code=400, detail=f"Source node '{payload.source}' does not exist")

    destination_id = _find_node_id(db, payload.destination)
    if destination_id is None:
        raise HTTPException(status_code=400, detail=f"Destination node '{payload.destination}' does not exist")

    try:
        cursor = db.execute(
            "INSERT INTO edges (source_id, destination_id, latency) VALUES (?, ?, ?)",
            (source_id, destination_id, payload.latency),
        )
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=400,
            detail=f"Edge from '{payload.source}' to '{payload.destination}' already exists",
        )

    return EdgeOut(
        id=cursor.lastrowid,
        source=payload.source,
        destination=payload.destination,
        latency=payload.latency,
    )


@router.get("/edges", response_model=List[EdgeOut])
def list_edges(db: sqlite3.Connection = Depends(get_db)) -> List[EdgeOut]:
    rows = db.execute(
        """
        SELECT edges.id AS id, src.name AS source, dst.name AS destination, edges.latency AS latency
        FROM edges
        JOIN nodes AS src ON src.id = edges.source_id
        JOIN nodes AS dst ON dst.id = edges.destination_id
        ORDER BY edges.id
        """
    ).fetchall()
    return [
        EdgeOut(id=row["id"], source=row["source"], destination=row["destination"], latency=row["latency"])
        for row in rows
    ]


@router.delete("/edges/{edge_id}", status_code=204)
def delete_edge(edge_id: int, db: sqlite3.Connection = Depends(get_db)) -> Response:
    cursor = db.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail=f"Edge {edge_id} not found")
    return Response(status_code=204)
