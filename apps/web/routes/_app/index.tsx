import { formatRelative } from "@mp-scanner/api-client/format";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { buttonClass } from "~/components/Button";
import { Card, CardHeader } from "~/components/Card";
import { Icon } from "~/components/Icon";
import { PageHeader } from "~/components/PageHeader";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { ListingGrid } from "~/features/listings/ListingCard";
import { RunsTable } from "~/features/runs/RunsTable";
import { connectorsQuery, listingsQuery, notificationsQuery, runsQuery, searchesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/")({ component: Overview });

const POLL = 15_000;

function Stat({ label, value, to }: { label: string; value: number | string | undefined; to?: string }) {
  const body = (
    <>
      <p className="text-xs text-muted">{label}</p>
      {value === undefined ? (
        <Skeleton className="mt-2 h-7 w-12" />
      ) : (
        <p className="mt-1 text-2xl font-semibold tracking-tight text-fg num">{value}</p>
      )}
    </>
  );
  const box = "rounded-lg border border-line bg-surface px-4 py-3.5";
  return to ? (
    <Link to={to} className={`${box} transition-colors hover:border-muted/40`}>
      {body}
    </Link>
  ) : (
    <div className={box}>{body}</div>
  );
}

function Overview() {
  const active = useQuery({ ...searchesQuery({ status: "active", page_size: 1 }), refetchInterval: POLL });
  const listings = useQuery({ ...listingsQuery({ page_size: 6 }), refetchInterval: POLL });
  const runs = useQuery({ ...runsQuery({ page_size: 8 }), refetchInterval: POLL });
  const unread = useQuery({
    ...notificationsQuery({ unread_only: true, page_size: 5 }),
    refetchInterval: POLL,
  });
  const connectors = useQuery(connectorsQuery);
  const ready = connectors.data?.filter((c) => c.enabled && c.health_status === "ready").length;

  return (
    <>
      <PageHeader
        title="Overview"
        description="Your marketplace scans at a glance."
        actions={
          <Link to="/searches/new" className={buttonClass("primary")}>
            <Icon name="plus" className="size-3.5" /> New scan
          </Link>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Active scans" value={active.data?.total} to="/searches" />
        <Stat label="Matched listings" value={listings.data?.total} to="/discover" />
        <Stat label="Unread alerts" value={unread.data?.total} />
        <Stat
          label="Connectors ready"
          value={connectors.data ? `${ready}/${connectors.data.filter((c) => c.enabled).length}` : undefined}
          to="/connectors"
        />
      </div>

      <section className="mt-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-medium text-fg">Latest matches</h2>
          <Link to="/discover" className="text-xs text-muted hover:text-fg">
            View all →
          </Link>
        </div>
        {listings.isError ? (
          <ErrorState error={listings.error} onRetry={() => listings.refetch()} />
        ) : listings.data?.items.length === 0 ? (
          <Card>
            <EmptyState
              title="No matches yet"
              description="Create a scan and start it. Matching listings appear here."
              action={
                <Link to="/searches/new" className={buttonClass("primary", "sm")}>
                  New scan
                </Link>
              }
            />
          </Card>
        ) : listings.data ? (
          <ListingGrid listings={listings.data.items} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-40" />
            ))}
          </div>
        )}
      </section>

      <div className="mt-8 grid items-start gap-6 xl:grid-cols-[2fr_1fr]">
        <Card>
          <CardHeader
            title="Recent scans"
            actions={
              <Link to="/history" className="text-xs text-muted hover:text-fg">
                History →
              </Link>
            }
          />
          {runs.data?.items.length ? (
            <RunsTable runs={runs.data.items} showSearch />
          ) : runs.data ? (
            <EmptyState icon="history" title="No scans have run yet" />
          ) : (
            <div className="p-4">
              <Skeleton className="h-24" />
            </div>
          )}
        </Card>
        <Card>
          <CardHeader title="Alerts" description="Unread notifications" />
          {unread.data?.items.length ? (
            <ul className="divide-y divide-line/60">
              {unread.data.items.map((n) => (
                <li key={n.id} className="px-4 py-3">
                  {n.listing_id ? (
                    <Link
                      to="/listings/$listingId"
                      params={{ listingId: n.listing_id }}
                      className="text-sm text-fg hover:text-accent"
                    >
                      {n.title}
                    </Link>
                  ) : (
                    <p className="text-sm text-fg">{n.title}</p>
                  )}
                  {n.body && <p className="mt-0.5 text-xs text-muted">{n.body}</p>}
                  <p className="mt-1 text-xs text-subtle">{formatRelative(n.created_at)}</p>
                </li>
              ))}
            </ul>
          ) : unread.data ? (
            <EmptyState icon="bell" title="No alerts" />
          ) : (
            <div className="p-4">
              <Skeleton className="h-24" />
            </div>
          )}
        </Card>
      </div>
    </>
  );
}
