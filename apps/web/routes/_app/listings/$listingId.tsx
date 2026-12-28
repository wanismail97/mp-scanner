import { formatDateTime, formatMoney, titleCase } from "@mp-scanner/api-client/format";
import type { PricePointOut } from "@mp-scanner/shared-types";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute, Link, useRouter } from "@tanstack/react-router";
import { buttonClass } from "~/components/Button";
import { Card, CardHeader } from "~/components/Card";
import { Icon } from "~/components/Icon";
import { Price } from "~/components/Price";
import { Skeleton } from "~/components/Spinner";
import { ErrorState } from "~/components/States";
import { WatchButton } from "~/features/listings/WatchButton";
import { listingQuery, searchesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/listings/$listingId")({ component: ListingPage });

function PriceHistory({ points }: { points: PricePointOut[] }) {
  if (points.length === 0) return <p className="px-4 py-6 text-sm text-muted">No price history yet.</p>;
  const sorted = [...points].sort((a, b) => b.observed_at.localeCompare(a.observed_at));
  return (
    <table className="w-full text-sm">
      <tbody>
        {sorted.map((p, i) => {
          const prev = sorted[i + 1];
          const delta = prev ? Number(p.price) - Number(prev.price) : 0;
          return (
            <tr key={p.observed_at} className="border-b border-line/60 last:border-b-0">
              <td className="px-4 py-2 text-muted num">{formatDateTime(p.observed_at)}</td>
              <td className="px-4 py-2 text-right num font-medium">{formatMoney(p.price, p.currency)}</td>
              <td
                className={`w-28 px-4 py-2 text-right text-xs num ${delta < 0 ? "text-success" : delta > 0 ? "text-danger" : "text-subtle"}`}
              >
                {delta === 0 ? "" : `${delta > 0 ? "+" : "−"}${formatMoney(Math.abs(delta), p.currency)}`}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function ListingPage() {
  const { listingId } = Route.useParams();
  const router = useRouter();
  const q = useQuery(listingQuery(listingId));
  const searches = useQuery(searchesQuery({ page_size: 100 }));
  const searchName = (id: string) => searches.data?.items.find((s) => s.id === id)?.name ?? "Search";

  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data) return <Skeleton className="h-80" />;
  const l = q.data;
  const facts: [string, string][] = [
    ["Marketplace", l.marketplace],
    ["Condition", l.condition ? titleCase(l.condition) : "—"],
    ["Location", l.location ?? "—"],
    ["Seller", l.seller?.name ? `${l.seller.name}${l.seller.rating ? ` · ${l.seller.rating}★` : ""}` : "—"],
    ["First seen", formatDateTime(l.first_seen_at)],
    ["Last seen", formatDateTime(l.last_seen_at)],
  ];

  return (
    <div className="animate-in">
      <button
        type="button"
        onClick={() => router.history.back()}
        className="mb-4 text-sm text-muted hover:text-fg"
      >
        ← Back
      </button>
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="min-w-0">
          <div className="flex items-start justify-between gap-4">
            <h1 className="text-xl font-semibold tracking-tight">{l.title}</h1>
            <WatchButton listingId={l.id} watched={l.watched ?? false} />
          </div>
          <Price value={l.price} currency={l.currency} className="mt-2 block text-3xl tracking-tight" />
          {l.images.length > 0 && (
            <div className="mt-5 flex gap-2 overflow-x-auto">
              {l.images.map((src) => (
                <img
                  key={src}
                  src={src}
                  alt=""
                  loading="lazy"
                  referrerPolicy="no-referrer"
                  className="h-40 rounded-md border border-line object-cover"
                />
              ))}
            </div>
          )}
          {l.description && (
            <p className="mt-5 whitespace-pre-line text-sm leading-relaxed text-muted">{l.description}</p>
          )}
          {l.url && (
            <a
              href={l.url}
              target="_blank"
              rel="noopener noreferrer"
              className={`${buttonClass("primary")} mt-5`}
            >
              Open on {l.marketplace} <Icon name="external" className="size-3.5" />
            </a>
          )}
          <Card className="mt-6">
            <CardHeader title="Price history" />
            <PriceHistory points={l.price_history} />
          </Card>
        </div>
        <div className="flex flex-col gap-4">
          <Card>
            <dl className="divide-y divide-line/60">
              {facts.map(([k, v]) => (
                <div key={k} className="flex justify-between gap-4 px-4 py-2.5 text-sm">
                  <dt className="text-muted">{k}</dt>
                  <dd className="truncate text-right text-fg">{v}</dd>
                </div>
              ))}
            </dl>
          </Card>
          <Card>
            <CardHeader title="Deal Score" description="Per matching search" />
            <ul className="divide-y divide-line/60">
              {l.matches.map((m) => (
                <li key={m.search_id} className="px-4 py-3">
                  <div className="flex items-center justify-between">
                    <Link
                      to="/searches/$searchId"
                      params={{ searchId: m.search_id }}
                      className="text-sm text-fg hover:text-accent"
                    >
                      {searchName(m.search_id)}
                    </Link>
                    <span className="text-lg font-semibold num">{m.deal_score}</span>
                  </div>
                  <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1">
                    {Object.entries(m.score_breakdown).map(([k, v]) => (
                      <div key={k} className="flex justify-between text-xs">
                        <dt className="text-subtle">{titleCase(k)}</dt>
                        <dd className="text-muted num">
                          {typeof v === "number" ? Math.round(v * 100) / 100 : String(v)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
