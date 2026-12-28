import { pathFromUrl, pushData } from "@/services/deepLinks";

describe("pathFromUrl", () => {
  it.each([
    ["mpscanner://listings/3f2b-11", "/listings/3f2b-11"],
    ["mpscanner://scans/abc", "/scans/abc"],
    ["mpscanner://alerts", "/alerts"],
    ["mpscanner:///alerts/", "/alerts"],
    ["mpscanner://listings/abc?ref=push", "/listings/abc"],
  ])("maps %s to %s", (url, path) => {
    expect(pathFromUrl(url)).toBe(path);
  });

  it.each([
    null,
    undefined,
    "",
    "https://evil.example/listings/1",
    "mpscanner://admin",
    "mpscanner://listings/a/b",
  ])("rejects %p", (url) => {
    expect(pathFromUrl(url)).toBeNull();
  });
});

describe("pushData", () => {
  const response = (data: Record<string, unknown> | null, remote?: Record<string, unknown>) => ({
    notification: {
      request: {
        content: { data },
        trigger: remote ? { type: "push", remoteMessage: { data: remote } } : null,
      },
    },
  });

  it("reads content.data", () => {
    expect(pushData(response({ url: "mpscanner://alerts", notification_id: "n1" }))).toEqual({
      url: "mpscanner://alerts",
      notification_id: "n1",
    });
  });

  it("falls back to the FCM remoteMessage data", () => {
    expect(pushData(response(null, { url: "mpscanner://scans/s1", event_type: "price_drop" }))).toEqual({
      url: "mpscanner://scans/s1",
      event_type: "price_drop",
    });
  });

  it("drops non-string values", () => {
    expect(pushData(response({ url: "x", n: 3 }))).toEqual({ url: "x" });
  });
});
