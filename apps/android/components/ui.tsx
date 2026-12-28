/** Basic themed building blocks. Colours come from @mp-scanner/ui-tokens (blueprint 11.1). */
import { radius } from "@mp-scanner/ui-tokens";
import type { ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  type PressableProps,
  Text as RNText,
  type StyleProp,
  StyleSheet,
  TextInput,
  type TextInputProps,
  type TextProps,
  type TextStyle,
  View,
  type ViewProps,
  type ViewStyle,
} from "react-native";
import { useTheme } from "@/hooks/useTheme";

type TextVariant = "title" | "heading" | "body" | "muted" | "subtle" | "label" | "price";

const textStyles = StyleSheet.create({
  title: { fontSize: 24, fontWeight: "700", letterSpacing: -0.3 },
  heading: { fontSize: 16, fontWeight: "600" },
  body: { fontSize: 15 },
  muted: { fontSize: 14 },
  subtle: { fontSize: 12 },
  label: { fontSize: 12, fontWeight: "600", letterSpacing: 0.2 },
  // Tabular numerals keep prices aligned (blueprint 11.1).
  price: { fontSize: 17, fontWeight: "600", fontVariant: ["tabular-nums"] },
});

export function Text({
  variant = "body",
  style,
  tone,
  ...rest
}: TextProps & { variant?: TextVariant; tone?: "accent" | "success" | "danger" | "warning" }) {
  const { c } = useTheme();
  const color =
    tone === "accent"
      ? c.accent
      : tone === "success"
        ? c.success
        : tone === "danger"
          ? c.danger
          : tone === "warning"
            ? c.warning
            : variant === "muted" || variant === "label"
              ? c.textMuted
              : variant === "subtle"
                ? c.textSubtle
                : c.text;
  return <RNText style={[textStyles[variant], { color }, style]} {...rest} />;
}

export function Num({ style, ...rest }: TextProps) {
  return <Text style={[{ fontVariant: ["tabular-nums"] }, style]} {...rest} />;
}

export function Card({ style, ...rest }: ViewProps) {
  const { c } = useTheme();
  return (
    <View
      style={[
        {
          backgroundColor: c.surface,
          borderColor: c.border,
          borderWidth: StyleSheet.hairlineWidth,
          borderRadius: radius.lg,
        },
        style,
      ]}
      {...rest}
    />
  );
}

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";

export function Button({
  title,
  variant = "secondary",
  loading,
  disabled,
  icon,
  style,
  compact,
  ...rest
}: PressableProps & {
  title: string;
  variant?: ButtonVariant;
  loading?: boolean;
  icon?: ReactNode;
  compact?: boolean;
  style?: StyleProp<ViewStyle>;
}) {
  const { c } = useTheme();
  const palette: Record<ButtonVariant, { bg: string; fg: string; border: string }> = {
    primary: { bg: c.accent, fg: c.accentContrast, border: c.accent },
    secondary: { bg: c.surfaceRaised, fg: c.text, border: c.border },
    ghost: { bg: "transparent", fg: c.textMuted, border: "transparent" },
    danger: { bg: "transparent", fg: c.danger, border: c.danger },
  };
  const p = palette[variant];
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!(disabled || loading), busy: !!loading }}
      disabled={disabled || loading}
      style={({ pressed }) => [
        styles.button,
        compact && styles.buttonCompact,
        { backgroundColor: p.bg, borderColor: p.border, opacity: disabled ? 0.5 : pressed ? 0.8 : 1 },
        style,
      ]}
      {...rest}
    >
      {loading ? <ActivityIndicator size="small" color={p.fg} /> : icon}
      <RNText style={[styles.buttonText, compact && { fontSize: 13 }, { color: p.fg }]}>{title}</RNText>
    </Pressable>
  );
}

export function Chip({
  label,
  selected,
  onPress,
}: {
  label: string;
  selected: boolean;
  onPress: () => void;
}) {
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected }}
      onPress={onPress}
      style={[
        styles.chip,
        {
          borderColor: selected ? c.accent : c.border,
          backgroundColor: selected ? `${c.accent}22` : "transparent",
        },
      ]}
    >
      <RNText style={{ color: selected ? c.text : c.textMuted, fontSize: 13, fontWeight: "500" }}>
        {label}
      </RNText>
    </Pressable>
  );
}

export function Field({
  label,
  error,
  hint,
  children,
}: {
  label: string;
  error?: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <View style={{ gap: 6 }}>
      <Text variant="label">{label}</Text>
      {children}
      {error ? (
        <Text variant="subtle" tone="danger" accessibilityRole="alert">
          {error}
        </Text>
      ) : hint ? (
        <Text variant="subtle">{hint}</Text>
      ) : null}
    </View>
  );
}

export function Input({ style, invalid, ...rest }: TextInputProps & { invalid?: boolean }) {
  const { c } = useTheme();
  return (
    <TextInput
      placeholderTextColor={c.textSubtle}
      style={[
        styles.input,
        { color: c.text, backgroundColor: c.background, borderColor: invalid ? c.danger : c.border },
        style as StyleProp<TextStyle>,
      ]}
      {...rest}
    />
  );
}

export function Center({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[{ flex: 1, alignItems: "center", justifyContent: "center", padding: 24 }, style]}>
      {children}
    </View>
  );
}

export function Loading() {
  const { c } = useTheme();
  return (
    <Center>
      <ActivityIndicator color={c.accent} />
    </Center>
  );
}

export const styles = StyleSheet.create({
  button: {
    minHeight: 44,
    paddingHorizontal: 16,
    borderRadius: radius.md,
    borderWidth: 1,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  buttonCompact: { minHeight: 34, paddingHorizontal: 12 },
  buttonText: { fontSize: 15, fontWeight: "600" },
  chip: {
    minHeight: 34,
    paddingHorizontal: 12,
    borderRadius: radius.md,
    borderWidth: 1,
    justifyContent: "center",
  },
  input: { minHeight: 46, borderRadius: radius.md, borderWidth: 1, paddingHorizontal: 12, fontSize: 15 },
});
