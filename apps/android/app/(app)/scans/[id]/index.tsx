import {
  formatDateTime,
  formatDuration,
  formatElapsed,
  formatMoney,
  formatRelative,
  titleCase,
} from "@mp-scanner/api-client/format";
import { Stack, useLocalSearchParams, useRouter } from "expo-router";
import type { ReactNode } from "react";
import { Alert, ScrollView, View } from "react-native";
import { Gap, SectionHeader } from "@/components/Section";
import { EmptyState, ErrorState } from "@/components/States";
import { StatusBadge } from "@/components/StatusBadge";
import { Button, Card, Loading, Num, Text } from "@/components/ui";
import { ListingCard } from "@/features/listings/ListingCard";
import { SearchCommandButton } from "@/features/searches/SearchCommandButton";
import { SaveTemplate } from "@/features/searches/templates";
import { useDeleteSearch, useListingFeed, useSearch, useSearchRuns } from "@/hooks/queries";

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", gap: 16, paddingVertical: 6 }}>
      <Text variant="muted">{label}</Text>
      <View style={{ flexShrink: 1, alignItems: "flex-end" }}>{children}</View>
    </View>
  );
}

/** Scan Manager for one search: schedule, filters, recent runs and its matches. */
export default function ScanScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const search = useSearch(id);
  const runs = useSearchRuns(id);
  const matches = useListingFeed({ search_id: id, sort: "newest" });
  const remove = useDeleteSearch();

  if (search.isError) return <ErrorState error={search.error} onRetry={() => search.refetch()} />;
  if (!search.data) return <Loading />;
  const s = search.data;
  const sch = s.schedule;
  const priceRange =
    s.price_min || s.price_max
      ? `${s.price_min ? formatMoney(s.price_min, s.currency) : "Any"} – ${s.price_max ? formatMoney(s.price_max, s.currency) : "Any"}`
      : "Any";
  const location = s.location
    ? [s.location.state, s.location.radius_km ? `${s.location.radius_km} km` : null]
        .filter(Boolean)
        .join(" · ")
    : "";

  function confirmDelete() {
    Alert.alert(
      "Delete scan?",
      `"${s.name}" and its schedule will be removed. Listings already found stay.`,
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Delete",
          style: "destructive",
          onPress: () => remove.mutate(id, { onSuccess: () => router.back() }),
        },
      ],
    );
  }

  const items = matches.data?.pages.flatMap((p) => p.items).slice(0, 10) ?? [];
  return (
    <>
      <Stack.Screen options={{ title: s.name }} />
      <ScrollView contentContainerStyle={{ padding: 16, paddingBottom: 32 }}>
        <View style={{ flexDirection: "row", alignItems: "center", gap: 10 }}>
          <StatusBadge status={s.status} />
          <View style={{ flex: 1 }} />
          <Button title="Edit" compact onPress={() => router.push(`/scans/${id}/edit`)} />
          <SearchCommandButton search={s} compact />
        </View>
        <View style={{ marginTop: 12 }}>
          <SaveTemplate searchId={s.id} defaultName={s.name} />
        </View>

        <Card style={{ paddingHorizontal: 16, paddingVertical: 8, marginTop: 12 }}>
          <Row label="Interval">
            <Text>Every {formatDuration(sch.interval_seconds)}</Text>
          </Row>
          <Row label="Duration">
            <Text>{formatDuration(sch.duration_seconds)}</Text>
          </Row>
          {sch.status === "active" ? (
            <Row label="Next scan">
              <Text>{formatRelative(sch.next_run_at)}</Text>
            </Row>
          ) : null}
          <Row label="Last scan">
            <Text>{formatRelative(sch.last_run_at)}</Text>
          </Row>
          {sch.ends_at ? (
            <Row label="Ends">
              <Text>{formatDateTime(sch.ends_at)}</Text>
            </Row>
          ) : null}
        </Card>

        <Card style={{ paddingHorizontal: 16, paddingVertical: 8, marginTop: 12 }}>
          <Row label="Keywords">
            <Text style={{ textAlign: "right" }}>
              {[...s.keywords, ...s.required_keywords].join(", ") || "—"}
            </Text>
          </Row>
          {s.exclude_keywords.length ? (
            <Row label="Excluded">
              <Text tone="danger" style={{ textAlign: "right" }}>
                {s.exclude_keywords.join(", ")}
              </Text>
            </Row>
          ) : null}
          <Row label="Marketplaces">
            <Text style={{ textAlign: "right" }}>{s.marketplaces.join(", ")}</Text>
          </Row>
          <Row label="Price">
            <Num>{priceRange}</Num>
          </Row>
          <Row label="Condition">
            <Text style={{ textAlign: "right" }}>
              {s.condition.length ? s.condition.map(titleCase).join(", ") : "Any"}
            </Text>
          </Row>
          {location ? (
            <Row label="Location">
              <Text>{location}</Text>
            </Row>
          ) : null}
        </Card>

        <SectionHeader title="Recent runs" />
        {runs.isError ? (
          <ErrorState error={runs.error} onRetry={() => runs.refetch()} />
        ) : runs.data?.items.length === 0 ? (
          <Text variant="muted">No runs yet.</Text>
        ) : (
          <Card style={{ paddingHorizontal: 16, paddingVertical: 4 }}>
            {runs.data?.items.map((r) => (
              <View
                key={r.id}
                style={{ flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 10 }}
              >
                <View style={{ flex: 1 }}>
                  <Num style={{ fontSize: 13 }}>{formatDateTime(r.slot_at)}</Num>
                  <Num style={{ fontSize: 12, marginTop: 2 }}>
                    <Text variant="subtle">
                      {r.listings_found} found · {r.new_matches} new ·{" "}
                      {formatElapsed(r.started_at, r.finished_at)}
                    </Text>
                  </Num>
                  {r.error ? (
                    <Text variant="subtle" tone="danger" numberOfLines={2}>
                      {r.error}
                    </Text>
                  ) : null}
                </View>
                <StatusBadge status={r.status} />
              </View>
            ))}
          </Card>
        )}

        <SectionHeader title="Matches" href={{ pathname: "/discover" }} />
        {items.length === 0 ? (
          <Card>
            <EmptyState title="No matches yet" description="Matches appear after the scan runs." />
          </Card>
        ) : (
          <Gap>
            {items.map((l) => (
              <ListingCard key={l.id} listing={l} />
            ))}
          </Gap>
        )}

        <Button
          title="Delete scan"
          variant="danger"
          loading={remove.isPending}
          onPress={confirmDelete}
          style={{ marginTop: 32 }}
        />
      </ScrollView>
    </>
  );
}
