import { useQuery } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { z } from "zod";
import { Card } from "~/components/Card";
import { Select } from "~/components/Field";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { RunsTable } from "~/features/runs/RunsTable";
import { runsQuery, searchesQuery } from "~/services/api";

const STATUSES = ["queued", "running", "completed", "partial", "failed", "paused"] as const;

export const Route = createFileRoute("/_app/history")({
  validateSearch: z.object({
    search_id: z.string().optional(),
    status: z.enum(STATUSES).optional().catch(undefined),
    page: z.number().int().min(1).catch(1).default(1),
  }),
  component: HistoryPage,
});

const PAGE_SIZE = 25;

function HistoryPage() {
  const params = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const q = useQuery({ ...runsQuery({ ...params, page_size: PAGE_SIZE }), refetchInterval: 10_000 });
  const searches = useQuery(searchesQuery({ page_size: 100 }));
  const setFilter = (patch: Partial<typeof params>) =>
    navigate({ search: (prev) => ({ ...prev, ...patch, page: 1 }) });

  return (
    <>
      <PageHeader title="Scan History" description="Every scan run across all search profiles." />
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
          aria-label="Status"
          className="w-40"
          value={params.status ?? ""}
          onChange={(e) =>
            setFilter({ status: (e.target.value || undefined) as (typeof STATUSES)[number] | undefined })
          }
        >
          <option value="">Any status</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s[0]?.toUpperCase() + s.slice(1)}
            </option>
          ))}
        </Select>
      </div>
      <Card>
        {q.isError ? (
          <div className="p-4">
            <ErrorState error={q.error} onRetry={() => q.refetch()} />
          </div>
        ) : !q.data ? (
          <div className="p-4">
            <Skeleton className="h-48" />
          </div>
        ) : q.data.items.length === 0 ? (
          <EmptyState icon="history" title="No scans found" />
        ) : (
          <>
            <RunsTable runs={q.data.items} showSearch />
            <div className="px-4 pb-3">
              <Pagination
                page={params.page}
                pageSize={PAGE_SIZE}
                total={q.data.total}
                onPage={(p) => navigate({ search: (prev) => ({ ...prev, page: p }) })}
              />
            </div>
          </>
        )}
      </Card>
    </>
  );
}
