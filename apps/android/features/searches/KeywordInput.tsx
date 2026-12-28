import { useState } from "react";
import { Pressable, View } from "react-native";
import { Input, Text } from "@/components/ui";
import { useTheme } from "@/hooks/useTheme";

/** Add keywords with the keyboard's submit key or a comma; tap a keyword to remove it. */
export function KeywordInput({
  value,
  onChange,
  placeholder,
  tone = "default",
  invalid,
  accessibilityLabel,
}: {
  value: string[];
  onChange: (value: string[]) => void;
  placeholder?: string;
  tone?: "default" | "exclude";
  invalid?: boolean;
  accessibilityLabel: string;
}) {
  const { c } = useTheme();
  const [draft, setDraft] = useState("");

  function commit(text: string) {
    const next = [...value];
    for (const part of text
      .split(",")
      .map((p) => p.trim())
      .filter(Boolean)) {
      if (!next.some((k) => k.toLowerCase() === part.toLowerCase())) next.push(part);
    }
    if (next.length !== value.length) onChange(next);
    setDraft("");
  }

  const color = tone === "exclude" ? c.danger : c.accent;
  return (
    <View style={{ gap: 8 }}>
      {value.length > 0 ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
          {value.map((kw) => (
            <Pressable
              key={kw}
              accessibilityRole="button"
              accessibilityLabel={`Remove ${kw}`}
              onPress={() => onChange(value.filter((k) => k !== kw))}
              style={{
                flexDirection: "row",
                gap: 6,
                paddingHorizontal: 10,
                paddingVertical: 5,
                borderRadius: 6,
                backgroundColor: `${color}22`,
              }}
            >
              <Text style={{ fontSize: 13, color: tone === "exclude" ? c.danger : c.text }}>{kw}</Text>
              <Text variant="muted" style={{ fontSize: 13 }}>
                ×
              </Text>
            </Pressable>
          ))}
        </View>
      ) : null}
      <Input
        accessibilityLabel={accessibilityLabel}
        value={draft}
        invalid={invalid}
        placeholder={placeholder}
        autoCapitalize="none"
        returnKeyType="done"
        submitBehavior="submit"
        onChangeText={(t) => (t.endsWith(",") ? commit(t) : setDraft(t))}
        onSubmitEditing={() => commit(draft)}
        onBlur={() => commit(draft)}
      />
    </View>
  );
}
