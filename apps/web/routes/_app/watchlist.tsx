import { useQuery } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { z } from "zod";
import { Card } from "~/components/Card";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { ListingGrid } from "~/features/listings/ListingCard";
import { watchlistQuery } from "~/services/api";

export const Route = createFileRoute("/_app/watchlist")({
  validateSearch: z.object({ page: z.number().int().min(1).catch(1).default(1) }),
  component: WatchlistPage,
});

const PAGE_SIZE = 24;

function WatchlistPage() {
  const { page } = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const q = useQuery(watchlistQuery({ page, page_size: PAGE_SIZE }));
  return (
    <>
      <PageHeader title="Watchlist" description="Listings you saved to keep an eye on." />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : !q.data ? (
        <Skeleton className="h-40" />
      ) : q.data.items.length === 0 ? (
        <Card>
          <EmptyState
            icon="watch"
            title="Your watchlist is empty"
            description="Use the bookmark on any listing to save it here."
          />
        </Card>
      ) : (
        <>
          <ListingGrid listings={q.data.items.map((w) => w.listing)} />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={q.data.total}
            onPage={(p) => navigate({ search: { page: p } })}
          />
        </>
      )}
    </>
  );
}
