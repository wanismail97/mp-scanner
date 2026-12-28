import type { ThemeName } from "@mp-scanner/ui-tokens";
import { createContext, type ReactNode, useContext, useEffect, useMemo, useState } from "react";
import { useColorScheme } from "react-native";
import { getItem, KEYS, setItem } from "@/services/storage";
import { type Palette, paletteFor, resolveTheme, type ThemePreference } from "@/services/theme";

interface ThemeState {
  preference: ThemePreference;
  theme: ThemeName;
  c: Palette;
  setPreference: (pref: ThemePreference) => void;
}

const ThemeContext = createContext<ThemeState | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const system = useColorScheme();
  const [preference, setPref] = useState<ThemePreference>("dark");

  useEffect(() => {
    getItem(KEYS.theme).then((v) => {
      if (v === "system" || v === "dark" || v === "light") setPref(v);
    });
  }, []);

  const value = useMemo(() => {
    const theme = resolveTheme(preference, system);
    return {
      preference,
      theme,
      c: paletteFor(theme),
      setPreference: (pref: ThemePreference) => {
        setPref(pref);
        void setItem(KEYS.theme, pref);
      },
    };
  }, [preference, system]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeState {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used inside ThemeProvider");
  return ctx;
}
