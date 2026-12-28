/**
 * Phase 5 display helpers shared by web and Android: price history chart geometry,
 * Smart Deal Score explanation, listing comparison and keyword suggestions.
 * Pure functions; the API decides every score and match.
 */
import type { ListingMatchOut, PricePointOut } from "@mp-scanner/shared-types";

export interface PricePoint {
  t: number;
  price: number;
  currency: string;
}

/** Price observations in time order, numeric. Invalid rows are dropped. */
export function priceSeries(points: PricePointOut[]): PricePoint[] {
  return points
    .map((p) => ({ t: new Date(p.observed_at).getTime(), price: Number(p.price), currency: p.currency }))
    .filter((p) => Number.isFinite(p.t) && Number.isFinite(p.price))
    .sort((a, b) => a.t - b.t);
}

/** Rounded axis ticks (1, 2 or 5 times a power of ten) that cover [min, max]. */
export function niceTicks(min: number, max: number, count = 4): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max)) return [];
  if (min === max) {
    const pad = Math.max(Math.abs(min) * 0.1, 1);
    return niceTicks(Math.max(0, min - pad), max + pad, count);
  }
  const raw = (max - min) / Math.max(1, count);
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 5, 10].find((m) => m * power >= raw) ?? 10) * power;
  const ticks: number[] = [];
  for (let v = Math.floor(min / step) * step; v <= max + step * 1e-9; v += step) {
    ticks.push(Math.round(v * 1e6) / 1e6);
  }
  const top = ticks.at(-1) ?? min;
  if (top < max) ticks.push(top + step);
  return ticks;
}

export interface ChartBox {
  width: number;
  height: number;
  left: number;
  right: number;
  top: number;
  bottom: number;
}

export interface PriceChart {
  /** SVG path of a step line: a price holds until the next observation. */
  path: string;
  points: { x: number; y: number; point: PricePoint }[];
  yTicks: { y: number; value: number }[];
  /** x of the end of the line (the last time the listing was seen). */
  endX: number;
  x: (t: number) => number;
}

/**
 * Geometry for the price history chart. The y axis covers the price range with rounded
 * ticks; it does not start at zero because the change between prices is what matters.
 */
export function priceChart(series: PricePoint[], box: ChartBox, until?: number): PriceChart | null {
  const head = series[0];
  const tail = series.at(-1);
  if (!head || !tail) return null;
  const first = head.t;
  const last = Math.max(tail.t, until ?? 0);
  const span = last - first || 1;
  const prices = series.map((p) => p.price);
  const ticks = niceTicks(Math.min(...prices), Math.max(...prices));
  const lo = ticks[0] ?? 0;
  const hi = ticks.at(-1) ?? lo;
  const plotW = box.width - box.left - box.right;
  const plotH = box.height - box.top - box.bottom;
  const x = (t: number) =>
    box.left + (series.length === 1 && !until ? plotW / 2 : ((t - first) / span) * plotW);
  const y = (v: number) => box.top + (hi === lo ? plotH / 2 : (1 - (v - lo) / (hi - lo)) * plotH);
  const points = series.map((point) => ({ x: x(point.t), y: y(point.price), point }));
  const endX = series.length === 1 && !until ? x(first) : box.left + plotW;
  const steps = points
    .map((p, i) =>
      i === 0 ? `M${p.x.toFixed(1)},${p.y.toFixed(1)}` : `H${p.x.toFixed(1)}V${p.y.toFixed(1)}`,
    )
    .join("");
  const path = `${steps}H${endX.toFixed(1)}`;
  return { path, points, yTicks: ticks.map((value) => ({ y: y(value), value })), endX, x };
}

/** Index of the observation in effect at x (the last one at or before it). */
export function pointAt(chart: PriceChart, px: number): number {
  let index = 0;
  chart.points.forEach((p, i) => {
    if (p.x <= px + 0.5) index = i;
  });
  return index;
}

/** Compact axis label: 950, 1,200, 12K. */
export function axisLabel(value: number): string {
  if (Math.abs(value) >= 10_000) return `${+(value / 1000).toFixed(1)}K`;
  return new Intl.NumberFormat("en-MY", { maximumFractionDigits: 0 }).format(value);
}

/** Price change from the first observation, or null when there is only one. */
export function priceChange(series: PricePoint[]): { amount: number; pct: number } | null {
  const head = series[0];
  const tail = series.at(-1);
  if (!head || !tail || series.length < 2) return null;
  const first = head.price;
  const amount = tail.price - first;
  return { amount, pct: first ? (amount / first) * 100 : 0 };
}

export interface ScoreBasis {
  kind: "market" | "range";
  text: string;
}

/** Plain explanation of how the price part of the Smart Deal Score was decided. */
export function scoreBasis(match: Pick<ListingMatchOut, "score_details">): ScoreBasis {
  const d = (match.score_details ?? {}) as Record<string, unknown>;
  if (d.price_basis === "market" && typeof d.price_vs_market_pct === "number") {
    const pct = d.price_vs_market_pct;
    const n = Number(d.market_samples ?? 0);
    const where =
      Math.abs(pct) < 0.05
        ? "At the market median"
        : `${Math.abs(pct).toFixed(1)}% ${pct < 0 ? "below" : "above"} the market median`;
    return { kind: "market", text: `${where} (${n} similar listings)` };
  }
  return { kind: "range", text: "Scored against your price range (not enough market data yet)" };
}

export const MAX_COMPARE = 4;
export const MIN_COMPARE = 2;

/** Add or remove a listing from the comparison; the oldest pick drops out past the limit. */
export function toggleCompare(ids: string[], id: string): string[] {
  if (ids.includes(id)) return ids.filter((x) => x !== id);
  return [...ids, id].slice(-MAX_COMPARE);
}

/** Lowest value wins; returns the indexes that hold the best value, or [] if none or all equal. */
export function bestIndexes(values: (number | null | undefined)[], better: "low" | "high"): number[] {
  const nums = values.map((v) => (typeof v === "number" && Number.isFinite(v) ? v : null));
  const present = nums.filter((v): v is number => v !== null);
  if (present.length < 2) return [];
  const best = better === "low" ? Math.min(...present) : Math.max(...present);
  if (present.every((v) => v === best)) return [];
  return nums.flatMap((v, i) => (v === best ? [i] : []));
}

/** Add a suggested keyword unless the list already has it (case-insensitive). */
export function addKeyword(list: string[], keyword: string): string[] {
  const k = keyword.trim();
  if (!k || list.some((x) => x.toLowerCase() === k.toLowerCase())) return list;
  return [...list, k];
}

/** Short help for the advanced keyword syntax (Phase 5). */
export const KEYWORD_SYNTAX_HELP: { example: string; meaning: string }[] = [
  { example: '"iphone 15 pro"', meaning: "Exact phrase, words in this order" },
  { example: "galax*", meaning: "Word starting with galax" },
  { example: "~samsung", meaning: "Allows a small typo (samsnug)" },
];
