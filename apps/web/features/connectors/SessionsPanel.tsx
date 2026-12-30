import { unwrap } from "@mp-scanner/api-client";
import { formatRelative } from "@mp-scanner/api-client/format";
import type { ConnectorSessionOut } from "@mp-scanner/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { type FormEvent, useState } from "react";
import { Button } from "~/components/Button";
import { Field, Input, Textarea } from "~/components/Field";
import { StatusBadge } from "~/components/StatusBadge";
import { api, keys } from "~/services/api";

type Cookies = string | Record<string, unknown> | Record<string, unknown>[];

/** Cookie text as pasted: a JSON export (list or storage_state object) or a Cookie header. */
export function parseCookieText(text: string): Cookies {
  const raw = text.trim();
  if (!raw.startsWith("[") && !raw.startsWith("{")) return raw;
  try {
    return JSON.parse(raw) as Cookies;
  } catch {
    throw new Error("Not valid JSON. Paste the exported cookie list or a Cookie header.");
  }
}

const COOKIE_HINT =
  "Export from a browser logged in to the account (e.g. Cookie-Editor → Export JSON) or paste a Cookie header. Values are never shown again.";

function CookieField({
  value,
  onChange,
  error,
  label = "Cookies",
}: {
  value: string;
  onChange: (v: string) => void;
  error?: string | null;
  label?: string;
}) {
  return (
    <Field label={label} hint={COOKIE_HINT} error={error ?? undefined}>
      {(id, invalid) => (
        <Textarea
          id={id}
          aria-invalid={invalid}
          rows={3}
          spellCheck={false}
          autoComplete="off"
          className="font-mono text-xs"
          placeholder='[{"name": "c_user", "value": "…", "domain": ".facebook.com"}, …]'
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </Field>
  );
}

const STATUS_HELP: Record<string, string> = {
  expired: "Cookies expired. Paste fresh cookies to use this session again.",
  session_required: "The marketplace asked for a new login. Paste fresh cookies.",
  blocked:
    "The marketplace blocked this account (challenge). Check it in a browser, then paste fresh cookies.",
  unreadable: "Cannot be decrypted (the server secret changed). Paste the cookies again.",
};

function SessionRow({
  connectorId,
  row,
  onChanged,
}: {
  connectorId: string;
  row: ConnectorSessionOut;
  onChanged: () => void;
}) {
  const [mode, setMode] = useState<"view" | "rename" | "cookies" | "confirm">("view");
  const [label, setLabel] = useState(row.label);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const path = { connector_id: connectorId, session_id: row.id };

  const update = useMutation({
    mutationFn: (body: { label?: string; cookies?: Cookies }) =>
      unwrap(
        api.PATCH("/api/v1/connectors/{connector_id}/sessions/{session_id}", { params: { path }, body }),
      ),
    onSuccess: () => {
      setMode("view");
      setText("");
      onChanged();
    },
  });
  const remove = useMutation({
    mutationFn: () =>
      unwrap(api.DELETE("/api/v1/connectors/{connector_id}/sessions/{session_id}", { params: { path } })),
    onSuccess: onChanged,
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (mode === "rename") {
      update.mutate({ label: label.trim() });
      return;
    }
    try {
      update.mutate({ cookies: parseCookieText(text) });
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const facts = [
    `${row.cookie_count} cookies`,
    row.expires_at ? `expires ${new Date(row.expires_at).toLocaleDateString()}` : null,
    row.last_used_at ? `last used ${formatRelative(row.last_used_at)}` : "not used yet",
    `${row.use_count} scans`,
  ].filter(Boolean);

  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="text-sm font-medium text-fg">{row.label}</span>
        <StatusBadge status={row.status} />
        <span className="num text-xs text-muted">{facts.join(" · ")}</span>
        {mode === "view" && (
          <span className="ml-auto flex gap-1">
            <Button size="sm" variant="ghost" onClick={() => setMode("rename")}>
              Rename
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setMode("cookies")}>
              Replace cookies
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setMode("confirm")}>
              Remove
            </Button>
          </span>
        )}
        {mode === "confirm" && (
          <span className="ml-auto flex items-center gap-1 text-xs text-muted">
            Remove {row.label}?
            <Button size="sm" variant="ghost" onClick={() => setMode("view")}>
              Cancel
            </Button>
            <Button size="sm" variant="danger" loading={remove.isPending} onClick={() => remove.mutate()}>
              Remove
            </Button>
          </span>
        )}
      </div>
      {row.status !== "active" && (
        <p className="mt-1 text-xs text-warning">
          {STATUS_HELP[row.status] ?? "Not used by scans."}
          {row.last_error && <span className="text-muted"> ({row.last_error})</span>}
        </p>
      )}
      {(mode === "rename" || mode === "cookies") && (
        <form onSubmit={submit} className="mt-2 flex flex-col gap-2" noValidate>
          {mode === "rename" ? (
            <Field label="Name" error={update.error?.message}>
              {(id, invalid) => (
                <Input
                  id={id}
                  aria-invalid={invalid}
                  className="w-64"
                  maxLength={80}
                  value={label}
                  onChange={(e) => setLabel(e.target.value)}
                />
              )}
            </Field>
          ) : (
            <CookieField
              label="New cookies"
              value={text}
              onChange={setText}
              error={error ?? update.error?.message}
            />
          )}
          <div className="flex justify-end gap-2">
            <Button size="sm" variant="ghost" onClick={() => setMode("view")}>
              Cancel
            </Button>
            <Button
              size="sm"
              type="submit"
              variant="primary"
              loading={update.isPending}
              disabled={mode === "rename" ? !label.trim() : !text.trim()}
            >
              Save
            </Button>
          </div>
        </form>
      )}
    </li>
  );
}

/** Several login sessions (accounts) for a connector. Scans use the active ones in turn. */
export function SessionsPanel({ connectorId }: { connectorId: string }) {
  const queryClient = useQueryClient();
  const key = keys.connectorSessions(connectorId);
  const sessions = useQuery({
    queryKey: key,
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/connectors/{connector_id}/sessions", {
          params: { path: { connector_id: connectorId } },
        }),
      ),
  });
  const [label, setLabel] = useState("");
  const [text, setText] = useState("");
  const [parseError, setParseError] = useState<string | null>(null);
  const onChanged = () => queryClient.invalidateQueries({ queryKey: keys.connectors });

  const add = useMutation({
    mutationFn: (cookies: Cookies) =>
      unwrap(
        api.POST("/api/v1/connectors/{connector_id}/sessions", {
          params: { path: { connector_id: connectorId } },
          body: { label: label.trim(), cookies },
        }),
      ),
    onSuccess: () => {
      setLabel("");
      setText("");
      onChanged();
    },
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    setParseError(null);
    try {
      add.mutate(parseCookieText(text));
    } catch (err) {
      setParseError((err as Error).message);
    }
  }

  const data = sessions.data;
  const items = data?.items ?? [];
  const full = data ? items.length >= data.limit : false;

  return (
    <div className="border-t border-line px-4 py-4">
      <p className="text-xs text-muted">
        {data ? (
          <>
            <span className="num">
              {items.length} of {data.limit}
            </span>{" "}
            sessions · <span className="num">{data.active}</span> active.{" "}
            {items.length > 1
              ? "Each scan uses the next active session in turn."
              : items.length === 1
                ? "Add more accounts to use them in turn."
                : "No session stored. Scans for this connector fail until one is added."}
          </>
        ) : (
          "Loading sessions…"
        )}
      </p>
      {items.length > 0 && (
        <ul className="mt-2 divide-y divide-line" aria-label="Sessions">
          {items.map((row) => (
            <SessionRow key={row.id} connectorId={connectorId} row={row} onChanged={onChanged} />
          ))}
        </ul>
      )}
      {full ? (
        <p className="mt-3 text-xs text-muted">
          Session limit reached. Remove a session or raise the limit in{" "}
          <Link to="/settings" className="text-accent hover:underline">
            Settings
          </Link>
          .
        </p>
      ) : (
        <form onSubmit={submit} className="mt-3 flex flex-col gap-3 border-t border-line pt-3" noValidate>
          <span className="text-xs font-medium text-fg">Add session</span>
          <Field label="Name" hint="Optional, e.g. the account owner. Default: Session N.">
            {(id) => (
              <Input
                id={id}
                className="w-64"
                maxLength={80}
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                placeholder={`Session ${items.length + 1}`}
              />
            )}
          </Field>
          <CookieField value={text} onChange={setText} error={parseError ?? add.error?.message} />
          <div className="flex justify-end">
            <Button size="sm" type="submit" variant="primary" loading={add.isPending} disabled={!text.trim()}>
              Add session
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
