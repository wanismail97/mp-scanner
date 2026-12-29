/** New Scan / edit form (blueprint 11.4). Field mapping and presets are shared with the web. */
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
import { type ReactNode, useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, Switch, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Button, Card, Chip, Field, Input, Text } from "@/components/ui";
import { useMarketplaces } from "@/hooks/queries";
import { useTheme } from "@/hooks/useTheme";
import { KeywordInput } from "./KeywordInput";
import { KEYWORD_SYNTAX_TEXT, KeywordSuggestions } from "./KeywordSuggestions";

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((x) => x !== item) : [...list, item];
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card style={{ padding: 16, gap: 16 }}>
      <Text variant="heading">{title}</Text>
      {children}
    </Card>
  );
}

function ChipRow({ children, scroll }: { children: ReactNode; scroll?: boolean }) {
  if (scroll) {
    return (
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        {children}
      </ScrollView>
    );
  }
  return <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>{children}</View>;
}

export function SearchForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial: SearchFormValues;
  submitLabel: string;
  onSubmit: (payload: SearchCreate) => Promise<unknown>;
}) {
  const { c } = useTheme();
  const insets = useSafeAreaInsets();
  const marketplaces = useMarketplaces();
  const [v, setV] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const set = <K extends keyof SearchFormValues>(key: K, value: SearchFormValues[K]) =>
    setV((prev) => ({ ...prev, [key]: value }));

  async function submit() {
    setSaving(true);
    setErrors({});
    try {
      await onSubmit(toPayload(v));
    } catch (err) {
      const mapped = mapFieldErrors(fieldErrors(err));
      setErrors(
        Object.keys(mapped).length ? mapped : { _: err instanceof Error ? err.message : "Save failed" },
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView
        contentContainerStyle={{ padding: 16, gap: 12, paddingBottom: 32 + insets.bottom }}
        keyboardShouldPersistTaps="handled"
      >
        {errors._ ? (
          <Text tone="danger" accessibilityRole="alert">
            {errors._}
          </Text>
        ) : null}

        <Section title="Search">
          <Field label="Search name" error={errors.name}>
            <Input
              accessibilityLabel="Search name"
              value={v.name}
              invalid={!!errors.name}
              placeholder="e.g. iPhone 15 Pro"
              onChangeText={(t) => set("name", t)}
            />
          </Field>
          <Field
            label="Keywords"
            hint={`A listing must contain at least one.\nAdvanced: ${KEYWORD_SYNTAX_TEXT}`}
            error={errors.keywords}
          >
            <KeywordInput
              accessibilityLabel="Keywords"
              value={v.keywords}
              invalid={!!errors.keywords}
              placeholder="Type and press enter"
              onChange={(x) => set("keywords", x)}
            />
          </Field>
          <KeywordSuggestions
            name={v.name}
            keywords={v.keywords}
            requiredKeywords={v.requiredKeywords}
            excludeKeywords={v.excludeKeywords}
            onChange={(x) => set("keywords", x)}
          />
          <Field
            label="Excluded keywords"
            hint="Listings with any of these are ignored."
            error={errors.excludeKeywords}
          >
            <KeywordInput
              accessibilityLabel="Excluded keywords"
              tone="exclude"
              value={v.excludeKeywords}
              placeholder="parts, broken"
              onChange={(x) => set("excludeKeywords", x)}
            />
          </Field>
        </Section>

        <Section title="Marketplaces">
          <ChipRow>
            {(marketplaces.data ?? [])
              .filter((m) => m.enabled || v.marketplaces.includes(m.id))
              .map((m) => (
                <Chip
                  key={m.id}
                  label={m.name}
                  selected={v.marketplaces.includes(m.id)}
                  onPress={() => set("marketplaces", toggle(v.marketplaces, m.id))}
                />
              ))}
          </ChipRow>
          {errors.marketplaces ? (
            <Text variant="subtle" tone="danger">
              {errors.marketplaces}
            </Text>
          ) : null}
        </Section>

        <Section title="Price & condition">
          <View style={{ flexDirection: "row", gap: 12 }}>
            <View style={{ flex: 1 }}>
              <Field label={`Min (${v.currency})`} error={errors.priceMin}>
                <Input
                  accessibilityLabel="Minimum price"
                  keyboardType="decimal-pad"
                  value={v.priceMin}
                  invalid={!!errors.priceMin}
                  placeholder="0"
                  onChangeText={(t) => set("priceMin", t)}
                  style={{ fontVariant: ["tabular-nums"] }}
                />
              </Field>
            </View>
            <View style={{ flex: 1 }}>
              <Field label={`Max (${v.currency})`} error={errors.priceMax}>
                <Input
                  accessibilityLabel="Maximum price"
                  keyboardType="decimal-pad"
                  value={v.priceMax}
                  invalid={!!errors.priceMax}
                  placeholder="Any"
                  onChangeText={(t) => set("priceMax", t)}
                  style={{ fontVariant: ["tabular-nums"] }}
                />
              </Field>
            </View>
          </View>
          <Field label="Product condition" hint="None selected means any condition.">
            <ChipRow>
              {CONDITIONS.map((x) => (
                <Chip
                  key={x.value}
                  label={x.label}
                  selected={v.conditions.includes(x.value)}
                  onPress={() => set("conditions", toggle(v.conditions, x.value))}
                />
              ))}
            </ChipRow>
          </Field>
        </Section>

        <Section title="Location">
          <Field
            label={v.states.length ? `States (${v.states.length})` : "States"}
            hint={
              v.states.length
                ? "A listing matches when it is in any selected state."
                : "Anywhere searches all of Malaysia, including Sabah and Sarawak."
            }
            error={errors.states}
          >
            <ChipRow>
              <Chip label="Anywhere" selected={v.states.length === 0} onPress={() => set("states", [])} />
              {MALAYSIA_STATES.map((s) => (
                <Chip
                  key={s}
                  label={s}
                  selected={v.states.includes(s)}
                  onPress={() => set("states", toggle(v.states, s))}
                />
              ))}
            </ChipRow>
          </Field>
          {v.states.length > 0 ? (
            <Field label="Radius (km)" hint="Around each selected state." error={errors.radiusKm}>
              <Input
                accessibilityLabel="Radius in kilometres"
                keyboardType="number-pad"
                value={v.radiusKm}
                invalid={!!errors.radiusKm}
                placeholder="40"
                onChangeText={(t) => set("radiusKm", t)}
              />
            </Field>
          ) : null}
        </Section>

        <Section title="Schedule">
          <Field label="Scan interval" error={errors.interval}>
            <ChipRow>
              {INTERVAL_PRESETS.map((p) => (
                <Chip
                  key={p.seconds}
                  label={p.label}
                  selected={v.interval === p.seconds}
                  onPress={() => set("interval", p.seconds)}
                />
              ))}
              <Chip
                label="Custom"
                selected={v.interval === "custom"}
                onPress={() => set("interval", "custom")}
              />
            </ChipRow>
          </Field>
          {v.interval === "custom" ? (
            <Input
              accessibilityLabel="Custom interval in minutes"
              keyboardType="number-pad"
              placeholder="Minutes"
              value={v.customIntervalMinutes}
              onChangeText={(t) => set("customIntervalMinutes", t)}
            />
          ) : null}
          <Field label="Monitoring duration" error={errors.duration}>
            <ChipRow>
              {DURATION_PRESETS.map((p) => (
                <Chip
                  key={p.seconds}
                  label={p.label}
                  selected={v.duration === p.seconds}
                  onPress={() => set("duration", p.seconds)}
                />
              ))}
              <Chip
                label="Custom"
                selected={v.duration === "custom"}
                onPress={() => set("duration", "custom")}
              />
              <Chip
                label="Until stopped"
                selected={v.duration === "until_stopped"}
                onPress={() => set("duration", "until_stopped")}
              />
            </ChipRow>
          </Field>
          {v.duration === "custom" ? (
            <Input
              accessibilityLabel="Custom duration in hours"
              keyboardType="number-pad"
              placeholder="Hours"
              value={v.customDurationHours}
              onChangeText={(t) => set("customDurationHours", t)}
            />
          ) : null}
        </Section>

        <Section title="Notifications">
          {NOTIFICATION_TYPES.map((n) => (
            <View
              key={n.value}
              style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}
            >
              <Text>{n.label}</Text>
              <Switch
                accessibilityLabel={n.label}
                value={v.notifications.includes(n.value)}
                onValueChange={() => set("notifications", toggle(v.notifications, n.value))}
                trackColor={{ true: c.accent, false: c.border }}
                thumbColor="#FFFFFF"
              />
            </View>
          ))}
        </Section>

        <Button title={submitLabel} variant="primary" loading={saving} onPress={submit} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
