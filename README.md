# Network Route Optimizer API

A small FastAPI service for building a network graph of nodes and
latency-weighted directed edges, finding the lowest-latency route between
two nodes, and keeping a persistent history of route queries.

## Tech stack

- **Python 3.12** (tested with 3.12.6; developed/tested on Windows, should
  work the same on macOS/Linux). Python 3.10+ should work; 3.12 is
  recommended because it's what this project was built and tested against.
- **FastAPI** for the HTTP API and request validation (Pydantic v2 models).
- **SQLite** (via the standard library `sqlite3` module, no ORM) for
  storage, using `UNIQUE`/`CHECK`/`FOREIGN KEY` constraints for data
  integrity.
- **pytest** + FastAPI's `TestClient` for tests.

No sample/seed data is created automatically on startup; the database
starts empty and you populate it through the API (see examples below).

## Project structure

```
app/
  main.py          FastAPI app, startup (schema init), global error handling
  database.py      SQLite connection management + schema (DDL)
  schemas.py       Pydantic request/response models and field validation
  pathfinding.py   Dijkstra's algorithm, independent of HTTP/storage layers
  timeutils.py     UTC timestamp formatting/parsing for route history
  routers/
    nodes.py       POST/GET /nodes, DELETE /nodes/{id}
    edges.py       POST/GET /edges, DELETE /edges/{id}
    routes.py      POST /routes/shortest, GET /routes/history
tests/
  conftest.py      Per-test temporary SQLite database fixture
  test_nodes.py
  test_edges.py
  test_routes_shortest.py
  test_history.py
  test_invalid_endpoints.py
requirements.txt
pyproject.toml      pytest configuration
.gitignore
```

## Setup

From the project root (PowerShell on Windows; adjust activation for other
shells):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

On macOS/Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

## Running the app

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API is then available at `http://127.0.0.1:8000`, with interactive docs
at `http://127.0.0.1:8000/docs`.

### Database behavior

- On startup, the app ensures `data/app.db` exists and has the required
  schema (`CREATE TABLE IF NOT EXISTS ...`); it never inserts data.
- The database file is created the first time the app starts (the `data/`
  directory is created automatically if missing) and is reused on every
  subsequent run, so nodes, edges, and route history all survive restarts.
- To start over with a clean slate, stop the app and delete `data/app.db`
  (and any `-wal`/`-shm`/`-journal` sidecar files).
- The database path is not currently configurable via an environment
  variable; it is always `<project root>/data/app.db` (see
  `app/database.py`'s `DEFAULT_DB_PATH`).

## Running tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Each test runs against its own temporary SQLite file (via `tmp_path` and a
FastAPI dependency override of `get_db`), so tests do not touch
`data/app.db` and cannot interfere with each other or with a running
instance of the app.

## API reference & examples

All request/response bodies are JSON. Examples use PowerShell's
`Invoke-WebRequest`; `curl.exe` on Windows works too but be careful with
quoting of embedded double quotes.

### `POST /nodes` — create a node

```powershell
Invoke-WebRequest http://127.0.0.1:8000/nodes -Method Post `
  -ContentType "application/json" -Body '{"name":"ServerA"}'
```

- `201` with `{"id": 1, "name": "ServerA"}` on success.
- `400` if `name` is missing, not a string, empty/whitespace-only, or
  already used by another node (comparison is exact-match after trimming,
  case-sensitive — see Assumptions).

### `POST /edges` — create a directed edge

```powershell
Invoke-WebRequest http://127.0.0.1:8000/edges -Method Post `
  -ContentType "application/json" `
  -Body '{"source":"ServerA","destination":"ServerB","latency":12.5}'
```

- `201` with `{"id": 1, "source": "ServerA", "destination": "ServerB", "latency": 12.5}`.
- `400` if `source`/`destination` are missing/empty/not strings, `latency`
  is missing, not a plain number, or not strictly greater than zero, either
  node does not exist, or the (source, destination) pair already exists.

### `POST /routes/shortest` — find the lowest-latency route

```powershell
Invoke-WebRequest http://127.0.0.1:8000/routes/shortest -Method Post `
  -ContentType "application/json" `
  -Body '{"source":"ServerA","destination":"ServerD"}'
```

- `200` with `{"total_latency": 23.4, "path": ["ServerA", "ServerB", "ServerD"]}`.
  A request where source and destination are the same existing node
  returns `{"total_latency": 0.0, "path": ["ServerA"]}`.
- `400` if `source`/`destination` are missing/empty/not strings or either
  node does not exist.
- `404` if both nodes exist but no path connects them.
- Every successful (`200`) query is recorded in route history.

### `GET /routes/history` — list past route queries

```powershell
Invoke-WebRequest "http://127.0.0.1:8000/routes/history?source=ServerA&limit=10"
```

Optional query filters (all combinable):

| Filter        | Meaning                                                        |
|---------------|-----------------------------------------------------------------|
| `source`      | Exact match (post-trim) on the queried source node name         |
| `destination` | Exact match (post-trim) on the queried destination node name    |
| `limit`       | Max number of records returned, most recent first; must be a positive integer (default 100) |
| `date_from`   | Inclusive lower bound on `created_at` (UTC)                      |
| `date_to`     | Inclusive upper bound on `created_at` (UTC)                      |

**Accepted date format** for `date_from`/`date_to`: either a plain calendar
date `YYYY-MM-DD` (expanded to the start/end of that UTC day respectively),
or a full ISO 8601 datetime such as `2026-01-31T13:45:00`,
`2026-01-31T13:45:00Z`, or with an explicit UTC offset like
`2026-01-31T19:15:00+05:30`. A datetime with no offset is assumed to already
be UTC. All `created_at` values stored by the server are in UTC.

An invalid `limit` (`<= 0` or non-numeric) or an unparseable `date_from`/
`date_to` returns `400`.

### Optional endpoints (implemented)

- `GET /nodes` — list all nodes, `200` with an array of `{"id", "name"}`.
- `GET /edges` — list all edges, `200` with an array of
  `{"id", "source", "destination", "latency"}`.
- `DELETE /nodes/{id}` — `204` on success, `404` if the id does not exist.
  Deleting a node also deletes any edges that reference it (`ON DELETE
  CASCADE`).
- `DELETE /edges/{id}` — `204` on success, `404` if the id does not exist.

## Validation and error status codes

FastAPI/Pydantic request-validation failures (missing fields, wrong JSON
types, malformed JSON bodies, and query-parameter constraint failures such
as `limit=0`) are normally reported as HTTP `422`. Because this exercise's
spec only calls for `400` and `404`, a global exception handler
(`app/main.py`) remaps all of these to `400` so the API consistently uses
only `400` (bad input), `404` (not found), and `405`/other framework
defaults for things not covered by the spec (e.g. calling an unsupported
HTTP method on a known path, or requesting a path that doesn't exist at
all, both of which fall through to Starlette's normal routing behavior).

Strict Pydantic types (`StrictStr`, `StrictInt`/`StrictFloat`) are used
throughout so that, for example, a numeric `name` is rejected rather than
silently converted to a string, and a `latency` sent as a numeric *string*
(e.g. `"12.5"`) is rejected rather than silently parsed into a float.

## Assumptions

The exercise left a few details unspecified. The following simple, internally
consistent defaults were chosen:

1. **Edges are directed.** An edge `A -> B` does not imply `B -> A`. Creating
   the reverse edge separately is allowed and is a distinct edge. This
   matches how real network links/routes are often asymmetric (different
   latency per direction) and keeps the model simple to reason about.
2. **A duplicate edge** means another edge already exists with the exact
   same `(source, destination)` **ordered** pair, regardless of latency. A
   `UNIQUE(source_id, destination_id)` constraint enforces this at the
   database level.
3. **Self-loop edges (`source == destination`) are allowed.** The exercise
   does not forbid a node having an edge to itself, so one can be created
   like any other edge (subject to the same latency and duplicate rules).
   Note this has no effect on `/routes/shortest`, since a same-node route
   request is always answered by the trivial zero-latency rule (see
   assumption 6 below) regardless of whether a self-loop edge exists.
4. **Node names are trimmed and compared case-sensitively.** Leading/
   trailing whitespace is stripped before storage and lookups; `"ServerA"`
   and `"servera"` are treated as different nodes. A name that is empty
   after trimming is rejected as invalid (treated as "missing").
5. **Latency must be a plain number (int or float) strictly greater than
   zero.** Non-numeric or boolean values are rejected (not coerced).
6. **A route query where source and destination are the same existing
   node** is treated as a trivial zero-latency route consisting of that one
   node, and is recorded in history like any other successful query.
7. **History `source`/`destination` filters** are exact string matches
   (post-trim) against the node names used in the original query, not
   substring/fuzzy matches.
8. **`route_history` is append-only.** There is no API to delete or edit
   history records; only new successful route queries add rows.

## Known limitations

- The SQLite database path (`data/app.db`) is not configurable via an
  environment variable or CLI flag.
- `GET /routes/history` filters `source`/`destination` are limited to exact
  (trimmed) matches; there's no partial/fuzzy search.
- There is no authentication/authorization — this is a self-contained
  exercise API, not hardened for multi-tenant or public deployment.
- SQLite is used directly (no connection pool); this is adequate for an
  exercise/low-concurrency use case but would need revisiting (e.g. a
  pooled client/server database) for high-concurrency production use.
- Node/edge "get by id" single-item endpoints were not requested and are
  not implemented; only list (`GET /nodes`, `GET /edges`) and delete are
  provided for the optional endpoints.
