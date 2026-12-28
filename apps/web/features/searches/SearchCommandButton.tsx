import type { SearchOut } from "@mp-scanner/shared-types";
import { Button } from "~/components/Button";
import { Icon } from "~/components/Icon";
import { primaryCommand, useSearchCommand } from "./useSearchActions";

const LABELS = {
  start: { text: "Start", icon: "play" },
  pause: { text: "Pause", icon: "pause" },
  resume: { text: "Resume", icon: "play" },
} as const;

export function SearchCommandButton({ search, size = "md" }: { search: SearchOut; size?: "sm" | "md" }) {
  const command = primaryCommand(search.schedule.status);
  const run = useSearchCommand();
  if (!command) return null;
  const label = search.schedule.status === "expired" ? "Restart" : LABELS[command].text;
  return (
    <Button
      size={size}
      variant={command === "pause" ? "secondary" : "primary"}
      loading={run.isPending}
      onClick={(e) => {
        e.preventDefault();
        e.stopPropagation();
        run.mutate({ id: search.id, command });
      }}
    >
      <Icon name={LABELS[command].icon} className="size-3.5" />
      {label}
    </Button>
  );
}
