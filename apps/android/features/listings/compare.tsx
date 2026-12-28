/** Listings picked for comparison (Phase 5). Kept in memory for the app session. */
import Ionicons from "@expo/vector-icons/Ionicons";
import { MAX_COMPARE, MIN_COMPARE, toggleCompare } from "@mp-scanner/api-client/insights";
import { usePathname, useRouter } from "expo-router";
import { createContext, type ReactNode, useContext, useMemo, useState } from "react";
import { Pressable, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Button, Num, Text } from "@/components/ui";
import { useTheme } from "@/hooks/useTheme";

interface CompareState {
  ids: string[];
  toggle: (id: string) => void;
  remove: (id: string) => void;
  clear: () => void;
}

const CompareContext = createContext<CompareState>({
  ids: [],
  toggle: () => {},
  remove: () => {},
  clear: () => {},
});

export function CompareProvider({ children }: { children: ReactNode }) {
  const [ids, setIds] = useState<string[]>([]);
  const value = useMemo(
    () => ({
      ids,
      toggle: (id: string) => setIds((prev) => toggleCompare(prev, id)),
      remove: (id: string) => setIds((prev) => prev.filter((x) => x !== id)),
      clear: () => setIds([]),
    }),
    [ids],
  );
  return <CompareContext.Provider value={value}>{children}</CompareContext.Provider>;
}

export const useCompare = () => useContext(CompareContext);

export function CompareToggle({ listingId, size = 20 }: { listingId: string; size?: number }) {
  const { c } = useTheme();
  const { ids, toggle } = useCompare();
  const active = ids.includes(listingId);
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={active ? "Remove from comparison" : "Add to comparison"}
      accessibilityState={{ selected: active }}
      hitSlop={10}
      onPress={() => toggle(listingId)}
      style={{ padding: 6 }}
    >
      <Ionicons
        name={active ? "albums" : "albums-outline"}
        size={size}
        color={active ? c.accent : c.textSubtle}
      />
    </Pressable>
  );
}

/** Floating bar while listings are picked; hidden on the compare screen itself. */
export function CompareBar() {
  const { c } = useTheme();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const pathname = usePathname();
  const { ids, clear } = useCompare();
  if (ids.length === 0 || pathname === "/compare") return null;
  const ready = ids.length >= MIN_COMPARE;
  const countText = `${ids.length} of ${MAX_COMPARE}`;
  return (
    <View
      pointerEvents="box-none"
      style={{ position: "absolute", left: 0, right: 0, bottom: insets.bottom + 64, alignItems: "center" }}
    >
      <View
        style={{
          flexDirection: "row",
          alignItems: "center",
          gap: 12,
          paddingHorizontal: 14,
          paddingVertical: 8,
          borderRadius: 12,
          borderWidth: 1,
          borderColor: c.border,
          backgroundColor: c.surfaceRaised,
        }}
      >
        <Num style={{ fontSize: 14 }}>{countText}</Num>
        <Pressable accessibilityRole="button" onPress={clear} hitSlop={8}>
          <Text variant="subtle">Clear</Text>
        </Pressable>
        <Button
          compact
          variant="primary"
          title={ready ? "Compare" : `Pick ${MIN_COMPARE - ids.length} more`}
          disabled={!ready}
          onPress={() => router.push("/compare")}
        />
      </View>
    </View>
  );
}
