import { formatDateTime } from "@mp-scanner/api-client/format";
import type { ThemeName } from "@mp-scanner/ui-tokens";
import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Button } from "~/components/Button";
import { Card, CardHeader } from "~/components/Card";
import { Chip } from "~/components/Field";
import { Icon } from "~/components/Icon";
import { PageHeader } from "~/components/PageHeader";
import { useLogout } from "~/features/auth/useLogout";
import { TemplateList } from "~/features/searches/templates";
import { ConnectorSessionSettings } from "~/features/settings/ConnectorSessionSettings";
import { TelegramSettings } from "~/features/settings/TelegramSettings";
import { getTheme, setTheme } from "~/services/theme";

export const Route = createFileRoute("/_app/settings")({ component: SettingsPage });

function SettingsPage() {
  const { user } = Route.useRouteContext();
  const logout = useLogout();
  const [theme, setThemeState] = useState<ThemeName>("dark");
  useEffect(() => setThemeState(getTheme()), []);
  const choose = (t: ThemeName) => {
    setTheme(t);
    setThemeState(t);
  };

  return (
    <div className="max-w-2xl">
      <PageHeader title="Settings" />
      <Card>
        <CardHeader title="Appearance" />
        <fieldset className="flex gap-2 p-4" aria-label="Theme">
          <Chip selected={theme === "dark"} onClick={() => choose("dark")}>
            <span className="flex items-center gap-1.5">
              <Icon name="moon" className="size-3.5" /> Dark
            </span>
          </Chip>
          <Chip selected={theme === "light"} onClick={() => choose("light")}>
            <span className="flex items-center gap-1.5">
              <Icon name="sun" className="size-3.5" /> Light
            </span>
          </Chip>
        </fieldset>
      </Card>
      <Card className="mt-4">
        <CardHeader title="Telegram" description="Receive alerts from your Telegram bot." />
        <TelegramSettings />
      </Card>
      <Card className="mt-4">
        <CardHeader
          title="Connector sessions"
          description="Login cookies for connectors such as Facebook. Add accounts on the Connectors page."
        />
        <ConnectorSessionSettings />
      </Card>
      <Card className="mt-4">
        <CardHeader title="Search templates" description="Reuse search criteria in New Scan." />
        <TemplateList />
      </Card>
      <Card className="mt-4">
        <CardHeader title="Account" />
        <dl className="divide-y divide-line/60 text-sm">
          {[
            ["Email", user.email],
            ["Name", user.display_name ?? "—"],
            ["Last sign-in", formatDateTime(user.last_login_at)],
          ].map(([k, v]) => (
            <div key={k} className="flex justify-between px-4 py-2.5">
              <dt className="text-muted">{k}</dt>
              <dd className="text-fg num">{v}</dd>
            </div>
          ))}
        </dl>
        <div className="border-t border-line px-4 py-3">
          <Button variant="danger" size="sm" loading={logout.isPending} onClick={() => logout.mutate()}>
            <Icon name="logout" className="size-3.5" /> Sign out
          </Button>
        </div>
      </Card>
    </div>
  );
}
