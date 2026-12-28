import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { PageHeader } from "~/components/PageHeader";
import { Skeleton } from "~/components/Spinner";
import { ErrorState } from "~/components/States";
import { ConnectorCard } from "~/features/connectors/ConnectorCard";
import { connectorsQuery } from "~/services/api";

export const Route = createFileRoute("/_app/connectors")({ component: ConnectorsPage });

function ConnectorsPage() {
  const q = useQuery({ ...connectorsQuery, refetchInterval: 30_000 });
  return (
    <>
      <PageHeader
        title="Connectors"
        description="Health, capabilities and execution settings for each marketplace connector."
      />
      {q.isError ? (
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      ) : !q.data ? (
        <Skeleton className="h-40" />
      ) : (
        <div className="flex flex-col gap-3">
          {q.data.map((c) => (
            <ConnectorCard key={c.id} connector={c} />
          ))}
        </div>
      )}
    </>
  );
}
