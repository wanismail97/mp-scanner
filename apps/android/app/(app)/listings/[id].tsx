import Ionicons from "@expo/vector-icons/Ionicons";
import { formatDateTime, formatMoney, formatRelative, titleCase } from "@mp-scanner/api-client/format";
import type { PricePointOut } from "@mp-scanner/shared-types";
import { Link, Stack, useLocalSearchParams } from "expo-router";
import * as WebBrowser from "expo-web-browser";
import { Image, ScrollView, View } from "react-native";
import { ErrorState } from "@/components/States";
import { Button, Card, Loading, Num, Text } from "@/components/ui";
import { ScorePill } from "@/features/listings/ListingCard";
import { WatchButton } from "@/features/listings/WatchButton";
import { useListing, useSearches } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

function PriceHistory({ points }: { points: PricePointOut[] }) {
  const { c } = useTheme();
  if (points.length === 0) return <Text variant="muted">No price history yet.</Text>;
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
            <Num
              style={{
                width: 88,
                textAlign: "right",
                fontSize: 12,
                color: delta < 0 ? c.success : delta > 0 ? c.danger : c.textSubtle,
              }}
            >
              {delta === 0 ? "" : `${delta > 0 ? "+" : "−"}${formatMoney(Math.abs(delta), p.currency)}`}
            </Num>
          </View>
        );
      })}
    </View>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", gap: 16, paddingVertical: 6 }}>
      <Text variant="muted">{label}</Text>
      <Text style={{ flexShrink: 1, textAlign: "right" }}>{value}</Text>
    </View>
  );
}

/** Listing detail: images, price, seller, price history and Deal Score per matching scan. */
export default function ListingScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { c } = useTheme();
  const q = useListing(id);
  const searches = useSearches();
  const searchName = (sid: string) => searches.data?.items.find((s) => s.id === sid)?.name ?? "Scan";

  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (!q.data) return <Loading />;
  const l = q.data;
  const images = l.images.length ? l.images : l.image_url ? [l.image_url] : [];

  return (
    <>
      <Stack.Screen
        options={{ headerRight: () => <WatchButton listingId={l.id} watched={l.watched} size={22} /> }}
      />
      <ScrollView contentContainerStyle={{ paddingBottom: 32 }}>
        {images.length > 0 ? (
          <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false}>
            {images.map((src) => (
              <Image
                key={src}
                source={{ uri: src }}
                style={{ width: 360, height: 260, backgroundColor: c.surfaceRaised }}
                resizeMode="cover"
              />
            ))}
          </ScrollView>
        ) : null}
        <View style={{ padding: 16, gap: 12 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
            <Text
              variant="subtle"
              style={{ textTransform: "uppercase", letterSpacing: 0.6, fontWeight: "600" }}
            >
              {l.marketplace}
            </Text>
            <ScorePill score={l.best_deal_score} />
          </View>
          <Text variant="title" style={{ fontSize: 20 }}>
            {l.title}
          </Text>
          <Text variant="price" style={{ fontSize: 26 }}>
            {formatMoney(l.price, l.currency)}
          </Text>
          {l.url ? (
            <Button
              title={`Open on ${l.marketplace}`}
              variant="primary"
              icon={<Ionicons name="open-outline" size={16} color={c.accentContrast} />}
              onPress={() => void WebBrowser.openBrowserAsync(l.url as string)}
            />
          ) : null}

          <Card style={{ paddingHorizontal: 16, paddingVertical: 8 }}>
            <Detail label="Condition" value={l.condition ? titleCase(l.condition) : "—"} />
            <Detail label="Location" value={l.location ?? "—"} />
            <Detail
              label="Seller"
              value={
                l.seller?.name ? `${l.seller.name}${l.seller.rating ? ` · ${l.seller.rating}★` : ""}` : "—"
              }
            />
            <Detail label="First seen" value={formatRelative(l.first_seen_at)} />
            <Detail label="Last seen" value={formatRelative(l.last_seen_at)} />
          </Card>

          {l.description ? (
            <Card style={{ padding: 16, gap: 8 }}>
              <Text variant="heading">Description</Text>
              <Text variant="muted">{l.description}</Text>
            </Card>
          ) : null}

          <Card style={{ padding: 16, gap: 8 }}>
            <Text variant="heading">Price history</Text>
            <PriceHistory points={l.price_history} />
          </Card>

          {l.matches.length > 0 ? (
            <Card style={{ padding: 16, gap: 12 }}>
              <Text variant="heading">Deal Score</Text>
              {l.matches.map((m) => (
                <View key={m.search_id} style={{ gap: 6 }}>
                  <View
                    style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}
                  >
                    <Link href={`/scans/${m.search_id}`}>
                      <Text tone="accent">{searchName(m.search_id)}</Text>
                    </Link>
                    <Num style={{ fontSize: 18, fontWeight: "700" }}>{m.deal_score}</Num>
                  </View>
                  {Object.entries(m.score_breakdown).map(([k, v]) => (
                    <View key={k} style={{ flexDirection: "row", justifyContent: "space-between" }}>
                      <Text variant="subtle">{titleCase(k)}</Text>
                      <Num style={{ fontSize: 12, color: c.textMuted }}>
                        {typeof v === "number" ? Math.round(v * 100) / 100 : String(v)}
                      </Num>
                    </View>
                  ))}
                </View>
              ))}
            </Card>
          ) : null}
        </View>
      </ScrollView>
    </>
  );
}
