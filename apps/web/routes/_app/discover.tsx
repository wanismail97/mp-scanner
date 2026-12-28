import { useQuery } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { z } from "zod";
import { Card } from "~/components/Card";
import { Select } from "~/components/Field";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { ListingGrid } from "~/features/listings/ListingCard";
import { listingsQuery, marketplacesQuery, searchesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/discover")({
  validateSearch: z.object({
    search_id: z.string().optional(),
    marketplace: z.string().optional(),
    sort: z.enum(["newest", "deal_score"]).catch("newest").default("newest"),
    page: z.number().int().min(1).catch(1).default(1),
  }),
  component: DiscoverPage,
});

const PAGE_SIZE = 24;

function DiscoverPage() {
  const params = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const q = useQuery({ ...listingsQuery({ ...params, page_size: PAGE_SIZE }), refetchInterval: 15_000 });
  const searches = useQuery(searchesQuery({ page_size: 100 }));
  const marketplaces = useQuery(marketplacesQuery);
  const setFilter = (patch: Partial<typeof params>) =>
    navigate({ search: (prev) => ({ ...prev, ...patch, page: 1 }) });

  return (
    <>
      <PageHeader title="Discover" description="Listings that matched your search profiles." />
      <div className="mb-4 flex flex-wrap gap-2">
        <Select
          aria-label="Search profile"
          className="w-56"
          value={params.search_id ?? ""}
          onChange={(e) => setFilter({ search_id: e.target.value || undefined })}
        >
          <option value="">All searches</option>
          {searches.data?.items.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Marketplace"
          className="w-44"
          value={params.marketplace ?? ""}
          onChange={(e) => setFilter({ marketplace: e.target.value || undefined })}
        >
          <option value="">All marketplaces</option>
          {marketplaces.data?.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Sort"
          className="w-44"
          value={params.sort}
          onChange={(e) => setFilter({ sort: e.target.value as "newest" | "deal_score" })}
        >
          <option value="newest">Newest first</option>
          <option value="deal_score">Best Deal Score</option>
        </Select>
        {q.data && (
          <span className="ml-auto self-center text-xs text-muted num">{q.data.total} listings</span>
        )}
      </div>
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : !q.data ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <Skeleton key={i} className="h-40" />
          ))}
        </div>
      ) : q.data.items.length === 0 ? (
        <Card>
          <EmptyState title="No listings found" description="Matches from active scans appear here." />
        </Card>
      ) : (
        <>
          <ListingGrid listings={q.data.items} />
          <Pagination
            page={params.page}
            pageSize={PAGE_SIZE}
            total={q.data.total}
            onPage={(p) => navigate({ search: (prev) => ({ ...prev, page: p }) })}
          />
        </>
      )}
    </>
  );
}
