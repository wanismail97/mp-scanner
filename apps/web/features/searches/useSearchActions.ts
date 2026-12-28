import { unwrap } from "@mp-scanner/api-client";
import type { SearchOut } from "@mp-scanner/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, keys } from "~/services/api";

type Command = "start" | "pause" | "resume";

export function useSearchCommand() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, command }: { id: string; command: Command }): Promise<SearchOut> => {
      const path = { params: { path: { search_id: id } } };
      if (command === "start") return unwrap(api.POST("/api/v1/searches/{search_id}/start", path));
      if (command === "pause") return unwrap(api.POST("/api/v1/searches/{search_id}/pause", path));
      return unwrap(api.POST("/api/v1/searches/{search_id}/resume", path));
    },
    onSuccess: (search) => {
      queryClient.setQueryData(keys.search(search.id), search);
      queryClient.invalidateQueries({ queryKey: ["searches"] });
      queryClient.invalidateQueries({ queryKey: ["runs"] });
    },
  });
}

export function useDeleteSearch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/v1/searches/{search_id}", { params: { path: { search_id: id } } })),
    onSuccess: (_, id) => {
      queryClient.removeQueries({ queryKey: keys.search(id) });
      queryClient.invalidateQueries({ queryKey: ["searches"] });
      queryClient.invalidateQueries({ queryKey: ["listings"] });
    },
  });
}

/** Which lifecycle command applies to a search's current schedule status. */
export function primaryCommand(status: string): Command | null {
  if (status === "draft" || status === "expired") return "start";
  if (status === "active") return "pause";
  if (status === "paused") return "resume";
  return null;
}
