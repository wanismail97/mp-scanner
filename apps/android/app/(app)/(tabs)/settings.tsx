import { formatDateTime } from "@mp-scanner/api-client/format";
import { useQuery } from "@tanstack/react-query";
import Constants from "expo-constants";
import { useRouter } from "expo-router";
import type { ReactNode } from "react";
import { Linking, ScrollView, View } from "react-native";
import { Button, Card, Chip, Text } from "@/components/ui";
import { TemplateList } from "@/features/searches/templates";
import { TelegramSettings } from "@/features/settings/TelegramSettings";
import { useMe } from "@/hooks/queries";
import { useSession } from "@/hooks/useSession";
import { useTheme } from "@/hooks/useTheme";
import type { PushState } from "@/services/push";

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <View style={{ flexDirection: "row", justifyContent: "space-between", gap: 16, paddingVertical: 10 }}>
      <Text variant="muted">{label}</Text>
      <Text style={{ flexShrink: 1, textAlign: "right" }} numberOfLines={1}>
        {value}
      </Text>
    </View>
  );
}

function pushLabel(state: PushState | undefined): string {
  if (!state) return "Checking…";
  switch (state.status) {
    case "registered":
      return "On";
    case "denied":
      return "Blocked in Android settings";
    case "unsupported":
      return state.reason;
    case "error":
      return "Not available";
  }
}

export default function SettingsScreen() {
  const router = useRouter();
  const { preference, setPreference } = useTheme();
  const { session, signOut } = useSession();
  const me = useMe();
  const push = useQuery<PushState>({ queryKey: ["push-registration"], enabled: false });
  const pushError = push.data?.status === "error" ? push.data.error : null;

  return (
    <ScrollView contentContainerStyle={{ padding: 16, gap: 12 }}>
      <Card style={{ paddingHorizontal: 16, paddingVertical: 6 }}>
        <Row label="Email" value={me.data?.email ?? "…"} />
        <Row label="Name" value={me.data?.display_name ?? "—"} />
        <Row label="Server" value={session?.server ?? "—"} />
        <Row label="Last sign-in" value={formatDateTime(me.data?.last_login_at)} />
      </Card>

      <Card style={{ padding: 16, gap: 12 }}>
        <Text variant="heading">Appearance</Text>
        <View style={{ flexDirection: "row", gap: 8 }}>
          <Chip label="System" selected={preference === "system"} onPress={() => setPreference("system")} />
          <Chip label="Dark" selected={preference === "dark"} onPress={() => setPreference("dark")} />
          <Chip label="Light" selected={preference === "light"} onPress={() => setPreference("light")} />
        </View>
      </Card>

      <Card style={{ paddingHorizontal: 16, paddingVertical: 6 }}>
        <Row label="Push notifications" value={pushLabel(push.data)} />
        {pushError ? (
          <Text variant="subtle" style={{ paddingBottom: 10 }}>
            {pushError}
          </Text>
        ) : null}
        {push.data?.status === "denied" ? (
          <Button
            title="Open Android settings"
            compact
            onPress={() => Linking.openSettings()}
            style={{ marginBottom: 10 }}
          />
        ) : null}
      </Card>

      <Card style={{ padding: 16, gap: 12 }}>
        <Text variant="heading">Telegram</Text>
        <TelegramSettings />
      </Card>

      <Card style={{ padding: 16, gap: 12 }}>
        <Text variant="heading">Search templates</Text>
        <TemplateList />
      </Card>

      <Button title="Watchlist" onPress={() => router.push("/watchlist")} />
      <Button title="Sign out" variant="danger" onPress={() => void signOut()} />
      <Text variant="subtle" style={{ textAlign: "center", marginTop: 8 }}>
        MP Scanner {Constants.expoConfig?.version ?? ""}
      </Text>
    </ScrollView>
  );
}
