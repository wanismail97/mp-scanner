import { formatMoney } from "@mp-scanner/api-client/format";
import { cn } from "./cn";

export function Price({
  value,
  currency,
  className,
}: {
  value: string | number | null | undefined;
  currency?: string;
  className?: string;
}) {
  return <span className={cn("num font-medium", className)}>{formatMoney(value, currency)}</span>;
}
