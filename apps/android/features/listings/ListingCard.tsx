import { formatMoney, formatRelative, titleCase } from "@mp-scanner/api-client/format";
import type { ListingOut } from "@mp-scanner/shared-types";
import { Link } from "expo-router";
import { Image, Pressable, View } from "react-native";
import { Card, Num, Text } from "@/components/ui";
import { useTheme } from "@/hooks/useTheme";
import { CompareToggle } from "./compare";
import { WatchButton } from "./WatchButton";

export function ScorePill({ score }: { score: number | null | undefined }) {
  const { c } = useTheme();
  if (score === null || score === undefined) return null;
  const color = score >= 80 ? c.success : score >= 60 ? c.accent : c.textMuted;
  return (
    <View
      accessibilityLabel={`Deal Score ${score}`}
      style={{ paddingHorizontal: 6, paddingVertical: 2, borderRadius: 6, backgroundColor: `${color}1F` }}
    >
      <Num style={{ color, fontSize: 12, fontWeight: "700" }}>{score}</Num>
    </View>
  );
}

export function ListingCard({ listing }: { listing: ListingOut }) {
  const { c } = useTheme();
  const meta = [listing.condition ? titleCase(listing.condition) : null, listing.location]
    .filter(Boolean)
    .join(" · ");
  return (
    <Link href={`/listings/${listing.id}`} asChild>
      <Pressable accessibilityRole="link" accessibilityLabel={listing.title}>
        {({ pressed }) => (
          <Card style={{ padding: 14, flexDirection: "row", gap: 12, opacity: pressed ? 0.85 : 1 }}>
            {listing.image_url ? (
              <Image
                source={{ uri: listing.image_url }}
                style={{ width: 64, height: 64, borderRadius: 8, backgroundColor: c.surfaceRaised }}
              />
            ) : null}
            <View style={{ flex: 1, minWidth: 0 }}>
              <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                <Text
                  variant="subtle"
                  style={{ textTransform: "uppercase", letterSpacing: 0.6, fontWeight: "600" }}
                >
                  {listing.marketplace}
                </Text>
                <ScorePill score={listing.best_deal_score} />
                <View style={{ flex: 1 }} />
                <CompareToggle listingId={listing.id} />
                <WatchButton listingId={listing.id} watched={listing.watched ?? false} />
              </View>
              <Text numberOfLines={2} style={{ fontWeight: "500", marginTop: 2 }}>
                {listing.title}
              </Text>
              <Text variant="price" style={{ marginTop: 6 }}>
                {formatMoney(listing.price, listing.currency)}
              </Text>
              <Text variant="subtle" numberOfLines={1} style={{ marginTop: 2 }}>
                {meta ? `${meta} · ` : ""}found {formatRelative(listing.first_seen_at)}
              </Text>
            </View>
          </Card>
        )}
      </Pressable>
    </Link>
  );
}
