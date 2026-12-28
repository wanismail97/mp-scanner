import { titleCase } from "@mp-scanner/api-client/format";
import { type StatusName, statusTone } from "@mp-scanner/ui-tokens";
import { cn } from "./cn";

const toneClass: Record<string, string> = {
  success: "text-success bg-success/10 ring-success/25",
  warning: "text-warning bg-warning/10 ring-warning/25",
  danger: "text-danger bg-danger/10 ring-danger/25",
  info: "text-info bg-info/10 ring-info/25",
  accent: "text-accent bg-accent/10 ring-accent/25",
  textMuted: "text-muted bg-raised ring-line",
  textSubtle: "text-subtle bg-raised ring-line",
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  const tone = statusTone[status as StatusName] ?? "textMuted";
  const live = status === "running" || status === "active";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        toneClass[tone],
        className,
      )}
    >
      <span className={cn("size-1.5 rounded-full bg-current", live && "animate-pulse")} />
      {titleCase(status)}
    </span>
  );
}
