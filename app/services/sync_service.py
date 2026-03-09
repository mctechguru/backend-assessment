import asyncio
import logging
from typing import Any

from providers import ProviderA, ProviderB
from providers.provider_a import ProviderUnavailableError, RateLimitError as RateLimitErrorA
from providers.provider_b import ProviderTimeoutError, RateLimitError as RateLimitErrorB
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.repositories import EventRepository, SyncStateRepository
from app.schemas.sync import SyncResponse
from app.services.normalizers import normalize_provider_a_batch, normalize_provider_b_batch

logger = logging.getLogger(__name__)

# Rate limits: A 10/min => ~6s between calls; B 5/30s => 6s between calls
RATE_LIMIT_DELAY_A = 6.0
RATE_LIMIT_DELAY_B = 6.0
MAX_RETRIES = 2
RETRY_DELAYS = [1.0, 2.0]


async def _fetch_provider_a(symbols: list[str], api_key: str) -> list[dict[str, Any]]:
    """Fetch all events from Provider A for given symbols (with retries)."""
    for attempt in range(MAX_RETRIES + 1):
        try:
            async with ProviderA(api_key=api_key) as provider:
                return await provider.fetch_events(symbols, days_ahead=30)
        except (ProviderUnavailableError, RateLimitErrorA) as e:
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt]
                if getattr(e, "retry_after", None) is not None:
                    delay = min(delay, getattr(e, "retry_after", delay))
                await asyncio.sleep(delay)
            else:
                raise
    return []


async def _fetch_provider_b_all_pages(symbols: list[str], api_key: str) -> list[dict[str, Any]]:
    """Fetch all events from Provider B for given symbols (paginated, with retries)."""
    all_events: list[dict[str, Any]] = []
    cursor: str | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            async with ProviderB(api_key=api_key) as provider:
                while True:
                    result = await provider.fetch_events(
                        symbols,
                        days_ahead=30,
                        cursor=cursor,
                        page_size=20,
                    )
                    all_events.extend(result["events"])
                    pagination = result.get("pagination", {})
                    if not pagination.get("has_next"):
                        break
                    cursor = pagination.get("next_cursor")
                    if not cursor:
                        break
                    await asyncio.sleep(RATE_LIMIT_DELAY_B)
            return all_events
        except (ProviderTimeoutError, RateLimitErrorB) as e:
            if attempt < MAX_RETRIES:
                delay = RETRY_DELAYS[attempt]
                if getattr(e, "retry_after", None) is not None:
                    delay = min(delay, getattr(e, "retry_after", delay))
                await asyncio.sleep(delay)
            else:
                raise
    return all_events


async def run_sync(session: AsyncSession, symbols: list[str], force: bool) -> SyncResponse:
    """
    Sync events from both providers for the given symbols.
    If force=False, symbols synced in the last hour are skipped.
    """
    symbols = [s.strip().upper() for s in symbols if s.strip()]
    if not symbols:
        return SyncResponse(
            status="completed",
            symbols_synced=[],
            symbols_skipped=[],
            events_created=0,
            events_updated=0,
            errors=[],
        )

    sync_state_repo = SyncStateRepository(session)
    event_repo = EventRepository(session)

    if force:
        to_sync = list(symbols)
        skipped = []
    else:
        synced_recently = await sync_state_repo.get_symbols_synced_within_minutes(symbols, minutes=60)
        to_sync = [s for s in symbols if s not in synced_recently]
        skipped = [s for s in symbols if s in synced_recently]

    errors: list[str] = []
    all_normalized: list[dict[str, Any]] = []

    for symbol in to_sync:
        try:
            await asyncio.sleep(RATE_LIMIT_DELAY_A)
            events_a, events_b = await asyncio.gather(
                _fetch_provider_a([symbol], settings.provider_a_api_key),
                _fetch_provider_b_all_pages([symbol], settings.provider_b_api_key),
            )
            all_normalized.extend(normalize_provider_a_batch(events_a))
            all_normalized.extend(normalize_provider_b_batch(events_b))
        except Exception as e:
            errors.append(f"{symbol}: {e!s}")
            logger.exception("Sync failed for symbol %s", symbol)

    created, updated = 0, 0
    if all_normalized:
        created, updated = await event_repo.upsert_events_batch(all_normalized)

    if to_sync and not errors:
        await sync_state_repo.mark_synced(to_sync)

    status = "completed" if not errors else ("partial" if (created or updated) else "failed")
    return SyncResponse(
        status=status,
        symbols_synced=to_sync,
        symbols_skipped=skipped,
        events_created=created,
        events_updated=updated,
        errors=errors,
    )
