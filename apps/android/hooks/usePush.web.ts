/**
 * Web preview only (used for visual checks): push and notification taps are Android
 * features, and expo-notifications has no web implementation of them.
 */
import { useQuery } from "@tanstack/react-query";
import type { PushState } from "@/services/push";

export function usePushRegistration() {
  return useQuery<PushState>({
    queryKey: ["push-registration"],
    queryFn: () => ({ status: "unsupported", reason: "Android only" }),
    staleTime: Number.POSITIVE_INFINITY,
  });
}

export function useNotificationNavigation(): void {}
