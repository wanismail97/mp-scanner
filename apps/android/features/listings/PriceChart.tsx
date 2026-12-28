/**
 * Price history as a step line (a price holds until it changes). Drawn with plain Views so
 * no chart library is needed; geometry is shared with the web (`api-client/insights`).
 * Tap the plot to read a price; the readout above shows the latest price by default.
 */
import { formatDateTime, formatMoney } from "@mp-scanner/api-client/format";
import { axisLabel, pointAt, priceChange, priceChart, priceSeries } from "@mp-scanner/api-client/insights";
import type { PricePointOut } from "@mp-scanner/shared-types";
import { useMemo, useState } from "react";
import { type LayoutChangeEvent, Pressable, View } from "react-native";
import { Num, Text } from "@/components/ui";
import { useTheme } from "@/hooks/useTheme";

const HEIGHT = 168;
const BOX = { left: 44, right: 8, top: 8, bottom: 22 };
const LINE = 2;
const MARKER = 8;
const MARKER_LIMIT = 12;

function PriceTable({ points }: { points: PricePointOut[] }) {
  const { c } = useTheme();
  const sorted = [...points].sort((a, b) => b.observed_at.localeCompare(a.observed_at));
  return (
    <View>
      {sorted.map((p, i) => {
        const prev = sorted[i + 1];
        const delta = prev ? Number(p.price) - Number(prev.price) : 0;
        return (
          <View
            key={p.observed_at}
            style={{
              flexDirection: "row",
              paddingVertical: 8,
              borderTopWidth: i ? 1 : 0,
              borderTopColor: c.border,
            }}
          >
            <Num style={{ flex: 1, color: c.textMuted, fontSize: 13 }}>{formatDateTime(p.observed_at)}</Num>
            <Num style={{ fontWeight: "600" }}>{formatMoney(p.price, p.currency)}</Num>
            <Num style={{ width: 88, textAlign: "right", fontSize: 12, color: c.textMuted }}>
              {delta === 0 ? "" : `${delta > 0 ? "+" : "−"}${formatMoney(Math.abs(delta), p.currency)}`}
            </Num>
          </View>
        );
      })}
    </View>
  );
}

export function PriceHistory({ points, until }: { points: PricePointOut[]; until?: string | null }) {
  const { c } = useTheme();
  const [width, setWidth] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const [showTable, setShowTable] = useState(false);
  const series = useMemo(() => priceSeries(points), [points]);
  const chart = useMemo(
    () =>
      width > 0
        ? priceChart(series, { width, height: HEIGHT, ...BOX }, until ? new Date(until).getTime() : undefined)
        : null,
    [series, width, until],
  );

  if (series.length === 0) return <Text variant="muted">No price history yet.</Text>;
  const change = priceChange(series);
  const currency = series[0]?.currency ?? "MYR";
  const changeText = change
    ? `· ${change.amount < 0 ? "Down" : "Up"} ${formatMoney(Math.abs(change.amount), currency)} (${Math.abs(change.pct).toFixed(1)}%) since first seen`
    : "";
  const index = selected ?? series.length - 1;
  const current = series[index];

  const segments: { left: number; top: number; width: number; height: number }[] = [];
  if (chart) {
    chart.points.forEach((p, i) => {
      const next = chart.points[i + 1];
      const endX = next ? next.x : chart.endX;
      segments.push({ left: p.x - LINE / 2, top: p.y - LINE / 2, width: endX - p.x + LINE, height: LINE });
      if (next) {
        const top = Math.min(p.y, next.y);
        segments.push({
          left: next.x - LINE / 2,
          top: top - LINE / 2,
          width: LINE,
          height: Math.abs(next.y - p.y) + LINE,
        });
      }
    });
  }

  return (
    <View style={{ gap: 8 }}>
      <View style={{ flexDirection: "row", alignItems: "baseline", gap: 8, flexWrap: "wrap" }}>
        {current ? (
          <>
            <Num style={{ fontSize: 16, fontWeight: "700" }}>
              {formatMoney(current.price, current.currency)}
            </Num>
            <Num style={{ color: c.textMuted, fontSize: 12 }}>
              {selected === null ? "Latest" : formatDateTime(new Date(current.t).toISOString())}
            </Num>
          </>
        ) : null}
        {change && change.amount !== 0 ? (
          <Num style={{ color: c.textMuted, fontSize: 12 }}>{changeText}</Num>
        ) : null}
      </View>
      <Pressable
        accessibilityRole="adjustable"
        accessibilityLabel={`Price history chart, ${series.length} observations`}
        accessibilityValue={{
          text: current
            ? `${formatMoney(current.price, current.currency)}, ${formatDateTime(new Date(current.t).toISOString())}`
            : "",
        }}
        accessibilityActions={[{ name: "increment" }, { name: "decrement" }]}
        onAccessibilityAction={(e) => {
          const step = e.nativeEvent.actionName === "increment" ? 1 : -1;
          setSelected(Math.min(series.length - 1, Math.max(0, index + step)));
        }}
        onLayout={(e: LayoutChangeEvent) => setWidth(Math.round(e.nativeEvent.layout.width))}
        onPressIn={(e) => chart && setSelected(pointAt(chart, e.nativeEvent.locationX))}
        onPressOut={() => setSelected(null)}
        style={{ height: HEIGHT }}
        testID="price-chart"
      >
        {chart ? (
          <View pointerEvents="none" style={{ flex: 1 }}>
            {chart.yTicks.map((t) => (
              <View key={t.value}>
                <View
                  style={{
                    position: "absolute",
                    left: BOX.left,
                    right: BOX.right,
                    top: t.y,
                    height: 1,
                    backgroundColor: c.border,
                  }}
                />
                <Num
                  style={{
                    position: "absolute",
                    left: 0,
                    width: BOX.left - 8,
                    top: t.y - 8,
                    textAlign: "right",
                    fontSize: 11,
                    color: c.textSubtle,
                  }}
                >
                  {axisLabel(t.value)}
                </Num>
              </View>
            ))}
            {segments.map((s) => (
              <View
                key={`${s.left.toFixed(1)}:${s.top.toFixed(1)}:${s.width.toFixed(1)}`}
                style={{ position: "absolute", ...s, backgroundColor: c.chart, borderRadius: LINE / 2 }}
              />
            ))}
            {selected !== null && chart.points[selected] ? (
              <View
                style={{
                  position: "absolute",
                  left: (chart.points[selected]?.x ?? 0) - 0.5,
                  top: BOX.top,
                  bottom: BOX.bottom,
                  width: 1,
                  backgroundColor: c.textSubtle,
                }}
              />
            ) : null}
            {chart.points.map((p, i) =>
              chart.points.length <= MARKER_LIMIT || i === index ? (
                <View
                  key={p.point.t}
                  style={{
                    position: "absolute",
                    left: p.x - MARKER / 2 - 2,
                    top: p.y - MARKER / 2 - 2,
                    width: MARKER + 4,
                    height: MARKER + 4,
                    borderRadius: (MARKER + 4) / 2,
                    borderWidth: 2,
                    borderColor: c.surface,
                    backgroundColor: c.chart,
                  }}
                />
              ) : null,
            )}
            <Text variant="subtle" style={{ position: "absolute", left: BOX.left, bottom: 2, fontSize: 11 }}>
              {formatDateTime(points.length ? new Date(series[0]?.t ?? 0).toISOString() : null)}
            </Text>
            {series.length > 1 ? (
              <Text
                variant="subtle"
                style={{ position: "absolute", right: BOX.right, bottom: 2, fontSize: 11 }}
              >
                Now
              </Text>
            ) : null}
          </View>
        ) : null}
      </Pressable>
      <Pressable accessibilityRole="button" onPress={() => setShowTable((s) => !s)} hitSlop={8}>
        <Text variant="subtle" tone="accent">
          {showTable ? "Hide table" : "Show as table"}
        </Text>
      </Pressable>
      {showTable ? <PriceTable points={points} /> : null}
    </View>
  );
}
