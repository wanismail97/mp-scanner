import { unwrap } from "@mp-scanner/api-client";
import { emptyValues, fromCriteria, type SearchFormValues } from "@mp-scanner/api-client/search-form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { PageHeader } from "~/components/PageHeader";
import { Skeleton } from "~/components/Spinner";
import { SearchForm } from "~/features/searches/SearchForm";
import { TemplatePicker } from "~/features/searches/templates";
import { api, keys, marketplacesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/searches/new")({ component: NewSearchPage });

function NewSearchPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const marketplaces = useQuery(marketplacesQuery);
  const enabled = marketplaces.data?.filter((m) => m.enabled).map((m) => m.id);
  // A picked template replaces the form; the key remounts it with the new values.
  const [preset, setPreset] = useState<{ key: string; values: SearchFormValues } | null>(null);

  return (
    <div className="max-w-4xl">
      <PageHeader
        title="New scan"
        description="Create a search profile. It is saved as a draft until you start it."
      />
      {!enabled ? (
        <Skeleton className="h-96" />
      ) : (
        <>
          <TemplatePicker
            onPick={(t) => setPreset(t ? { key: t.id, values: fromCriteria(t.criteria, t.name) } : null)}
          />
          <SearchForm
            key={preset?.key ?? "blank"}
            initial={preset?.values ?? emptyValues(enabled.length === 1 ? enabled : [])}
            submitLabel="Create search"
            onCancel={() => navigate({ to: "/searches", search: { page: 1 } })}
            onSubmit={async (payload) => {
              const created = await unwrap(api.POST("/api/v1/searches", { body: payload }));
              queryClient.setQueryData(keys.search(created.id), created);
              await queryClient.invalidateQueries({ queryKey: ["searches"] });
              await navigate({ to: "/searches/$searchId", params: { searchId: created.id } });
            }}
          />
        </>
      )}
    </div>
  );
}
