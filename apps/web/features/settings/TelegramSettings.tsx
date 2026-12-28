import { fieldErrors, unwrap } from "@mp-scanner/api-client";
import type { TelegramSettingsOut } from "@mp-scanner/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useEffect, useState } from "react";
import { Button } from "~/components/Button";
import { Field, Input } from "~/components/Field";
import { Icon } from "~/components/Icon";
import { Skeleton } from "~/components/Spinner";
import { api, keys, telegramQuery } from "~/services/api";

const message = (err: unknown) => (err instanceof Error ? err.message : "Request failed");

function TelegramForm({ current }: { current: TelegramSettingsOut }) {
  const queryClient = useQueryClient();
  const [chatId, setChatId] = useState(current.chat_id ?? "");
  const [enabled, setEnabled] = useState(current.enabled);
  useEffect(() => {
    setChatId(current.chat_id ?? "");
    setEnabled(current.enabled);
  }, [current]);

  const save = useMutation({
    mutationFn: () =>
      unwrap(
        api.PUT("/api/v1/settings/telegram", {
          body: { enabled, chat_id: chatId.trim() || null },
        }),
      ),
    onSuccess: (data) => queryClient.setQueryData(keys.telegram, data),
  });
  const test = useMutation({
    mutationFn: () => unwrap(api.POST("/api/v1/settings/telegram/test")),
  });
  const dirty = chatId.trim() !== (current.chat_id ?? "") || enabled !== current.enabled;
  const chatError = save.isError ? fieldErrors(save.error).chat_id : undefined;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    test.reset();
    save.mutate();
  };

  return (
    <form onSubmit={submit} className="flex flex-col gap-4 p-4" noValidate>
      <Field
        label="Chat ID"
        hint="Send /start to your bot, then use your numeric chat ID (or @channel for a channel)."
        error={chatError}
      >
        {(id, invalid) => (
          <Input
            id={id}
            aria-invalid={invalid}
            className="num w-64"
            value={chatId}
            onChange={(e) => setChatId(e.target.value)}
            placeholder="123456789"
          />
        )}
      </Field>
      <label className="flex cursor-pointer items-center gap-2.5 text-sm text-fg">
        <input
          type="checkbox"
          className="size-4 accent-[var(--mps-accent)]"
          checked={enabled}
          onChange={(e) => setEnabled(e.target.checked)}
        />
        Send alerts to Telegram
      </label>
      {save.isError && !chatError && (
        <p role="alert" className="text-xs text-danger">
          {message(save.error)}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Button type="submit" variant="primary" size="sm" loading={save.isPending} disabled={!dirty}>
          Save
        </Button>
        <Button
          size="sm"
          loading={test.isPending}
          disabled={!current.chat_id || dirty}
          onClick={() => test.mutate()}
        >
          <Icon name="send" className="size-3.5" /> Send test
        </Button>
        {test.isSuccess && (
          <span role="status" className="flex items-center gap-1 text-xs text-success">
            <Icon name="check" className="size-3.5" /> Test message sent
          </span>
        )}
        {test.isError && (
          <span role="alert" className="text-xs text-danger">
            {message(test.error)}
          </span>
        )}
        {dirty && current.chat_id && <span className="text-xs text-subtle">Save before testing.</span>}
      </div>
    </form>
  );
}

/** Telegram delivery settings (Phase 5). The bot token is set on the server. */
export function TelegramSettings() {
  const q = useQuery(telegramQuery);
  if (!q.data) {
    return q.isError ? (
      <p className="p-4 text-sm text-danger">{message(q.error)}</p>
    ) : (
      <div className="p-4">
        <Skeleton className="h-24" />
      </div>
    );
  }
  if (!q.data.available) {
    return (
      <p className="p-4 text-sm text-muted">
        Telegram is not set up on the server. Set <code className="font-mono">MPS_TELEGRAM_BOT_TOKEN</code> to
        enable it.
      </p>
    );
  }
  return <TelegramForm current={q.data} />;
}
