import { formatDateTime, formatDuration, formatRelative } from "@mp-scanner/api-client/format";
import type { SearchOut } from "@mp-scanner/shared-types";

export function ScheduleSummary({ search }: { search: SearchOut }) {
  const s = search.schedule;
  const items: [string, string][] = [
    ["Every", formatDuration(s.interval_seconds)],
    ["Duration", formatDuration(s.duration_seconds)],
    ["Next scan", s.status === "active" ? formatRelative(s.next_run_at) : "—"],
    ["Ends", s.ends_at ? formatDateTime(s.ends_at) : s.starts_at ? "Until stopped" : "—"],
  ];
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-4">
      {items.map(([label, value]) => (
        <div key={label}>
          <dt className="text-xs text-subtle">{label}</dt>
          <dd className="mt-0.5 text-sm text-fg num">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
