import { fromSearch } from "@mp-scanner/api-client/search-form";
import { useLocalSearchParams, useRouter } from "expo-router";
import { ErrorState } from "@/components/States";
import { Loading } from "@/components/ui";
import { SearchForm } from "@/features/searches/SearchForm";
import { useSaveSearch, useSearch } from "@/hooks/queries";

export default function EditScanScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const search = useSearch(id);
  const save = useSaveSearch(id);
  if (search.isError) return <ErrorState error={search.error} onRetry={() => search.refetch()} />;
  if (!search.data) return <Loading />;
  return (
    <SearchForm
      initial={fromSearch(search.data)}
      submitLabel="Save changes"
      onSubmit={async (payload) => {
        await save.mutateAsync(payload);
        router.back();
      }}
    />
  );
}
