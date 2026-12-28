import { type KeyboardEvent, useState } from "react";
import { cn } from "~/components/cn";

/** Tag-style input: Enter or comma adds a keyword, Backspace on empty removes the last. */
export function KeywordInput({
  id,
  value,
  onChange,
  placeholder,
  invalid,
  tone = "default",
}: {
  id: string;
  value: string[];
  onChange: (value: string[]) => void;
  placeholder?: string;
  invalid?: boolean;
  tone?: "default" | "exclude";
}) {
  const [draft, setDraft] = useState("");

  function commit(text = draft) {
    const parts = text
      .split(",")
      .map((p) => p.trim())
      .filter(Boolean);
    const next = [...value];
    for (const p of parts) if (!next.some((k) => k.toLowerCase() === p.toLowerCase())) next.push(p);
    if (next.length !== value.length) onChange(next);
    setDraft("");
  }

  function onKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter" || e.key === ",") {
      e.preventDefault();
      commit();
    } else if (e.key === "Backspace" && draft === "" && value.length) {
      onChange(value.slice(0, -1));
    }
  }

  return (
    <div
      aria-invalid={invalid}
      className={cn(
        "flex min-h-9 flex-wrap items-center gap-1.5 rounded-md border border-line bg-bg px-2 py-1.5",
        "transition-colors focus-within:border-accent aria-[invalid=true]:border-danger",
      )}
    >
      {value.map((kw) => (
        <span
          key={kw}
          className={cn(
            "inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-xs",
            tone === "exclude" ? "bg-danger/10 text-danger" : "bg-accent/12 text-fg",
          )}
        >
          {kw}
          <button
            type="button"
            aria-label={`Remove ${kw}`}
            className="text-muted hover:text-fg"
            onClick={() => onChange(value.filter((k) => k !== kw))}
          >
            ×
          </button>
        </span>
      ))}
      <input
        id={id}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKeyDown}
        onBlur={() => commit()}
        placeholder={value.length ? "" : placeholder}
        className="min-w-24 flex-1 bg-transparent text-sm text-fg placeholder:text-subtle focus:outline-none"
      />
    </div>
  );
}
