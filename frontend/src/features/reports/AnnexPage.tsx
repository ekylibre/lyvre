// Annexe des comptes annuels (lot F, F6.10) : quatre sections en texte libre, pré-rédigées par l'assistant
// **à la demande seulement** (boutons « Pré-rédiger »), relues et modifiées, puis validées. Une annexe validée est
// figée et figure dans la plaquette ; la rouvrir est explicite et impossible une fois la plaquette archivée.
import { useState } from "react";
import { Alert, Badge, Button, Group, Paper, Stack, Text, Title, Typography } from "@mantine/core";
import { RichTextEditor } from "@mantine/tiptap";
import "@mantine/tiptap/styles.css";
import { useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import { CheckCircle, Lock, Sparkles } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { useCan } from "../../api/session";
import { AppLink } from "../../app/navigation";
import { confirmAction } from "../../components/ConfirmButton";
import { useUrlParams } from "../../components/FilterBar";
import { formatDateTime } from "../../lib/format";
import { ReportFrame, type ReportMeta } from "./ReportFrame";

interface Section {
  key: string; title: string; body_html: string; origin: "assistant" | "assistant_edited" | "manual" | null;
  drafted_at: string | null; updated_at: string | null; updated_by: string | null;
}
export interface AnnexItem {
  status: "draft" | "validated"; sections: Section[]; validated_at: string | null; validated_by: string | null;
  archived: boolean; assistant: boolean; plaquette_url: string;
}
interface Response { item: AnnexItem | null; meta: ReportMeta }
type Reply = { item: AnnexItem; notices: Notice[] };

function origin(s: Section) {
  if (s.origin === "assistant") return `Pré-rédigée par l'assistant le ${formatDateTime(s.drafted_at)} — à relire`;
  if (s.origin === "assistant_edited") return `Pré-rédigée par l'assistant, modifiée${s.updated_by ? ` par ${s.updated_by}` : ""} le ${formatDateTime(s.updated_at)}`;
  if (s.origin === "manual") return `Rédigée${s.updated_by ? ` par ${s.updated_by}` : ""} le ${formatDateTime(s.updated_at)}`;
  return "Vide";
}

function SectionEditor({ section, fyId, canWrite, assistant, onDirty }: {
  section: Section; fyId: number; canWrite: boolean; assistant: boolean; onDirty: (key: string, dirty: boolean) => void;
}) {
  const [html, setHtml] = useState(section.body_html);
  const dirty = html !== section.body_html;
  const editor = useEditor({
    extensions: [StarterKit.configure({ link: false, heading: { levels: [3] } })],
    content: section.body_html, editable: canWrite, immediatelyRender: true,
    onUpdate: ({ editor: e }) => {
      const next = e.isEmpty ? "" : e.getHTML();
      setHtml(next);
      onDirty(section.key, next !== section.body_html);
    },
  });
  const key = ["reports", "annex"];
  const save = useAction(() => api.put<Reply>(`/api/v1/reports/annexe/sections/${section.key}`, { fy_id: fyId, body_html: html }),
    { invalidate: [key] });
  const draft = useAction(() => api.post<Reply>("/api/v1/reports/annexe/draft", { fy_id: fyId, keys: [section.key] }),
    { invalidate: [key] });
  const redraft = () => (section.body_html || dirty) ? confirmAction({
    title: `Pré-rédiger « ${section.title} » ?`, confirmLabel: "Remplacer le texte",
    message: "Le texte actuel de la section sera remplacé par une nouvelle proposition de l'assistant.",
    onConfirm: () => draft.mutate(undefined),
  }) : draft.mutate(undefined);
  return (
    <Paper withBorder p="md">
      <Group justify="space-between" mb={4}>
        <Title order={3} size="h5">{section.title}</Title>
        {canWrite && assistant && (
          <Button size="compact-sm" variant="subtle" leftSection={<Sparkles size={14} />} loading={draft.isPending}
            onClick={redraft}>Pré-rédiger cette section</Button>
        )}
      </Group>
      <Text size="xs" c={section.origin === "assistant" ? "orange" : "dimmed"} mb="xs">{origin(section)}</Text>
      <RichTextEditor editor={editor}>
        {canWrite && (
          <RichTextEditor.Toolbar>
            <RichTextEditor.ControlsGroup><RichTextEditor.H3 /><RichTextEditor.Bold /><RichTextEditor.Italic /></RichTextEditor.ControlsGroup>
            <RichTextEditor.ControlsGroup><RichTextEditor.BulletList /><RichTextEditor.OrderedList /></RichTextEditor.ControlsGroup>
          </RichTextEditor.Toolbar>
        )}
        <RichTextEditor.Content mih={120} aria-label={section.title} />
      </RichTextEditor>
      {canWrite && (
        <Group justify="flex-end" mt="xs">
          <Button size="compact-sm" disabled={!dirty} loading={save.isPending} onClick={() => save.mutate(undefined)}>
            Enregistrer</Button>
        </Group>
      )}
    </Paper>
  );
}

export default function AnnexPage() {
  const [params, setParams] = useUrlParams({ fy_id: "" });
  const can = useCan();
  const [dirty, setDirty] = useState<Record<string, boolean>>({});
  const query = params.fy_id ? `?fy_id=${params.fy_id}` : "";
  const { data, isFetching } = useQuery({
    queryKey: ["reports", "annex", query], placeholderData: (prev) => prev,
    queryFn: () => api.get<Response>(`/api/v1/reports/annexe${query}`),
  });
  const item = data?.item;
  const fyId = data?.meta?.fiscal_year?.id ?? 0;
  const invalidate = { invalidate: [["reports", "annex"], ["reports", "plaquette"]] };
  const draftAll = useAction(() => api.post<Reply>("/api/v1/reports/annexe/draft", { fy_id: fyId }), invalidate);
  const validate = useAction(() => api.post<Reply>("/api/v1/reports/annexe/validate", { fy_id: fyId }), invalidate);
  const reopen = useAction(() => api.post<Reply>("/api/v1/reports/annexe/reopen", { fy_id: fyId }), invalidate);
  const validated = item?.status === "validated";
  const canWrite = can.write && !validated;
  const unsaved = Object.values(dirty).some(Boolean);
  const onDirty = (key: string, value: boolean) => setDirty((d) => (d[key] === value ? d : { ...d, [key]: value }));
  const hasText = item?.sections.some((s) => s.body_html) ?? false;
  return (
    <ReportFrame title="Annexe des comptes annuels" meta={data?.meta} fyId={params.fy_id}
      onFyChange={(fy_id) => { setDirty({}); setParams({ fy_id }); }} loading={isFetching || draftAll.isPending}
      actions={item && <>
        <Button variant="default" component={AppLink} href={item.plaquette_url}>Plaquette</Button>
        {canWrite && item.assistant && (
          <Button variant="default" leftSection={<Sparkles size={18} />} loading={draftAll.isPending}
            onClick={() => hasText ? confirmAction({
              title: "Pré-rédiger toute l'annexe ?", confirmLabel: "Remplacer les textes",
              message: "Le texte de chaque section sera remplacé par une proposition de l'assistant.",
              onConfirm: () => draftAll.mutate(undefined),
            }) : draftAll.mutate(undefined)}>Pré-rédiger avec l'assistant</Button>
        )}
        {canWrite && (
          <Button leftSection={<CheckCircle size={18} />} disabled={unsaved || !hasText} loading={validate.isPending}
            title={unsaved ? "Enregistrez d'abord les sections modifiées" : undefined}
            onClick={() => confirmAction({
              title: "Valider l'annexe ?", danger: false, confirmLabel: "Valider",
              message: "L'annexe est figée et figure dans la plaquette telle quelle.",
              onConfirm: () => validate.mutate(undefined),
            })}>Valider l'annexe</Button>
        )}
        {validated && can.write && !item.archived && (
          <Button variant="default" leftSection={<Lock size={18} />} loading={reopen.isPending}
            onClick={() => confirmAction({
              title: "Rouvrir l'annexe ?", confirmLabel: "Rouvrir",
              message: "L'annexe redevient un brouillon et sort de la plaquette jusqu'à sa nouvelle validation.",
              onConfirm: () => reopen.mutate(undefined),
            })}>Rouvrir l'annexe</Button>
        )}
      </>}>
      {item && (
        <Stack gap="md">
          <Group gap="sm">
            {validated ? <Badge color="green">Validée</Badge> : <Badge color="gray">Brouillon</Badge>}
            {validated && <Text size="sm" c="dimmed">
              {item.validated_by ? `par ${item.validated_by} ` : ""}le {formatDateTime(item.validated_at)}
              {item.archived ? " — plaquette archivée, annexe définitive" : ""}</Text>}
          </Group>
          {!item.assistant && !validated && (
            <Alert color="gray">L'assistant n'est pas configuré pour cette instance : rédigez les sections à la main.</Alert>
          )}
          {draftAll.isPending && <Alert color="blue">L'assistant pré-rédige l'annexe à partir des données de l'exercice…</Alert>}
          {validated ? item.sections.filter((s) => s.body_html).map((s) => (
            <Paper withBorder p="md" key={s.key}>
              <Title order={3} size="h5" mb={4}>{s.title}</Title>
              <Text size="xs" c="dimmed" mb="xs">{origin(s)}</Text>
              <Typography><div dangerouslySetInnerHTML={{ __html: s.body_html }} /></Typography>
            </Paper>
          )) : item.sections.map((s) => (
            <SectionEditor key={`${fyId}-${s.key}-${s.updated_at ?? ""}`} section={s} fyId={fyId} canWrite={canWrite}
              assistant={item.assistant} onDirty={onDirty} />
          ))}
        </Stack>
      )}
    </ReportFrame>
  );
}
