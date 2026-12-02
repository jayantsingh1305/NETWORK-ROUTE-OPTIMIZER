"""Shortest-path computation, kept independent from the HTTP/storage layers.

Dijkstra's algorithm is used because all edge latencies are required to be
strictly positive (enforced at the database/schema layer), which is exactly
the precondition Dijkstra needs. A binary heap (``heapq``) keeps the
implementation at O((V + E) log V).
"""
from __future__ import annotations

import heapq
from typing import Dict, List, Optional, Tuple

Graph = Dict[int, List[Tuple[int, float]]]


def dijkstra(graph: Graph, start: int, end: int) -> Optional[Tuple[float, List[int]]]:
    """Return ``(total_latency, path)`` of node ids for the lowest-latency
    path from ``start`` to ``end``, or ``None`` if no path exists.

    A request where ``start == end`` is treated as a trivial zero-latency
    route consisting of that single node, regardless of whether it has any
    edges.
    """
    if start == end:
        return 0.0, [start]

    distances: Dict[int, float] = {start: 0.0}
    previous: Dict[int, int] = {}
    visited: set[int] = set()
    heap: List[Tuple[float, int]] = [(0.0, start)]

    while heap:
        dist, node = heapq.heappop(heap)
        if node in visited:
            continue
        visited.add(node)

        if node == end:
            break

        for neighbor, weight in graph.get(node, []):
            if neighbor in visited:
                continue
            new_dist = dist + weight
            if new_dist < distances.get(neighbor, float("inf")):
                distances[neighbor] = new_dist
                previous[neighbor] = node
                heapq.heappush(heap, (new_dist, neighbor))

    if end not in distances:
        return None

    path = [end]
    while path[-1] != start:
        path.append(previous[path[-1]])
    path.reverse()

    return distances[end], path
