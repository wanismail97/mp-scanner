import { useState } from "react";
import { FlatList, RefreshControl, ScrollView, View } from "react-native";
import { EmptyState, ErrorState } from "@/components/States";
import { Chip, Loading, Text } from "@/components/ui";
import { ListingCard } from "@/features/listings/ListingCard";
import { type ListingSort, useListingFeed, useSearches } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

/** Listing Discovery: matched listings, newest or best Deal Score first, paginated. */
export default function DiscoverScreen() {
  const { c } = useTheme();
  const [searchId, setSearchId] = useState<string | undefined>();
  const [sort, setSort] = useState<ListingSort>("newest");
  const searches = useSearches();
  const feed = useListingFeed({ search_id: searchId, sort });
  const items = feed.data?.pages.flatMap((p) => p.items) ?? [];
  const total = feed.data?.pages[0]?.total;

  return (
    <View style={{ flex: 1 }}>
      <View style={{ paddingTop: 12, gap: 8 }}>
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={{ gap: 8, paddingHorizontal: 16 }}
        >
          <Chip label="All scans" selected={!searchId} onPress={() => setSearchId(undefined)} />
          {searches.data?.items.map((s) => (
            <Chip key={s.id} label={s.name} selected={searchId === s.id} onPress={() => setSearchId(s.id)} />
          ))}
        </ScrollView>
        <View style={{ flexDirection: "row", gap: 8, paddingHorizontal: 16, alignItems: "center" }}>
          <Chip label="Newest" selected={sort === "newest"} onPress={() => setSort("newest")} />
          <Chip label="Best deal" selected={sort === "deal_score"} onPress={() => setSort("deal_score")} />
          <View style={{ flex: 1 }} />
          {total !== undefined ? <Text variant="subtle">{total} listings</Text> : null}
        </View>
      </View>
      {feed.isError ? (
        <ErrorState error={feed.error} onRetry={() => feed.refetch()} />
      ) : feed.isPending ? (
        <Loading />
      ) : (
        <FlatList
          data={items}
          keyExtractor={(l) => l.id}
          contentContainerStyle={{ padding: 16, gap: 10 }}
          renderItem={({ item }) => <ListingCard listing={item} />}
          onEndReachedThreshold={0.5}
          onEndReached={() => {
            if (feed.hasNextPage && !feed.isFetchingNextPage) void feed.fetchNextPage();
          }}
          ListFooterComponent={feed.isFetchingNextPage ? <Loading /> : undefined}
          ListEmptyComponent={
            <EmptyState title="No listings found" description="Matches from active scans appear here." />
          }
          refreshControl={
            <RefreshControl
              refreshing={feed.isRefetching}
              onRefresh={() => void feed.refetch()}
              tintColor={c.accent}
              colors={[c.accent]}
            />
          }
        />
      )}
    </View>
  );
}
