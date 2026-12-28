import { titleCase } from "@mp-scanner/api-client/format";
import { type StatusName, statusTone } from "@mp-scanner/ui-tokens";
import { View } from "react-native";
import { useTheme } from "@/hooks/useTheme";
import { Text } from "./ui";

export function StatusBadge({ status }: { status: string }) {
  const { c } = useTheme();
  const tone = statusTone[status as StatusName] ?? "textMuted";
  const color = c[tone];
  return (
    <View
      accessibilityLabel={`Status ${status}`}
      style={{
        flexDirection: "row",
        alignItems: "center",
        gap: 6,
        paddingHorizontal: 8,
        paddingVertical: 3,
        borderRadius: 999,
        backgroundColor: `${color}1F`,
        alignSelf: "flex-start",
      }}
    >
      <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: color }} />
      <Text style={{ color, fontSize: 12, fontWeight: "600" }}>{titleCase(status)}</Text>
    </View>
  );
}
