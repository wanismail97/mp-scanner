import { fieldErrors } from "@mp-scanner/api-client";
import {
  CONDITIONS,
  DURATION_PRESETS,
  INTERVAL_PRESETS,
  MALAYSIA_STATES,
  mapFieldErrors,
  NOTIFICATION_TYPES,
  type SearchFormValues,
  toPayload,
} from "@mp-scanner/api-client/search-form";
import type { SearchCreate } from "@mp-scanner/shared-types";
import { useQuery } from "@tanstack/react-query";
import { type FormEvent, type ReactNode, useState } from "react";
import { Button } from "~/components/Button";
import { Card } from "~/components/Card";
import { Chip, Field, Input } from "~/components/Field";
import { marketplacesQuery } from "~/services/api";
import { KeywordInput } from "./KeywordInput";
import { KeywordSuggestions, KeywordSyntaxHint } from "./KeywordSuggestions";

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="grid gap-4 border-b border-line px-5 py-5 last:border-b-0 md:grid-cols-[200px_1fr] md:gap-8">
      <div>
        <h2 className="text-sm font-medium text-fg">{title}</h2>
        {description && <p className="mt-1 text-xs text-muted">{description}</p>}
      </div>
      <div className="flex min-w-0 flex-col gap-4">{children}</div>
    </section>
  );
}

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
}

export function SearchForm({
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initial: SearchFormValues;
  submitLabel: string;
  onSubmit: (payload: SearchCreate) => Promise<unknown>;
  onCancel?: () => void;
}) {
  const [v, setV] = useState<SearchFormValues>(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const marketplaces = useQuery(marketplacesQuery);
  const set = <K extends keyof SearchFormValues>(key: K, value: SearchFormValues[K]) =>
    setV((prev) => ({ ...prev, [key]: value }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setErrors({});
    try {
      await onSubmit(toPayload(v));
    } catch (err) {
      const mapped = mapFieldErrors(fieldErrors(err));
      setErrors(
        Object.keys(mapped).length ? mapped : { _: err instanceof Error ? err.message : "Save failed" },
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate>
      <Card>
        {errors._ && (
          <p role="alert" className="mx-5 mt-5 rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
            {errors._}
          </p>
        )}

        <Section title="Search" description="What to look for. Type a keyword and press Enter.">
          <Field label="Search name" error={errors.name}>
            {(id, invalid) => (
              <Input
                id={id}
                aria-invalid={invalid}
                value={v.name}
                onChange={(e) => set("name", e.target.value)}
                placeholder="e.g. iPhone 15 Pro"
              />
            )}
          </Field>
          <Field
            label="Keywords"
            hint={
              <>
                A listing must contain at least one of these.
                <br />
                <KeywordSyntaxHint />
              </>
            }
            error={errors.keywords}
          >
            {(id, invalid) => (
              <KeywordInput
                id={id}
                invalid={invalid}
                value={v.keywords}
                onChange={(x) => set("keywords", x)}
                placeholder="iPhone 15 Pro, 15 Pro 256GB"
              />
            )}
          </Field>
          <KeywordSuggestions
            name={v.name}
            keywords={v.keywords}
            requiredKeywords={v.requiredKeywords}
            excludeKeywords={v.excludeKeywords}
            onChange={(x) => set("keywords", x)}
          />
          <Field
            label="Required keywords"
            hint="Optional. A listing must contain all of these."
            error={errors.requiredKeywords}
          >
            {(id, invalid) => (
              <KeywordInput
                id={id}
                invalid={invalid}
                value={v.requiredKeywords}
                onChange={(x) => set("requiredKeywords", x)}
              />
            )}
          </Field>
          <Field
            label="Excluded keywords"
            hint="Listings containing any of these are ignored."
            error={errors.excludeKeywords}
          >
            {(id, invalid) => (
              <KeywordInput
                id={id}
                tone="exclude"
                invalid={invalid}
                value={v.excludeKeywords}
                onChange={(x) => set("excludeKeywords", x)}
                placeholder="parts, broken, screen only"
              />
            )}
          </Field>
        </Section>

        <Section title="Marketplaces" description="Where to scan.">
          <fieldset className="flex flex-wrap gap-2" aria-label="Marketplaces">
            {(marketplaces.data ?? [])
              .filter((m) => m.enabled || v.marketplaces.includes(m.id))
              .map((m) => (
                <Chip
                  key={m.id}
                  selected={v.marketplaces.includes(m.id)}
                  onClick={() => set("marketplaces", toggle(v.marketplaces, m.id))}
                >
                  {m.name}
                </Chip>
              ))}
            {marketplaces.data?.length === 0 && (
              <p className="text-sm text-muted">No marketplaces available.</p>
            )}
          </fieldset>
          {errors.marketplaces && <p className="text-xs text-danger">{errors.marketplaces}</p>}
        </Section>

        <Section title="Price & condition">
          <div className="grid grid-cols-2 gap-4">
            <Field label={`Minimum price (${v.currency})`} error={errors.priceMin}>
              {(id, invalid) => (
                <Input
                  id={id}
                  aria-invalid={invalid}
                  inputMode="decimal"
                  className="num"
                  value={v.priceMin}
                  onChange={(e) => set("priceMin", e.target.value)}
                  placeholder="0"
                />
              )}
            </Field>
            <Field label={`Maximum price (${v.currency})`} error={errors.priceMax}>
              {(id, invalid) => (
                <Input
                  id={id}
                  aria-invalid={invalid}
                  inputMode="decimal"
                  className="num"
                  value={v.priceMax}
                  onChange={(e) => set("priceMax", e.target.value)}
                  placeholder="Any"
                />
              )}
            </Field>
          </div>
          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted">Product condition</span>
            <fieldset className="flex flex-wrap gap-2" aria-label="Product condition">
              {CONDITIONS.map((c) => (
                <Chip
                  key={c.value}
                  selected={v.conditions.includes(c.value)}
                  onClick={() => set("conditions", toggle(v.conditions, c.value))}
                >
                  {c.label}
                </Chip>
              ))}
            </fieldset>
            <span className="text-xs text-subtle">None selected means any condition.</span>
          </div>
        </Section>

        <Section title="Location" description="Malaysia. Pick one or more states, or leave all off.">
          <div className="flex flex-col gap-1.5">
            <div className="flex items-baseline justify-between gap-2">
              <span className="text-xs font-medium text-muted">States</span>
              {v.states.length > 0 && (
                <button
                  type="button"
                  className="text-xs text-accent hover:underline"
                  onClick={() => set("states", [])}
                >
                  Clear ({v.states.length})
                </button>
              )}
            </div>
            <fieldset className="flex flex-wrap gap-2" aria-label="States">
              <Chip selected={v.states.length === 0} onClick={() => set("states", [])}>
                Anywhere
              </Chip>
              {MALAYSIA_STATES.map((s) => (
                <Chip
                  key={s}
                  selected={v.states.includes(s)}
                  onClick={() => set("states", toggle(v.states, s))}
                >
                  {s}
                </Chip>
              ))}
            </fieldset>
            <span className="text-xs text-subtle">
              {v.states.length === 0
                ? "Anywhere searches all of Malaysia, including Sabah and Sarawak."
                : "A listing matches when it is in any selected state."}
            </span>
            {errors.states && <p className="text-xs text-danger">{errors.states}</p>}
          </div>
          {v.states.length > 0 && (
            <div className="grid grid-cols-2 gap-4">
              <Field label="Radius (km)" hint="Around each selected state." error={errors.radiusKm}>
                {(id, invalid) => (
                  <Input
                    id={id}
                    aria-invalid={invalid}
                    inputMode="numeric"
                    className="num"
                    value={v.radiusKm}
                    onChange={(e) => set("radiusKm", e.target.value)}
                    placeholder="40"
                  />
                )}
              </Field>
            </div>
          )}
        </Section>

        <Section title="Schedule" description="How often to scan and for how long.">
          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted">Scan interval</span>
            <fieldset className="flex flex-wrap gap-2" aria-label="Scan interval">
              {INTERVAL_PRESETS.map((p) => (
                <Chip
                  key={p.seconds}
                  selected={v.interval === p.seconds}
                  onClick={() => set("interval", p.seconds)}
                >
                  {p.label}
                </Chip>
              ))}
              <Chip selected={v.interval === "custom"} onClick={() => set("interval", "custom")}>
                Custom
              </Chip>
            </fieldset>
            {v.interval === "custom" && (
              <Input
                aria-label="Custom interval in minutes"
                inputMode="numeric"
                className="num mt-1 w-40"
                value={v.customIntervalMinutes}
                onChange={(e) => set("customIntervalMinutes", e.target.value)}
                placeholder="Minutes"
              />
            )}
            {errors.interval && <p className="text-xs text-danger">{errors.interval}</p>}
          </div>
          <div className="flex flex-col gap-1.5">
            <span className="text-xs font-medium text-muted">Monitoring duration</span>
            <fieldset className="flex flex-wrap gap-2" aria-label="Monitoring duration">
              {DURATION_PRESETS.map((p) => (
                <Chip
                  key={p.seconds}
                  selected={v.duration === p.seconds}
                  onClick={() => set("duration", p.seconds)}
                >
                  {p.label}
                </Chip>
              ))}
              <Chip selected={v.duration === "custom"} onClick={() => set("duration", "custom")}>
                Custom
              </Chip>
              <Chip
                selected={v.duration === "until_stopped"}
                onClick={() => set("duration", "until_stopped")}
              >
                Until stopped
              </Chip>
            </fieldset>
            {v.duration === "custom" && (
              <Input
                aria-label="Custom duration in hours"
                inputMode="numeric"
                className="num mt-1 w-40"
                value={v.customDurationHours}
                onChange={(e) => set("customDurationHours", e.target.value)}
                placeholder="Hours"
              />
            )}
            {errors.duration && <p className="text-xs text-danger">{errors.duration}</p>}
          </div>
        </Section>

        <Section title="Notifications" description="Which events create a notification.">
          <fieldset className="grid gap-2 sm:grid-cols-2" aria-label="Notification preference">
            {NOTIFICATION_TYPES.map((n) => (
              <label key={n.value} className="flex cursor-pointer items-center gap-2.5 text-sm text-fg">
                <input
                  type="checkbox"
                  className="size-4 accent-[var(--mps-accent)]"
                  checked={v.notifications.includes(n.value)}
                  onChange={() => set("notifications", toggle(v.notifications, n.value))}
                />
                {n.label}
              </label>
            ))}
          </fieldset>
        </Section>
      </Card>

      <div className="mt-4 flex justify-end gap-2">
        {onCancel && <Button onClick={onCancel}>Cancel</Button>}
        <Button type="submit" variant="primary" loading={submitting}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
