import Ionicons from "@expo/vector-icons/Ionicons";
import { formatRelative } from "@mp-scanner/api-client/format";
import type { NotificationOut } from "@mp-scanner/shared-types";
import { useNavigation, useRouter } from "expo-router";
import { useLayoutEffect } from "react";
import { FlatList, Pressable, RefreshControl, View } from "react-native";
import { EmptyState, ErrorState } from "@/components/States";
import { Button, Loading, Text } from "@/components/ui";
import { useAlerts, useMarkAllRead, useMarkRead } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

const ICONS: Record<string, React.ComponentProps<typeof Ionicons>["name"]> = {
  new_listing: "sparkles-outline",
  price_drop: "trending-down-outline",
  listing_updated: "create-outline",
  search_completed: "checkmark-done-outline",
  search_expired: "time-outline",
  connector_error: "warning-outline",
  scan_recovery: "refresh-outline",
};

function targetOf(n: NotificationOut): string | null {
  if (n.listing_id) return `/listings/${n.listing_id}`;
  if (n.search_profile_id) return `/scans/${n.search_profile_id}`;
  return null;
}

/** Notification Center: the inbox, newest first. Tapping opens the listing or scan. */
export default function AlertsScreen() {
  const { c } = useTheme();
  const router = useRouter();
  const navigation = useNavigation();
  const alerts = useAlerts();
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();
  const items = alerts.data?.pages.flatMap((p) => p.items) ?? [];
  const anyUnread = items.some((n) => !n.read_at);

  useLayoutEffect(() => {
    navigation.setOptions({
      headerRight: () =>
        anyUnread ? (
          <Button
            title="Mark all read"
            variant="ghost"
            compact
            loading={markAll.isPending}
            onPress={() => markAll.mutate()}
          />
        ) : null,
    });
  }, [navigation, anyUnread, markAll]);

  if (alerts.isError) return <ErrorState error={alerts.error} onRetry={() => alerts.refetch()} />;
  if (alerts.isPending) return <Loading />;
  return (
    <FlatList
      data={items}
      keyExtractor={(n) => n.id}
      contentContainerStyle={{ paddingVertical: 8 }}
      ItemSeparatorComponent={() => <View style={{ height: 1, backgroundColor: c.border, marginLeft: 60 }} />}
      renderItem={({ item: n }) => {
        const unread = !n.read_at;
        const target = targetOf(n);
        return (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`${unread ? "Unread. " : ""}${n.title}`}
            onPress={() => {
              if (unread) markRead.mutate(n.id);
              if (target) router.push(target as never);
            }}
            style={({ pressed }) => ({
              flexDirection: "row",
              gap: 12,
              paddingHorizontal: 16,
              paddingVertical: 12,
              backgroundColor: pressed ? c.surfaceRaised : "transparent",
            })}
          >
            <View
              style={{
                width: 32,
                height: 32,
                borderRadius: 16,
                backgroundColor: c.surfaceRaised,
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Ionicons
                name={ICONS[n.event_type] ?? "notifications-outline"}
                size={16}
                color={unread ? c.accent : c.textMuted}
              />
            </View>
            <View style={{ flex: 1 }}>
              <Text style={{ fontWeight: unread ? "600" : "400" }} numberOfLines={2}>
                {n.title}
              </Text>
              {n.body ? (
                <Text variant="muted" numberOfLines={2} style={{ marginTop: 2 }}>
                  {n.body}
                </Text>
              ) : null}
              <Text variant="subtle" style={{ marginTop: 4 }}>
                {formatRelative(n.created_at)}
              </Text>
            </View>
            {unread ? (
              <View
                accessibilityLabel="Unread"
                style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: c.accent, marginTop: 6 }}
              />
            ) : null}
          </Pressable>
        );
      }}
      onEndReachedThreshold={0.5}
      onEndReached={() => {
        if (alerts.hasNextPage && !alerts.isFetchingNextPage) void alerts.fetchNextPage();
      }}
      ListEmptyComponent={
        <EmptyState
          icon="notifications-outline"
          title="No alerts yet"
          description="New listings and price drops appear here."
        />
      }
      refreshControl={
        <RefreshControl
          refreshing={alerts.isRefetching}
          onRefresh={() => void alerts.refetch()}
          tintColor={c.accent}
          colors={[c.accent]}
        />
      }
    />
  );
}
