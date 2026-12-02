"""Pydantic request/response schemas.

Strict types (``StrictStr``, ``StrictInt``/``StrictFloat``) are used for all
incoming fields so that FastAPI/Pydantic never silently coerces an invalid
value into a valid one (for example a numeric ``name`` into a string, or a
numeric string ``latency`` into a float). Combined with the global
validation-error handler in ``app.main`` (which maps validation failures to
HTTP 400), this keeps input validation predictable: missing fields, wrong
types, and business-rule violations are all reported as 400 with a message.
"""
from __future__ import annotations

from typing import List, Optional, Union

from pydantic import BaseModel, StrictFloat, StrictInt, StrictStr, field_validator


def _require_non_empty(value: str, field_name: str) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must not be empty")
    return stripped


class NodeCreate(BaseModel):
    name: StrictStr

    @field_validator("name")
    @classmethod
    def _validate_name(cls, value: str) -> str:
        return _require_non_empty(value, "name")


class NodeOut(BaseModel):
    id: int
    name: str


class EdgeCreate(BaseModel):
    source: StrictStr
    destination: StrictStr
    latency: Union[StrictInt, StrictFloat]

    @field_validator("source", "destination")
    @classmethod
    def _validate_names(cls, value: str) -> str:
        return _require_non_empty(value, "source/destination")

    @field_validator("latency")
    @classmethod
    def _validate_latency(cls, value: Union[int, float]) -> float:
        if value <= 0:
            raise ValueError("latency must be greater than zero")
        return float(value)


class EdgeOut(BaseModel):
    id: int
    source: str
    destination: str
    latency: float


class RouteRequest(BaseModel):
    source: StrictStr
    destination: StrictStr

    @field_validator("source", "destination")
    @classmethod
    def _validate_names(cls, value: str) -> str:
        return _require_non_empty(value, "source/destination")


class RouteResult(BaseModel):
    total_latency: float
    path: List[str]


class RouteHistoryOut(BaseModel):
    id: int
    source: str
    destination: str
    total_latency: float
    path: List[str]
    created_at: str
