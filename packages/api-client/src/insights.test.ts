import { describe, expect, it } from "vitest";
import {
  addKeyword,
  bestIndexes,
  niceTicks,
  pointAt,
  priceChange,
  priceChart,
  priceSeries,
  scoreBasis,
  toggleCompare,
} from "./insights";
import { emptyValues, fromCriteria, toCriteria } from "./searchForm";

const POINTS = [
  { observed_at: "2026-12-02T10:00:00Z", price: "1000.00", currency: "MYR" },
  { observed_at: "2026-12-01T10:00:00Z", price: "1200.00", currency: "MYR" },
  { observed_at: "2026-12-03T10:00:00Z", price: "950.00", currency: "MYR" },
];
const BOX = { width: 400, height: 200, left: 40, right: 10, top: 10, bottom: 20 };

describe("price chart", () => {
  it("sorts the series and computes the change", () => {
    const s = priceSeries(POINTS);
    expect(s.map((p) => p.price)).toEqual([1200, 1000, 950]);
    expect(priceChange(s)).toEqual({ amount: -250, pct: (-250 / 1200) * 100 });
    expect(priceChange(s.slice(0, 1))).toBeNull();
  });

  it("uses rounded ticks covering the range", () => {
    expect(niceTicks(950, 1200)).toEqual([900, 1000, 1100, 1200]);
    expect(niceTicks(0, 7)).toEqual([0, 2, 4, 6, 8]);
    expect(niceTicks(500, 500).length).toBeGreaterThan(1);
  });

  it("draws a step line that reaches the end of the plot", () => {
    const chart = priceChart(priceSeries(POINTS), BOX, Date.parse("2026-12-04T10:00:00Z"));
    expect(chart).not.toBeNull();
    if (!chart) return;
    expect(chart.path.startsWith("M40.0,")).toBe(true);
    expect(chart.path.endsWith("H390.0")).toBe(true);
    expect(chart.points.map((p) => Math.round(p.x))).toEqual([40, 157, 273]);
    // Highest price sits highest (smallest y).
    expect(chart.points[0]?.y).toBeLessThan(chart.points[2]?.y ?? 0);
    expect(pointAt(chart, 200)).toBe(1);
    expect(pointAt(chart, 10)).toBe(0);
    expect(pointAt(chart, 389)).toBe(2);
  });

  it("handles a single observation and no data", () => {
    const one = priceChart(priceSeries(POINTS.slice(0, 1)), BOX);
    expect(one?.points[0]?.x).toBe(215);
    expect(priceChart([], BOX)).toBeNull();
  });
});

describe("score basis", () => {
  it("explains a market comparison", () => {
    const basis = scoreBasis({
      score_details: { price_basis: "market", price_vs_market_pct: -12.34, market_samples: 9 },
    });
    expect(basis).toEqual({ kind: "market", text: "12.3% below the market median (9 similar listings)" });
    expect(
      scoreBasis({ score_details: { price_basis: "market", price_vs_market_pct: 5, market_samples: 6 } })
        .text,
    ).toContain("above");
  });

  it("falls back to the price range", () => {
    expect(scoreBasis({ score_details: { price_basis: "range" } }).kind).toBe("range");
    expect(scoreBasis({ score_details: {} }).kind).toBe("range");
  });
});

describe("compare and keywords", () => {
  it("keeps at most four listings", () => {
    let ids: string[] = [];
    for (const id of ["a", "b", "c", "d", "e"]) ids = toggleCompare(ids, id);
    expect(ids).toEqual(["b", "c", "d", "e"]);
    expect(toggleCompare(ids, "c")).toEqual(["b", "d", "e"]);
  });

  it("finds the best values", () => {
    expect(bestIndexes([1200, 950, 950, null], "low")).toEqual([1, 2]);
    expect(bestIndexes([70, 85], "high")).toEqual([1]);
    expect(bestIndexes([5, 5], "low")).toEqual([]);
    expect(bestIndexes([5, null], "low")).toEqual([]);
  });

  it("adds a suggestion once", () => {
    expect(addKeyword(["iPhone 15"], "iphone 15")).toEqual(["iPhone 15"]);
    expect(addKeyword(["iPhone 15"], " ip15 ")).toEqual(["iPhone 15", "ip15"]);
  });
});

describe("templates", () => {
  it("round-trips criteria through the form", () => {
    const v = { ...emptyValues(["mock"]), name: "X", keywords: ["iphone"], priceMax: "3000", interval: 600 };
    const criteria = toCriteria(v);
    expect("name" in criteria).toBe(false);
    const back = fromCriteria({ ...criteria, price_max: "3000.00", price_min: null } as never, "Copy");
    expect(back.name).toBe("Copy");
    expect(back.keywords).toEqual(["iphone"]);
    expect(back.priceMax).toBe("3000");
    expect(back.interval).toBe(600);
  });
});
