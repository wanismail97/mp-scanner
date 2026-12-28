import type { PricePointOut } from "@mp-scanner/shared-types";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PriceHistory } from "~/features/listings/PriceChart";
import { KeywordSuggestions } from "~/features/searches/KeywordSuggestions";
import { TelegramSettings } from "~/features/settings/TelegramSettings";
import { api } from "~/services/api";

const ok = (data: unknown) => ({ data, response: new Response(null, { status: 200 }) });

function wrap(node: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

afterEach(() => vi.restoreAllMocks());

const POINTS: PricePointOut[] = [
  { observed_at: "2026-12-01T10:00:00Z", price: "1200.00", currency: "MYR" },
  { observed_at: "2026-12-02T10:00:00Z", price: "1000.00", currency: "MYR" },
];

describe("PriceHistory", () => {
  it("draws the chart, reads values with the keyboard and offers a table", () => {
    const { container } = render(<PriceHistory points={POINTS} until="2026-12-03T10:00:00Z" />);
    expect(screen.getByText(/Down RM\s?200 \(16\.7%\) since first seen/)).toBeTruthy();
    expect(container.querySelector("path")?.getAttribute("d")).toMatch(/^M48\.0,.*H\d+\.0$/);
    const chart = screen.getByRole("img", { name: /Price history chart, 2 observations/ });
    fireEvent.keyDown(chart, { key: "ArrowRight" });
    expect(screen.getByRole("status").textContent).toContain("RM\u00a01,200");
    fireEvent.keyDown(chart, { key: "ArrowRight" });
    expect(screen.getByRole("status").textContent).toContain("RM\u00a01,000");
    fireEvent.keyDown(chart, { key: "Escape" });
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText("Show as table")).toBeTruthy();
    expect(screen.getAllByRole("row")).toHaveLength(3);
  });

  it("says when there is no history", () => {
    render(<PriceHistory points={[]} />);
    expect(screen.getByText("No price history yet.")).toBeTruthy();
  });
});

describe("KeywordSuggestions", () => {
  it("is hidden when the server has no AI key", async () => {
    const get = vi
      .spyOn(api, "GET")
      .mockResolvedValue(ok({ telegram: false, keyword_suggestions: false }) as never);
    const { container } = wrap(
      <KeywordSuggestions
        name=""
        keywords={["iphone"]}
        requiredKeywords={[]}
        excludeKeywords={[]}
        onChange={() => {}}
      />,
    );
    await waitFor(() => expect(get).toHaveBeenCalled());
    expect(container.textContent).toBe("");
  });

  it("shows suggestions and adds only the picked one", async () => {
    vi.spyOn(api, "GET").mockResolvedValue(ok({ telegram: false, keyword_suggestions: true }) as never);
    const post = vi.spyOn(api, "POST").mockResolvedValue(
      ok({
        suggestions: [
          { keyword: "ip15 pro", reason: "Short form" },
          { keyword: "iphone15pro", reason: "No spaces" },
        ],
      }) as never,
    );
    const onChange = vi.fn();
    wrap(
      <KeywordSuggestions
        name="Phone"
        keywords={["iPhone 15 Pro"]}
        requiredKeywords={[]}
        excludeKeywords={["case"]}
        onChange={onChange}
      />,
    );
    fireEvent.click(await screen.findByRole("button", { name: /Suggest keywords/ }));
    await waitFor(() => expect(post).toHaveBeenCalledTimes(1));
    expect(post.mock.calls[0]?.[1]).toMatchObject({
      body: { name: "Phone", keywords: ["iPhone 15 Pro"], exclude_keywords: ["case"] },
    });
    fireEvent.click(await screen.findByRole("button", { name: /ip15 pro/ }));
    expect(onChange).toHaveBeenCalledWith(["iPhone 15 Pro", "ip15 pro"]);
  });
});

describe("TelegramSettings", () => {
  it("explains when the bot is not configured", async () => {
    vi.spyOn(api, "GET").mockResolvedValue(ok({ available: false, enabled: false, chat_id: null }) as never);
    wrap(<TelegramSettings />);
    expect(await screen.findByText(/MPS_TELEGRAM_BOT_TOKEN/)).toBeTruthy();
  });

  it("saves the chat ID and sends a test", async () => {
    vi.spyOn(api, "GET").mockResolvedValue(ok({ available: true, enabled: false, chat_id: null }) as never);
    const put = vi
      .spyOn(api, "PUT")
      .mockResolvedValue(ok({ available: true, enabled: true, chat_id: "12345" }) as never);
    const post = vi.spyOn(api, "POST").mockResolvedValue(ok({ ok: true }) as never);
    wrap(<TelegramSettings />);
    fireEvent.change(await screen.findByLabelText("Chat ID"), { target: { value: "12345" } });
    fireEvent.click(screen.getByLabelText("Send alerts to Telegram"));
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(put).toHaveBeenCalledTimes(1));
    expect(put.mock.calls[0]?.[1]).toMatchObject({ body: { enabled: true, chat_id: "12345" } });
    const test = await screen.findByRole("button", { name: /Send test/ });
    await waitFor(() => expect((test as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(test);
    expect(await screen.findByText("Test message sent")).toBeTruthy();
    expect(post).toHaveBeenCalledWith("/api/v1/settings/telegram/test");
  });
});
