import { createFileRoute, redirect, useNavigate } from "@tanstack/react-router";
import { z } from "zod";
import { LoginForm } from "~/features/auth/LoginForm";
import { meQuery } from "~/services/api";

export const Route = createFileRoute("/login")({
  validateSearch: z.object({ redirect: z.string().optional() }),
  beforeLoad: async ({ context, search }) => {
    const me = await context.queryClient.fetchQuery(meQuery).catch(() => null);
    if (me) throw redirect({ to: search.redirect ?? "/" });
  },
  component: LoginPage,
});

function LoginPage() {
  const search = Route.useSearch();
  const navigate = useNavigate();
  return (
    <main className="flex min-h-dvh items-center justify-center px-4">
      <div className="w-full max-w-sm animate-in">
        <div className="mb-8 flex items-center gap-2.5">
          <Logo />
          <span className="text-base font-semibold tracking-tight">MP Scanner</span>
        </div>
        <h1 className="text-lg font-semibold tracking-tight">Sign in</h1>
        <p className="mt-1 mb-6 text-sm text-muted">Marketplace monitoring dashboard</p>
        <LoginForm onSuccess={() => navigate({ to: search.redirect ?? "/" })} />
      </div>
    </main>
  );
}

export function Logo() {
  return (
    <div className="grid size-7 place-items-center rounded-md bg-accent text-accent-fg">
      <svg
        viewBox="0 0 24 24"
        className="size-4"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.25"
        strokeLinecap="round"
        aria-hidden="true"
      >
        <path d="M4 12h3l2-5 3 10 2-5h6" />
      </svg>
    </div>
  );
}
