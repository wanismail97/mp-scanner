import { ApiError } from "@mp-scanner/api-client";
import { createFileRoute, Link, Outlet, redirect } from "@tanstack/react-router";
import { cn } from "~/components/cn";
import { Icon, type IconName } from "~/components/Icon";
import { useLogout } from "~/features/auth/useLogout";
import { CompareBar, CompareProvider } from "~/features/listings/compare";
import { meQuery } from "~/services/api";
import { Logo } from "./login";

/** Authenticated area. Redirects to /login when the session is missing or expired. */
export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context, location }) => {
    try {
      const user = await context.queryClient.ensureQueryData(meQuery);
      return { user };
    } catch (err) {
      if (err instanceof ApiError && err.isUnauthorized) {
        throw redirect({ to: "/login", search: { redirect: location.href } });
      }
      throw err;
    }
  },
  component: AppLayout,
});

const NAV: { to: string; label: string; icon: IconName; exact?: boolean }[] = [
  { to: "/", label: "Overview", icon: "overview", exact: true },
  { to: "/searches", label: "Search Profiles", icon: "search" },
  { to: "/discover", label: "Discover", icon: "discover" },
  { to: "/watchlist", label: "Watchlist", icon: "watch" },
  { to: "/history", label: "Scan History", icon: "history" },
  { to: "/marketplaces", label: "Marketplaces", icon: "store" },
  { to: "/connectors", label: "Connectors", icon: "plug" },
  { to: "/settings", label: "Settings", icon: "settings" },
];

function NavLinks({ compact = false }: { compact?: boolean }) {
  return (
    <>
      {NAV.map((item) => (
        <Link
          key={item.to}
          to={item.to}
          activeOptions={{ exact: item.exact ?? false }}
          className={cn(
            "flex items-center gap-2.5 rounded-md text-sm transition-colors duration-150",
            compact ? "shrink-0 px-2.5 py-1.5" : "px-2.5 py-1.5",
            "text-muted hover:bg-raised hover:text-fg",
            "data-[status=active]:bg-raised data-[status=active]:text-fg",
          )}
        >
          <Icon name={item.icon} className="size-4" />
          <span>{item.label}</span>
        </Link>
      ))}
    </>
  );
}

function AppLayout() {
  const { user } = Route.useRouteContext();
  const logout = useLogout();
  return (
    <CompareProvider>
      <div className="min-h-dvh lg:grid lg:grid-cols-[232px_1fr]">
        <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-surface/60 px-3 py-4 lg:flex">
          <div className="mb-6 flex items-center gap-2.5 px-2">
            <Logo />
            <span className="font-semibold tracking-tight">MP Scanner</span>
          </div>
          <nav className="flex flex-col gap-0.5" aria-label="Main">
            <NavLinks />
          </nav>
          <div className="mt-auto border-t border-line px-2 pt-3">
            <p className="truncate text-xs text-muted" title={user.email}>
              {user.display_name ?? user.email}
            </p>
            <button
              type="button"
              onClick={() => logout.mutate()}
              className="mt-2 flex items-center gap-2 text-xs text-subtle transition-colors hover:text-fg"
            >
              <Icon name="logout" className="size-3.5" /> Sign out
            </button>
          </div>
        </aside>

        <div className="sticky top-0 z-10 border-b border-line bg-bg/90 backdrop-blur lg:hidden">
          <div className="flex items-center gap-2.5 px-4 pt-3">
            <Logo />
            <span className="font-semibold tracking-tight">MP Scanner</span>
          </div>
          <nav className="flex gap-1 overflow-x-auto px-3 py-2" aria-label="Main">
            <NavLinks compact />
          </nav>
        </div>

        <main className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
        <CompareBar />
      </div>
    </CompareProvider>
  );
}
