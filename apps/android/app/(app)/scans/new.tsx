import { emptyValues, fromCriteria, type SearchFormValues } from "@mp-scanner/api-client/search-form";
import { useRouter } from "expo-router";
import { useState } from "react";
import { View } from "react-native";
import { Loading } from "@/components/ui";
import { SearchForm } from "@/features/searches/SearchForm";
import { TemplatePicker } from "@/features/searches/templates";
import { useMarketplaces, useSaveSearch } from "@/hooks/queries";

export default function NewScanScreen() {
  const router = useRouter();
  const marketplaces = useMarketplaces();
  const save = useSaveSearch();
  const enabled = marketplaces.data?.filter((m) => m.enabled).map((m) => m.id);
  // A picked template replaces the form; the key remounts it with the new values.
  const [preset, setPreset] = useState<{ id: string; values: SearchFormValues } | null>(null);
  if (!enabled) return <Loading />;
  return (
    <View style={{ flex: 1 }}>
      <TemplatePicker
        selected={preset?.id ?? null}
        onPick={(t) => setPreset(t ? { id: t.id, values: fromCriteria(t.criteria, t.name) } : null)}
      />
      <SearchForm
        key={preset?.id ?? "blank"}
        initial={preset?.values ?? emptyValues(enabled.length === 1 ? enabled : [])}
        submitLabel="Create scan"
        onSubmit={async (payload) => {
          const created = await save.mutateAsync(payload);
          router.replace(`/scans/${created.id}`);
        }}
      />
    </View>
  );
}
