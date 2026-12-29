"""Several search areas through the API, scheduler and worker."""

import httpx
from sqlalchemy import select

from core.database import session_scope
from core.models import Listing, ListingMatch
from tests.integration.conftest import (
    create_and_start,
    drain,
    mock_item,
    scheduler_tick,
    set_mock_config,
)

ITEMS = [
    mock_item("kd", "iPhone 15 Pro Kedah", 1000, state="Kedah"),
    mock_item("kt", "iPhone 15 Pro Kuantan", 1000, state=None, area="Kuantan"),
    mock_item("pn", "iPhone 15 Pro Penang", 1000, state="Penang"),
    mock_item("pk", "iPhone 15 Pro Perak", 1000, state="Perak"),
]
AREAS = [{"state": "Pahang"}, {"state": "Pulau Pinang", "radius_km": 30}]


async def matched_titles() -> set[str]:
    async with session_scope() as s:
        rows = await s.execute(select(Listing.title).join(ListingMatch))
        return {r[0] for r in rows}


async def test_search_with_several_areas_matches_any_of_them(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    body = await create_and_start(client, location=None, locations=AREAS)
    assert [a["state"] for a in body["locations"]] == ["Pahang", "Pulau Pinang"]
    assert body["location"]["state"] == "Pahang"  # first area, single-area form
    await scheduler_tick()
    await drain()
    # Kuantan has no state name but is in Pahang; Penang is Pulau Pinang's other name.
    assert await matched_titles() == {"iPhone 15 Pro Kuantan", "iPhone 15 Pro Penang"}


async def test_anywhere_matches_every_area(client: httpx.AsyncClient) -> None:
    await set_mock_config({"items": ITEMS})
    body = await create_and_start(client, location=None)
    assert body["locations"] == [] and body["location"] is None
    await scheduler_tick()
    await drain()
    assert len(await matched_titles()) == 4


async def test_update_and_templates_keep_areas(client: httpx.AsyncClient) -> None:
    r = await client.post(
        "/api/v1/searches",
        json={"name": "S70", "keywords": ["proton s70"], "marketplaces": ["mock"]},
    )
    assert r.status_code == 201 and r.json()["locations"] == []
    sid = r.json()["id"]

    r = await client.patch(f"/api/v1/searches/{sid}", json={"locations": AREAS})
    assert [a["state"] for a in r.json()["locations"]] == ["Pahang", "Pulau Pinang"]
    r = await client.patch(f"/api/v1/searches/{sid}", json={"name": "S70 renamed"})
    assert len(r.json()["locations"]) == 2  # untouched when not sent
    r = await client.patch(f"/api/v1/searches/{sid}", json={"location": {"state": "Johor"}})
    assert [a["state"] for a in r.json()["locations"]] == ["Johor"]
    r = await client.patch(f"/api/v1/searches/{sid}", json={"location": None, "locations": []})
    assert r.status_code == 422
    r = await client.patch(f"/api/v1/searches/{sid}", json={"locations": AREAS})

    r = await client.post(f"/api/v1/searches/{sid}/template", json={"name": "S70 areas"})
    assert r.status_code == 201
    criteria = r.json()["criteria"]
    assert [a["state"] for a in criteria["locations"]] == ["Pahang", "Pulau Pinang"]
    assert criteria["location"] is None

    r = await client.post(
        "/api/v1/templates",
        json={
            "name": "Old form",
            "criteria": {
                "keywords": ["x"],
                "marketplaces": ["mock"],
                "location": {"state": "Kedah"},
            },
        },
    )
    assert r.status_code == 201
    assert [a["state"] for a in r.json()["criteria"]["locations"]] == ["Kedah"]
    assert r.json()["criteria"]["location"] is None
