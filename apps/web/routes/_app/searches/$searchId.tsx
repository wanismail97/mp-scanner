import { unwrap } from "@mp-scanner/api-client";
import { titleCase } from "@mp-scanner/api-client/format";
import { fromSearch } from "@mp-scanner/api-client/search-form";
import type { SearchOut } from "@mp-scanner/shared-types";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { z } from "zod";
import { Button } from "~/components/Button";
import { Card, CardHeader } from "~/components/Card";
import { Icon } from "~/components/Icon";
import { PageHeader } from "~/components/PageHeader";
import { Pagination } from "~/components/Pagination";
import { Price } from "~/components/Price";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { StatusBadge } from "~/components/StatusBadge";
import { ListingGrid } from "~/features/listings/ListingCard";
import { RunsTable } from "~/features/runs/RunsTable";
import { ScheduleSummary } from "~/features/searches/ScheduleSummary";
import { SearchCommandButton } from "~/features/searches/SearchCommandButton";
import { SearchForm } from "~/features/searches/SearchForm";
import { SaveTemplateButton } from "~/features/searches/templates";
import { useDeleteSearch } from "~/features/searches/useSearchActions";
import { api, keys, listingsQuery, searchQuery, searchRunsQuery } from "~/services/api";

export const Route = createFileRoute("/_app/searches/$searchId")({
  validateSearch: z.object({
    edit: z.boolean().optional(),
    runsPage: z.number().int().min(1).catch(1).optional(),
  }),
  component: SearchDetailPage,
});

function Criteria({ s }: { s: SearchOut }) {
  const rows: [string, React.ReactNode][] = [
    ["Keywords", s.keywords.join(", ") || "—"],
    ["Required", s.required_keywords.join(", ") || "—"],
    ["Excluded", s.exclude_keywords.join(", ") || "—"],
    [
      "Price",
      s.price_min || s.price_max ? (
        <>
          {s.price_min ? <Price value={s.price_min} currency={s.currency} /> : "0"} –{" "}
          {s.price_max ? <Price value={s.price_max} currency={s.currency} /> : "∞"}
        </>
      ) : (
        "Any"
      ),
    ],
    [
      "Location",
      s.location?.state || s.location?.radius_km
        ? [s.location.state, s.location.radius_km ? `${s.location.radius_km} km` : null]
            .filter(Boolean)
            .join(" · ")
        : "Anywhere",
    ],
    ["Condition", s.condition.map(titleCase).join(", ") || "Any"],
    ["Marketplaces", s.marketplaces.join(", ")],
    ["Notifications", s.notifications.map(titleCase).join(", ") || "Default"],
  ];
  return (
    <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
      {rows.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-xs text-subtle">{label}</dt>
          <dd className="mt-0.5 break-words text-sm text-fg">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function SearchDetailPage() {
  const { searchId } = Route.useParams();
  const { edit, runsPage = 1 } = Route.useSearch();
  const navigate = useNavigate({ from: Route.fullPath });
  const queryClient = useQueryClient();
  const search = useQuery({ ...searchQuery(searchId), refetchInterval: 10_000 });
  const runs = useQuery({
    ...searchRunsQuery(searchId, { page: runsPage, page_size: 10 }),
    refetchInterval: 10_000,
  });
  const matches = useQuery({
    ...listingsQuery({ search_id: searchId, page_size: 6 }),
    refetchInterval: 15_000,
  });
  const remove = useDeleteSearch();
  const [confirmDelete, setConfirmDelete] = useState(false);

  if (search.isError) return <ErrorState error={search.error} onRetry={() => search.refetch()} />;
  if (!search.data) return <Skeleton className="h-64" />;
  const s = search.data;

  if (edit) {
    return (
      <div className="max-w-4xl">
        <PageHeader title={`Edit ${s.name}`} description="Changes apply from the next scan." />
        <SearchForm
          initial={fromSearch(s)}
          submitLabel="Save changes"
          onCancel={() => navigate({ search: {} })}
          onSubmit={async (payload) => {
            const updated = await unwrap(
              api.PATCH("/api/v1/searches/{search_id}", {
                params: { path: { search_id: s.id } },
                body: payload,
              }),
            );
            queryClient.setQueryData(keys.search(s.id), updated);
            queryClient.invalidateQueries({ queryKey: ["searches"] });
            queryClient.invalidateQueries({ queryKey: ["listings"] });
            await navigate({ search: {} });
          }}
        />
      </div>
    );
  }

  return (
    <>
      <PageHeader
        title={
          <span className="flex items-center gap-3">
            {s.name} <StatusBadge status={s.status} />
          </span>
        }
        description={
          <Link to="/searches" search={{ page: 1 }} className="hover:text-fg">
            ← Search Profiles
          </Link>
        }
        actions={
          <>
            <SaveTemplateButton searchId={s.id} defaultName={s.name} />
            <Button onClick={() => navigate({ search: { edit: true } })}>
              <Icon name="edit" className="size-3.5" /> Edit
            </Button>
            {confirmDelete ? (
              <Button
                variant="danger"
                loading={remove.isPending}
                onClick={() =>
                  remove.mutate(s.id, { onSuccess: () => navigate({ to: "/searches", search: { page: 1 } }) })
                }
              >
                Confirm delete
              </Button>
            ) : (
              <Button variant="ghost" onClick={() => setConfirmDelete(true)} aria-label="Delete search">
                <Icon name="trash" className="size-3.5" />
              </Button>
            )}
            <SearchCommandButton search={s} />
          </>
        }
      />

      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Schedule" description={titleCase(s.schedule.status)} />
          <div className="p-4">
            <ScheduleSummary search={s} />
          </div>
        </Card>
        <Card>
          <CardHeader title="Criteria" />
          <div className="p-4">
            <Criteria s={s} />
          </div>
        </Card>
      </div>

      <section className="mt-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-medium text-fg">
            Matches {matches.data ? <span className="text-muted num">({matches.data.total})</span> : null}
          </h2>
          <Link
            to="/discover"
            search={{ search_id: s.id, page: 1, sort: "newest" }}
            className="text-xs text-muted hover:text-fg"
          >
            View all →
          </Link>
        </div>
        {matches.data?.items.length ? (
          <ListingGrid listings={matches.data.items} />
        ) : matches.data ? (
          <Card>
            <EmptyState
              title="No matches yet"
              description={
                s.status === "draft"
                  ? "Start the scan to begin monitoring."
                  : "New matches appear here after each scan."
              }
            />
          </Card>
        ) : (
          <Skeleton className="h-40" />
        )}
      </section>

      <Card className="mt-8">
        <CardHeader title="Scan history" description={runs.data ? `${runs.data.total} scans` : undefined} />
        {runs.data?.items.length ? (
          <div className="px-0 pb-2">
            <RunsTable runs={runs.data.items} />
            <div className="px-4">
              <Pagination
                page={runsPage}
                pageSize={10}
                total={runs.data.total}
                onPage={(p) => navigate({ search: { runsPage: p } })}
              />
            </div>
          </div>
        ) : runs.data ? (
          <EmptyState icon="history" title="No scans yet" />
        ) : (
          <div className="p-4">
            <Skeleton className="h-24" />
          </div>
        )}
      </Card>
    </>
  );
}
