import { colors, type ThemeName } from "@mp-scanner/ui-tokens";

export type ThemePreference = "system" | ThemeName;
export type Palette = (typeof colors)[ThemeName];

export function resolveTheme(pref: ThemePreference, system: string | null | undefined): ThemeName {
  if (pref === "system") return system === "light" ? "light" : "dark";
  return pref;
}

export function paletteFor(theme: ThemeName): Palette {
  return colors[theme];
}
