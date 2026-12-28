"""Market price reference for the Smart Deal Score (Phase 5).

The reference is the median current price of listings this search profile has matched and
seen in the last `MARKET_WINDOW_DAYS` days, in the profile's currency. It is computed once per
scan job, before the listings are evaluated.
"""

import uuid
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.models import Listing, ListingMatch

MARKET_WINDOW_DAYS = 30
MIN_MARKET_SAMPLES = 5


@dataclass(frozen=True)
class MarketReference:
    median: Decimal
    samples: int
    currency: str


async def market_reference(
    session: AsyncSession, profile_id: uuid.UUID, currency: str
) -> MarketReference | None:
    since = func.now() - timedelta(days=MARKET_WINDOW_DAYS)
    row = (
        await session.execute(
            select(
                func.percentile_cont(0.5).within_group(Listing.price),
                func.count(Listing.id),
            )
            .join(ListingMatch, ListingMatch.listing_id == Listing.id)
            .where(
                ListingMatch.search_profile_id == profile_id,
                Listing.price.is_not(None),
                Listing.price > 0,
                Listing.currency == currency,
                Listing.last_seen_at >= since,
            )
        )
    ).one()
    median, samples = row
    if median is None or samples < MIN_MARKET_SAMPLES:
        return None
    return MarketReference(Decimal(str(median)).quantize(Decimal("0.01")), int(samples), currency)
