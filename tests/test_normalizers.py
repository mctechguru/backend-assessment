from datetime import date

import pytest

from app.models.event import EventType
from app.services.normalizers import (
    normalize_provider_a,
    normalize_provider_a_batch,
    normalize_provider_b,
    normalize_provider_b_batch,
)


def test_normalize_provider_a():
    raw = {
        "event_id": "pa-AAPL-earnings-202602",
        "ticker": "AAPL",
        "type": "earnings",
        "date": "2026-02-20",
        "time": "10:30:00",
        "title": "Q1 2026 Earnings Release",
        "metadata": {"source": "provider_a", "confidence": 0.9},
        "details": {"eps_estimate": 1.5, "revenue_estimate": 100_000_000_000},
    }
    out = normalize_provider_a(raw)
    assert out["symbol"] == "AAPL"
    assert out["event_type"] == EventType.EARNINGS
    assert out["event_date"] == date(2026, 2, 20)
    assert out["title"] == "Q1 2026 Earnings Release"
    assert out["details"]["eps_estimate"] == 1.5
    assert "_source_metadata" in out["details"]


def test_normalize_provider_a_dividend():
    raw = {
        "event_id": "pa-MSFT-dividend-202603",
        "ticker": "msft",
        "type": "dividend",
        "date": "2026-03-15",
        "time": None,
        "title": "MSFT Dividend",
        "metadata": {},
        "details": {"amount": 0.75},
    }
    out = normalize_provider_a(raw)
    assert out["symbol"] == "MSFT"
    assert out["event_type"] == EventType.DIVIDEND
    assert out["event_date"] == date(2026, 3, 15)


def test_normalize_provider_a_batch():
    raw_list = [
        {"event_id": "1", "ticker": "AAPL", "type": "earnings", "date": "2026-02-20", "title": "Earnings"},
        {"event_id": "2", "ticker": "MSFT", "type": "split", "date": "2026-03-01", "title": "Split"},
    ]
    out = normalize_provider_a_batch(raw_list)
    assert len(out) == 2
    assert out[0]["event_type"] == EventType.EARNINGS
    assert out[1]["event_type"] == EventType.SPLIT


def test_normalize_provider_b():
    raw = {
        "id": "pb_AAPL_earnings_release_20260220_1234",
        "instrument": {"symbol": "AAPL", "exchange": "NASDAQ"},
        "event": {
            "category": "earnings_release",
            "scheduled_at": "2026-02-20T14:00:00Z",
            "title": "AAPL - Earnings Release",
            "earnings_data": {"eps_consensus": 2.0, "period": "FY2026Q1"},
        },
        "provider_metadata": {"source": "provider_b"},
    }
    out = normalize_provider_b(raw)
    assert out["symbol"] == "AAPL"
    assert out["event_type"] == EventType.EARNINGS
    assert out["event_date"] == date(2026, 2, 20)
    assert out["title"] == "AAPL - Earnings Release"
    assert out["details"].get("eps_consensus") == 2.0
    assert out["details"].get("period") == "FY2026Q1"


def test_normalize_provider_b_economic():
    raw = {
        "id": "pb_CPI_economic_20260301_5678",
        "instrument": {"symbol": "US", "exchange": "NYSE"},
        "event": {
            "category": "economic_indicator",
            "scheduled_at": "2026-03-01T09:00:00Z",
            "title": "CPI Release",
            "economic_data": {"indicator_name": "CPI", "forecast_value": 2.5},
        },
        "provider_metadata": {},
    }
    out = normalize_provider_b(raw)
    assert out["event_type"] == EventType.ECONOMIC
    assert out["event_date"] == date(2026, 3, 1)
    assert out["details"].get("indicator_name") == "CPI"


def test_normalize_provider_b_batch():
    raw_list = [
        {
            "id": "1",
            "instrument": {"symbol": "AAPL"},
            "event": {"category": "dividend_payment", "scheduled_at": "2026-04-01T00:00:00Z", "title": "Div"},
        },
    ]
    out = normalize_provider_b_batch(raw_list)
    assert len(out) == 1
    assert out[0]["event_type"] == EventType.DIVIDEND
    assert out[0]["symbol"] == "AAPL"
