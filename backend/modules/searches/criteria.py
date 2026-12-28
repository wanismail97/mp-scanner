"""Translate a stored search profile into connector criteria and a match profile."""

from connectors.base.models import SearchCriteria, SearchLocation
from core.enums import KeywordKind
from core.models import SearchProfile
from modules.matching.engine import MatchProfile
from modules.matching.keywords import search_text


def _keywords(profile: SearchProfile, kind: KeywordKind) -> list[str]:
    return [k.keyword for k in profile.keywords if k.kind == kind]


def location_of(profile: SearchProfile) -> SearchLocation | None:
    return SearchLocation.model_validate(profile.location_json) if profile.location_json else None


def _queries(profile: SearchProfile, kind: KeywordKind) -> list[str]:
    """Keywords for marketplace queries: matching syntax ("…", *, ~) removed, duplicates dropped."""
    return list(dict.fromkeys(search_text(k) for k in _keywords(profile, kind)))


def build_criteria(profile: SearchProfile) -> SearchCriteria:
    return SearchCriteria(
        keywords=_queries(profile, KeywordKind.ALTERNATIVE),
        required_keywords=_queries(profile, KeywordKind.REQUIRED),
        exclude_keywords=_queries(profile, KeywordKind.EXCLUDED),
        price_min=profile.price_min,
        price_max=profile.price_max,
        currency=profile.currency,
        location=location_of(profile),
        condition=list(profile.condition_json or []),
    )


def build_match_profile(profile: SearchProfile) -> MatchProfile:
    return MatchProfile(
        required_keywords=tuple(_keywords(profile, KeywordKind.REQUIRED)),
        alternative_keywords=tuple(_keywords(profile, KeywordKind.ALTERNATIVE)),
        excluded_keywords=tuple(_keywords(profile, KeywordKind.EXCLUDED)),
        price_min=profile.price_min,
        price_max=profile.price_max,
        currency=profile.currency,
        location=location_of(profile),
        conditions=tuple(profile.condition_json or []),
        marketplaces=tuple(m.marketplace_id for m in profile.marketplaces),
    )
