import * as WebBrowser from "expo-web-browser";
import { Linking } from "react-native";

/**
 * Open a marketplace listing outside the app.
 *
 * `Linking.openURL` hands the link to Android, which opens the marketplace's own app when it
 * handles that domain (Facebook, Shopee, Lazada, ...), as Chrome does, and the default browser
 * otherwise. An in-app browser tab (`WebBrowser`) would load the page itself and never offer the
 * app, so it is only the fallback when Android cannot open the link.
 *
 * Listing URLs come from scraped marketplace data, so only http(s) links are opened.
 */
export async function openListingUrl(url: string): Promise<boolean> {
  if (!/^https?:\/\//i.test(url)) return false;
  try {
    await Linking.openURL(url);
  } catch {
    await WebBrowser.openBrowserAsync(url);
  }
  return true;
}
