import { formatDateTime, formatMoney } from "@mp-scanner/api-client/format";
import {
  axisLabel,
  type PriceChart as Geometry,
  pointAt,
  priceChange,
  priceChart,
  priceSeries,
} from "@mp-scanner/api-client/insights";
import type { PricePointOut } from "@mp-scanner/shared-types";
import { type KeyboardEvent, type PointerEvent, useEffect, useMemo, useRef, useState } from "react";

// The band above the plot (top) holds the tooltip so it never covers the line.
const HEIGHT = 236;
const BOX = { left: 48, right: 16, top: 52, bottom: 28 };
const MARKER_LIMIT = 12;

function useWidth<T extends HTMLElement>(fallback: number) {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setWidth(Math.max(240, Math.round(entry.contentRect.width)));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

function PriceTable({ points }: { points: PricePointOut[] }) {
  const sorted = [...points].sort((a, b) => b.observed_at.localeCompare(a.observed_at));
  return (
    <table className="w-full text-sm">
      <thead className="sr-only">
        <tr>
          <th>Observed</th>
          <th>Price</th>
          <th>Change</th>
        </tr>
      </thead>
      <tbody>
        {sorted.map((p, i) => {
          const prev = sorted[i + 1];
          const delta = prev ? Number(p.price) - Number(prev.price) : 0;
          return (
            <tr key={p.observed_at} className="border-b border-line/60 last:border-b-0">
              <td className="px-4 py-2 text-muted num">{formatDateTime(p.observed_at)}</td>
              <td className="px-4 py-2 text-right num font-medium">{formatMoney(p.price, p.currency)}</td>
              <td className="w-28 px-4 py-2 text-right text-xs text-muted num">
                {delta === 0 ? "" : `${delta > 0 ? "+" : "−"}${formatMoney(Math.abs(delta), p.currency)}`}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Plot({ chart, width, active }: { chart: Geometry; width: number; active: number | null }) {
  const plotBottom = HEIGHT - BOX.bottom;
  const first = chart.points[0];
  const last = chart.points.at(-1);
  const hovered = active === null ? null : chart.points[active];
  const showMarkers = chart.points.length <= MARKER_LIMIT;
  return (
    <svg width={width} height={HEIGHT} className="block overflow-visible" aria-hidden="true">
      {chart.yTicks.map((t) => (
        <g key={t.value}>
          <line
            x1={BOX.left}
            x2={width - BOX.right}
            y1={t.y}
            y2={t.y}
            stroke="var(--mps-border)"
            strokeWidth={1}
            shapeRendering="crispEdges"
          />
          <text
            x={BOX.left - 8}
            y={t.y}
            dy="0.32em"
            textAnchor="end"
            className="fill-[var(--mps-text-subtle)] text-[11px] num"
          >
            {axisLabel(t.value)}
          </text>
        </g>
      ))}
      {first && (
        <text x={BOX.left} y={plotBottom + 18} className="fill-[var(--mps-text-subtle)] text-[11px]">
          {formatDateTime(new Date(first.point.t).toISOString())}
        </text>
      )}
      {last && chart.points.length > 1 && (
        <text
          x={width - BOX.right}
          y={plotBottom + 18}
          textAnchor="end"
          className="fill-[var(--mps-text-subtle)] text-[11px]"
        >
          Now
        </text>
      )}
      <path
        d={chart.path}
        fill="none"
        stroke="var(--mps-chart)"
        strokeWidth={2}
        strokeLinejoin="round"
        strokeLinecap="round"
      />
      {hovered && (
        <line
          x1={hovered.x}
          x2={hovered.x}
          y1={BOX.top}
          y2={plotBottom}
          stroke="var(--mps-text-subtle)"
          strokeWidth={1}
          shapeRendering="crispEdges"
        />
      )}
      {chart.points.map((p, i) =>
        showMarkers || i === chart.points.length - 1 || i === active ? (
          <circle
            key={p.point.t}
            cx={p.x}
            cy={p.y}
            r={i === active ? 5 : 4}
            fill="var(--mps-chart)"
            stroke="var(--mps-surface)"
            strokeWidth={2}
          />
        ) : null,
      )}
    </svg>
  );
}

/**
 * Price history as a step line (a price holds until it changes), with a crosshair tooltip
 * and the same data as a table. Single series: no legend.
 */
export function PriceHistory({ points, until }: { points: PricePointOut[]; until?: string | null }) {
  const series = useMemo(() => priceSeries(points), [points]);
  const [wrapRef, width] = useWidth<HTMLDivElement>(560);
  const [active, setActive] = useState<number | null>(null);
  const chart = useMemo(
    () =>
      priceChart(series, { width, height: HEIGHT, ...BOX }, until ? new Date(until).getTime() : undefined),
    [series, width, until],
  );

  if (!chart || series.length === 0) {
    return <p className="px-4 py-6 text-sm text-muted">No price history yet.</p>;
  }
  const change = priceChange(series);
  const currency = series[0]?.currency ?? "MYR";
  const hovered = active === null ? null : chart.points[active];

  const onMove = (e: PointerEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    setActive(pointAt(chart, e.clientX - rect.left));
  };
  const onKey = (e: KeyboardEvent<HTMLDivElement>) => {
    const lastIndex = chart.points.length - 1;
    if (e.key === "ArrowLeft") setActive((i) => Math.max(0, (i ?? lastIndex + 1) - 1));
    else if (e.key === "ArrowRight") setActive((i) => Math.min(lastIndex, (i ?? -1) + 1));
    else if (e.key === "Escape") setActive(null);
    else return;
    e.preventDefault();
  };

  return (
    <div>
      <div className="flex flex-wrap items-baseline gap-x-3 px-4 pt-3 text-xs text-muted">
        <span>
          {series.length} price {series.length === 1 ? "observation" : "observations"}
        </span>
        {change && change.amount !== 0 && (
          <span className="num">
            {change.amount < 0 ? "Down" : "Up"} {formatMoney(Math.abs(change.amount), currency)} (
            {Math.abs(change.pct).toFixed(1)}%) since first seen
          </span>
        )}
      </div>
      <div
        ref={wrapRef}
        className="relative px-0 py-2 focus:outline-none focus-visible:ring-1 focus-visible:ring-accent/25"
        role="img"
        aria-label={`Price history chart, ${series.length} observations. Use the arrow keys to read each price.`}
        // biome-ignore lint/a11y/noNoninteractiveTabindex: keyboard access to the chart readout
        tabIndex={0}
        onPointerMove={onMove}
        onPointerLeave={() => setActive(null)}
        onKeyDown={onKey}
        onBlur={() => setActive(null)}
      >
        <Plot chart={chart} width={width} active={active} />
        {hovered && (
          <div
            role="status"
            className="pointer-events-none absolute top-1 rounded-md border border-line bg-raised px-2.5 py-1.5 text-xs shadow"
            style={{
              left: Math.min(Math.max(hovered.x - 70, 4), width - 144),
              width: 140,
            }}
          >
            <div className="flex items-center gap-1.5">
              <span className="h-0.5 w-3 rounded bg-chart" aria-hidden="true" />
              <span className="font-semibold text-fg num">
                {formatMoney(hovered.point.price, hovered.point.currency)}
              </span>
            </div>
            <div className="mt-0.5 text-muted num">
              {formatDateTime(new Date(hovered.point.t).toISOString())}
            </div>
          </div>
        )}
      </div>
      <details className="border-t border-line">
        <summary className="cursor-pointer px-4 py-2.5 text-xs text-muted hover:text-fg">
          Show as table
        </summary>
        <PriceTable points={points} />
      </details>
    </div>
  );
}
