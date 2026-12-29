/**
 * Mapping between the New Scan form (blueprint 11.4) and the API payload.
 * Validation rules live in the API; the form shows the API's field errors.
 */
import type {
  Condition,
  LocationIn,
  NotificationEventType,
  SearchCreate,
  SearchCriteriaIn,
  SearchCriteriaOut,
  SearchOut,
} from "@mp-scanner/shared-types";

export const INTERVAL_PRESETS = [
  { label: "1 min", seconds: 60 },
  { label: "5 min", seconds: 300 },
  { label: "10 min", seconds: 600 },
  { label: "15 min", seconds: 900 },
  { label: "30 min", seconds: 1800 },
  { label: "1 hour", seconds: 3600 },
] as const;

export const DURATION_PRESETS = [
  { label: "1 hour", seconds: 3600 },
  { label: "6 hours", seconds: 21600 },
  { label: "12 hours", seconds: 43200 },
  { label: "24 hours", seconds: 86400 },
  { label: "3 days", seconds: 259200 },
  { label: "7 days", seconds: 604800 },
] as const;

export const CONDITIONS: { value: Condition; label: string }[] = [
  { value: "new", label: "New" },
  { value: "like_new", label: "Like new" },
  { value: "used", label: "Used" },
  { value: "refurbished", label: "Refurbished" },
  { value: "for_parts", label: "For parts" },
];

export const NOTIFICATION_TYPES: { value: NotificationEventType; label: string }[] = [
  { value: "new_listing", label: "New listing" },
  { value: "price_drop", label: "Price drop" },
  { value: "listing_updated", label: "Listing updated" },
  { value: "search_completed", label: "Each scan completed" },
  { value: "search_expired", label: "Search expired" },
  { value: "connector_error", label: "Connector error" },
  { value: "scan_recovery", label: "Scan recovery" },
];

/** Same defaults as the API uses when no preference is given. */
export const DEFAULT_NOTIFICATIONS: NotificationEventType[] = [
  "new_listing",
  "price_drop",
  "search_expired",
  "connector_error",
  "scan_recovery",
];

export const MALAYSIA_STATES = [
  "Johor",
  "Kedah",
  "Kelantan",
  "Melaka",
  "Negeri Sembilan",
  "Pahang",
  "Perak",
  "Perlis",
  "Pulau Pinang",
  "Sabah",
  "Sarawak",
  "Selangor",
  "Terengganu",
  "Kuala Lumpur",
  "Labuan",
  "Putrajaya",
] as const;

export type IntervalChoice = number | "custom";
export type DurationChoice = number | "custom" | "until_stopped";

export interface SearchFormValues {
  name: string;
  keywords: string[];
  requiredKeywords: string[];
  excludeKeywords: string[];
  marketplaces: string[];
  priceMin: string;
  priceMax: string;
  currency: string;
  /** Search areas (states); empty = anywhere in Malaysia. */
  states: string[];
  /** Radius around each selected state, in km; blank = the marketplace default. */
  radiusKm: string;
  conditions: Condition[];
  interval: IntervalChoice;
  customIntervalMinutes: string;
  duration: DurationChoice;
  customDurationHours: string;
  notifications: NotificationEventType[];
}

export function emptyValues(marketplaces: string[] = []): SearchFormValues {
  return {
    name: "",
    keywords: [],
    requiredKeywords: [],
    excludeKeywords: [],
    marketplaces,
    priceMin: "",
    priceMax: "",
    currency: "MYR",
    states: [],
    radiusKm: "",
    conditions: [],
    interval: 300,
    customIntervalMinutes: "",
    duration: 86400,
    customDurationHours: "",
    notifications: [...DEFAULT_NOTIFICATIONS],
  };
}

const isPreset = (list: readonly { seconds: number }[], s: number) => list.some((p) => p.seconds === s);

/** Areas of saved criteria: `locations`, or the older single `location`. */
function areasOf(c: { locations?: LocationIn[] | null; location?: LocationIn | null }): LocationIn[] {
  if (c.locations?.length) return c.locations;
  return c.location ? [c.location] : [];
}

/** "Pahang, Pulau Pinang · 30 km", or "Anywhere in Malaysia" when there is no area. */
export function describeAreas(locations: LocationIn[] | null | undefined): string {
  const areas = locations ?? [];
  const names = [...new Set(areas.map((a) => a.state || a.city).filter(Boolean))];
  if (names.length === 0) return "Anywhere in Malaysia";
  const radii = [...new Set(areas.map((a) => a.radius_km).filter((r) => r != null))];
  const radius = radii.length === 1 ? ` · ${radii[0]} km` : "";
  return `${names.join(", ")}${radius}`;
}

/** Form values from saved search criteria (a search template), with a name to start from. */
export function fromCriteria(c: SearchCriteriaOut, name = ""): SearchFormValues {
  const interval = c.interval_seconds;
  const duration = c.duration_seconds;
  const notifications = c.notifications ?? [];
  return {
    name,
    keywords: c.keywords ?? [],
    requiredKeywords: c.required_keywords ?? [],
    excludeKeywords: c.exclude_keywords ?? [],
    marketplaces: c.marketplaces,
    priceMin: c.price_min ? String(Number(c.price_min)) : "",
    priceMax: c.price_max ? String(Number(c.price_max)) : "",
    currency: c.currency,
    states: [...new Set(areasOf(c).flatMap((a) => (a.state ? [a.state] : [])))],
    radiusKm: String(areasOf(c).find((a) => a.radius_km)?.radius_km ?? ""),
    conditions: (c.condition ?? []) as Condition[],
    interval: isPreset(INTERVAL_PRESETS, interval) ? interval : "custom",
    customIntervalMinutes: isPreset(INTERVAL_PRESETS, interval) ? "" : String(interval / 60),
    duration:
      duration === null ? "until_stopped" : isPreset(DURATION_PRESETS, duration) ? duration : "custom",
    customDurationHours:
      duration !== null && !isPreset(DURATION_PRESETS, duration) ? String(duration / 3600) : "",
    notifications: notifications.length
      ? (notifications as NotificationEventType[])
      : [...DEFAULT_NOTIFICATIONS],
  };
}

export function fromSearch(s: SearchOut): SearchFormValues {
  return fromCriteria(
    {
      keywords: s.keywords,
      required_keywords: s.required_keywords,
      exclude_keywords: s.exclude_keywords,
      marketplaces: s.marketplaces,
      price_min: s.price_min,
      price_max: s.price_max,
      currency: s.currency,
      locations: s.locations,
      condition: s.condition as Condition[],
      interval_seconds: s.schedule.interval_seconds,
      duration_seconds: s.schedule.duration_seconds,
      notifications: s.notifications as NotificationEventType[],
    },
    s.name,
  );
}

function numberOrNull(value: string): number | null {
  const trimmed = value.trim();
  if (trimmed === "") return null;
  const n = Number(trimmed);
  return Number.isFinite(n) ? n : Number.NaN;
}

export function intervalSeconds(v: SearchFormValues): number {
  if (v.interval !== "custom") return v.interval;
  return Math.round((numberOrNull(v.customIntervalMinutes) ?? 0) * 60);
}

export function durationSeconds(v: SearchFormValues): number | null {
  if (v.duration === "until_stopped") return null;
  if (v.duration !== "custom") return v.duration;
  return Math.round((numberOrNull(v.customDurationHours) ?? 0) * 3600);
}

export function toPayload(v: SearchFormValues): SearchCreate {
  const radius = numberOrNull(v.radiusKm);
  return {
    name: v.name.trim(),
    keywords: v.keywords,
    required_keywords: v.requiredKeywords,
    exclude_keywords: v.excludeKeywords,
    price_min: numberOrNull(v.priceMin),
    price_max: numberOrNull(v.priceMax),
    currency: v.currency,
    locations: v.states.map((state) => ({ country: "MY", state, radius_km: radius })),
    condition: v.conditions,
    marketplaces: v.marketplaces,
    interval_seconds: intervalSeconds(v),
    duration_seconds: durationSeconds(v),
    notifications: v.notifications,
  };
}

/** Search criteria without the name, for saving the form as a template. */
export function toCriteria(v: SearchFormValues): SearchCriteriaIn {
  const { name: _name, ...criteria } = toPayload(v);
  return criteria;
}

/** Map API field names to form field names for error display. */
export const FIELD_FOR_API: Record<string, keyof SearchFormValues | "_"> = {
  name: "name",
  keywords: "keywords",
  required_keywords: "requiredKeywords",
  exclude_keywords: "excludeKeywords",
  marketplaces: "marketplaces",
  price_min: "priceMin",
  price_max: "priceMax",
  currency: "currency",
  locations: "states",
  "locations.state": "states",
  "locations.radius_km": "radiusKm",
  "location.state": "states",
  "location.radius_km": "radiusKm",
  condition: "conditions",
  interval_seconds: "interval",
  duration_seconds: "duration",
  notifications: "notifications",
};

export function mapFieldErrors(apiErrors: Record<string, string>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [key, msg] of Object.entries(apiErrors)) {
    const base = key.replace(/\.\d+(?=\.|$)/g, "");
    const field = FIELD_FOR_API[base] ?? "_";
    out[field] ??= msg;
  }
  return out;
}
