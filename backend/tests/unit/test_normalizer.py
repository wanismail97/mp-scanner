from decimal import Decimal

from connectors.base.models import NormalizedListing, Seller
from modules.listings.normalizer import (
    canonicalize_url,
    compute_fingerprint,
    normalize_condition,
    prepare_listing,
)


def make(**kw: object) -> NormalizedListing:
    base: dict[str, object] = {"marketplace": "mock", "title": "  iPhone   15 Pro  ", "price": 1200}
    base.update(kw)
    return NormalizedListing.model_validate(base)


def test_canonical_url_strips_tracking_and_fragment() -> None:
    url = "HTTPS://Example.com/item/123/?utm_source=fb&ref=abc&color=red#photos"
    assert canonicalize_url(url) == "https://example.com/item/123?color=red"
    assert canonicalize_url("not a url") is None
    assert canonicalize_url(None) is None


def test_condition_aliases() -> None:
    assert normalize_condition("Brand New") == "new"
    assert normalize_condition("Second Hand") == "used"
    assert normalize_condition("Used - Like New") == "like_new"
    assert normalize_condition(None) is None


def test_prepare_cleans_fields() -> None:
    p = prepare_listing(make(currency="myr", condition="Terpakai", price=Decimal("1200.5")))
    assert p.listing.title == "iPhone 15 Pro"
    assert p.listing.currency == "MYR"
    assert p.listing.condition == "used"
    assert p.listing.price == Decimal("1200.50")


def test_fingerprint_stable_under_formatting() -> None:
    a = compute_fingerprint(make(title="iPhone 15 Pro!", seller=Seller(name="Ali")))
    b = compute_fingerprint(make(title="iphone  15  pro", seller=Seller(name="ALI")))
    c = compute_fingerprint(make(title="iPhone 15 Pro", price=1100))
    assert a == b
    assert a != c


def test_content_hash_ignores_price() -> None:
    def h(item: NormalizedListing) -> str:
        return prepare_listing(item).content_hash

    assert h(make(price=1)) == h(make(price=2))
    assert h(make()) != h(make(description="x"))
