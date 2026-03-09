# Market Events Service

Build a FastAPI service that aggregates financial market events (earnings, dividends, splits) from multiple providers and exposes a unified API.

**Time:** 2-3 days

## What You're Building

A service that:
- Fetches events from two external providers (simulated in `providers/`)
- Normalizes their different formats into a unified schema
- Stores in PostgreSQL with deduplication
- Caches with Redis
- Exposes a REST API

## API Spec

### `GET /api/v1/events`

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `symbols` | string | No | Comma-separated (e.g., `AAPL,MSFT`) |
| `event_type` | string | No | `earnings`, `dividend`, `economic`, `split` |
| `from_date` | string | No | YYYY-MM-DD |
| `to_date` | string | No | YYYY-MM-DD |
| `limit` | int | No | Default 50, max 500 |
| `offset` | int | No | Pagination offset |

Response:
```json
{
  "data": [
    {
      "id": "uuid",
      "symbol": "AAPL",
      "event_type": "earnings",
      "event_date": "2026-02-20",
      "title": "Q1 2026 Earnings Release",
      "details": {},
      "created_at": "2026-02-15T10:30:00Z"
    }
  ],
  "total": 150,
  "limit": 50,
  "offset": 0,
  "has_more": true
}
```

Include `X-Cache: HIT` or `X-Cache: MISS` header.

### `GET /api/v1/events/{event_id}`

Single event by ID.

### `POST /api/v1/events/sync`

```json
{
  "symbols": ["AAPL", "MSFT"],
  "force": false
}
```

Response:
```json
{
  "status": "completed",
  "symbols_synced": ["AAPL", "MSFT"],
  "symbols_skipped": [],
  "events_created": 12,
  "events_updated": 3,
  "errors": []
}
```

- `force: false` skips symbols synced in the last hour
- `force: true` always fetches fresh

### `GET /api/v1/health`

Service health with Redis/DB status.

## Providers

The `providers/` folder contains two simulated external APIs. They have different interfaces and return different data formats.

**Don't modify anything in `providers/`** - treat them like external APIs you can't control.


Check the docstrings for details on rate limits and error handling.

## Data Model

Design your schema considering:
- Both providers might return the same real-world event with different IDs
- You need deduplication
- Query by symbol, date range, type

## Deliverables

1. Working service (`docker-compose up` should work)
2. Your README with setup instructions and architecture notes
3. Tests for core logic

## Setup

```bash
docker-compose up -d
cp .env.example .env
poetry install
poetry run uvicorn app.main:app --reload --port 8000
```

Database tables are created automatically on first startup. No separate migration step is required.

**Run tests** (requires Postgres and Redis from `docker-compose up`):

```bash
poetry run pytest -v
```

API docs: http://localhost:8000/docs

## Architecture

- **Flow**: External providers (A and B) are called by the sync service; their responses are normalized into a unified schema (symbol, event_type, event_date, title, details). Events are upserted into PostgreSQL by deduplication key `(symbol, event_type, event_date)`, so the same real-world event from both providers becomes one row. List and get-by-id requests are served from Redis when cached, otherwise from the database; responses include an `X-Cache: HIT` or `X-Cache: MISS` header.
- **Deduplication**: Unique constraint on `(symbol, event_type, event_date)`. Provider A types (earnings, dividend, split) and Provider B categories (earnings_release → earnings, dividend_payment → dividend, stock_split → split, economic_indicator → economic) are mapped to the unified event types.
- **Sync**: `POST /api/v1/events/sync` with `force: false` skips symbols that were synced in the last hour (tracked in `symbol_sync_state`); `force: true` always fetches. Rate limits are respected (Provider A: 10/min, Provider B: 5/30s) with retries on 5xx/timeout.
- **Cache**: Redis caches list and single-event GET responses with a TTL (default 5 minutes). Cache key for list is a hash of query params; for single event, `event:{id}`.

## Questions?

If something's unclear, document your assumptions and move on.
