"""Engine-side listing normalizer.

Connectors already return `NormalizedListing`; this step enforces engine-wide rules so
that every listing is stored the same way regardless of connector:
whitespace, currency case, condition vocabulary, canonical URL, fingerprint and content hash.
"""

import hashlib
import re
from decimal import Decimal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import BaseModel

from connectors.base.models import NormalizedListing

_WS = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^\w]+", re.UNICODE)

TRACKING_PARAMS = frozenset(
    {"ref", "referral", "referrer", "source", "fbclid", "gclid", "mibextid", "tracking_id"}
)
TRACKING_PREFIXES = ("utm_",)

CONDITION_ALIASES: dict[str, str] = {
    "new": "new",
    "brand new": "new",
    "brand_new": "new",
    "baru": "new",
    "like new": "like_new",
    "like_new": "like_new",
    "used - like new": "like_new",
    "used_like_new": "like_new",
    "used - good": "used",
    "used_good": "used",
    "used - fair": "used",
    "used_fair": "used",
    "lightly used": "used",
    "well used": "used",
    "heavily used": "used",
    "used": "used",
    "second hand": "used",
    "secondhand": "used",
    "pre-owned": "used",
    "preowned": "used",
    "terpakai": "used",
    "refurbished": "refurbished",
    "for parts": "for_parts",
    "for_parts": "for_parts",
}


class PreparedListing(BaseModel):
    listing: NormalizedListing
    canonical_url: str | None
    fingerprint: str
    content_hash: str


def clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = _WS.sub(" ", value).strip()
    return cleaned or None


def normalize_condition(value: str | None) -> str | None:
    if not value:
        return None
    key = _WS.sub(" ", value.strip().lower())
    return CONDITION_ALIASES.get(key, key.replace(" ", "_"))


def canonicalize_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url.strip())
    if not parts.scheme or not parts.netloc:
        return None
    query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith(TRACKING_PREFIXES)
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), path, urlencode(sorted(query)), "")
    )


def _norm_token_string(value: str | None) -> str:
    if not value:
        return ""
    return " ".join(_NON_WORD.sub(" ", value.lower()).split())


def compute_fingerprint(listing: NormalizedListing) -> str:
    """Fallback identity when neither external ID nor URL is available (blueprint 8.3)."""
    price = f"{listing.price:.2f}" if listing.price is not None else ""
    parts = [
        listing.marketplace,
        _norm_token_string(listing.title),
        price,
        listing.currency,
        _norm_token_string(listing.location),
        _norm_token_string(listing.seller.name),
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def compute_content_hash(listing: NormalizedListing) -> str:
    """Hash of user-visible content other than price; a change means 'listing updated'."""
    parts = [
        listing.title,
        listing.description or "",
        listing.condition or "",
        listing.location or "",
        listing.image_url or "",
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def prepare_listing(listing: NormalizedListing) -> PreparedListing:
    price = listing.price.quantize(Decimal("0.01")) if listing.price is not None else None
    cleaned = listing.model_copy(
        update={
            "external_id": clean_text(listing.external_id),
            "title": clean_text(listing.title) or listing.title,
            "description": clean_text(listing.description),
            "price": price,
            "currency": listing.currency.strip().upper(),
            "condition": normalize_condition(listing.condition),
            "location": clean_text(listing.location),
            "url": listing.url.strip() if listing.url else None,
        }
    )
    return PreparedListing(
        listing=cleaned,
        canonical_url=canonicalize_url(cleaned.url),
        fingerprint=compute_fingerprint(cleaned),
        content_hash=compute_content_hash(cleaned),
    )
