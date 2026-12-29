import type { SearchOut } from "@mp-scanner/shared-types";
import { describe, expect, it } from "vitest";
import {
  DEFAULT_NOTIFICATIONS,
  describeAreas,
  emptyValues,
  fromCriteria,
  fromSearch,
  mapFieldErrors,
  toPayload,
} from "./searchForm";

const search: SearchOut = {
  id: "s1",
  name: "iPhone 15 Pro",
  status: "active",
  keywords: ["iPhone 15 Pro"],
  required_keywords: ["256GB"],
  exclude_keywords: ["broken"],
  price_min: "2500.00",
  price_max: "4200.00",
  currency: "MYR",
  locations: [
    { country: "MY", state: "Selangor", city: null, radius_km: 50, coordinates: null },
    { country: "MY", state: "Pahang", city: null, radius_km: 50, coordinates: null },
  ],
  location: { country: "MY", state: "Selangor", city: null, radius_km: 50, coordinates: null },
  condition: ["used", "like_new"],
  marketplaces: ["mock"],
  notifications: ["new_listing", "price_drop"],
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
  schedule: {
    status: "active",
    interval_seconds: 420,
    duration_seconds: 86400,
    starts_at: "2026-12-01T00:00:00Z",
    ends_at: "2026-12-02T00:00:00Z",
    next_run_at: "2026-12-01T00:07:00Z",
    last_run_at: null,
  },
} as SearchOut;

describe("search form model", () => {
  it("builds the API payload from form values", () => {
    const v = {
      ...emptyValues(["mock"]),
      name: "  Switch OLED ",
      keywords: ["switch oled"],
      priceMax: "900",
    };
    expect(toPayload(v)).toEqual({
      name: "Switch OLED",
      keywords: ["switch oled"],
      required_keywords: [],
      exclude_keywords: [],
      price_min: null,
      price_max: 900,
      currency: "MYR",
      locations: [],
      condition: [],
      marketplaces: ["mock"],
      interval_seconds: 300,
      duration_seconds: 86400,
      notifications: DEFAULT_NOTIFICATIONS,
    });
  });

  it("maps custom interval, custom duration and until-stopped", () => {
    const base = emptyValues();
    expect(
      toPayload({
        ...base,
        interval: "custom",
        customIntervalMinutes: "7",
        duration: "custom",
        customDurationHours: "2",
      }),
    ).toMatchObject({ interval_seconds: 420, duration_seconds: 7200 });
    expect(toPayload({ ...base, duration: "until_stopped" }).duration_seconds).toBeNull();
  });

  it("keeps non-numeric prices as NaN so the API rejects them instead of silently dropping", () => {
    expect(Number.isNaN(toPayload({ ...emptyValues(), priceMin: "abc" }).price_min)).toBe(true);
  });

  it("round-trips an existing search, using custom when the interval is not a preset", () => {
    const v = fromSearch(search);
    expect(v.interval).toBe("custom");
    expect(v.customIntervalMinutes).toBe("7");
    expect(v.duration).toBe(86400);
    expect(v.priceMin).toBe("2500");
    expect(v.states).toEqual(["Selangor", "Pahang"]);
    expect(v.radiusKm).toBe("50");
    expect(toPayload(v)).toMatchObject({
      interval_seconds: 420,
      duration_seconds: 86400,
      price_min: 2500,
      locations: [
        { country: "MY", state: "Selangor", radius_km: 50 },
        { country: "MY", state: "Pahang", radius_km: 50 },
      ],
      condition: ["used", "like_new"],
    });
  });

  it("sends one area per selected state with the shared radius", () => {
    const v = { ...emptyValues(["mock"]), keywords: ["x"], states: ["Johor", "Kedah"], radiusKm: "" };
    expect(toPayload(v).locations).toEqual([
      { country: "MY", state: "Johor", radius_km: null },
      { country: "MY", state: "Kedah", radius_km: null },
    ]);
  });

  it("reads the older single-location form from a saved template", () => {
    const v = fromCriteria({
      keywords: ["x"],
      marketplaces: ["mock"],
      currency: "MYR",
      interval_seconds: 300,
      duration_seconds: 86400,
      location: { state: "Perak", radius_km: 20 },
    });
    expect(v.states).toEqual(["Perak"]);
    expect(v.radiusKm).toBe("20");
  });

  it("describes search areas", () => {
    expect(describeAreas([])).toBe("Anywhere in Malaysia");
    expect(describeAreas(null)).toBe("Anywhere in Malaysia");
    expect(describeAreas(search.locations)).toBe("Selangor, Pahang · 50 km");
    expect(describeAreas([{ state: "Johor" }, { state: "Kedah", radius_km: 30 }])).toBe(
      "Johor, Kedah · 30 km",
    );
  });

  it("maps API error locations to form fields", () => {
    expect(
      mapFieldErrors({
        price_max: "must be >= price_min",
        "keywords.0": "too long",
        "locations.1.radius_km": "bad",
        x: "?",
      }),
    ).toEqual({ priceMax: "must be >= price_min", keywords: "too long", radiusKm: "bad", _: "?" });
    expect(mapFieldErrors({ "location.state": "x" })).toEqual({ states: "x" });
  });
});
