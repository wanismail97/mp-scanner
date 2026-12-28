import { formatDateTime, formatElapsed } from "@mp-scanner/api-client/format";
import type { ScanRunHistoryOut, ScanRunOut } from "@mp-scanner/shared-types";
import { Link } from "@tanstack/react-router";
import { StatusBadge } from "~/components/StatusBadge";

type Run = ScanRunOut & Partial<Pick<ScanRunHistoryOut, "search_id" | "search_name">>;

export function RunsTable({ runs, showSearch = false }: { runs: Run[]; showSearch?: boolean }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-line text-xs text-subtle">
            <th className="px-4 py-2.5 font-medium">Scan time</th>
            {showSearch && <th className="px-4 py-2.5 font-medium">Search</th>}
            <th className="px-4 py-2.5 font-medium">Status</th>
            <th className="px-4 py-2.5 text-right font-medium">Listings</th>
            <th className="px-4 py-2.5 text-right font-medium">New matches</th>
            <th className="px-4 py-2.5 font-medium">Connectors</th>
            <th className="px-4 py-2.5 text-right font-medium">Took</th>
          </tr>
        </thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id} className="border-b border-line/60 last:border-b-0 hover:bg-raised/50">
              <td className="whitespace-nowrap px-4 py-2.5 text-fg num">{formatDateTime(r.slot_at)}</td>
              {showSearch && (
                <td className="max-w-48 truncate px-4 py-2.5">
                  {r.search_id ? (
                    <Link
                      to="/searches/$searchId"
                      params={{ searchId: r.search_id }}
                      className="text-fg hover:text-accent"
                    >
                      {r.search_name}
                    </Link>
                  ) : null}
                </td>
              )}
              <td className="px-4 py-2.5">
                <StatusBadge status={r.status} />
              </td>
              <td className="whitespace-nowrap px-4 py-2.5 text-right num text-muted">{r.listings_found}</td>
              <td className="px-4 py-2.5 text-right num">
                <span className={r.new_matches ? "font-medium text-success" : "text-muted"}>
                  {r.new_matches}
                </span>
              </td>
              <td className="px-4 py-2.5">
                <div className="flex flex-wrap gap-1.5">
                  {r.connectors.map((c) => (
                    <span
                      key={c.connector_id}
                      title={c.error ?? `${c.status}, attempt ${c.attempt}`}
                      className="inline-flex items-center gap-1 rounded bg-raised px-1.5 py-0.5 text-xs text-muted"
                    >
                      {c.connector_id}
                      {c.attempt > 1 && <span className="text-warning num">×{c.attempt}</span>}
                      {c.status === "failed" && <span className="text-danger">!</span>}
                    </span>
                  ))}
                </div>
                {r.error && (
                  <p className="mt-1 max-w-72 truncate text-xs text-danger" title={r.error}>
                    {r.error}
                  </p>
                )}
              </td>
              <td className="whitespace-nowrap px-4 py-2.5 text-right num text-muted">
                {formatElapsed(r.started_at, r.finished_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
