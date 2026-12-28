import Ionicons from "@expo/vector-icons/Ionicons";
import { Tabs } from "expo-router";
import type { ComponentProps } from "react";
import type { ColorValue } from "react-native";
import { useUnreadCount } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

type IconName = ComponentProps<typeof Ionicons>["name"];

/** Android navigation (blueprint 11.2): Home, Discover, My Scans, Alerts, Settings. */
export default function TabsLayout() {
  const { c } = useTheme();
  const unread = useUnreadCount();
  const icon =
    (name: IconName, focusedName: IconName) =>
    ({ color, focused }: { color: ColorValue; focused: boolean }) => (
      <Ionicons name={focused ? focusedName : name} size={22} color={color as string} />
    );
  return (
    <Tabs
      screenOptions={{
        headerStyle: { backgroundColor: c.background },
        headerTintColor: c.text,
        headerShadowVisible: false,
        headerTitleStyle: { fontWeight: "600" },
        tabBarStyle: { backgroundColor: c.surface, borderTopColor: c.border },
        tabBarActiveTintColor: c.accent,
        tabBarInactiveTintColor: c.textSubtle,
        sceneStyle: { backgroundColor: c.background },
      }}
    >
      <Tabs.Screen name="index" options={{ title: "Home", tabBarIcon: icon("home-outline", "home") }} />
      <Tabs.Screen
        name="discover"
        options={{ title: "Discover", tabBarIcon: icon("compass-outline", "compass") }}
      />
      <Tabs.Screen name="scans" options={{ title: "My Scans", tabBarIcon: icon("radio-outline", "radio") }} />
      <Tabs.Screen
        name="alerts"
        options={{
          title: "Alerts",
          tabBarIcon: icon("notifications-outline", "notifications"),
          tabBarBadge: unread.data ? (unread.data > 99 ? "99+" : unread.data) : undefined,
          tabBarBadgeStyle: { backgroundColor: c.accent, color: c.accentContrast },
        }}
      />
      <Tabs.Screen
        name="settings"
        options={{ title: "Settings", tabBarIcon: icon("settings-outline", "settings") }}
      />
    </Tabs>
  );
}
