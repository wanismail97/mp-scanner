/**
 * Deep links (scheme `mpscanner://`) map one-to-one to app routes:
 *   mpscanner://listings/<id>  -> /listings/<id>
 *   mpscanner://scans/<id>     -> /scans/<id>
 *   mpscanner://alerts         -> /alerts
 * The backend puts the link in the push payload as `data.url`.
 */
const KNOWN = /^\/(listings\/[\w-]+|scans\/[\w-]+|alerts|discover|scans|watchlist|settings)?$/;

export function pathFromUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  const match = /^mpscanner:\/\/\/?(.*)$/i.exec(url.trim());
  if (!match) return null;
  const path = `/${(match[1] ?? "").split(/[?#]/)[0]?.replace(/\/+$/, "") ?? ""}`;
  return KNOWN.test(path) ? path : null;
}

interface ResponseLike {
  notification: {
    request: {
      content: { data?: Record<string, unknown> | null };
      trigger?: unknown;
    };
  };
}

/** FCM data can surface in `content.data` or under the trigger's `remoteMessage`. */
export function pushData(response: ResponseLike): Record<string, string> {
  const { content, trigger } = response.notification.request;
  const remote = (trigger as { remoteMessage?: { data?: Record<string, unknown> } } | null | undefined)
    ?.remoteMessage?.data;
  const merged = { ...(remote ?? {}), ...(content.data ?? {}) };
  return Object.fromEntries(
    Object.entries(merged)
      .filter(([, v]) => typeof v === "string")
      .map(([k, v]) => [k, v as string]),
  );
}
