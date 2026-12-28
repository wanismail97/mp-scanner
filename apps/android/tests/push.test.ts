import * as Notifications from "expo-notifications";
import { Platform } from "react-native";
import { clientFor } from "@/services/api";
import { registerForPush, unregisterDevice } from "@/services/push";
import { getItem, KEYS, setItem } from "@/services/storage";

jest.mock("expo-notifications", () => ({
  AndroidImportance: { HIGH: 4 },
  setNotificationChannelAsync: jest.fn(async () => null),
  getPermissionsAsync: jest.fn(),
  requestPermissionsAsync: jest.fn(),
  getDevicePushTokenAsync: jest.fn(),
  setNotificationHandler: jest.fn(),
}));
jest.mock("expo-device", () => ({ modelName: "Pixel 7" }));
jest.mock("expo-secure-store", () => {
  const store = new Map<string, string>();
  return {
    getItemAsync: jest.fn(async (k: string) => store.get(k) ?? null),
    setItemAsync: jest.fn(async (k: string, v: string) => void store.set(k, v)),
    deleteItemAsync: jest.fn(async (k: string) => void store.delete(k)),
  };
});

const N = Notifications as jest.Mocked<typeof Notifications>;
const granted = { granted: true, canAskAgain: true, status: "granted" } as never;
const denied = { granted: false, canAskAgain: false, status: "denied" } as never;

function json(status: number, body: unknown): Response {
  return new Response(body === null ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

let fetchMock: jest.Mock;
beforeEach(() => {
  jest.clearAllMocks();
  Platform.OS = "android";
  fetchMock = jest.fn(async (req: Request) =>
    req.method === "DELETE"
      ? json(204, null)
      : json(201, { id: "dev-1", platform: "android", name: "Pixel 7", last_seen_at: "x", created_at: "x" }),
  );
  global.fetch = fetchMock as unknown as typeof fetch;
});

const api = () => clientFor("https://srv", "tok");

describe("registerForPush", () => {
  it("creates the alerts channel, gets the FCM token and registers the device", async () => {
    N.getPermissionsAsync.mockResolvedValue(granted);
    N.getDevicePushTokenAsync.mockResolvedValue({ type: "android", data: "fcm-token-abcdef" });
    await expect(registerForPush(api())).resolves.toEqual({ status: "registered", deviceId: "dev-1" });
    expect(N.setNotificationChannelAsync).toHaveBeenCalledWith(
      "alerts",
      expect.objectContaining({ importance: 4 }),
    );
    const req = fetchMock.mock.calls[0]?.[0] as Request;
    expect(req.method).toBe("POST");
    expect(req.url).toBe("https://srv/api/v1/devices");
    expect(await req.json()).toEqual({
      platform: "android",
      push_token: "fcm-token-abcdef",
      name: "Pixel 7",
    });
    expect(await getItem(KEYS.deviceId)).toBe("dev-1");
  });

  it("asks for permission once and stops when denied", async () => {
    N.getPermissionsAsync.mockResolvedValue({
      granted: false,
      canAskAgain: true,
      status: "undetermined",
    } as never);
    N.requestPermissionsAsync.mockResolvedValue(denied);
    await expect(registerForPush(api())).resolves.toEqual({ status: "denied" });
    expect(N.requestPermissionsAsync).toHaveBeenCalledTimes(1);
    expect(N.getDevicePushTokenAsync).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("reports a missing Firebase config instead of throwing", async () => {
    N.getPermissionsAsync.mockResolvedValue(granted);
    N.getDevicePushTokenAsync.mockRejectedValue(new Error("Default FirebaseApp is not initialized"));
    await expect(registerForPush(api())).resolves.toEqual({
      status: "error",
      error: "Default FirebaseApp is not initialized",
    });
  });

  it("does nothing outside Android", async () => {
    Platform.OS = "ios";
    await expect(registerForPush(api())).resolves.toMatchObject({ status: "unsupported" });
    expect(N.getPermissionsAsync).not.toHaveBeenCalled();
  });
});

describe("unregisterDevice", () => {
  it("deletes the stored device on sign-out", async () => {
    await setItem(KEYS.deviceId, "dev-9");
    await unregisterDevice(api());
    const req = fetchMock.mock.calls[0]?.[0] as Request;
    expect(req.method).toBe("DELETE");
    expect(req.url).toBe("https://srv/api/v1/devices/dev-9");
    expect(await getItem(KEYS.deviceId)).toBeNull();
  });

  it("skips the call when no device was registered", async () => {
    await unregisterDevice(api());
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
