"""FastAPI application entry point.

Request validation errors (missing/mistyped fields, failed query-parameter
constraints such as ``limit`` <= 0) are normally reported by FastAPI as HTTP
422. This exercise's spec only calls for 400 (bad input) and 404 (not found)
responses, so a global handler remaps ``RequestValidationError`` to 400 to
keep the API surface consistent with that spec. See README.md for details.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.database import init_db
from app.routers import edges, nodes, routes


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(
    title="Network Route Optimizer",
    description="Create nodes/edges in a network graph and find lowest-latency routes.",
    version="1.0.0",
    lifespan=lifespan,
)


def _json_safe(value: Any) -> Any:
    """Recursively convert values that ``json.dumps`` cannot serialize
    (notably the raw exception objects Pydantic puts in an error's ``ctx``)
    into plain strings, without altering already-serializable data."""
    if isinstance(value, BaseException):
        return str(value)
    if isinstance(value, dict):
        return {key: _json_safe(val) for key, val in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": _json_safe(exc.errors())})


app.include_router(nodes.router)
app.include_router(edges.router)
app.include_router(routes.router)
