import { formatDuration, formatRelative } from "@mp-scanner/api-client/format";
import type { SearchOut } from "@mp-scanner/shared-types";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { z } from "zod";
import { buttonClass } from "~/components/Button";
import { Card } from "~/components/Card";
import { Icon } from "~/components/Icon";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import { Price } from "~/components/Price";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { StatusBadge } from "~/components/StatusBadge";
import { SearchCommandButton } from "~/features/searches/SearchCommandButton";
import { searchesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/searches/")({
  validateSearch: z.object({ page: z.number().int().min(1).catch(1).default(1) }),
  component: SearchesPage,
});

const PAGE_SIZE = 20;

function PriceRange({ s }: { s: SearchOut }) {
  if (!s.price_min && !s.price_max) return <span className="text-muted">Any price</span>;
  return (
    <span>
      {s.price_min ? <Price value={s.price_min} currency={s.currency} /> : "0"}
      <span className="mx-1 text-subtle">–</span>
      {s.price_max ? <Price value={s.price_max} currency={s.currency} /> : "∞"}
    </span>
  );
}

function SearchesPage() {
  const { page } = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const q = useQuery({ ...searchesQuery({ page, page_size: PAGE_SIZE }), refetchInterval: 15_000 });

  return (
    <>
      <PageHeader
        title="Search Profiles"
        description="Saved searches and their monitoring schedules."
        actions={
          <Link to="/searches/new" className={buttonClass("primary")}>
            <Icon name="plus" className="size-3.5" /> New scan
          </Link>
        }
      />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : !q.data ? (
        <div className="flex flex-col gap-2">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-20" />
          ))}
        </div>
      ) : q.data.items.length === 0 ? (
        <Card>
          <EmptyState
            icon="search"
            title="No search profiles"
            description="A search profile holds your keywords, price range, location and scan schedule."
            action={
              <Link to="/searches/new" className={buttonClass("primary", "sm")}>
                Create your first scan
              </Link>
            }
          />
        </Card>
      ) : (
        <>
          <ul className="flex flex-col gap-2">
            {q.data.items.map((s) => (
              <li key={s.id}>
                <Link
                  to="/searches/$searchId"
                  params={{ searchId: s.id }}
                  className="flex flex-wrap items-center gap-x-6 gap-y-3 rounded-lg border border-line bg-surface px-4 py-3.5 transition-colors hover:border-muted/40 animate-in"
                >
                  <div className="min-w-48 flex-1">
                    <div className="flex items-center gap-2.5">
                      <span className="font-medium text-fg">{s.name}</span>
                      <StatusBadge status={s.status} />
                    </div>
                    <p className="mt-1 truncate text-xs text-muted">
                      {[...s.keywords, ...s.required_keywords].join(", ")}
                      {s.exclude_keywords.length > 0 && (
                        <span className="text-subtle"> · excluding {s.exclude_keywords.join(", ")}</span>
                      )}
                    </p>
                  </div>
                  <div className="text-xs text-muted">
                    <PriceRange s={s} />
                  </div>
                  <div className="w-36 text-xs text-muted">
                    <p>Every {formatDuration(s.schedule.interval_seconds)}</p>
                    <p className="text-subtle">
                      {s.schedule.status === "active"
                        ? `Next ${formatRelative(s.schedule.next_run_at)}`
                        : s.marketplaces.join(", ")}
                    </p>
                  </div>
                  <SearchCommandButton search={s} size="sm" />
                </Link>
              </li>
            ))}
          </ul>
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
