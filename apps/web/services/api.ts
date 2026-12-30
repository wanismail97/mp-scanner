/** API client instance and TanStack Query definitions used across the dashboard. */
import { createApiClient, unwrap } from "@mp-scanner/api-client";
import type {
  ConnectorOut,
  ConnectorSessionSettingsOut,
  FeaturesOut,
  ListingDetailOut,
  ListingOut,
  MarketplaceOut,
  NotificationOut,
  Page,
  ScanRunHistoryOut,
  ScanRunOut,
  SearchOut,
  TelegramSettingsOut,
  TemplateOut,
  UserOut,
  WatchlistItemOut,
} from "@mp-scanner/shared-types";
import { queryOptions } from "@tanstack/react-query";

export const api = createApiClient();

export const keys = {
  me: ["me"] as const,
  searches: (p: object = {}) => ["searches", p] as const,
  search: (id: string) => ["search", id] as const,
  searchRuns: (id: string, p: object = {}) => ["search", id, "runs", p] as const,
  runs: (p: object = {}) => ["runs", p] as const,
  listings: (p: object = {}) => ["listings", p] as const,
  listing: (id: string) => ["listing", id] as const,
  watchlist: (p: object = {}) => ["watchlist", p] as const,
  notifications: (p: object = {}) => ["notifications", p] as const,
  marketplaces: ["marketplaces"] as const,
  connectors: ["connectors"] as const,
  features: ["features"] as const,
  templates: ["templates"] as const,
  telegram: ["settings", "telegram"] as const,
  sessionSettings: ["settings", "connector-sessions"] as const,
  connectorSessions: (id: string) => ["connectors", id, "sessions"] as const,
  compare: (ids: string[]) => ["listings", "compare", ids] as const,
};

export interface PageParams {
  page?: number;
  page_size?: number;
}

export const meQuery = queryOptions({
  queryKey: keys.me,
  queryFn: (): Promise<UserOut> => unwrap(api.GET("/api/v1/auth/me")),
  staleTime: 60_000,
});

export const searchesQuery = (p: PageParams & { status?: string } = {}) =>
  queryOptions({
    queryKey: keys.searches(p),
    queryFn: async (): Promise<Page<SearchOut>> =>
      unwrap(api.GET("/api/v1/searches", { params: { query: p } })),
  });

export const searchQuery = (id: string) =>
  queryOptions({
    queryKey: keys.search(id),
    queryFn: (): Promise<SearchOut> =>
      unwrap(api.GET("/api/v1/searches/{search_id}", { params: { path: { search_id: id } } })),
  });

export const searchRunsQuery = (id: string, p: PageParams = {}) =>
  queryOptions({
    queryKey: keys.searchRuns(id, p),
    queryFn: (): Promise<Page<ScanRunOut>> =>
      unwrap(
        api.GET("/api/v1/searches/{search_id}/runs", {
          params: { path: { search_id: id }, query: p },
        }),
      ),
  });

export type RunsParams = PageParams & {
  search_id?: string;
  status?: "queued" | "running" | "completed" | "partial" | "failed" | "paused";
};

export const runsQuery = (p: RunsParams = {}) =>
  queryOptions({
    queryKey: keys.runs(p),
    queryFn: (): Promise<Page<ScanRunHistoryOut>> =>
      unwrap(api.GET("/api/v1/runs", { params: { query: p } })),
  });

export type ListingsParams = PageParams & {
  search_id?: string;
  marketplace?: string;
  sort?: "newest" | "deal_score";
};

export const listingsQuery = (p: ListingsParams = {}) =>
  queryOptions({
    queryKey: keys.listings(p),
    queryFn: (): Promise<Page<ListingOut>> => unwrap(api.GET("/api/v1/listings", { params: { query: p } })),
  });

export const listingQuery = (id: string) =>
  queryOptions({
    queryKey: keys.listing(id),
    queryFn: (): Promise<ListingDetailOut> =>
      unwrap(api.GET("/api/v1/listings/{listing_id}", { params: { path: { listing_id: id } } })),
  });

export const watchlistQuery = (p: PageParams = {}) =>
  queryOptions({
    queryKey: keys.watchlist(p),
    queryFn: (): Promise<Page<WatchlistItemOut>> =>
      unwrap(api.GET("/api/v1/watchlist", { params: { query: p } })),
  });

export const notificationsQuery = (p: PageParams & { unread_only?: boolean } = {}) =>
  queryOptions({
    queryKey: keys.notifications(p),
    queryFn: (): Promise<Page<NotificationOut>> =>
      unwrap(api.GET("/api/v1/notifications", { params: { query: p } })),
  });

export const marketplacesQuery = queryOptions({
  queryKey: keys.marketplaces,
  queryFn: (): Promise<MarketplaceOut[]> => unwrap(api.GET("/api/v1/marketplaces")),
});

export const connectorsQuery = queryOptions({
  queryKey: keys.connectors,
  queryFn: (): Promise<ConnectorOut[]> => unwrap(api.GET("/api/v1/connectors")),
});

/** Optional server features (Phase 5): Telegram delivery and AI keyword suggestions. */
export const featuresQuery = queryOptions({
  queryKey: keys.features,
  queryFn: (): Promise<FeaturesOut> => unwrap(api.GET("/api/v1/features")),
  staleTime: 5 * 60_000,
});

export const templatesQuery = queryOptions({
  queryKey: keys.templates,
  queryFn: (): Promise<TemplateOut[]> => unwrap(api.GET("/api/v1/templates")),
});

export const sessionSettingsQuery = queryOptions({
  queryKey: keys.sessionSettings,
  queryFn: (): Promise<ConnectorSessionSettingsOut> => unwrap(api.GET("/api/v1/settings/connector-sessions")),
});

export const telegramQuery = queryOptions({
  queryKey: keys.telegram,
  queryFn: (): Promise<TelegramSettingsOut> => unwrap(api.GET("/api/v1/settings/telegram")),
});

export const compareQuery = (ids: string[]) =>
  queryOptions({
    queryKey: keys.compare(ids),
    queryFn: (): Promise<ListingDetailOut[]> =>
      unwrap(api.GET("/api/v1/listings/compare", { params: { query: { ids } } })),
  });
