import type { SearchOut } from "@mp-scanner/shared-types";
import { describe, expect, it } from "vitest";
import {
  DEFAULT_NOTIFICATIONS,
  emptyValues,
  fromSearch,
  mapFieldErrors,
  toPayload,
} from "~/features/searches/formModel";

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
      location: null,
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
    expect(v.state).toBe("Selangor");
    expect(toPayload(v)).toMatchObject({
      interval_seconds: 420,
      duration_seconds: 86400,
      price_min: 2500,
      location: { country: "MY", state: "Selangor", radius_km: 50 },
      condition: ["used", "like_new"],
    });
  });

  it("maps API error locations to form fields", () => {
    expect(
      mapFieldErrors({
        price_max: "must be >= price_min",
        "keywords.0": "too long",
        "location.radius_km": "bad",
        x: "?",
      }),
    ).toEqual({ priceMax: "must be >= price_min", keywords: "too long", radiusKm: "bad", _: "?" });
  });
});
