/** Search templates (Phase 5): save from a scan, start a new scan from one, delete in Settings. */
import type { TemplateOut } from "@mp-scanner/shared-types";
import { useState } from "react";
import { Pressable, ScrollView, View } from "react-native";
import { Button, Chip, Input, Text } from "@/components/ui";
import { useDeleteTemplate, useSaveTemplate, useTemplates } from "@/hooks/queries";

export function SaveTemplate({ searchId, defaultName }: { searchId: string; defaultName: string }) {
  const save = useSaveTemplate();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(defaultName);
  if (!open) {
    return (
      <Button
        title={save.isSuccess ? "Saved as template" : "Save as template"}
        compact
        onPress={() => {
          save.reset();
          setOpen(true);
        }}
      />
    );
  }
  return (
    <View style={{ gap: 8 }}>
      <Input accessibilityLabel="Template name" value={name} onChangeText={setName} autoFocus />
      <View style={{ flexDirection: "row", gap: 8 }}>
        <Button
          title="Save"
          variant="primary"
          compact
          loading={save.isPending}
          disabled={!name.trim()}
          onPress={() => save.mutate({ searchId, name: name.trim() }, { onSuccess: () => setOpen(false) })}
        />
        <Button title="Cancel" variant="ghost" compact onPress={() => setOpen(false)} />
      </View>
      {save.isError ? (
        <Text variant="subtle" tone="danger" accessibilityRole="alert">
          {save.error instanceof Error ? save.error.message : "Could not save the template"}
        </Text>
      ) : null}
    </View>
  );
}

export function TemplatePicker({
  selected,
  onPick,
}: {
  selected: string | null;
  onPick: (template: TemplateOut | null) => void;
}) {
  const templates = useTemplates();
  if (!templates.data?.length) return null;
  return (
    <View style={{ gap: 6, paddingHorizontal: 16, paddingTop: 12 }}>
      <Text variant="label">Start from template</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>
        <Chip label="Blank" selected={selected === null} onPress={() => onPick(null)} />
        {templates.data.map((t) => (
          <Chip key={t.id} label={t.name} selected={selected === t.id} onPress={() => onPick(t)} />
        ))}
      </ScrollView>
    </View>
  );
}

export function TemplateList() {
  const templates = useTemplates();
  const remove = useDeleteTemplate();
  if (!templates.data) return null;
  if (templates.data.length === 0) {
    return <Text variant="muted">No templates yet. Open a scan and choose “Save as template”.</Text>;
  }
  return (
    <View style={{ gap: 10 }}>
      {templates.data.map((t) => (
        <View key={t.id} style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text numberOfLines={1}>{t.name}</Text>
            <Text variant="subtle" numberOfLines={1}>
              {(t.criteria.keywords ?? []).join(", ")}
            </Text>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={`Delete template ${t.name}`}
            hitSlop={8}
            onPress={() => remove.mutate(t.id)}
          >
            <Text tone="danger" variant="subtle">
              Delete
            </Text>
          </Pressable>
        </View>
      ))}
    </View>
  );
}
