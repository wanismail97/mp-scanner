"""Several search areas: matching, schema folding and connector areas."""

import pytest
from pydantic import ValidationError

from api.schemas.searches import SearchCreate, SearchUpdate
from connectors.base.models import NormalizedListing, SearchCriteria, SearchLocation
from modules.matching.engine import MatchProfile, _location_rule
from modules.matching.places import state_places


def located(location: str | None) -> NormalizedListing:
    return NormalizedListing(marketplace="mock", title="Proton S70 1.6 auto", location=location)


def location_rule(profile: MatchProfile, item: NormalizedListing) -> tuple[bool, str]:
    passed, _score, reason = _location_rule(profile, item)
    return passed, reason


ANY = MatchProfile(alternative_keywords=("proton s70",))
PAHANG = MatchProfile(
    alternative_keywords=("proton s70",), locations=(SearchLocation(state="Pahang"),)
)
TWO = MatchProfile(
    alternative_keywords=("proton s70",),
    locations=(SearchLocation(state="Pahang"), SearchLocation(state="Pulau Pinang")),
)


@pytest.mark.parametrize(
    ("text", "passes"),
    [
        ("Kuantan", True),  # town only, no state name: still Pahang
        ("Temerloh, Pahang", True),
        ("Cameron Highlands", True),
        ("Kuala Lumpur", False),
        ("Shah Alam, Selangor", False),
    ],
)
def test_state_area_accepts_its_towns(text: str, passes: bool) -> None:
    assert location_rule(PAHANG, located(text))[0] is passes


def test_listing_matches_when_in_any_area() -> None:
    assert location_rule(TWO, located("Kuantan"))[0]
    assert location_rule(TWO, located("Bukit Mertajam"))[0]
    assert location_rule(TWO, located("George Town, Penang"))[0]
    passed, reason = location_rule(TWO, located("Ipoh, Perak"))
    assert not passed and "2 search areas" in reason


def test_no_area_or_unknown_location() -> None:
    assert location_rule(ANY, located("Kuching"))[0]
    passed, reason = location_rule(PAHANG, located(None))
    assert passed and reason == "listing location unknown"


def test_state_places_ignores_case_and_unknown_states() -> None:
    assert "Kuantan" in state_places("pahang")
    assert state_places("Narnia") == ()


BODY = {"name": "S70", "keywords": ["proton s70"], "marketplaces": ["mock"]}


def test_single_location_is_folded_into_locations() -> None:
    body = SearchCreate.model_validate({**BODY, "location": {"state": "Pahang"}})
    assert [loc.state for loc in body.locations] == ["Pahang"] and body.location is None
    body = SearchCreate.model_validate(
        {**BODY, "locations": [{"state": "Pahang"}, {"state": "Johor"}, {"state": "Pahang"}]}
    )
    assert [loc.state for loc in body.locations] == ["Pahang", "Johor"]  # duplicate dropped
    assert SearchCreate.model_validate(BODY).locations == []
    with pytest.raises(ValidationError, match="either location or locations"):
        SearchCreate.model_validate(
            {**BODY, "location": {"state": "Kedah"}, "locations": [{"state": "Johor"}]}
        )
    with pytest.raises(ValidationError):
        SearchCreate.model_validate({**BODY, "locations": [{"state": f"S{i}"} for i in range(21)]})


def test_update_locations_forms() -> None:
    assert SearchUpdate.model_validate({"name": "x"}).locations_update() is None
    assert SearchUpdate.model_validate({"location": None}).locations_update() == []
    assert SearchUpdate.model_validate({"locations": []}).locations_update() == []
    one = SearchUpdate.model_validate({"location": {"state": "Perak"}}).locations_update()
    assert one is not None and [loc.state for loc in one] == ["Perak"]
    with pytest.raises(ValidationError, match="either location or locations"):
        SearchUpdate.model_validate({"location": None, "locations": []})


def test_criteria_areas() -> None:
    anywhere = SearchCriteria(keywords=["x"])
    assert anywhere.areas() == [anywhere]
    two = SearchCriteria(
        keywords=["x"], locations=[SearchLocation(state="Pahang"), SearchLocation(state="Johor")]
    )
    assert [a.location.state for a in two.areas() if a.location] == ["Pahang", "Johor"]
