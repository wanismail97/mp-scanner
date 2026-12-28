import { unwrap } from "@mp-scanner/api-client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { Card } from "~/components/Card";
import { Toggle } from "~/components/Field";
import { PageHeader } from "~/components/PageHeader";
import { Skeleton } from "~/components/Spinner";
import { ErrorState } from "~/components/States";
import { StatusBadge } from "~/components/StatusBadge";
import { api, connectorsQuery, keys, marketplacesQuery } from "~/services/api";

export const Route = createFileRoute("/_app/marketplaces")({ component: MarketplacesPage });

function MarketplacesPage() {
  const queryClient = useQueryClient();
  const q = useQuery(marketplacesQuery);
  const connectors = useQuery(connectorsQuery);
  const update = useMutation({
    mutationFn: ({ id, enabled }: { id: string; enabled: boolean }) =>
      unwrap(
        api.PATCH("/api/v1/marketplaces/{marketplace_id}", {
          params: { path: { marketplace_id: id } },
          body: { enabled },
        }),
      ),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.marketplaces }),
  });

  return (
    <>
      <PageHeader
        title="Marketplaces"
        description="Disabled marketplaces are skipped by every scan and cannot be chosen for new searches."
      />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : !q.data ? (
        <Skeleton className="h-32" />
      ) : (
        <Card>
          <ul className="divide-y divide-line/60">
            {q.data.map((m) => {
              const own = connectors.data?.filter((c) => c.marketplace_id === m.id) ?? [];
              return (
                <li key={m.id} className="flex flex-wrap items-center gap-4 px-4 py-4">
                  <div className="min-w-48 flex-1">
                    <p className="font-medium text-fg">{m.name}</p>
                    <p className="mt-0.5 text-xs text-muted">{m.base_url ?? m.id}</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {own.map((c) => (
                      <span key={c.id} className="flex items-center gap-2 text-xs text-muted">
                        {c.name} <StatusBadge status={c.enabled ? c.health_status : "disabled"} />
                      </span>
                    ))}
                  </div>
                  <Toggle
                    label={`Enable ${m.name}`}
                    checked={m.enabled}
                    disabled={update.isPending && update.variables?.id === m.id}
                    onChange={(enabled) => update.mutate({ id: m.id, enabled })}
                  />
                </li>
              );
            })}
          </ul>
        </Card>
      )}
      {update.isError && <p className="mt-3 text-sm text-danger">{update.error.message}</p>}
    </>
  );
}
