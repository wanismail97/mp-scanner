import { existsSync } from "node:fs";
import type { ConfigContext, ExpoConfig } from "expo/config";

/**
 * Firebase config for push (FCM). Download google-services.json from the Firebase console
 * (Android app with the package below) and put it here, or point GOOGLE_SERVICES_JSON at it.
 * It is not committed.
 */
const googleServicesFile = process.env.GOOGLE_SERVICES_JSON ?? "./google-services.json";

export default ({ config }: ConfigContext): ExpoConfig => ({
  ...config,
  name: "MP Scanner",
  slug: "mp-scanner",
  version: "0.1.0",
  scheme: "mpscanner",
  orientation: "portrait",
  userInterfaceStyle: "automatic",
  backgroundColor: "#0B0D10",
  android: {
    package: process.env.ANDROID_PACKAGE ?? "com.mpscanner.app",
    ...(existsSync(googleServicesFile) ? { googleServicesFile } : {}),
  },
  plugins: [
    "expo-router",
    "expo-secure-store",
    ["expo-notifications", { color: "#7C9CFF", defaultChannel: "alerts" }],
  ],
  experiments: { typedRoutes: true },
  extra: {
    /** Default server shown on the sign-in screen; the user can change it there. */
    apiUrl: process.env.EXPO_PUBLIC_API_URL ?? "",
  },
});
