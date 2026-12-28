import { emptyValues } from "@mp-scanner/api-client/search-form";
import { useRouter } from "expo-router";
import { Loading } from "@/components/ui";
import { SearchForm } from "@/features/searches/SearchForm";
import { useMarketplaces, useSaveSearch } from "@/hooks/queries";

export default function NewScanScreen() {
  const router = useRouter();
  const marketplaces = useMarketplaces();
  const save = useSaveSearch();
  const enabled = marketplaces.data?.filter((m) => m.enabled).map((m) => m.id);
  if (!enabled) return <Loading />;
  return (
    <SearchForm
      initial={emptyValues(enabled.length === 1 ? enabled : [])}
      submitLabel="Create scan"
      onSubmit={async (payload) => {
        const created = await save.mutateAsync(payload);
        router.replace(`/scans/${created.id}`);
      }}
    />
  );
}
