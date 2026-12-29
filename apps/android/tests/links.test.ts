import * as WebBrowser from "expo-web-browser";
import { Linking } from "react-native";
import { openListingUrl } from "@/services/links";

jest.mock("expo-web-browser", () => ({ openBrowserAsync: jest.fn(async () => ({ type: "opened" })) }));

const FB = "https://www.facebook.com/marketplace/item/123456/";

describe("openListingUrl", () => {
  let openURL: jest.SpyInstance;

  beforeEach(() => {
    jest.clearAllMocks();
    openURL = jest.spyOn(Linking, "openURL").mockResolvedValue(undefined);
  });

  afterEach(() => openURL.mockRestore());

  it("hands the link to Android so the marketplace app can open it", async () => {
    await expect(openListingUrl(FB)).resolves.toBe(true);
    expect(openURL).toHaveBeenCalledWith(FB);
    expect(WebBrowser.openBrowserAsync).not.toHaveBeenCalled();
  });

  it("falls back to the in-app browser when Android cannot open the link", async () => {
    openURL.mockRejectedValueOnce(new Error("No Activity found"));
    await expect(openListingUrl(FB)).resolves.toBe(true);
    expect(WebBrowser.openBrowserAsync).toHaveBeenCalledWith(FB);
  });

  it.each(["intent://scan#Intent;end", "tel:123", "javascript:alert(1)", "mpscanner://alerts", ""])(
    "ignores non-http link %p",
    async (url) => {
      await expect(openListingUrl(url)).resolves.toBe(false);
      expect(openURL).not.toHaveBeenCalled();
      expect(WebBrowser.openBrowserAsync).not.toHaveBeenCalled();
    },
  );
});
