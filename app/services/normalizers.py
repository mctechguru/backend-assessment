"""
Normalize provider-specific event formats into a unified shape for storage.
Unified shape: symbol, event_type, event_date, title, details (all required for upsert key).
"""
from datetime import date
from typing import Any

from app.models.event import EventType

# Provider B category -> unified event_type
PROVIDER_B_CATEGORY_MAP = {
    "earnings_release": EventType.EARNINGS,
    "dividend_payment": EventType.DIVIDEND,
    "stock_split": EventType.SPLIT,
    "economic_indicator": EventType.ECONOMIC,
}


def _parse_date(s: str) -> date:
    """Parse YYYY-MM-DD or ISO datetime to date."""
    if "T" in s:
        s = s.split("T")[0]
    return date.fromisoformat(s[:10])


def normalize_provider_a(raw: dict[str, Any]) -> dict[str, Any]:
    """
    Normalize a single Provider A event to unified shape.
    Provider A: event_id, ticker, type, date, time, title, metadata, details.
    """
    event_type_str = raw.get("type", "earnings")
    event_type = EventType(event_type_str) if event_type_str in (e.value for e in EventType) else EventType.EARNINGS
    event_date = _parse_date(raw["date"])
    details = dict(raw.get("details") or {})
    if raw.get("metadata"):
        details["_source_metadata"] = raw["metadata"]
    return {
        "symbol": raw["ticker"].strip().upper(),
        "event_type": event_type,
        "event_date": event_date,
        "title": (raw.get("title") or "").strip() or f"{raw['ticker']} {event_type_str}",
        "details": details,
    }


def normalize_provider_a_batch(raw_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize a list of Provider A events."""
    return [normalize_provider_a(e) for e in raw_events]


def normalize_provider_b(raw: dict[str, Any]) -> dict[str, Any]:
    """
    Normalize a single Provider B event to unified shape.
    Provider B: id, instrument.symbol, event.category, event.scheduled_at, event.title, event.*_data.
    """
    category = raw.get("event", {}).get("category", "earnings_release")
    event_type = PROVIDER_B_CATEGORY_MAP.get(category, EventType.EARNINGS)
    scheduled = raw.get("event", {}).get("scheduled_at", "")
    event_date = _parse_date(scheduled) if scheduled else date.today()
    symbol = (raw.get("instrument", {}).get("symbol") or "").strip().upper()
    title = (raw.get("event", {}).get("title") or "").strip() or f"{symbol} {category.replace('_', ' ')}"

    details: dict[str, Any] = {}
    event_obj = raw.get("event", {})
    if "earnings_data" in event_obj:
        details.update(event_obj["earnings_data"])
    if "dividend_data" in event_obj:
        details.update(event_obj["dividend_data"])
    if "economic_data" in event_obj:
        details.update(event_obj["economic_data"])
    if raw.get("provider_metadata"):
        details["_source_metadata"] = raw["provider_metadata"]

    return {
        "symbol": symbol,
        "event_type": event_type,
        "event_date": event_date,
        "title": title,
        "details": details,
    }


def normalize_provider_b_batch(raw_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize a list of Provider B events (one page)."""
    return [normalize_provider_b(e) for e in raw_events]
