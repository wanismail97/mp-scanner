/**
 * Design tokens shared by web and Android (blueprint 11.1: dark premium minimal, light mode
 * optional). Web consumes them as CSS variables (`tokens.css`); React Native imports this file.
 */
export const colors = {
  dark: {
    background: "#0B0D10",
    surface: "#12151A",
    surfaceRaised: "#181C22",
    border: "#232831",
    text: "#E8EAED",
    textMuted: "#9097A1",
    textSubtle: "#5F6670",
    accent: "#7C9CFF",
    accentContrast: "#0B0D10",
    success: "#3DD68C",
    warning: "#F5B74F",
    danger: "#F2555A",
    info: "#5AB0F2",
    /** Data series colour for charts (checked for contrast and lightness on the surface). */
    chart: "#6E8EF7",
  },
  light: {
    background: "#F7F8FA",
    surface: "#FFFFFF",
    surfaceRaised: "#FFFFFF",
    border: "#E3E6EB",
    text: "#14171C",
    textMuted: "#5B626C",
    textSubtle: "#8A919B",
    accent: "#3A5BD9",
    accentContrast: "#FFFFFF",
    success: "#1A9E5F",
    warning: "#B7791F",
    danger: "#D33A3F",
    info: "#2B7FC2",
    chart: "#3A5BD9",
  },
} as const;

export type ThemeName = keyof typeof colors;
export type ColorToken = keyof (typeof colors)["dark"];

export const radius = { sm: 6, md: 10, lg: 14, full: 9999 } as const;
export const spacing = { 1: 4, 2: 8, 3: 12, 4: 16, 5: 20, 6: 24, 8: 32, 10: 40 } as const;

export const typography = {
  fontFamily:
    'Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif',
  monoFamily: 'ui-monospace, "SF Mono", "JetBrains Mono", Menlo, monospace',
  /** Prices and counts use tabular numerals so digits line up. */
  numeric: "tabular-nums",
} as const;

export const motion = { fast: "120ms", base: "180ms", easing: "cubic-bezier(0.2, 0, 0, 1)" } as const;

/** Colour role of each scan/search status, so status reads the same on every platform. */
export const statusTone = {
  draft: "textMuted",
  active: "success",
  paused: "warning",
  expired: "textSubtle",
  queued: "info",
  running: "accent",
  completed: "success",
  partial: "warning",
  failed: "danger",
  ready: "success",
  degraded: "warning",
  down: "danger",
  disabled: "textSubtle",
  unknown: "textMuted",
  unavailable: "textSubtle",
  // Connector cookie sessions
  session_required: "warning",
  blocked: "danger",
  unreadable: "danger",
} as const satisfies Record<string, ColorToken>;

export type StatusName = keyof typeof statusTone;
