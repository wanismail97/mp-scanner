import { existsSync } from "node:fs";
import type { ConfigContext, ExpoConfig } from "expo/config";

/**
 * Firebase config for push (FCM). Download google-services.json from the Firebase console
 * (Android app with the package below) and put it here, or point GOOGLE_SERVICES_JSON at it.
 * It is not committed.
 */
const googleServicesFile = process.env.GOOGLE_SERVICES_JSON ?? "./google-services.json";

/**
 * Plain http:// servers are blocked in release builds unless this is "true". Only the EAS
 * "preview" test profile sets it (owner-approved exception for testing against a server without
 * HTTPS); production builds keep the default.
 */
const allowHttp = process.env.ANDROID_ALLOW_HTTP === "true";

/** EAS project ID from `eas init`, set in eas.json (not secret). */
const easProjectId = process.env.EAS_PROJECT_ID;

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
    ["expo-build-properties", { android: { usesCleartextTraffic: allowHttp } }],
  ],
  experiments: { typedRoutes: true },
  extra: {
    /** Default server shown on the sign-in screen; the user can change it there. */
    apiUrl: process.env.EXPO_PUBLIC_API_URL ?? "",
    ...(easProjectId ? { eas: { projectId: easProjectId } } : {}),
  },
});
