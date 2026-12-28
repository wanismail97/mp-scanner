import Ionicons from "@expo/vector-icons/Ionicons";
import { formatRelative } from "@mp-scanner/api-client/format";
import { Link, useRouter } from "expo-router";
import { Pressable, RefreshControl, ScrollView, View } from "react-native";
import { Gap, SectionHeader } from "@/components/Section";
import { EmptyState, ErrorState } from "@/components/States";
import { StatusBadge } from "@/components/StatusBadge";
import { Button, Card, Num, Text } from "@/components/ui";
import { ListingCard } from "@/features/listings/ListingCard";
import { useLatestListings, useMe, useSearches, useUnreadCount } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

function Stat({
  label,
  value,
  onPress,
}: {
  label: string;
  value: number | string | undefined;
  onPress?: () => void;
}) {
  return (
    <Pressable
      style={{ flex: 1 }}
      onPress={onPress}
      accessibilityRole={onPress ? "button" : undefined}
      accessibilityLabel={`${label} ${value ?? ""}`}
    >
      <Card style={{ padding: 14 }}>
        <Text variant="subtle">{label}</Text>
        <Num style={{ fontSize: 24, fontWeight: "700", marginTop: 4 }}>{value ?? "–"}</Num>
      </Card>
    </Pressable>
  );
}

export default function HomeScreen() {
  const router = useRouter();
  const { c } = useTheme();
  const me = useMe();
  const searches = useSearches();
  const latest = useLatestListings(5);
  const unread = useUnreadCount();
  const active = searches.data?.items.filter((s) => s.schedule.status === "active") ?? [];
  const refreshing = searches.isRefetching || latest.isRefetching;

  return (
    <ScrollView
      contentContainerStyle={{ padding: 16, paddingBottom: 32 }}
      refreshControl={
        <RefreshControl
          refreshing={refreshing}
          tintColor={c.accent}
          colors={[c.accent]}
          onRefresh={() => {
            void searches.refetch();
            void latest.refetch();
            void unread.refetch();
          }}
        />
      }
    >
      <Text variant="muted">Hello{me.data?.display_name ? `, ${me.data.display_name}` : ""}</Text>
      <View style={{ flexDirection: "row", gap: 10, marginTop: 12 }}>
        <Stat
          label="Active scans"
          value={searches.data ? active.length : undefined}
          onPress={() => router.push("/scans")}
        />
        <Stat label="Matches" value={latest.data?.total} onPress={() => router.push("/discover")} />
        <Stat label="Unread" value={unread.data} onPress={() => router.push("/alerts")} />
      </View>

      <Button
        title="New scan"
        variant="primary"
        style={{ marginTop: 16 }}
        icon={<Ionicons name="add" size={18} color={c.accentContrast} />}
        onPress={() => router.push("/scans/new")}
      />

      <SectionHeader title="Active scans" href="/scans" />
      {searches.isError ? (
        <ErrorState error={searches.error} onRetry={() => searches.refetch()} />
      ) : active.length === 0 ? (
        <Card>
          <EmptyState
            icon="radio-outline"
            title="No active scans"
            description="Start a scan to monitor marketplaces."
          />
        </Card>
      ) : (
        <Gap>
          {active.slice(0, 3).map((s) => (
            <Link key={s.id} href={`/scans/${s.id}`} asChild>
              <Pressable accessibilityRole="link">
                <Card style={{ padding: 14, flexDirection: "row", alignItems: "center", gap: 12 }}>
                  <View style={{ flex: 1 }}>
                    <Text style={{ fontWeight: "600" }} numberOfLines={1}>
                      {s.name}
                    </Text>
                    <Text variant="subtle" style={{ marginTop: 2 }}>
                      Next scan {formatRelative(s.schedule.next_run_at)}
                    </Text>
                  </View>
                  <StatusBadge status={s.status} />
                </Card>
              </Pressable>
            </Link>
          ))}
        </Gap>
      )}

      <SectionHeader title="Latest matches" href="/discover" />
      {latest.isError ? (
        <ErrorState error={latest.error} onRetry={() => latest.refetch()} />
      ) : latest.data?.items.length === 0 ? (
        <Card>
          <EmptyState title="No matches yet" description="Matching listings from your scans appear here." />
        </Card>
      ) : (
        <Gap>
          {latest.data?.items.map((l) => (
            <ListingCard key={l.id} listing={l} />
          ))}
        </Gap>
      )}

      <SectionHeader title="Watchlist" href="/watchlist" linkLabel="Open" />
    </ScrollView>
  );
}
