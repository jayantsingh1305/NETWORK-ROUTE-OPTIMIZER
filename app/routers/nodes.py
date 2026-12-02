"""``/nodes`` endpoints."""
from __future__ import annotations

import sqlite3
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response

from app.database import get_db
from app.schemas import NodeCreate, NodeOut

router = APIRouter(tags=["nodes"])


@router.post("/nodes", response_model=NodeOut, status_code=201)
def create_node(payload: NodeCreate, db: sqlite3.Connection = Depends(get_db)) -> NodeOut:
    try:
        cursor = db.execute("INSERT INTO nodes (name) VALUES (?)", (payload.name,))
        db.commit()
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail=f"Node '{payload.name}' already exists")
    return NodeOut(id=cursor.lastrowid, name=payload.name)


@router.get("/nodes", response_model=List[NodeOut])
def list_nodes(db: sqlite3.Connection = Depends(get_db)) -> List[NodeOut]:
    rows = db.execute("SELECT id, name FROM nodes ORDER BY id").fetchall()
    return [NodeOut(id=row["id"], name=row["name"]) for row in rows]


@router.delete("/nodes/{node_id}", status_code=204)
def delete_node(node_id: int, db: sqlite3.Connection = Depends(get_db)) -> Response:
    cursor = db.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail=f"Node {node_id} not found")
    return Response(status_code=204)
