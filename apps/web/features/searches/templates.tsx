import { ApiError, unwrap } from "@mp-scanner/api-client";
import type { TemplateOut } from "@mp-scanner/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Button } from "~/components/Button";
import { Input, Select } from "~/components/Field";
import { Icon } from "~/components/Icon";
import { api, keys, templatesQuery } from "~/services/api";

const errorText = (err: unknown) =>
  err instanceof ApiError || err instanceof Error ? err.message : "Could not save the template";

/** Saves an existing search's criteria as a reusable template. */
export function SaveTemplateButton({ searchId, defaultName }: { searchId: string; defaultName: string }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(defaultName);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: () =>
      unwrap(
        api.POST("/api/v1/searches/{search_id}/template", {
          params: { path: { search_id: searchId } },
          body: { name: name.trim() },
        }),
      ),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: keys.templates });
      setOpen(false);
      setSaved(true);
    },
  });

  if (!open) {
    return (
      <Button
        onClick={() => {
          setOpen(true);
          setSaved(false);
          save.reset();
        }}
      >
        <Icon name={saved ? "check" : "template"} className="size-3.5" />
        {saved ? "Saved as template" : "Save as template"}
      </Button>
    );
  }
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };
  return (
    <form onSubmit={submit} className="flex items-center gap-2">
      <Input
        aria-label="Template name"
        className="h-9 w-48"
        value={name}
        autoFocus
        onChange={(e) => setName(e.target.value)}
      />
      <Button type="submit" variant="primary" loading={save.isPending} disabled={!name.trim()}>
        Save
      </Button>
      <Button variant="ghost" onClick={() => setOpen(false)}>
        Cancel
      </Button>
      {save.isError && (
        <span role="alert" className="text-xs text-danger">
          {errorText(save.error)}
        </span>
      )}
    </form>
  );
}

/** Template picker for the New Scan form. */
export function TemplatePicker({ onPick }: { onPick: (template: TemplateOut | null) => void }) {
  const templates = useQuery(templatesQuery);
  if (!templates.data?.length) return null;
  return (
    <div className="mb-4 flex items-center gap-3">
      <label htmlFor="template-picker" className="text-xs font-medium text-muted">
        Start from template
      </label>
      <Select
        id="template-picker"
        className="w-64"
        defaultValue=""
        onChange={(e) => {
          onPick(templates.data?.find((x) => x.id === e.target.value) ?? null);
        }}
      >
        <option value="">Blank form</option>
        {templates.data.map((t) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </Select>
    </div>
  );
}

/** Template list with delete, for Settings. */
export function TemplateList() {
  const queryClient = useQueryClient();
  const templates = useQuery(templatesQuery);
  const remove = useMutation({
    mutationFn: (id: string) =>
      unwrap(api.DELETE("/api/v1/templates/{template_id}", { params: { path: { template_id: id } } })),
    onSettled: () => queryClient.invalidateQueries({ queryKey: keys.templates }),
  });
  if (!templates.data) return null;
  if (templates.data.length === 0) {
    return (
      <p className="px-4 py-4 text-sm text-muted">
        No templates yet. Open a search profile and choose “Save as template”.
      </p>
    );
  }
  return (
    <ul className="divide-y divide-line/60">
      {templates.data.map((t) => (
        <li key={t.id} className="flex items-center justify-between gap-4 px-4 py-2.5 text-sm">
          <div className="min-w-0">
            <p className="truncate text-fg">{t.name}</p>
            <p className="truncate text-xs text-muted">{(t.criteria.keywords ?? []).join(", ")}</p>
          </div>
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Delete template ${t.name}`}
            loading={remove.isPending && remove.variables === t.id}
            onClick={() => remove.mutate(t.id)}
          >
            <Icon name="trash" className="size-3.5" />
          </Button>
        </li>
      ))}
    </ul>
  );
}
