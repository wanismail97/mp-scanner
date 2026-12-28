/** TanStack Query definitions for the app. All data comes from the API (blueprint 16). */
import { unwrap } from "@mp-scanner/api-client";
import type {
  KeywordSuggestionsIn,
  SearchCreate,
  SearchOut,
  TelegramSettingsIn,
} from "@mp-scanner/shared-types";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useApi } from "./useSession";

const PAGE_SIZE = 20;

export function useMe() {
  const api = useApi();
  return useQuery({ queryKey: ["me"], queryFn: () => unwrap(api.GET("/api/v1/auth/me")), staleTime: 60_000 });
}

export function useSearches(status?: "draft" | "active" | "paused" | "expired") {
  const api = useApi();
  return useQuery({
    queryKey: ["searches", { status }],
    queryFn: () => unwrap(api.GET("/api/v1/searches", { params: { query: { status, page_size: 100 } } })),
    refetchInterval: 15_000,
  });
}

export function useSearch(id: string) {
  const api = useApi();
  return useQuery({
    queryKey: ["search", id],
    queryFn: () => unwrap(api.GET("/api/v1/searches/{search_id}", { params: { path: { search_id: id } } })),
    refetchInterval: 10_000,
  });
}

export function useSearchRuns(id: string) {
  const api = useApi();
  return useQuery({
    queryKey: ["search", id, "runs"],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/searches/{search_id}/runs", {
          params: { path: { search_id: id }, query: { page_size: 10 } },
        }),
      ),
    refetchInterval: 10_000,
  });
}

export type ListingSort = "newest" | "deal_score";

export function useListingFeed(params: { search_id?: string; sort?: ListingSort } = {}) {
  const api = useApi();
  return useInfiniteQuery({
    queryKey: ["listings", "feed", params],
    initialPageParam: 1,
    queryFn: ({ pageParam }) =>
      unwrap(
        api.GET("/api/v1/listings", {
          params: { query: { ...params, page: pageParam, page_size: PAGE_SIZE } },
        }),
      ),
    getNextPageParam: (last) => (last.page * last.page_size < last.total ? last.page + 1 : undefined),
    refetchInterval: 30_000,
  });
}

export function useLatestListings(size = 5) {
  const api = useApi();
  return useQuery({
    queryKey: ["listings", "latest", size],
    queryFn: () => unwrap(api.GET("/api/v1/listings", { params: { query: { page_size: size } } })),
    refetchInterval: 15_000,
  });
}

export function useListing(id: string) {
  const api = useApi();
  return useQuery({
    queryKey: ["listing", id],
    queryFn: () => unwrap(api.GET("/api/v1/listings/{listing_id}", { params: { path: { listing_id: id } } })),
  });
}

export function useWatchlist() {
  const api = useApi();
  return useInfiniteQuery({
    queryKey: ["watchlist"],
    initialPageParam: 1,
    queryFn: ({ pageParam }) =>
      unwrap(api.GET("/api/v1/watchlist", { params: { query: { page: pageParam, page_size: PAGE_SIZE } } })),
    getNextPageParam: (last) => (last.page * last.page_size < last.total ? last.page + 1 : undefined),
  });
}

export function useAlerts() {
  const api = useApi();
  return useInfiniteQuery({
    queryKey: ["notifications", "inbox"],
    initialPageParam: 1,
    queryFn: ({ pageParam }) =>
      unwrap(
        api.GET("/api/v1/notifications", { params: { query: { page: pageParam, page_size: PAGE_SIZE } } }),
      ),
    getNextPageParam: (last) => (last.page * last.page_size < last.total ? last.page + 1 : undefined),
    refetchInterval: 30_000,
  });
}

export function useUnreadCount() {
  const api = useApi();
  return useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: async () =>
      (
        await unwrap(
          api.GET("/api/v1/notifications", { params: { query: { unread_only: true, page_size: 1 } } }),
        )
      ).total,
    refetchInterval: 30_000,
  });
}

export function useMarketplaces() {
  const api = useApi();
  return useQuery({ queryKey: ["marketplaces"], queryFn: () => unwrap(api.GET("/api/v1/marketplaces")) });
}

/* ---------- mutations ---------- */

export function useSearchCommand() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      command,
    }: {
      id: string;
      command: "start" | "pause" | "resume";
    }): Promise<SearchOut> => {
      const path = { params: { path: { search_id: id } } };
      if (command === "start") return unwrap(api.POST("/api/v1/searches/{search_id}/start", path));
      if (command === "pause") return unwrap(api.POST("/api/v1/searches/{search_id}/pause", path));
      return unwrap(api.POST("/api/v1/searches/{search_id}/resume", path));
    },
    onSuccess: (search) => {
      qc.setQueryData(["search", search.id], search);
      qc.invalidateQueries({ queryKey: ["searches"] });
      qc.invalidateQueries({ queryKey: ["search", search.id, "runs"] });
    },
  });
}

export function useSaveSearch(id?: string) {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SearchCreate): Promise<SearchOut> =>
      id
        ? unwrap(api.PATCH("/api/v1/searches/{search_id}", { params: { path: { search_id: id } }, body }))
        : unwrap(api.POST("/api/v1/searches", { body })),
    onSuccess: (search) => {
      qc.setQueryData(["search", search.id], search);
      qc.invalidateQueries({ queryKey: ["searches"] });
      qc.invalidateQueries({ queryKey: ["listings"] });
    },
  });
}

export function useDeleteSearch() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/v1/searches/{search_id}", { params: { path: { search_id: id } } })),
    onSuccess: (_, id) => {
      qc.removeQueries({ queryKey: ["search", id] });
      qc.invalidateQueries({ queryKey: ["searches"] });
      qc.invalidateQueries({ queryKey: ["listings"] });
    },
  });
}

export function useToggleWatch() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, watched }: { id: string; watched: boolean }) => {
      const path = { params: { path: { listing_id: id } } };
      return watched
        ? unwrap(api.DELETE("/api/v1/listings/{listing_id}/watch", path))
        : unwrap(api.POST("/api/v1/listings/{listing_id}/watch", path));
    },
    onSettled: (_, __, { id }) => {
      qc.invalidateQueries({ queryKey: ["listings"] });
      qc.invalidateQueries({ queryKey: ["listing", id] });
      qc.invalidateQueries({ queryKey: ["watchlist"] });
    },
  });
}

export function useMarkRead() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(
        api.POST("/api/v1/notifications/{notification_id}/read", {
          params: { path: { notification_id: id } },
        }),
      ),
    onSettled: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

export function useMarkAllRead() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/notifications/read-all")),
    onSettled: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

/* ---------- Phase 5: intelligence ---------- */

/** Optional server features: Telegram delivery and AI keyword suggestions. */
export function useFeatures() {
  const api = useApi();
  return useQuery({
    queryKey: ["features"],
    queryFn: () => unwrap(api.GET("/api/v1/features")),
    staleTime: 5 * 60_000,
  });
}

export function useCompareListings(ids: string[]) {
  const api = useApi();
  return useQuery({
    queryKey: ["listings", "compare", ids],
    queryFn: () => unwrap(api.GET("/api/v1/listings/compare", { params: { query: { ids } } })),
    enabled: ids.length >= 2,
  });
}

export function useTemplates() {
  const api = useApi();
  return useQuery({ queryKey: ["templates"], queryFn: () => unwrap(api.GET("/api/v1/templates")) });
}

export function useSaveTemplate() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ searchId, name }: { searchId: string; name: string }) =>
      unwrap(
        api.POST("/api/v1/searches/{search_id}/template", {
          params: { path: { search_id: searchId } },
          body: { name },
        }),
      ),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["templates"] }),
  });
}

export function useDeleteTemplate() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/v1/templates/{template_id}", { params: { path: { template_id: id } } })),
    onSettled: () => qc.invalidateQueries({ queryKey: ["templates"] }),
  });
}

export function useTelegramSettings() {
  const api = useApi();
  return useQuery({
    queryKey: ["settings", "telegram"],
    queryFn: () => unwrap(api.GET("/api/v1/settings/telegram")),
  });
}

export function useSaveTelegram() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: TelegramSettingsIn) => unwrap(api.PUT("/api/v1/settings/telegram", { body })),
    onSuccess: (data) => qc.setQueryData(["settings", "telegram"], data),
  });
}

export function useTestTelegram() {
  const api = useApi();
  return useMutation({ mutationFn: () => unwrap(api.POST("/api/v1/settings/telegram/test")) });
}

export function useKeywordSuggestions() {
  const api = useApi();
  return useMutation({
    mutationFn: (body: KeywordSuggestionsIn) =>
      unwrap(api.POST("/api/v1/searches/keyword-suggestions", { body })),
  });
}
