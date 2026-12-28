import Ionicons from "@expo/vector-icons/Ionicons";
import type { SearchOut } from "@mp-scanner/shared-types";
import { Button } from "@/components/ui";
import { useSearchCommand } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";

/** Which lifecycle command applies to a schedule status (same rule as the web). */
export function primaryCommand(status: string): "start" | "pause" | "resume" | null {
  if (status === "draft" || status === "expired") return "start";
  if (status === "active") return "pause";
  if (status === "paused") return "resume";
  return null;
}

export function SearchCommandButton({ search, compact }: { search: SearchOut; compact?: boolean }) {
  const { c } = useTheme();
  const run = useSearchCommand();
  const command = primaryCommand(search.schedule.status);
  if (!command) return null;
  const title =
    command === "pause"
      ? "Pause"
      : command === "resume"
        ? "Resume"
        : search.schedule.status === "expired"
          ? "Restart"
          : "Start";
  const variant = command === "pause" ? "secondary" : "primary";
  return (
    <Button
      title={title}
      compact={compact}
      variant={variant}
      loading={run.isPending}
      icon={
        run.isPending ? undefined : (
          <Ionicons
            name={command === "pause" ? "pause" : "play"}
            size={14}
            color={variant === "primary" ? c.accentContrast : c.text}
          />
        )
      }
      onPress={() => run.mutate({ id: search.id, command })}
    />
  );
}
