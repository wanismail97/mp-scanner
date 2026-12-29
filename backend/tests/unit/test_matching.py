from datetime import UTC, datetime, timedelta
from decimal import Decimal

from connectors.base.models import Coordinates, NormalizedListing, SearchLocation
from modules.matching.engine import MatchProfile, MatchResult, evaluate, haversine_km
from modules.matching.keywords import TextIndex, keyword_in

NOW = datetime(2026, 12, 28, 22, 0, tzinfo=UTC)

PROFILE = MatchProfile(
    alternative_keywords=("iPhone 15 Pro", "15 Pro 256GB"),
    excluded_keywords=("parts", "broken", "screen only"),
    price_min=Decimal("500"),
    price_max=Decimal("1500"),
    currency="MYR",
    locations=(SearchLocation(country="MY", state="Kedah", radius_km=50),),
    conditions=("used", "new"),
    marketplaces=("mock",),
)


def listing(**kw: object) -> NormalizedListing:
    base: dict[str, object] = {
        "marketplace": "mock",
        "external_id": "1",
        "title": "iPhone 15 Pro 256GB Natural Titanium",
        "price": Decimal("1200"),
        "currency": "MYR",
        "condition": "used",
        "location": "Alor Setar, Kedah",
    }
    base.update(kw)
    return NormalizedListing.model_validate(base)


def run(item: NormalizedListing, profile: MatchProfile = PROFILE) -> MatchResult:
    return evaluate(profile, item, first_seen_at=NOW, now=NOW)


def test_keyword_tokens_and_compact_form() -> None:
    idx = TextIndex.build("Apple iPhone 15 Pro 256 GB")
    assert keyword_in("iphone 15 pro", idx)
    assert keyword_in("15 Pro 256GB", idx)
    assert not keyword_in("iPhone 14", idx)


def test_full_match_scores_within_bounds() -> None:
    r = run(listing())
    assert r.matched
    assert 0 < r.score <= 100
    assert set(r.breakdown) == {"keyword", "price", "location", "condition", "freshness"}


def test_excluded_keyword_rejects() -> None:
    assert not run(listing(title="iPhone 15 Pro screen only")).matched
    assert not run(listing(description="selling for parts")).matched


def test_alternative_keyword_required() -> None:
    assert not run(listing(title="Samsung S24 Ultra")).matched


def test_required_keywords_all_needed() -> None:
    p = MatchProfile(required_keywords=("iphone", "256gb"))
    assert evaluate(p, listing(), first_seen_at=NOW, now=NOW).matched
    assert not evaluate(p, listing(title="iPhone 15 Pro 128GB"), first_seen_at=NOW, now=NOW).matched


def test_price_bounds_inclusive_and_exact() -> None:
    assert run(listing(price=Decimal("500"))).matched
    assert run(listing(price=Decimal("1500"))).matched
    assert not run(listing(price=Decimal("499.99"))).matched
    assert not run(listing(price=Decimal("1500.01"))).matched
    assert not run(listing(price=None)).matched


def test_cheaper_scores_higher() -> None:
    cheap = run(listing(price=Decimal("600")))
    pricey = run(listing(price=Decimal("1400")))
    assert cheap.breakdown["price"] > pricey.breakdown["price"]


def test_currency_mismatch_rejected() -> None:
    assert not run(listing(currency="SGD")).matched


def test_location_state_and_radius() -> None:
    assert not run(listing(location="Johor Bahru, Johor")).matched
    assert run(listing(location=None)).matched  # unknown location is not rejected
    centre = Coordinates(lat=6.1248, lon=100.3678)  # Alor Setar
    p = MatchProfile(locations=(SearchLocation(coordinates=centre, radius_km=50),))
    near = listing(coordinates=Coordinates(lat=6.0, lon=100.4), location=None)
    far = listing(coordinates=Coordinates(lat=1.4927, lon=103.7414), location=None)  # Johor Bahru
    assert evaluate(p, near, first_seen_at=NOW, now=NOW).matched
    assert not evaluate(p, far, first_seen_at=NOW, now=NOW).matched
    assert 500 < haversine_km(centre, far.coordinates) < 700  # type: ignore[arg-type]


def test_condition_filter() -> None:
    assert not run(listing(condition="for_parts")).matched
    assert run(listing(condition="like_new")).matched  # like-new counts as used
    assert run(listing(condition=None)).matched


def test_marketplace_filter() -> None:
    assert not run(listing(marketplace="other")).matched


def test_freshness() -> None:
    old = listing(source_created_at=NOW - timedelta(days=5))
    new = listing(source_created_at=NOW - timedelta(minutes=10))
    assert run(new).breakdown["freshness"] == 10
    assert run(old).breakdown["freshness"] == 0
