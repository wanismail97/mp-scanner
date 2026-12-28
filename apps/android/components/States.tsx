import Ionicons from "@expo/vector-icons/Ionicons";
import { ApiError } from "@mp-scanner/api-client";
import type { ComponentProps, ReactNode } from "react";
import { View } from "react-native";
import { useTheme } from "@/hooks/useTheme";
import { Button, Center, Text } from "./ui";

export function EmptyState({
  icon = "search-outline",
  title,
  description,
  action,
}: {
  icon?: ComponentProps<typeof Ionicons>["name"];
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  const { c } = useTheme();
  return (
    <Center style={{ paddingVertical: 48 }}>
      <View style={{ padding: 14, borderRadius: 999, backgroundColor: c.surfaceRaised, marginBottom: 12 }}>
        <Ionicons name={icon} size={22} color={c.textMuted} />
      </View>
      <Text variant="heading" style={{ textAlign: "center" }}>
        {title}
      </Text>
      {description ? (
        <Text variant="muted" style={{ textAlign: "center", marginTop: 4, maxWidth: 300 }}>
          {description}
        </Text>
      ) : null}
      {action ? <View style={{ marginTop: 16 }}>{action}</View> : null}
    </Center>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof Error ? error.message : "Something went wrong";
  const requestId = error instanceof ApiError ? error.requestId : null;
  return (
    <Center style={{ paddingVertical: 48 }}>
      <Text tone="danger" style={{ textAlign: "center" }} accessibilityRole="alert">
        {message}
      </Text>
      {requestId ? (
        <Text variant="subtle" style={{ marginTop: 4 }}>
          Request ID: {requestId}
        </Text>
      ) : null}
      {onRetry ? <Button title="Try again" compact onPress={onRetry} style={{ marginTop: 12 }} /> : null}
    </Center>
  );
}
