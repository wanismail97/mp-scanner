import { MAX_COMPARE, MIN_COMPARE, toggleCompare } from "@mp-scanner/api-client/insights";
import { Link, useRouterState } from "@tanstack/react-router";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { buttonClass } from "~/components/Button";
import { cn } from "~/components/cn";
import { Icon } from "~/components/Icon";

const STORAGE_KEY = "mps-compare";

interface CompareState {
  ids: string[];
  toggle: (id: string) => void;
  clear: () => void;
}

const CompareContext = createContext<CompareState>({ ids: [], toggle: () => {}, clear: () => {} });

/** Listings picked for comparison; kept for the browser tab so a page change does not lose them. */
export function CompareProvider({ children }: { children: ReactNode }) {
  const [ids, setIds] = useState<string[]>([]);
  useEffect(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "[]");
      if (Array.isArray(saved)) setIds(saved.filter((x) => typeof x === "string").slice(-MAX_COMPARE));
    } catch {
      // Ignore a corrupt value; start empty.
    }
  }, []);
  const save = useCallback((next: string[]) => {
    setIds(next);
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Storage can be unavailable (private mode); the selection still works for this page.
    }
  }, []);
  const value = useMemo(
    () => ({ ids, toggle: (id: string) => save(toggleCompare(ids, id)), clear: () => save([]) }),
    [ids, save],
  );
  return <CompareContext.Provider value={value}>{children}</CompareContext.Provider>;
}

export const useCompare = () => useContext(CompareContext);

export function CompareToggle({ listingId }: { listingId: string }) {
  const { ids, toggle } = useCompare();
  const active = ids.includes(listingId);
  const label = active ? "Remove from comparison" : "Add to comparison";
  return (
    <button
      type="button"
      aria-pressed={active}
      aria-label={label}
      title={label}
      onClick={(e) => {
        e.preventDefault();
        e.stopPropagation();
        toggle(listingId);
      }}
      className={cn(
        "rounded-md p-1.5 transition-colors duration-150",
        active ? "text-accent" : "text-subtle hover:bg-raised hover:text-fg",
      )}
    >
      <Icon name="compare" className="size-4" />
    </button>
  );
}

/** Floating bar shown while listings are picked. */
export function CompareBar() {
  const { ids, clear } = useCompare();
  const onComparePage = useRouterState({ select: (s) => s.location.pathname === "/compare" });
  if (ids.length === 0 || onComparePage) return null;
  const ready = ids.length >= MIN_COMPARE;
  return (
    <>
      {/* Spacer so the fixed bar never hides the end of the page. */}
      <div className="h-20" aria-hidden="true" />
      <div className="fixed inset-x-0 bottom-4 z-10 flex justify-center px-4">
        <div className="flex items-center gap-3 rounded-lg border border-line bg-raised px-4 py-2.5 shadow animate-in">
          <span className="text-sm text-fg num">
            {ids.length} of {MAX_COMPARE} selected
          </span>
          {!ready && <span className="text-xs text-muted">Pick at least {MIN_COMPARE}</span>}
          <button type="button" onClick={clear} className="text-xs text-muted hover:text-fg">
            Clear
          </button>
          {ready && (
            <Link to="/compare" search={{ ids: ids.join(",") }} className={buttonClass("primary", "sm")}>
              <Icon name="compare" className="size-3.5" /> Compare
            </Link>
          )}
        </div>
      </div>
    </>
  );
}
