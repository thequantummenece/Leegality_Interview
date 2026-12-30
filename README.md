# Network Route Optimization API

A Django REST Framework service that stores a network of servers (nodes) and one-way links between them (edges, each with a latency), finds the lowest-latency route between two servers with Dijkstra's algorithm, and keeps a searchable history of route queries.

## Tech stack

- Python 3.10+
- Django and Django REST Framework (versions in `requirements.txt`)
- SQLite (no setup needed)

## Setup

```bash
git clone https://github.com/thequantummenece/Leegality_Interview
cd Leegality
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API runs at `http://127.0.0.1:8000`. Every endpoint can also be tried in the browser through DRF's built-in page.

### Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DJANGO_SECRET_KEY` | a dev-only key | Set a real secret outside local development |
| `DJANGO_DEBUG` | `True` | Set to `False` in production |

## Running tests

```bash
python manage.py test routing
```

The suite covers every endpoint, including error cases, plus the Dijkstra function on its own.

## Endpoints

| Method | Path | Success | Errors |
|---|---|---|---|
| POST | `/nodes` | 201 | 400 name missing, blank or duplicate |
| GET | `/nodes` | 200 | |
| DELETE | `/nodes/{id}` | 204 | 404 not found |
| POST | `/edges` | 201 | 400 missing field, latency ≤ 0, unknown node, duplicate edge, self-loop |
| GET | `/edges` | 200 | |
| DELETE | `/edges/{id}` | 204 | 404 not found |
| POST | `/routes/shortest` | 200 | 400 missing or unknown node, 404 no path |
| GET | `/routes/history` | 200 | 400 invalid filter |

All errors use one format:

```json
{"error": "No path exists between ServerA and ServerD"}
```

### Example

```bash
curl -X POST http://127.0.0.1:8000/nodes -H "Content-Type: application/json" -d "{\"name\": \"ServerA\"}"
curl -X POST http://127.0.0.1:8000/nodes -H "Content-Type: application/json" -d "{\"name\": \"ServerB\"}"
curl -X POST http://127.0.0.1:8000/edges -H "Content-Type: application/json" -d "{\"source\": \"ServerA\", \"destination\": \"ServerB\", \"latency\": 12.5}"
curl -X POST http://127.0.0.1:8000/routes/shortest -H "Content-Type: application/json" -d "{\"source\": \"ServerA\", \"destination\": \"ServerB\"}"
```

Response:

```json
{"total_latency": 12.5, "path": ["ServerA", "ServerB"]}
```

### History filters

`GET /routes/history` accepts these optional query parameters:

- `source`, `destination`: exact node names
- `limit`: a whole number of 1 or more
- `date_from`, `date_to`: a date (`2026-12-30`) or a date and time (`2026-12-30T14:32:00Z`). A plain date in `date_to` includes that whole day.

Results are newest first, for example `/routes/history?source=ServerA&limit=5`.

## Design decisions and assumptions

- **Edges are one-way.** `A → B` does not create `B → A`; add both for a two-way link. The spec names a source and a destination and doesn't mention two-way links.
- **Node names are case-sensitive.** `ServerA` and `servera` are different nodes.
- **Rules are enforced in the database too.** Unique node names, unique edges, latency > 0 and no self-loops are database constraints, so they hold even if two requests arrive at the same moment.
- **Latency must be finite and positive.** Dijkstra is only correct when no edge makes a route cheaper, so zero, negative, NaN and infinite latency are rejected.
- **Deleting a node deletes its edges.**
- **History stores names, not links to nodes**, so past queries stay readable after a node is deleted.
- **Only successful queries are saved to history.** A 404 "no path" result is not logged.
- **A route from a node to itself** returns latency 0 and a one-node path.
- **Total latency is rounded to 6 decimal places** to avoid float noise such as `23.400000000000002`.

## Project structure

```
network_route/      Django project settings and root URLs
routing/
  models.py         Node, Edge, RouteQuery and their constraints
  serializers.py    Request validation and response shapes
  graph.py          Dijkstra shortest path, with no Django dependency
  views.py          API views
  urls.py           Endpoint routes
  tests.py          API and algorithm tests
```
