/**
 * TypeScript types for the MP Scanner API, generated from the backend OpenAPI schema.
 * Regenerate with `npm run generate:types` after changing backend schemas.
 */
import type { components, paths } from "./api";

export type { components, paths };

type Schemas = components["schemas"];

export type SearchOut = Schemas["SearchOut"];
export type SearchCreate = Schemas["SearchCreate"];
export type SearchUpdate = Schemas["SearchUpdate"];
export type ScheduleOut = Schemas["ScheduleOut"];
export type LocationIn = Schemas["LocationIn"];
export type ScanRunOut = Schemas["ScanRunOut"];
export type ScanRunHistoryOut = Schemas["ScanRunHistoryOut"];
export type ScanRunConnectorOut = Schemas["ScanRunConnectorOut"];
export type ListingOut = Schemas["ListingOut"];
export type ListingDetailOut = Schemas["ListingDetailOut"];
export type ListingMatchOut = Schemas["ListingMatchOut"];
export type PricePointOut = Schemas["PricePointOut"];
export type WatchlistItemOut = Schemas["WatchlistItemOut"];
export type NotificationOut = Schemas["NotificationOut"];
export type MarketplaceOut = Schemas["MarketplaceOut"];
export type ConnectorOut = Schemas["ConnectorOut"];
export type ConnectorUpdate = Schemas["ConnectorUpdate"];
export type ConnectorHealthOut = Schemas["ConnectorHealthOut"];
export type ConnectorTestIn = Schemas["ConnectorTestIn"];
export type ConnectorTestOut = Schemas["ConnectorTestOut"];
export type ConnectorSessionOut = Schemas["ConnectorSessionOut"];
export type ConnectorSessionsOut = Schemas["ConnectorSessionsOut"];
export type ConnectorSessionSettingsOut = Schemas["ConnectorSessionSettingsOut"];
export type UserOut = Schemas["UserOut"];
export type DeviceOut = Schemas["DeviceOut"];
export type DeviceRegister = Schemas["DeviceRegister"];
export type ReadAllOut = Schemas["ReadAllOut"];
export type LoginIn = Schemas["LoginIn"];
export type LoginOut = Schemas["LoginOut"];
export type SearchCriteriaIn = Schemas["SearchCriteriaIn-Input"];
export type SearchCriteriaOut = Schemas["SearchCriteriaIn-Output"];
export type TemplateOut = Schemas["TemplateOut"];
export type TemplateIn = Schemas["TemplateIn"];
export type FeaturesOut = Schemas["FeaturesOut"];
export type TelegramSettingsOut = Schemas["TelegramSettingsOut"];
export type TelegramSettingsIn = Schemas["TelegramSettingsIn"];
export type KeywordSuggestionsIn = Schemas["KeywordSuggestionsIn"];
export type KeywordSuggestionOut = Schemas["KeywordSuggestionOut"];

export interface Page<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
}

export type NotificationEventType = NonNullable<SearchCreate["notifications"]>[number];
export type Condition = NonNullable<SearchCreate["condition"]>[number];
export type ScanRunStatus = "queued" | "running" | "completed" | "partial" | "failed" | "paused";
export type SearchStatus = "draft" | "active" | "paused" | "expired";

/** Body of every API error response: `{ "error": ErrorDetail }` (see docs/API.md). */
export interface ErrorDetail {
  code: string;
  message: string;
  details: unknown;
  request_id: string | null;
}
