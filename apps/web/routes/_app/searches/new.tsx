import { unwrap } from "@mp-scanner/api-client";
import { emptyValues } from "@mp-scanner/api-client/search-form";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { PageHeader } from "~/components/PageHeader";
import { Skeleton } from "~/components/Spinner";
import { SearchForm } from "~/features/searches/SearchForm";
import { api, keys, marketplacesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/searches/new")({ component: NewSearchPage });

function NewSearchPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const marketplaces = useQuery(marketplacesQuery);
  const enabled = marketplaces.data?.filter((m) => m.enabled).map((m) => m.id);

  return (
    <div className="max-w-4xl">
      <PageHeader
        title="New scan"
        description="Create a search profile. It is saved as a draft until you start it."
      />
      {!enabled ? (
        <Skeleton className="h-96" />
      ) : (
        <SearchForm
          initial={emptyValues(enabled.length === 1 ? enabled : [])}
          submitLabel="Create search"
          onCancel={() => navigate({ to: "/searches", search: { page: 1 } })}
          onSubmit={async (payload) => {
            const created = await unwrap(api.POST("/api/v1/searches", { body: payload }));
            queryClient.setQueryData(keys.search(created.id), created);
            await queryClient.invalidateQueries({ queryKey: ["searches"] });
            await navigate({ to: "/searches/$searchId", params: { searchId: created.id } });
          }}
        />
      )}
    </div>
  );
}
