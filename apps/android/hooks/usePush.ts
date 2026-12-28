import { useQuery, useQueryClient } from "@tanstack/react-query";
import * as Notifications from "expo-notifications";
import { useRouter } from "expo-router";
import { useEffect, useRef } from "react";
import { Platform } from "react-native";
import { pathFromUrl, pushData } from "@/services/deepLinks";
import { registerDevice, registerForPush, unregisterDevice } from "@/services/push";
import { useMarkRead } from "./queries";
import { useApi, useSession } from "./useSession";

/** Register this phone for push while signed in, and keep the token current. */
export function usePushRegistration() {
  const api = useApi();
  const { setBeforeSignOut } = useSession();
  const query = useQuery({
    queryKey: ["push-registration"],
    queryFn: () => registerForPush(api),
    staleTime: Number.POSITIVE_INFINITY,
    retry: false,
  });

  useEffect(() => {
    if (Platform.OS !== "android") return;
    const sub = Notifications.addPushTokenListener((token) => {
      void registerDevice(api, String(token.data)).catch(() => undefined);
    });
    setBeforeSignOut(() => unregisterDevice(api).catch(() => undefined));
    return () => {
      sub.remove();
      setBeforeSignOut(null);
    };
  }, [api, setBeforeSignOut]);

  return query;
}

/** Open the screen a tapped notification points to, mark it read, refresh data on arrival. */
export function useNotificationNavigation() {
  const router = useRouter();
  const qc = useQueryClient();
  const markRead = useMarkRead();
  const last = Notifications.useLastNotificationResponse();
  const handled = useRef<string | null>(null);

  useEffect(() => {
    if (!last || last.actionIdentifier !== Notifications.DEFAULT_ACTION_IDENTIFIER) return;
    const id = last.notification.request.identifier;
    if (handled.current === id) return;
    handled.current = id;
    const data = pushData(last);
    if (data.notification_id) markRead.mutate(data.notification_id);
    const path = pathFromUrl(data.url);
    if (path) router.push(path as never);
  }, [last, router, markRead]);

  useEffect(() => {
    const sub = Notifications.addNotificationReceivedListener(() => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["listings"] });
      qc.invalidateQueries({ queryKey: ["searches"] });
    });
    return () => sub.remove();
  }, [qc]);
}
