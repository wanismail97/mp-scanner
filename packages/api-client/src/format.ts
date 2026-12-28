/** Display formatting shared by web and Android. Pure functions; no business rules. */

const LOCALE = "en-MY";

export function formatMoney(value: string | number | null | undefined, currency = "MYR"): string {
  if (value === null || value === undefined || value === "") return "—";
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isFinite(n)) return "—";
  return new Intl.NumberFormat(LOCALE, {
    style: "currency",
    currency,
    minimumFractionDigits: n % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(n);
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Intl.DateTimeFormat(LOCALE, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(iso));
}

export function formatRelative(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return "—";
  // Built by hand: Intl.RelativeTimeFormat is not reliably available on Hermes (Android).
  const diff = (new Date(iso).getTime() - now.getTime()) / 1000;
  const abs = Math.abs(diff);
  if (abs < 45) return diff >= 0 ? "in a few seconds" : "just now";
  const [n, unit] =
    abs < 3600
      ? [Math.round(abs / 60), "minute"]
      : abs < 86400
        ? [Math.round(abs / 3600), "hour"]
        : [Math.round(abs / 86400), "day"];
  if (unit === "day" && n === 1) return diff >= 0 ? "tomorrow" : "yesterday";
  const label = `${n} ${unit}${n === 1 ? "" : "s"}`;
  return diff >= 0 ? `in ${label}` : `${label} ago`;
}

/** 300 -> "5 min", 86400 -> "24 h", 259200 -> "3 days". */
export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return "Until stopped";
  if (seconds < 3600) return `${Math.round(seconds / 60)} min`;
  if (seconds < 86400 * 2 && seconds % 86400 !== 0) return `${+(seconds / 3600).toFixed(1)} h`;
  if (seconds === 86400) return "24 h";
  return `${+(seconds / 86400).toFixed(1)} days`;
}

export function formatElapsed(start: string | null, end: string | null): string {
  if (!start || !end) return "—";
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (ms < 1000) return `${ms} ms`;
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)} s`;
  return `${Math.round(ms / 60_000)} min`;
}

export function titleCase(value: string): string {
  return value.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}
