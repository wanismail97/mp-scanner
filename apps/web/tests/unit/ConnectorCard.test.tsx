import type { ConnectorOut } from "@mp-scanner/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConnectorCard, parseConfigText } from "~/features/connectors/ConnectorCard";
import { api } from "~/services/api";

vi.mock("@tanstack/react-router", () => ({
  Link: ({ to, children, ...rest }: { to: string; children: React.ReactNode }) => (
    <a href={to} {...rest}>
      {children}
    </a>
  ),
}));

const base: ConnectorOut = {
  id: "facebook",
  marketplace_id: "facebook",
  name: "Facebook Marketplace",
  execution_strategy: "browser",
  available: true,
  enabled: true,
  supports_search: true,
  supports_listing_details: false,
  supports_location_filter: true,
  supports_price_tracking: true,
  supports_pagination: true,
  requires_session: true,
  concurrency: 1,
  timeout_seconds: 180,
  max_attempts: 2,
  health_status: "down",
  health_details: { reason: "session_required" },
  last_health_check_at: null,
  config: { max_scrolls: 3 },
  config_overrides: {},
};

function renderCard(connector: ConnectorOut) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ConnectorCard connector={connector} />
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("parseConfigText", () => {
  it("accepts objects and treats empty text as defaults", () => {
    expect(parseConfigText("")).toEqual({});
    expect(parseConfigText('{"max_pages": 3}')).toEqual({ max_pages: 3 });
  });
  it("rejects non-objects", () => {
    expect(() => parseConfigText("[1]")).toThrow("JSON object");
    expect(() => parseConfigText("{nope")).toThrow();
  });
});

describe("ConnectorCard", () => {
  const sessionRow = (over: Record<string, unknown>) => ({
    id: "s1",
    connector_id: "facebook",
    label: "Session 1",
    status: "active",
    cookie_count: 2,
    cookie_names: ["c_user", "xs"],
    expires_at: null,
    last_used_at: null,
    use_count: 0,
    last_error: null,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    ...over,
  });
  const ok = (data: unknown, status = 200) => ({ data, response: new Response(null, { status }) });

  it("explains why a connector is down and adds a session", async () => {
    vi.spyOn(api, "GET").mockResolvedValue(ok({ limit: 5, active: 0, items: [] }) as never);
    const post = vi.spyOn(api, "POST").mockResolvedValue(ok(sessionRow({}), 201) as never);
    renderCard(base);
    expect(screen.getByText(/Login session missing or expired/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Sessions/ }));
    expect(await screen.findByText(/No session stored/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Akaun isteri" } });
    fireEvent.change(screen.getByLabelText("Cookies"), { target: { value: "c_user=1; xs=2" } });
    fireEvent.click(screen.getByRole("button", { name: "Add session" }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0]?.[1]).toMatchObject({
      body: { label: "Akaun isteri", cookies: "c_user=1; xs=2" },
    });
  });

  it("lists sessions with their status and replaces cookies of a blocked one", async () => {
    const items = [
      sessionRow({ use_count: 4, last_used_at: new Date().toISOString() }),
      sessionRow({ id: "s2", label: "Akaun 2", status: "blocked", last_error: "checkpoint" }),
    ];
    vi.spyOn(api, "GET").mockResolvedValue(ok({ limit: 2, active: 1, items }) as never);
    const patch = vi.spyOn(api, "PATCH").mockResolvedValue(ok(items[1]) as never);
    renderCard({
      ...base,
      health_status: "degraded",
      health_details: { reason: "blocked", session: "Akaun 2", active_sessions: 1 },
    });
    expect(screen.getByText(/Scans continue with/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Sessions/ }));
    expect(await screen.findByText(/Each scan uses the next active session in turn/)).toBeTruthy();
    expect(screen.getByText(/blocked this account/)).toBeTruthy();
    expect(screen.getByText(/4 scans/)).toBeTruthy();
    // At the limit: no add form, a pointer to Settings instead.
    expect(screen.getByText(/Session limit reached/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Add session" })).toBeNull();

    fireEvent.click(screen.getAllByRole("button", { name: "Replace cookies" })[1] as HTMLElement);
    fireEvent.change(screen.getByLabelText("New cookies"), {
      target: { value: '[{"name": "c_user", "value": "9"}, {"name": "xs", "value": "8"}]' },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(patch).toHaveBeenCalledTimes(1));
    expect(patch.mock.calls[0]?.[1]).toMatchObject({
      params: { path: { connector_id: "facebook", session_id: "s2" } },
      body: {
        cookies: [
          { name: "c_user", value: "9" },
          { name: "xs", value: "8" },
        ],
      },
    });
  });

  it("hides the session panel for connectors without a login", () => {
    renderCard({ ...base, id: "mudah", requires_session: false, health_status: "ready", health_details: {} });
    expect(screen.queryByRole("button", { name: /Sessions/ })).toBeNull();
    expect(screen.queryByText(/Login session/)).toBeNull();
  });
});
