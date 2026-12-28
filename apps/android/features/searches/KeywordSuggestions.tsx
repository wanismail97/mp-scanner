/** AI keyword suggestions (Phase 5, optional). Shown only when the server has a Claude API key. */
import { addKeyword, KEYWORD_SYNTAX_HELP } from "@mp-scanner/api-client/insights";
import type { KeywordSuggestionOut } from "@mp-scanner/shared-types";
import { useState } from "react";
import { Pressable, View } from "react-native";
import { Button, Text } from "@/components/ui";
import { useFeatures, useKeywordSuggestions } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

export const KEYWORD_SYNTAX_TEXT = KEYWORD_SYNTAX_HELP.map(
  (h) => `${h.example} ${h.meaning.toLowerCase()}`,
).join(" · ");

export function KeywordSuggestions({
  name,
  keywords,
  requiredKeywords,
  excludeKeywords,
  onChange,
}: {
  name: string;
  keywords: string[];
  requiredKeywords: string[];
  excludeKeywords: string[];
  onChange: (keywords: string[]) => void;
}) {
  const { c } = useTheme();
  const features = useFeatures();
  const suggest = useKeywordSuggestions();
  const [suggestions, setSuggestions] = useState<KeywordSuggestionOut[] | null>(null);
  if (!features.data?.keyword_suggestions) return null;
  const remaining = (suggestions ?? []).filter(
    (s) => !keywords.some((k) => k.toLowerCase() === s.keyword.toLowerCase()),
  );

  return (
    <View style={{ gap: 8 }}>
      <Button
        title="Suggest keywords"
        compact
        loading={suggest.isPending}
        disabled={keywords.length === 0}
        onPress={() =>
          suggest.mutate(
            {
              name: name.trim() || null,
              keywords,
              required_keywords: requiredKeywords,
              exclude_keywords: excludeKeywords,
            },
            { onSuccess: (r) => setSuggestions(r.suggestions) },
          )
        }
      />
      <Text variant="subtle">
        {keywords.length === 0 ? "Add a keyword first." : "AI suggestions. Tap the ones you want."}
      </Text>
      {suggest.isError ? (
        <Text variant="subtle" tone="danger" accessibilityRole="alert">
          {suggest.error instanceof Error ? suggest.error.message : "Suggestions failed"}
        </Text>
      ) : null}
      {suggestions ? (
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
          {remaining.map((s) => (
            <Pressable
              key={s.keyword}
              accessibilityRole="button"
              accessibilityLabel={`Add keyword ${s.keyword}`}
              accessibilityHint={s.reason}
              onPress={() => onChange(addKeyword(keywords, s.keyword))}
              style={{
                borderWidth: 1,
                borderStyle: "dashed",
                borderColor: c.border,
                borderRadius: 999,
                paddingHorizontal: 12,
                paddingVertical: 6,
              }}
            >
              <Text style={{ fontSize: 13 }}>+ {s.keyword}</Text>
            </Pressable>
          ))}
          {remaining.length === 0 ? (
            <Text variant="subtle">
              {suggestions.length ? "All suggestions added." : "No new suggestions."}
            </Text>
          ) : null}
        </View>
      ) : null}
    </View>
  );
}
