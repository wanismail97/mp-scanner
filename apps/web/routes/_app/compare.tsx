import { formatDateTime, formatMoney, titleCase } from "@mp-scanner/api-client/format";
import {
  bestIndexes,
  MAX_COMPARE,
  priceChange,
  priceSeries,
  scoreBasis,
} from "@mp-scanner/api-client/insights";
import type { ListingDetailOut } from "@mp-scanner/shared-types";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { z } from "zod";
import { cn } from "~/components/cn";
import { Icon } from "~/components/Icon";
import { PageHeader } from "~/components/PageHeader";
import { Skeleton } from "~/components/Spinner";
import { EmptyState, ErrorState } from "~/components/States";
import { useCompare } from "~/features/listings/compare";
import { compareQuery } from "~/services/api";

export const Route = createFileRoute("/_app/compare")({
  validateSearch: z.object({ ids: z.string().catch("") }),
  component: ComparePage,
});

const bestScore = (l: ListingDetailOut) =>
  l.matches.length ? Math.max(...l.matches.map((m) => m.deal_score)) : null;
const bestMatch = (l: ListingDetailOut) => [...l.matches].sort((a, b) => b.deal_score - a.deal_score)[0];

interface Row {
  label: string;
  cell: (l: ListingDetailOut) => ReactNode;
  /** Values used to mark the best listing on this row. */
  best?: { values: (l: ListingDetailOut) => number | null; better: "low" | "high" };
}

const ROWS: Row[] = [
  {
    label: "Price",
    cell: (l) => <span className="text-base font-semibold num">{formatMoney(l.price, l.currency)}</span>,
    best: { values: (l) => (l.price === null ? null : Number(l.price)), better: "low" },
  },
  {
    label: "Deal Score",
    cell: (l) => <span className="text-base font-semibold num">{bestScore(l) ?? "—"}</span>,
    best: { values: bestScore, better: "high" },
  },
  {
    label: "Price vs market",
    cell: (l) => {
      const m = bestMatch(l);
      return m ? <span className="text-xs text-muted">{scoreBasis(m).text}</span> : "—";
    },
  },
  {
    label: "Price change",
    cell: (l) => {
      const c = priceChange(priceSeries(l.price_history));
      if (!c || c.amount === 0) return <span className="text-muted">No change</span>;
      return (
        <span className="num">
          {c.amount < 0 ? "Down" : "Up"} {formatMoney(Math.abs(c.amount), l.currency)} (
          {Math.abs(c.pct).toFixed(1)}%)
        </span>
      );
    },
  },
  { label: "Marketplace", cell: (l) => l.marketplace },
  { label: "Condition", cell: (l) => (l.condition ? titleCase(l.condition) : "—") },
  { label: "Location", cell: (l) => l.location ?? "—" },
  {
    label: "Seller",
    cell: (l) =>
      l.seller?.name ? `${l.seller.name}${l.seller.rating ? ` · ${l.seller.rating}★` : ""}` : "—",
  },
  { label: "First seen", cell: (l) => <span className="num">{formatDateTime(l.first_seen_at)}</span> },
  { label: "Last seen", cell: (l) => <span className="num">{formatDateTime(l.last_seen_at)}</span> },
];

function ComparePage() {
  const { ids: raw } = Route.useSearch();
  const ids = [...new Set(raw.split(",").filter(Boolean))].slice(0, MAX_COMPARE);
  const { toggle } = useCompare();
  const q = useQuery({ ...compareQuery(ids), enabled: ids.length >= 2 });

  if (ids.length < 2) {
    return (
      <>
        <PageHeader title="Compare listings" />
        <EmptyState
          icon="compare"
          title="Pick listings to compare"
          description="Use the compare button on two to four listing cards, then press Compare."
        />
      </>
    );
  }
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data) return <Skeleton className="h-96" />;
  const listings = q.data;

  return (
    <>
      <PageHeader title="Compare listings" description={`${listings.length} listings side by side`} />
      <div className="overflow-x-auto rounded-lg border border-line bg-surface">
        <table className="w-full min-w-[640px] table-fixed text-sm">
          <thead>
            <tr className="border-b border-line">
              <th className="w-36 px-4 py-3 text-left text-xs font-medium text-subtle">Listing</th>
              {listings.map((l) => (
                <th key={l.id} className="px-4 py-3 text-left align-top font-normal">
                  {l.images[0] && (
                    <img
                      src={l.images[0]}
                      alt=""
                      loading="lazy"
                      referrerPolicy="no-referrer"
                      className="mb-2 h-24 w-full rounded-md border border-line object-cover"
                    />
                  )}
                  <Link
                    to="/listings/$listingId"
                    params={{ listingId: l.id }}
                    className="line-clamp-2 font-medium text-fg hover:text-accent"
                  >
                    {l.title}
                  </Link>
                  <div className="mt-2 flex gap-3 text-xs">
                    {l.url && (
                      <a
                        href={l.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-muted hover:text-fg"
                      >
                        Open <Icon name="external" className="inline size-3" />
                      </a>
                    )}
                    <button type="button" onClick={() => toggle(l.id)} className="text-subtle hover:text-fg">
                      Remove from selection
                    </button>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map((row) => {
              const best = row.best ? bestIndexes(listings.map(row.best.values), row.best.better) : [];
              return (
                <tr key={row.label} className="border-b border-line/60 last:border-b-0">
                  <th scope="row" className="px-4 py-2.5 text-left text-xs font-medium text-subtle">
                    {row.label}
                  </th>
                  {listings.map((l, i) => (
                    <td
                      key={l.id}
                      className={cn("px-4 py-2.5 align-top text-fg", best.includes(i) && "bg-success/10")}
                    >
                      <div className="flex flex-wrap items-center gap-2">
                        {row.cell(l)}
                        {best.includes(i) && (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-success">
                            <Icon name="check" className="size-3.5" /> Best
                          </span>
                        )}
                      </div>
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
