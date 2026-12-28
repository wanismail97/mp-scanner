import { unwrap } from "@mp-scanner/api-client";
import { addKeyword, KEYWORD_SYNTAX_HELP } from "@mp-scanner/api-client/insights";
import type { KeywordSuggestionOut } from "@mp-scanner/shared-types";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button } from "~/components/Button";
import { Icon } from "~/components/Icon";
import { api, featuresQuery } from "~/services/api";

/** One-line reminder of the advanced keyword syntax. */
export function KeywordSyntaxHint() {
  return (
    <span>
      Advanced:{" "}
      {KEYWORD_SYNTAX_HELP.map((h, i) => (
        <span key={h.example}>
          {i > 0 && " · "}
          <code className="font-mono text-muted" title={h.meaning}>
            {h.example}
          </code>{" "}
          {h.meaning.toLowerCase()}
        </span>
      ))}
    </span>
  );
}

/**
 * AI keyword suggestions (Phase 5, optional). Hidden unless the server has a Claude API key.
 * Suggestions are only shown; nothing is added until the user picks one.
 */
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
  const features = useQuery(featuresQuery);
  const [suggestions, setSuggestions] = useState<KeywordSuggestionOut[] | null>(null);
  const suggest = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/searches/keyword-suggestions", {
          body: {
            name: name.trim() || null,
            keywords,
            required_keywords: requiredKeywords,
            exclude_keywords: excludeKeywords,
          },
        }),
      ),
    onSuccess: (r) => setSuggestions(r.suggestions),
  });
  if (!features.data?.keyword_suggestions) return null;
  const remaining = (suggestions ?? []).filter(
    (s) => !keywords.some((k) => k.toLowerCase() === s.keyword.toLowerCase()),
  );

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-3">
        <Button
          size="sm"
          loading={suggest.isPending}
          disabled={keywords.length === 0}
          onClick={() => suggest.mutate()}
        >
          <Icon name="sparkle" className="size-3.5" /> Suggest keywords
        </Button>
        <span className="text-xs text-subtle">
          {keywords.length === 0 ? "Add a keyword first." : "AI suggestions. Pick the ones you want."}
        </span>
      </div>
      {suggest.isError && (
        <p role="alert" className="text-xs text-danger">
          {suggest.error instanceof Error ? suggest.error.message : "Suggestions failed"}
        </p>
      )}
      {suggestions && (
        <ul className="flex flex-wrap gap-2" aria-label="Keyword suggestions">
          {remaining.map((s) => (
            <li key={s.keyword}>
              <button
                type="button"
                title={s.reason}
                onClick={() => onChange(addKeyword(keywords, s.keyword))}
                className="inline-flex items-center gap-1 rounded-full border border-dashed border-line px-2.5 py-1 text-xs text-fg transition-colors hover:border-accent hover:text-accent"
              >
                <Icon name="plus" className="size-3" /> {s.keyword}
              </button>
            </li>
          ))}
          {remaining.length === 0 && (
            <li className="text-xs text-muted">
              {suggestions.length === 0 ? "No new suggestions." : "All suggestions added."}
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
