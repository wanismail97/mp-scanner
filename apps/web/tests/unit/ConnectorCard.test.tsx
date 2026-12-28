import type { ConnectorOut } from "@mp-scanner/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ConnectorCard, parseConfigText } from "~/features/connectors/ConnectorCard";
import { api } from "~/services/api";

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
  it("explains why a connector is down and offers the session panel", async () => {
    const session = (configured: boolean) => ({
      data: {
        connector_id: "facebook",
        configured,
        cookie_count: 2,
        cookie_names: ["c_user", "xs"],
        expires_at: null,
        updated_at: new Date().toISOString(),
      },
      response: new Response(null, { status: 200 }),
    });
    vi.spyOn(api, "GET").mockResolvedValue(session(false) as never);
    const put = vi.spyOn(api, "PUT").mockResolvedValue(session(true) as never);
    renderCard(base);
    expect(screen.getByText(/Login session missing or expired/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Session/ }));
    expect(await screen.findByText(/No session stored/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Cookies"), { target: { value: "c_user=1; xs=2" } });
    fireEvent.click(screen.getByRole("button", { name: "Save session" }));
    await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
    expect(put.mock.calls[0]?.[1]).toMatchObject({ body: { cookies: "c_user=1; xs=2" } });
  });

  it("hides the session panel for connectors without a login", () => {
    renderCard({ ...base, id: "mudah", requires_session: false, health_status: "ready", health_details: {} });
    expect(screen.queryByRole("button", { name: /Session/ })).toBeNull();
    expect(screen.queryByText(/Login session/)).toBeNull();
  });
});
