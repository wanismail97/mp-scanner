/** Telegram delivery settings (Phase 5). The bot token is configured on the server. */
import { fieldErrors } from "@mp-scanner/api-client";
import type { TelegramSettingsOut } from "@mp-scanner/shared-types";
import { useEffect, useState } from "react";
import { Switch, View } from "react-native";
import { Button, Field, Input, Text } from "@/components/ui";
import { useSaveTelegram, useTelegramSettings, useTestTelegram } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

const message = (err: unknown) => (err instanceof Error ? err.message : "Request failed");

function TelegramForm({ current }: { current: TelegramSettingsOut }) {
  const { c } = useTheme();
  const save = useSaveTelegram();
  const test = useTestTelegram();
  const [chatId, setChatId] = useState(current.chat_id ?? "");
  const [enabled, setEnabled] = useState(current.enabled);
  useEffect(() => {
    setChatId(current.chat_id ?? "");
    setEnabled(current.enabled);
  }, [current]);
  const dirty = chatId.trim() !== (current.chat_id ?? "") || enabled !== current.enabled;
  const chatError = save.isError ? fieldErrors(save.error).chat_id : undefined;

  return (
    <View style={{ gap: 12 }}>
      <Field
        label="Chat ID"
        hint="Send /start to your bot, then enter your numeric chat ID."
        error={chatError}
      >
        <Input
          accessibilityLabel="Chat ID"
          value={chatId}
          invalid={!!chatError}
          keyboardType="numbers-and-punctuation"
          placeholder="123456789"
          onChangeText={setChatId}
        />
      </Field>
      <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
        <Text>Send alerts to Telegram</Text>
        <Switch
          accessibilityLabel="Send alerts to Telegram"
          value={enabled}
          onValueChange={setEnabled}
          trackColor={{ true: c.accent, false: c.border }}
        />
      </View>
      {save.isError && !chatError ? (
        <Text variant="subtle" tone="danger" accessibilityRole="alert">
          {message(save.error)}
        </Text>
      ) : null}
      <View style={{ flexDirection: "row", gap: 8 }}>
        <Button
          title="Save"
          variant="primary"
          compact
          loading={save.isPending}
          disabled={!dirty}
          onPress={() => {
            test.reset();
            save.mutate({ enabled, chat_id: chatId.trim() || null });
          }}
        />
        <Button
          title="Send test"
          compact
          loading={test.isPending}
          disabled={!current.chat_id || dirty}
          onPress={() => test.mutate()}
        />
      </View>
      {test.isSuccess ? (
        <Text variant="subtle" tone="success" accessibilityRole="alert">
          Test message sent
        </Text>
      ) : null}
      {test.isError ? (
        <Text variant="subtle" tone="danger" accessibilityRole="alert">
          {message(test.error)}
        </Text>
      ) : null}
    </View>
  );
}

export function TelegramSettings() {
  const q = useTelegramSettings();
  if (!q.data) {
    return q.isError ? <Text tone="danger">{message(q.error)}</Text> : <Text variant="muted">Loading…</Text>;
  }
  if (!q.data.available) {
    return <Text variant="muted">Telegram is not set up on the server (MPS_TELEGRAM_BOT_TOKEN).</Text>;
  }
  return <TelegramForm current={q.data} />;
}
