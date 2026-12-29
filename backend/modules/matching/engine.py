"""Matching engine and Deal Score (blueprint section 8).

Pure functions with no I/O so the rules are easy to test. The Deal Score measures how
well a listing fits the user's criteria; it is not a guarantee of product or seller quality.
"""

import math
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

from connectors.base.models import Coordinates, NormalizedListing, SearchLocation
from modules.matching.keywords import TextIndex, keyword_in
from modules.matching.market import MIN_MARKET_SAMPLES, MarketReference
from modules.matching.places import state_places

WEIGHTS = {"keyword": 30, "price": 30, "location": 15, "condition": 15, "freshness": 10}

CONDITION_FAMILY = {"like_new": "used", "refurbished": "used"}

# Smart Deal Score: price / market median at or below FULL_SCORE_RATIO earns the full price
# points, at or above ZERO_SCORE_RATIO none; linear in between (1.0 = median = half points).
FULL_SCORE_RATIO = 0.7
ZERO_SCORE_RATIO = 1.3


@dataclass(frozen=True)
class MatchProfile:
    required_keywords: tuple[str, ...] = ()
    alternative_keywords: tuple[str, ...] = ()
    excluded_keywords: tuple[str, ...] = ()
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    currency: str = "MYR"
    # Search areas: a listing must be in one of them. Empty = anywhere.
    locations: tuple[SearchLocation, ...] = ()
    conditions: tuple[str, ...] = ()
    marketplaces: tuple[str, ...] = ()
    market: MarketReference | None = None


@dataclass
class MatchResult:
    matched: bool
    score: int = 0
    breakdown: dict[str, float] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


def market_comparison(profile: MatchProfile, listing: NormalizedListing) -> dict[str, Any] | None:
    """Listing price relative to the market median, when there is a usable reference."""
    m = profile.market
    if (
        m is None
        or m.samples < MIN_MARKET_SAMPLES
        or m.median <= 0
        or listing.price is None
        or listing.currency != m.currency
    ):
        return None
    ratio = float(listing.price / m.median)
    return {
        "price_basis": "market",
        "market_median": str(m.median),
        "market_samples": m.samples,
        "price_vs_market_pct": round((ratio - 1) * 100, 1),
        "ratio": ratio,
    }


def haversine_km(a: Coordinates, b: Coordinates) -> float:
    r = 6371.0088
    p1, p2 = math.radians(a.lat), math.radians(b.lat)
    dp, dl = p2 - p1, math.radians(b.lon - a.lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def _keyword_rule(profile: MatchProfile, listing: NormalizedListing) -> tuple[bool, float, str]:
    full = TextIndex.build(listing.title, listing.description)
    title = TextIndex.build(listing.title)

    for kw in profile.excluded_keywords:
        if keyword_in(kw, full):
            return False, 0, f"excluded keyword '{kw}'"
    for kw in profile.required_keywords:
        if not keyword_in(kw, full):
            return False, 0, f"missing required keyword '{kw}'"
    if profile.alternative_keywords and not any(
        keyword_in(kw, full) for kw in profile.alternative_keywords
    ):
        return False, 0, "no keyword matched"

    positive = profile.required_keywords + profile.alternative_keywords
    if not positive:
        return True, WEIGHTS["keyword"] / 2, "no keywords configured"
    in_title = [kw for kw in positive if keyword_in(kw, title)]
    if profile.required_keywords and all(keyword_in(k, title) for k in profile.required_keywords):
        return True, WEIGHTS["keyword"], "keywords in title"
    if in_title:
        return True, WEIGHTS["keyword"], "keyword in title"
    return True, WEIGHTS["keyword"] * 0.6, "keyword in description only"


def _price_rule(profile: MatchProfile, listing: NormalizedListing) -> tuple[bool, float, str]:
    w = WEIGHTS["price"]
    has_filter = profile.price_min is not None or profile.price_max is not None
    price = listing.price
    if price is None:
        return (False, 0, "listing has no price") if has_filter else (True, 0, "no price")
    if has_filter and listing.currency != profile.currency:
        return False, 0, f"currency {listing.currency} != {profile.currency}"
    lo, hi = profile.price_min, profile.price_max
    if lo is not None and price < lo:
        return False, 0, f"price {price} below minimum {lo}"
    if hi is not None and price > hi:
        return False, 0, f"price {price} above maximum {hi}"
    market = market_comparison(profile, listing)
    if market is not None:
        span = ZERO_SCORE_RATIO - FULL_SCORE_RATIO
        fraction = min(max((ZERO_SCORE_RATIO - market["ratio"]) / span, 0.0), 1.0)
        pct = market["price_vs_market_pct"]
        side = "below" if pct < 0 else "above"
        return True, w * fraction, f"{abs(pct)}% {side} market median {market['market_median']}"
    if lo is not None and hi is not None:
        ratio = float((hi - price) / (hi - lo)) if hi > lo else 1.0
        return True, w / 3 + (2 * w / 3) * ratio, "price within range"
    if hi is not None:
        ratio = float((hi - price) / hi) if hi > 0 else 0.0
        return True, w / 3 + (2 * w / 3) * ratio, "price below maximum"
    return True, w / 2, "price above minimum" if lo is not None else "no price filter"


def _area_rule(loc: SearchLocation, listing: NormalizedListing) -> tuple[bool, float, str]:
    w = WEIGHTS["location"]
    if loc.coordinates and loc.radius_km and listing.coordinates:
        distance = haversine_km(loc.coordinates, listing.coordinates)
        if distance > loc.radius_km:
            return False, 0, f"{distance:.1f} km outside radius {loc.radius_km} km"
        return True, w / 3 + (2 * w / 3) * (1 - distance / loc.radius_km), f"{distance:.1f} km"
    if not listing.location:
        return True, w / 3, "listing location unknown"
    text = TextIndex.build(listing.location)
    wanted = [p for p in (loc.city, loc.state) if p]
    places = [*wanted, *(state_places(loc.state) if loc.state else ())]
    if any(keyword_in(p, text) for p in places):
        return True, w, "location matched"
    return False, 0, f"location '{listing.location}' not in {wanted}"


def _location_rule(profile: MatchProfile, listing: NormalizedListing) -> tuple[bool, float, str]:
    """The listing must be in one of the search areas; the best-scoring area counts."""
    areas = [a for a in profile.locations if a.state or a.city or a.coordinates]
    if not areas:
        return True, WEIGHTS["location"], "no location filter"
    results = [_area_rule(a, listing) for a in areas]
    passed = [r for r in results if r[0]]
    if passed:
        return max(passed, key=lambda r: r[1])
    if len(results) == 1:
        return results[0]
    return False, 0, f"location '{listing.location}' not in any of {len(results)} search areas"


def _condition_rule(profile: MatchProfile, listing: NormalizedListing) -> tuple[bool, float, str]:
    w = WEIGHTS["condition"]
    if not profile.conditions:
        return True, w, "no condition filter"
    cond = listing.condition
    if cond is None:
        return True, w / 2, "condition unknown"
    if cond in profile.conditions:
        return True, w, "condition matched"
    if CONDITION_FAMILY.get(cond) in profile.conditions:
        return True, w * 0.8, f"condition {cond} counts as {CONDITION_FAMILY[cond]}"
    return False, 0, f"condition {cond} not in {list(profile.conditions)}"


def _freshness_score(listing: NormalizedListing, first_seen_at: datetime, now: datetime) -> float:
    reference = listing.source_created_at or first_seen_at
    age_hours = max((now - reference).total_seconds() / 3600, 0)
    for limit, fraction in ((1, 1.0), (6, 0.8), (24, 0.5), (72, 0.2)):
        if age_hours <= limit:
            return WEIGHTS["freshness"] * fraction
    return 0.0


def evaluate(
    profile: MatchProfile,
    listing: NormalizedListing,
    *,
    first_seen_at: datetime,
    now: datetime,
) -> MatchResult:
    if profile.marketplaces and listing.marketplace not in profile.marketplaces:
        return MatchResult(False, reasons=[f"marketplace {listing.marketplace} not selected"])

    breakdown: dict[str, float] = {}
    reasons: list[str] = []
    for name, rule in (
        ("keyword", _keyword_rule),
        ("price", _price_rule),
        ("location", _location_rule),
        ("condition", _condition_rule),
    ):
        ok, score, reason = rule(profile, listing)
        reasons.append(f"{name}: {reason}")
        if not ok:
            return MatchResult(False, reasons=reasons)
        breakdown[name] = round(score, 2)

    breakdown["freshness"] = round(_freshness_score(listing, first_seen_at, now), 2)
    total = round(sum(breakdown.values()))
    market = market_comparison(profile, listing)
    if market is not None:
        market.pop("ratio")
        details: dict[str, Any] = market
    else:
        details = {"price_basis": "range"}
    return MatchResult(
        True, score=min(total, 100), breakdown=breakdown, reasons=reasons, details=details
    )
