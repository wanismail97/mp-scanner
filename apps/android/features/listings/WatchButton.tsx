import Ionicons from "@expo/vector-icons/Ionicons";
import { Pressable } from "react-native";
import { useToggleWatch } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

export function WatchButton({
  listingId,
  watched,
  size = 20,
}: {
  listingId: string;
  watched: boolean;
  size?: number;
}) {
  const { c } = useTheme();
  const toggle = useToggleWatch();
  const active = toggle.isPending ? !watched : watched;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={active ? "Remove from watchlist" : "Add to watchlist"}
      accessibilityState={{ selected: active }}
      hitSlop={10}
      onPress={() => toggle.mutate({ id: listingId, watched })}
      style={{ padding: 6 }}
    >
      <Ionicons
        name={active ? "bookmark" : "bookmark-outline"}
        size={size}
        color={active ? c.accent : c.textSubtle}
      />
    </Pressable>
  );
}
