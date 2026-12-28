import { Stack } from "expo-router";
import { useNotificationNavigation, usePushRegistration } from "@/hooks/usePush";
import { useTheme } from "@/hooks/useTheme";

/** Signed-in area: registers for push and follows notification taps. */
export default function AppLayout() {
  const { c } = useTheme();
  usePushRegistration();
  useNotificationNavigation();
  return (
    <Stack
      screenOptions={{
        headerStyle: { backgroundColor: c.background },
        headerTintColor: c.text,
        headerShadowVisible: false,
        headerTitleStyle: { fontWeight: "600" },
        contentStyle: { backgroundColor: c.background },
      }}
    >
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="scans/new" options={{ title: "New scan", presentation: "modal" }} />
      <Stack.Screen name="scans/[id]/index" options={{ title: "Scan" }} />
      <Stack.Screen name="scans/[id]/edit" options={{ title: "Edit scan" }} />
      <Stack.Screen name="listings/[id]" options={{ title: "Listing" }} />
      <Stack.Screen name="watchlist" options={{ title: "Watchlist" }} />
    </Stack>
  );
}
