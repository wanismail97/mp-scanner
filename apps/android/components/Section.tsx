import type { Href } from "expo-router";
import { Link } from "expo-router";
import type { ReactNode } from "react";
import { View } from "react-native";
import { Text } from "./ui";

export function SectionHeader({
  title,
  href,
  linkLabel = "See all",
}: {
  title: string;
  href?: Href;
  linkLabel?: string;
}) {
  return (
    <View
      style={{
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "space-between",
        marginTop: 24,
        marginBottom: 10,
      }}
    >
      <Text variant="heading">{title}</Text>
      {href ? (
        <Link href={href} accessibilityRole="link">
          <Text variant="muted" tone="accent">
            {linkLabel}
          </Text>
        </Link>
      ) : null}
    </View>
  );
}

export function Gap({ children }: { children: ReactNode }) {
  return <View style={{ gap: 10 }}>{children}</View>;
}
