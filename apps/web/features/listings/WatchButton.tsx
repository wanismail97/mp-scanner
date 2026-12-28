import { unwrap } from "@mp-scanner/api-client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { cn } from "~/components/cn";
import { Icon } from "~/components/Icon";
import { api } from "~/services/api";

export function WatchButton({ listingId, watched }: { listingId: string; watched: boolean }) {
  const queryClient = useQueryClient();
  const toggle = useMutation({
    mutationFn: () => {
      const path = { params: { path: { listing_id: listingId } } };
      return watched
        ? unwrap(api.DELETE("/api/v1/listings/{listing_id}/watch", path))
        : unwrap(api.POST("/api/v1/listings/{listing_id}/watch", path));
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["listings"] });
      queryClient.invalidateQueries({ queryKey: ["listing", listingId] });
      queryClient.invalidateQueries({ queryKey: ["watchlist"] });
    },
  });
  const active = toggle.isPending ? !watched : watched;
  return (
    <button
      type="button"
      aria-pressed={active}
      aria-label={active ? "Remove from watchlist" : "Add to watchlist"}
      title={active ? "Remove from watchlist" : "Add to watchlist"}
      onClick={(e) => {
        e.preventDefault();
        e.stopPropagation();
        toggle.mutate();
      }}
      className={cn(
        "rounded-md p-1.5 transition-colors duration-150",
        active ? "text-accent" : "text-subtle hover:bg-raised hover:text-fg",
      )}
    >
      <Icon name="watch" className={cn("size-4", active && "fill-current")} />
    </button>
  );
}
