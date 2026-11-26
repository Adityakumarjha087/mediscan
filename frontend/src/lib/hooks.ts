import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router-dom";
import { api } from "./api";
import type { Profile } from "./types";

export function useProfiles() {
  return useQuery({ queryKey: ["profiles"], queryFn: api.profiles });
}

/** Selected family profile, persisted in the URL (?profile=ID) so views are shareable/bookmarkable. */
export function useSelectedProfile(): {
  profiles: Profile[] | undefined;
  selected: Profile | undefined;
  select: (id: number) => void;
  isLoading: boolean;
  error: unknown;
} {
  const { data, isLoading, error } = useProfiles();
  const [params, setParams] = useSearchParams();
  const id = Number(params.get("profile"));
  const selected = data?.find((p) => p.id === id) ?? data?.[0];
  const select = (pid: number) => {
    const next = new URLSearchParams(params);
    next.set("profile", String(pid));
    setParams(next, { replace: true });
  };
  return { profiles: data, selected, select, isLoading, error };
}
