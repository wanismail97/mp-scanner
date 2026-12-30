import { unwrap } from "@mp-scanner/api-client";
import type { ConnectorSessionSettingsOut } from "@mp-scanner/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { Button } from "~/components/Button";
import { Field, Input } from "~/components/Field";
import { Icon } from "~/components/Icon";
import { Skeleton } from "~/components/Spinner";
import { api, keys, sessionSettingsQuery } from "~/services/api";

function LimitForm({ current }: { current: ConnectorSessionSettingsOut }) {
  const queryClient = useQueryClient();
  const [value, setValue] = useState(String(current.limit));
  useEffect(() => setValue(String(current.limit)), [current.limit]);
  const save = useMutation({
    mutationFn: (limit: number) =>
      unwrap(api.PUT("/api/v1/settings/connector-sessions", { body: { limit } })),
    onSuccess: (data) => {
      queryClient.setQueryData(keys.sessionSettings, data);
      queryClient.invalidateQueries({ queryKey: keys.connectors });
    },
  });
  const limit = Number(value);
  const valid = Number.isInteger(limit) && limit >= 1 && limit <= current.max_limit;

  function submit(e: FormEvent) {
    e.preventDefault();
    if (valid) save.mutate(limit);
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4 p-4" noValidate>
      <Field
        label="Sessions per connector"
        hint={`1–${current.max_limit}. Scans use a connector's active sessions in turn. Lowering the limit keeps sessions already added.`}
        error={
          !valid && value !== ""
            ? `Enter a whole number from 1 to ${current.max_limit}.`
            : save.error?.message
        }
      >
        {(id, invalid) => (
          <Input
            id={id}
            aria-invalid={invalid}
            inputMode="numeric"
            className="num w-24"
            value={value}
            onChange={(e) => {
              save.reset();
              setValue(e.target.value);
            }}
          />
        )}
      </Field>
      <div className="flex items-center gap-2">
        <Button
          type="submit"
          variant="primary"
          size="sm"
          loading={save.isPending}
          disabled={!valid || limit === current.limit}
        >
          Save
        </Button>
        {save.isSuccess && (
          <span role="status" className="flex items-center gap-1 text-xs text-success">
            <Icon name="check" className="size-3.5" /> Saved
          </span>
        )}
      </div>
    </form>
  );
}

/** Settings: the most cookie sessions (accounts) one connector may hold. */
export function ConnectorSessionSettings() {
  const q = useQuery(sessionSettingsQuery);
  if (!q.data) {
    return q.isError ? (
      <p className="p-4 text-xs text-danger">{q.error.message}</p>
    ) : (
      <div className="p-4">
        <Skeleton className="h-9 w-24" />
      </div>
    );
  }
  return <LimitForm current={q.data} />;
}
