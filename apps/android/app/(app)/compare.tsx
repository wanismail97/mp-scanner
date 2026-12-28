import { formatDateTime, formatMoney, titleCase } from "@mp-scanner/api-client/format";
import { bestIndexes, priceChange, priceSeries, scoreBasis } from "@mp-scanner/api-client/insights";
import type { ListingDetailOut } from "@mp-scanner/shared-types";
import { Link } from "expo-router";
import type { ReactNode } from "react";
import { Image, Pressable, ScrollView, View } from "react-native";
import { ErrorState } from "@/components/States";
import { Center, Loading, Num, Text } from "@/components/ui";
import { useCompare } from "@/features/listings/compare";
import { useCompareListings } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

const COLUMN = 180;
const LABEL = 104;

const bestScore = (l: ListingDetailOut) =>
  l.matches.length ? Math.max(...l.matches.map((m) => m.deal_score)) : null;

interface Row {
  label: string;
  value: (l: ListingDetailOut) => string;
  best?: { of: (l: ListingDetailOut) => number | null; better: "low" | "high" };
  strong?: boolean;
}

const ROWS: Row[] = [
  {
    label: "Price",
    value: (l) => formatMoney(l.price, l.currency),
    best: { of: (l) => (l.price === null ? null : Number(l.price)), better: "low" },
    strong: true,
  },
  {
    label: "Deal Score",
    value: (l) => String(bestScore(l) ?? "—"),
    best: { of: bestScore, better: "high" },
    strong: true,
  },
  {
    label: "Vs market",
    value: (l) => {
      const m = [...l.matches].sort((a, b) => b.deal_score - a.deal_score)[0];
      return m ? scoreBasis(m).text : "—";
    },
  },
  {
    label: "Price change",
    value: (l) => {
      const ch = priceChange(priceSeries(l.price_history));
      if (!ch || ch.amount === 0) return "No change";
      return `${ch.amount < 0 ? "Down" : "Up"} ${formatMoney(Math.abs(ch.amount), l.currency)} (${Math.abs(ch.pct).toFixed(1)}%)`;
    },
  },
  { label: "Marketplace", value: (l) => l.marketplace },
  { label: "Condition", value: (l) => (l.condition ? titleCase(l.condition) : "—") },
  { label: "Location", value: (l) => l.location ?? "—" },
  { label: "Seller", value: (l) => l.seller?.name ?? "—" },
  { label: "First seen", value: (l) => formatDateTime(l.first_seen_at) },
];

function Cell({ children, best, width }: { children: ReactNode; best?: boolean; width: number }) {
  const { c } = useTheme();
  return (
    <View
      style={{
        width,
        paddingHorizontal: 10,
        paddingVertical: 10,
        backgroundColor: best ? `${c.success}1F` : "transparent",
        gap: 2,
      }}
    >
      {children}
    </View>
  );
}

/** Side-by-side comparison of 2-4 picked listings (Phase 5). */
export default function CompareScreen() {
  const { c } = useTheme();
  const { ids, remove } = useCompare();
  const q = useCompareListings(ids);

  if (ids.length < 2) {
    return (
      <Center>
        <Text variant="heading">Pick listings to compare</Text>
        <Text variant="muted" style={{ textAlign: "center", marginTop: 6 }}>
          Tap the compare icon on two to four listings.
        </Text>
      </Center>
    );
  }
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data) return <Loading />;
  const listings = q.data;

  return (
    <ScrollView contentContainerStyle={{ paddingVertical: 12 }}>
      <ScrollView horizontal showsHorizontalScrollIndicator={false}>
        <View>
          <View style={{ flexDirection: "row", borderBottomWidth: 1, borderBottomColor: c.border }}>
            <View style={{ width: LABEL }} />
            {listings.map((l) => (
              <Cell key={l.id} width={COLUMN}>
                {l.images[0] ? (
                  <Image
                    source={{ uri: l.images[0] }}
                    style={{
                      width: COLUMN - 20,
                      height: 90,
                      borderRadius: 8,
                      backgroundColor: c.surfaceRaised,
                    }}
                  />
                ) : null}
                <Link href={`/listings/${l.id}`}>
                  <Text numberOfLines={2} style={{ fontWeight: "600" }}>
                    {l.title}
                  </Text>
                </Link>
                <Pressable accessibilityRole="button" onPress={() => remove(l.id)} hitSlop={6}>
                  <Text variant="subtle">Remove</Text>
                </Pressable>
              </Cell>
            ))}
          </View>
          {ROWS.map((row) => {
            const best = row.best ? bestIndexes(listings.map(row.best.of), row.best.better) : [];
            return (
              <View
                key={row.label}
                style={{ flexDirection: "row", borderBottomWidth: 1, borderBottomColor: c.border }}
              >
                <Cell width={LABEL}>
                  <Text variant="subtle">{row.label}</Text>
                </Cell>
                {listings.map((l, i) => (
                  <Cell key={l.id} width={COLUMN} best={best.includes(i)}>
                    <Num style={row.strong ? { fontSize: 16, fontWeight: "700" } : { fontSize: 13 }}>
                      {row.value(l)}
                    </Num>
                    {best.includes(i) ? (
                      <Text variant="subtle" tone="success" style={{ fontWeight: "600" }}>
                        ✓ Best
                      </Text>
                    ) : null}
                  </Cell>
                ))}
              </View>
            );
          })}
        </View>
      </ScrollView>
    </ScrollView>
  );
}
