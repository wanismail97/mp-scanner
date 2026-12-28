import Ionicons from "@expo/vector-icons/Ionicons";
import { formatDuration, formatRelative } from "@mp-scanner/api-client/format";
import type { SearchOut } from "@mp-scanner/shared-types";
import { Link, useRouter } from "expo-router";
import { FlatList, Pressable, RefreshControl, View } from "react-native";
import { EmptyState, ErrorState } from "@/components/States";
import { StatusBadge } from "@/components/StatusBadge";
import { Button, Card, Loading, Text } from "@/components/ui";
import { SearchCommandButton } from "@/features/searches/SearchCommandButton";
import { useSearches } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

function ScanRow({ s }: { s: SearchOut }) {
  const schedule =
    s.schedule.status === "active"
      ? `Every ${formatDuration(s.schedule.interval_seconds)} · next ${formatRelative(s.schedule.next_run_at)}`
      : `Every ${formatDuration(s.schedule.interval_seconds)} · ${formatDuration(s.schedule.duration_seconds)}`;
  return (
    <Link href={`/scans/${s.id}`} asChild>
      <Pressable accessibilityRole="link" accessibilityLabel={s.name}>
        <Card style={{ padding: 14, gap: 10 }}>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
            <Text style={{ fontWeight: "600", flex: 1 }} numberOfLines={1}>
              {s.name}
            </Text>
            <StatusBadge status={s.status} />
          </View>
          <Text variant="muted" numberOfLines={1}>
            {[...s.keywords, ...s.required_keywords].join(", ")}
          </Text>
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
            <Text variant="subtle" style={{ flex: 1 }} numberOfLines={1}>
              {schedule}
            </Text>
            <SearchCommandButton search={s} compact />
          </View>
        </Card>
      </Pressable>
    </Link>
  );
}

/** My Scans: every search profile with its schedule state and start/pause/resume. */
export default function ScansScreen() {
  const router = useRouter();
  const { c } = useTheme();
  const q = useSearches();
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (q.isPending) return <Loading />;
  return (
    <View style={{ flex: 1 }}>
      <FlatList
        data={q.data.items}
        keyExtractor={(s) => s.id}
        contentContainerStyle={{ padding: 16, gap: 10, paddingBottom: 96 }}
        renderItem={({ item }) => <ScanRow s={item} />}
        ListEmptyComponent={
          <EmptyState
            icon="radio-outline"
            title="No scans yet"
            description="A scan holds your keywords, price range, location and schedule."
          />
        }
        refreshControl={
          <RefreshControl
            refreshing={q.isRefetching}
            onRefresh={() => void q.refetch()}
            tintColor={c.accent}
            colors={[c.accent]}
          />
        }
      />
      <View style={{ position: "absolute", right: 16, bottom: 16 }}>
        <Button
          title="New scan"
          variant="primary"
          icon={<Ionicons name="add" size={18} color={c.accentContrast} />}
          onPress={() => router.push("/scans/new")}
        />
      </View>
    </View>
  );
}
