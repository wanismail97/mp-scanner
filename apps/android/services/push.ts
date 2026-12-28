/**
 * Android push (FCM): permission, notification channel, native device token, and
 * registration with the backend (`POST /devices`). The backend sends through FCM HTTP v1.
 */
import { type ApiClient, unwrap } from "@mp-scanner/api-client";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import { Platform } from "react-native";
import { getItem, KEYS, removeItem, setItem } from "./storage";

export const ALERTS_CHANNEL = "alerts"; // must match ANDROID_CHANNEL_ID in the backend

export type PushState =
  | { status: "registered"; deviceId: string }
  | { status: "denied" }
  | { status: "unsupported"; reason: string }
  | { status: "error"; error: string };

export function configureForegroundHandling(): void {
  Notifications.setNotificationHandler({
    handleNotification: async () => ({
      shouldShowBanner: true,
      shouldShowList: true,
      shouldPlaySound: true,
      shouldSetBadge: false,
    }),
  });
}

async function ensureChannel(): Promise<void> {
  await Notifications.setNotificationChannelAsync(ALERTS_CHANNEL, {
    name: "Scan alerts",
    description: "New listings, price drops and scan status",
    importance: Notifications.AndroidImportance.HIGH,
  });
}

export async function registerDevice(api: ApiClient, token: string): Promise<string> {
  const device = await unwrap(
    api.POST("/api/v1/devices", {
      body: { platform: "android", push_token: token, name: Device.modelName ?? null },
    }),
  );
  await setItem(KEYS.deviceId, device.id);
  return device.id;
}

export async function registerForPush(api: ApiClient): Promise<PushState> {
  if (Platform.OS !== "android") return { status: "unsupported", reason: "Push is Android only" };
  try {
    await ensureChannel();
    let permission = await Notifications.getPermissionsAsync();
    if (!permission.granted && permission.canAskAgain) {
      permission = await Notifications.requestPermissionsAsync();
    }
    if (!permission.granted) return { status: "denied" };
    // Native FCM token; fails when the build has no google-services.json.
    const token = await Notifications.getDevicePushTokenAsync();
    const deviceId = await registerDevice(api, String(token.data));
    return { status: "registered", deviceId };
  } catch (err) {
    return { status: "error", error: err instanceof Error ? err.message : String(err) };
  }
}

/** Called on sign-out so the server stops pushing to this phone. */
export async function unregisterDevice(api: ApiClient): Promise<void> {
  const deviceId = await getItem(KEYS.deviceId);
  if (!deviceId) return;
  try {
    await unwrap(api.DELETE("/api/v1/devices/{device_id}", { params: { path: { device_id: deviceId } } }));
  } finally {
    await removeItem(KEYS.deviceId);
  }
}
