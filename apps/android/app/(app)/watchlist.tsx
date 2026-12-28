import { FlatList, RefreshControl } from "react-native";
import { EmptyState, ErrorState } from "@/components/States";
import { Loading } from "@/components/ui";
import { ListingCard } from "@/features/listings/ListingCard";
import { useWatchlist } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

export default function WatchlistScreen() {
  const { c } = useTheme();
  const q = useWatchlist();
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  if (q.isPending) return <Loading />;
  const items = q.data.pages.flatMap((p) => p.items);
  return (
    <FlatList
      data={items}
      keyExtractor={(w) => w.id}
      contentContainerStyle={{ padding: 16, gap: 10 }}
      renderItem={({ item }) => <ListingCard listing={item.listing} />}
      onEndReachedThreshold={0.5}
      onEndReached={() => {
        if (q.hasNextPage && !q.isFetchingNextPage) void q.fetchNextPage();
      }}
      ListEmptyComponent={
        <EmptyState
          icon="bookmark-outline"
          title="Your watchlist is empty"
          description="Tap the bookmark on any listing to save it here."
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
  );
}
