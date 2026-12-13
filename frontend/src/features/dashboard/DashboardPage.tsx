// Tableau de bord paramétrable (claudedocs/design_tableau_de_bord_parametrable.md § 8) : le serveur renvoie le tableau
// de l'utilisateur (ou celui par défaut) ; chaque cellule charge ses propres données (lot TB1). Lot TB2 : « Modifier »
// ouvre un brouillon local (ajouter, retirer, déplacer, taille, réglages) ; « Enregistrer » l'envoie, « Annuler »
// l'abandonne, « Revenir au tableau par défaut » efface le tableau enregistré.
import { useContext, useEffect, useState } from "react";
import { Navigate, UNSAFE_DataRouterContext, useBlocker } from "react-router";
import { Alert, Anchor, Button, Center, Group, Loader, Modal, Paper, Select, Text } from "@mantine/core";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, RotateCcw } from "lucide-react";
import { api } from "../../api/client";
import { useCan, useCurrentSession } from "../../api/session";
import { useUrlParams } from "../../components/FilterBar";
import { PageHeader } from "../../components/PageHeader";
import { confirmAction } from "../../components/ConfirmButton";
import { AppLink } from "../../app/navigation";
import { DashboardGrid } from "./cells/registry";
import type { DashboardLayout, LayoutCell } from "./cells/types";
import { AddCellDrawer } from "./edit/AddCellDrawer";
import { EditBoard } from "./edit/EditBoard";
import { MAX_CELLS, addCell, usedKey } from "./edit/draft";

export const LAYOUT_KEY = ["dashboard-layout"] as const;

type Saved = { layout: DashboardLayout["layout"]; is_default: boolean };

export default function DashboardPage() {
  // Livreur (lot L4) : pas de tableau de bord, accueil sur les bons de livraison.
  return useCan().deliveryOnly ? <Navigate to="/delivery-notes/" replace /> : <DashboardContent />;
}

/** Quitter la page avec un brouillon modifié : confirmation (navigation dans l'application et fermeture de l'onglet). */
function LeaveGuard({ when }: { when: boolean }) {
  const blocker = useBlocker(when);
  useEffect(() => {
    if (!when) return undefined;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [when]);
  return (
    <Modal opened={blocker.state === "blocked"} onClose={() => blocker.reset?.()} title="Quitter sans enregistrer ?">
      <Text size="sm" mb="md">Les changements du tableau de bord seront perdus.</Text>
      <Group justify="flex-end">
        <Button variant="default" onClick={() => blocker.reset?.()}>Rester</Button>
        <Button color="red" onClick={() => blocker.proceed?.()}>Quitter sans enregistrer</Button>
      </Group>
    </Modal>
  );
}

function DashboardContent() {
  const [params, setParams] = useUrlParams({ fy_id: "" });
  const client = useQueryClient();
  const seen = useCurrentSession().preferences.changelog_seen as string | undefined;
  const dataRouter = !!useContext(UNSAFE_DataRouterContext);   // useBlocker n'existe que sous un routeur de données
  const { data, isPending } = useQuery({
    queryKey: [...LAYOUT_KEY, params.fy_id], placeholderData: (prev) => prev,
    queryFn: () => api.get<DashboardLayout>(`/api/v1/dashboard/layout${params.fy_id ? `?fy_id=${params.fy_id}` : ""}`),
  });
  const [draft, setDraft] = useState<LayoutCell[] | null>(null);
  const [dirty, setDirty] = useState(false);
  const [adding, setAdding] = useState(false);

  const finish = (body: Saved) => {
    client.setQueriesData<DashboardLayout>({ queryKey: LAYOUT_KEY },
      (old) => old ? { ...old, layout: body.layout, is_default: body.is_default } : old);
    setDraft(null);
    setDirty(false);
  };
  const save = useMutation({
    mutationFn: (cells: LayoutCell[]) => api.put<Saved>("/api/v1/dashboard/layout", { layout: { version: 1, cells } }),
    onSuccess: finish,
  });
  const reset = useMutation({
    mutationFn: () => api.delete<Saved>("/api/v1/dashboard/layout"),
    onSuccess: finish,
  });
  const change = (cells: LayoutCell[]) => { setDraft(cells); setDirty(true); };
  const cancel = () => { setDraft(null); setDirty(false); };

  const fy = data?.meta.fiscal_year;
  const actions = (
    <Group gap="sm" wrap="nowrap">
      <Select aria-label="Exercice" data={data?.meta.fiscal_years ?? []} value={params.fy_id || (fy ? String(fy.id) : null)}
        w={180} allowDeselect={false} onChange={(v) => setParams({ fy_id: v ?? "" })} />
      {fy && data && draft === null && (
        <Button variant="default" leftSection={<Pencil size={16} aria-hidden />} onClick={() => setDraft(data.layout.cells)}>
          Modifier
        </Button>
      )}
    </Group>
  );

  let body;
  if (isPending || !data) body = <Center h={300}><Loader /></Center>;
  else if (!fy) {
    body = <Alert color="paille">Aucun exercice : <Anchor component={AppLink} href="/fiscal-years/new">créer un exercice</Anchor> pour commencer.</Alert>;
  } else if (draft === null) body = <DashboardGrid cells={data.layout.cells} fyId={fy.id} />;
  else {
    const full = draft.length >= MAX_CELLS;
    body = (
      <>
        <Text size="sm" c="dimmed" mb="sm">
          Déplacez les cellules par la poignée ou les flèches, choisissez leur taille, retirez-les ou ajoutez-en d'autres.
          Rien n'est gardé avant « Enregistrer ».
        </Text>
        {draft.length === 0 && <Alert color="gray" mb="sm">Tableau vide : ajoutez une cellule.</Alert>}
        <EditBoard cells={draft} catalog={data.catalog} fyId={fy.id} onChange={change} />
        <Paper className="lv-edit-bar" withBorder shadow="sm" p="sm" mt="md" role="toolbar" aria-label="Modification du tableau de bord">
          <Group justify="space-between" gap="sm">
            <Group gap="sm">
              <Button leftSection={<Plus size={16} aria-hidden />} variant="light" onClick={() => setAdding(true)} disabled={full}>
                Ajouter une cellule
              </Button>
              <Button variant="subtle" color="gray" leftSection={<RotateCcw size={16} aria-hidden />} loading={reset.isPending}
                onClick={() => confirmAction({
                  title: "Revenir au tableau par défaut ?", confirmLabel: "Revenir au tableau par défaut",
                  message: "Votre tableau est remplacé par celui que Lyvre propose pour votre structure.",
                  onConfirm: () => reset.mutate(),
                })}>
                Revenir au tableau par défaut
              </Button>
            </Group>
            <Group gap="sm">
              <Button variant="default" onClick={cancel}>Annuler</Button>
              <Button loading={save.isPending} onClick={() => save.mutate(draft)}>Enregistrer</Button>
            </Group>
          </Group>
        </Paper>
        <AddCellDrawer opened={adding} catalog={data.catalog} seen={seen} used={new Set(draft.map(usedKey))} full={full}
          onClose={() => setAdding(false)} onAdd={(entry, settings) => { change(addCell(draft, entry, settings)); setAdding(false); }} />
      </>
    );
  }
  return (
    <>
      <PageHeader title="Tableau de bord" description={fy ? `Exercice ${fy.label}` : undefined} actions={actions} />
      {body}
      {dataRouter && <LeaveGuard when={draft !== null && dirty} />}
    </>
  );
}
