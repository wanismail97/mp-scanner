import { formatRelative, titleCase } from "@mp-scanner/api-client/format";
import type { ListingOut } from "@mp-scanner/shared-types";
import { Link } from "@tanstack/react-router";
import { Price } from "~/components/Price";
import { CompareToggle } from "./compare";
import { WatchButton } from "./WatchButton";

function ScorePill({ score }: { score: number | null | undefined }) {
  if (score === null || score === undefined) return null;
  const tone =
    score >= 80
      ? "text-success bg-success/10"
      : score >= 60
        ? "text-accent bg-accent/10"
        : "text-muted bg-raised";
  return (
    <span
      className={`rounded px-1.5 py-0.5 text-xs font-medium num ${tone}`}
      title="Deal Score: how well this listing matches your criteria"
    >
      {score}
    </span>
  );
}

export function ListingCard({ listing }: { listing: ListingOut }) {
  return (
    <Link
      to="/listings/$listingId"
      params={{ listingId: listing.id }}
      className="group flex flex-col rounded-lg border border-line bg-surface p-4 transition-colors duration-150 hover:border-muted/40 animate-in"
    >
      <div className="flex items-start justify-between gap-3">
        <span className="rounded bg-raised px-1.5 py-0.5 text-[11px] font-medium uppercase tracking-wide text-muted">
          {listing.marketplace}
        </span>
        <div className="-mt-1 -mr-1 flex items-center gap-1">
          <ScorePill score={listing.best_deal_score} />
          <CompareToggle listingId={listing.id} />
          <WatchButton listingId={listing.id} watched={listing.watched ?? false} />
        </div>
      </div>
      <h3 className="mt-3 line-clamp-2 text-sm font-medium text-fg group-hover:text-accent">
        {listing.title}
      </h3>
      <div className="mt-auto pt-4">
        <Price value={listing.price} currency={listing.currency} className="text-lg text-fg" />
        <div className="mt-1 flex items-center gap-2 text-xs text-muted">
          {listing.condition && <span>{titleCase(listing.condition)}</span>}
          {listing.condition && listing.location && <span className="text-subtle">·</span>}
          {listing.location && <span className="truncate">{listing.location}</span>}
        </div>
        <p className="mt-2 text-xs text-subtle">Found {formatRelative(listing.first_seen_at)}</p>
      </div>
    </Link>
  );
}

export function ListingGrid({ listings }: { listings: ListingOut[] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {listings.map((l) => (
        <ListingCard key={l.id} listing={l} />
      ))}
    </div>
  );
}
