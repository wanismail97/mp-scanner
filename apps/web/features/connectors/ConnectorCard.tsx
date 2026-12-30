import { fieldErrors, unwrap } from "@mp-scanner/api-client";
import { formatRelative } from "@mp-scanner/api-client/format";
import type { ConnectorOut, ConnectorTestOut } from "@mp-scanner/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { Field, Input, Textarea, Toggle } from "~/components/Field";
import { Icon } from "~/components/Icon";
import { Price } from "~/components/Price";
import { StatusBadge } from "~/components/StatusBadge";
import { api, keys } from "~/services/api";
import { SessionsPanel } from "./SessionsPanel";

const HEALTH_REASONS: Record<string, string> = {
  blocked: "Blocked by the marketplace (challenge or access denied). Scans stop until it clears.",
  session_required: "Login session missing or expired. Paste fresh cookies in Sessions.",
  no_listings_parsed: "Search returned no recognisable listings. The page layout may have changed.",
  normalize_failed: "Listings were found but could not be normalized.",
  error: "The last check failed.",
};

/** Parse the config editor text; `{}` (or empty) resets to defaults. */
export function parseConfigText(text: string): Record<string, unknown> {
  if (!text.trim()) return {};
  const value: unknown = JSON.parse(text);
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("Config must be a JSON object");
  }
  return value as Record<string, unknown>;
}

const CAPABILITIES: [keyof ConnectorOut, string][] = [
  ["supports_search", "Search"],
  ["supports_pagination", "Pagination"],
  ["supports_listing_details", "Listing details"],
  ["supports_location_filter", "Location filter"],
  ["supports_price_tracking", "Price tracking"],
];

function Settings({ connector, onDone }: { connector: ConnectorOut; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [concurrency, setConcurrency] = useState(String(connector.concurrency));
  const [timeout, setTimeoutValue] = useState(String(connector.timeout_seconds));
  const [attempts, setAttempts] = useState(String(connector.max_attempts));
  const overrides = connector.config_overrides;
  const [configText, setConfigText] = useState(
    Object.keys(overrides).length ? JSON.stringify(overrides, null, 2) : "",
  );
  const [configError, setConfigError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: (config: Record<string, unknown>) =>
      unwrap(
        api.PATCH("/api/v1/connectors/{connector_id}", {
          params: { path: { connector_id: connector.id } },
          body: {
            concurrency: Number(concurrency),
            timeout_seconds: Number(timeout),
            max_attempts: Number(attempts),
            config,
          },
        }),
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: keys.connectors });
      onDone();
    },
  });
  const errors = fieldErrors(save.error);
  function submit(e: FormEvent) {
    e.preventDefault();
    let config: Record<string, unknown>;
    try {
      config = parseConfigText(configText);
    } catch (err) {
      setConfigError(err instanceof Error ? err.message : "Invalid JSON");
      return;
    }
    setConfigError(null);
    save.mutate(config);
  }
  return (
    <form onSubmit={submit} className="border-t border-line px-4 py-4" noValidate>
      <div className="grid grid-cols-3 gap-3">
        <Field label="Concurrency" hint="1–50" error={errors.concurrency}>
          {(id, invalid) => (
            <Input
              id={id}
              aria-invalid={invalid}
              inputMode="numeric"
              className="num"
              value={concurrency}
              onChange={(e) => setConcurrency(e.target.value)}
            />
          )}
        </Field>
        <Field label="Timeout (s)" hint="5–3600" error={errors.timeout_seconds}>
          {(id, invalid) => (
            <Input
              id={id}
              aria-invalid={invalid}
              inputMode="numeric"
              className="num"
              value={timeout}
              onChange={(e) => setTimeoutValue(e.target.value)}
            />
          )}
        </Field>
        <Field label="Max attempts" hint="1–10" error={errors.max_attempts}>
          {(id, invalid) => (
            <Input
              id={id}
              aria-invalid={invalid}
              inputMode="numeric"
              className="num"
              value={attempts}
              onChange={(e) => setAttempts(e.target.value)}
            />
          )}
        </Field>
      </div>
      <div className="mt-3">
        <Field
          label="Connector config (JSON overrides)"
          hint="Only keys that differ from the defaults. Leave empty to use defaults."
          error={configError ?? (save.error && !Object.keys(errors).length ? save.error.message : undefined)}
        >
          {(id, invalid) => (
            <Textarea
              id={id}
              aria-invalid={invalid}
              rows={5}
              spellCheck={false}
              className="font-mono text-xs"
              placeholder='{"max_pages": 3}'
              value={configText}
              onChange={(e) => setConfigText(e.target.value)}
            />
          )}
        </Field>
        <details className="mt-2 text-xs text-muted">
          <summary className="cursor-pointer select-none">Effective config</summary>
          <pre className="mt-2 overflow-x-auto rounded-md bg-raised p-3 font-mono">
            {JSON.stringify(connector.config, null, 2)}
          </pre>
        </details>
      </div>
      <div className="mt-3 flex justify-end gap-2">
        <Button size="sm" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
        <Button size="sm" type="submit" variant="primary" loading={save.isPending}>
          Save
        </Button>
      </div>
    </form>
  );
}

function TestPanel({ connectorId }: { connectorId: string }) {
  const [keywords, setKeywords] = useState("");
  const test = useMutation({
    mutationFn: (): Promise<ConnectorTestOut> =>
      unwrap(
        api.POST("/api/v1/connectors/{connector_id}/test", {
          params: { path: { connector_id: connectorId } },
          body: {
            keywords: keywords
              .split(",")
              .map((k) => k.trim())
              .filter(Boolean),
            currency: "MYR",
            max_results: 5,
          },
        }),
      ),
  });
  return (
    <div className="border-t border-line px-4 py-4">
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          test.mutate();
        }}
      >
        <Input
          aria-label="Test keywords"
          placeholder="Keywords, comma separated"
          value={keywords}
          onChange={(e) => setKeywords(e.target.value)}
        />
        <Button type="submit" variant="primary" loading={test.isPending} disabled={!keywords.trim()}>
          Run test
        </Button>
      </form>
      {test.error && <p className="mt-3 text-sm text-danger">{test.error.message}</p>}
      {test.data && (
        <div className="mt-3 animate-in">
          <p className={`text-xs ${test.data.ok ? "text-success" : "text-danger"}`}>
            {test.data.ok ? "OK" : "Failed"} · <span className="num">{test.data.results.length}</span> results
            · <span className="num">{test.data.duration_ms} ms</span>
            {test.data.invalid > 0 && <span className="text-warning"> · {test.data.invalid} invalid</span>}
          </p>
          {test.data.error && <p className="mt-1 text-xs text-danger">{test.data.error}</p>}
          <ul className="mt-2 divide-y divide-line/60 rounded-md border border-line">
            {test.data.results.map((r, i) => (
              <li key={r.external_id ?? i} className="flex justify-between gap-4 px-3 py-2 text-xs">
                <span className="truncate text-fg">{r.title}</span>
                <Price value={r.price} currency={r.currency ?? "MYR"} className="text-muted" />
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export function ConnectorCard({ connector: c }: { connector: ConnectorOut }) {
  const queryClient = useQueryClient();
  const [panel, setPanel] = useState<"settings" | "test" | "session" | null>(null);
  const health = useMutation({
    mutationFn: () =>
      unwrap(
        api.GET("/api/v1/connectors/{connector_id}/health", { params: { path: { connector_id: c.id } } }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: keys.connectors }),
  });
  const toggle = useMutation({
    mutationFn: (enabled: boolean) =>
      unwrap(
        api.PATCH("/api/v1/connectors/{connector_id}", {
          params: { path: { connector_id: c.id } },
          body: { enabled },
        }),
      ),
    onSettled: () => queryClient.invalidateQueries({ queryKey: keys.connectors }),
  });
  const status = !c.available ? "unavailable" : c.enabled ? c.health_status : "disabled";
  const reason = typeof c.health_details.reason === "string" ? c.health_details.reason : null;
  const failedSession = typeof c.health_details.session === "string" ? c.health_details.session : null;
  const activeLeft =
    typeof c.health_details.active_sessions === "number" ? c.health_details.active_sessions : null;

  return (
    <Card className="animate-in">
      <div className="flex flex-wrap items-start gap-4 px-4 py-4">
        <div className="min-w-48 flex-1">
          <div className="flex items-center gap-2.5">
            <p className="font-medium text-fg">{c.name}</p>
            <StatusBadge status={status} />
          </div>
          <p className="mt-1 text-xs text-muted">
            {c.marketplace_id} · {c.execution_strategy} · checked {formatRelative(c.last_health_check_at)}
          </p>
          {c.enabled && reason && c.health_status !== "ready" && (
            <p className="mt-1 text-xs text-warning">
              {failedSession && <span className="font-medium">{failedSession}: </span>}
              {HEALTH_REASONS[reason] ?? reason}
              {activeLeft !== null && activeLeft > 0 && (
                <span className="text-muted">
                  {" "}
                  Scans continue with <span className="num">{activeLeft}</span> other active session
                  {activeLeft === 1 ? "" : "s"}.
                </span>
              )}
            </p>
          )}
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {CAPABILITIES.map(([key, label]) => (
              <span
                key={key}
                className={`rounded px-1.5 py-0.5 text-[11px] ${c[key] ? "bg-raised text-muted" : "text-subtle line-through"}`}
              >
                {label}
              </span>
            ))}
          </div>
        </div>
        <dl className="grid grid-cols-3 gap-5 text-right">
          {[
            ["Concurrency", c.concurrency],
            ["Timeout", `${c.timeout_seconds}s`],
            ["Attempts", c.max_attempts],
          ].map(([k, v]) => (
            <div key={k}>
              <dt className="text-[11px] text-subtle">{k}</dt>
              <dd className="text-sm num text-fg">{v}</dd>
            </div>
          ))}
        </dl>
        <Toggle
          label={`Enable ${c.name}`}
          checked={c.enabled}
          disabled={toggle.isPending || !c.available}
          onChange={(v) => toggle.mutate(v)}
        />
      </div>
      <div className="flex gap-1 border-t border-line px-3 py-2">
        <Button
          size="sm"
          variant="ghost"
          loading={health.isPending}
          onClick={() => health.mutate()}
          disabled={!c.available}
        >
          <Icon name="pulse" className="size-3.5" /> Health check
        </Button>
        <Button
          size="sm"
          variant="ghost"
          onClick={() => setPanel(panel === "test" ? null : "test")}
          disabled={!c.available}
        >
          <Icon name="play" className="size-3.5" /> Test
        </Button>
        {c.requires_session && (
          <Button size="sm" variant="ghost" onClick={() => setPanel(panel === "session" ? null : "session")}>
            <Icon name="key" className="size-3.5" /> Sessions
          </Button>
        )}
        <Button size="sm" variant="ghost" onClick={() => setPanel(panel === "settings" ? null : "settings")}>
          <Icon name="settings" className="size-3.5" /> Settings
        </Button>
      </div>
      {health.data && !health.isPending && Object.keys(health.data.details).length > 0 && (
        <pre className="overflow-x-auto border-t border-line px-4 py-3 font-mono text-xs text-muted">
          {JSON.stringify(health.data.details, null, 2)}
        </pre>
      )}
      {health.error && (
        <p className="border-t border-line px-4 py-3 text-xs text-danger">{health.error.message}</p>
      )}
      {panel === "settings" && <Settings connector={c} onDone={() => setPanel(null)} />}
      {panel === "test" && <TestPanel connectorId={c.id} />}
      {panel === "session" && <SessionsPanel connectorId={c.id} />}
    </Card>
  );
}
