// Ventes › Livraisons › Nouveau bon (/delivery-notes/new) et brouillon (/delivery-notes/<id>/edit) : client (adresse de
// livraison affichée), « Reprendre le dernier bon » du client, date, mode, lignes (produit, quantité, unité, prix
// facultatif). Mise en page téléphone : une carte par ligne, Entrée dans la quantité ajoute une ligne.
// « Enregistrer et valider » numérote le bon (BL-AAAA-NNNN) et produit son PDF.
import { useEffect, useRef, useState } from "react";
import { useParams } from "react-router";
import {
  ActionIcon, Alert, Autocomplete, Button, Center, Checkbox, Group, Loader, Paper, SegmentedControl, Select, SimpleGrid, Stack, Text,
  TextInput, Textarea,
} from "@mantine/core";
import { Copy, Plus, X } from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../../api/client";
import { showNotices, type Notice } from "../../api/resources";
import { PageHeader } from "../../components/PageHeader";
import { writeOnly } from "../../components/ReadOnlyPage";
import { formatDate } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import {
  DELIVERIES_KEY, EMPTY_LINE, ORDERS_KEY, formatAddress, type DeliveryFormOptions, type DeliveryLineRow, type DeliveryNoteDetail,
  type OrderRow,
} from "./types";

type Header = { entity_id: string; delivered_on: string; mode: string; carrier_name: string; customer_reference: string;
  note: string; show_prices: boolean };

function DeliveryNoteFormPage() {
  const editId = Number(useParams().note_id) || null;
  const client = useQueryClient();
  const goTo = useGoTo();
  const options = useQuery({ queryKey: [...DELIVERIES_KEY, "form-options"],
    queryFn: () => api.get<DeliveryFormOptions>("/api/v1/delivery-notes/form-options") });
  const existing = useQuery({ queryKey: [...DELIVERIES_KEY, editId], enabled: !!editId,
    queryFn: () => api.get<{ item: DeliveryNoteDetail }>(`/api/v1/delivery-notes/${editId}`) });
  const [header, setHeader] = useState<Header>({ entity_id: "", delivered_on: "", mode: "own", carrier_name: "",
    customer_reference: "", note: "", show_prices: false });
  const [rows, setRows] = useState<DeliveryLineRow[]>([EMPTY_LINE]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState<"draft" | "deliver" | null>(null);
  const quantityRefs = useRef<(HTMLInputElement | null)[]>([]);
  const focusLast = useRef(false);
  const openOrders = useQuery({ queryKey: [...ORDERS_KEY, "to-deliver", header.entity_id], enabled: !editId && !!header.entity_id,
    queryFn: () => api.get<{ items: OrderRow[] }>(`/api/v1/customer-orders/to-deliver?entity_id=${header.entity_id}`) });
  const [preparing, setPreparing] = useState<number | null>(null);
  const deliverOrder = async (orderId: number) => {  // lot L2 : bon préparé avec le reste à livrer de la commande
    setPreparing(orderId);
    try {
      const r = await api.post<{ item: { id: number }; notices: Notice[] }>(`/api/v1/customer-orders/${orderId}/prepare-delivery`);
      showNotices(r.notices);
      void client.invalidateQueries({ queryKey: DELIVERIES_KEY });
      goTo(`/delivery-notes/${r.item.id}/edit`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Erreur inattendue.");
    } finally {
      setPreparing(null);
    }
  };
  const last = useQuery({ queryKey: [...DELIVERIES_KEY, "last", header.entity_id], enabled: !editId && !!header.entity_id,
    queryFn: () => api.get<{ item: DeliveryNoteDetail | null }>(`/api/v1/delivery-notes/last?entity_id=${header.entity_id}`) });

  useEffect(() => {
    const item = existing.data?.item;
    if (item) {
      setHeader({ entity_id: String(item.client.id), delivered_on: item.delivered_on, mode: item.mode, carrier_name: item.carrier_name,
        customer_reference: item.customer_reference, note: item.note, show_prices: item.show_prices });
      setRows(item.lines.map(({ id: _id, catalog_price: _c, ...row }) => row));
    }
  }, [existing.data]);
  useEffect(() => {
    if (!editId && options.data && !header.delivered_on) setHeader((h) => ({ ...h, delivered_on: options.data.today }));
  }, [editId, options.data, header.delivered_on]);
  useEffect(() => {
    if (focusLast.current) { focusLast.current = false; quantityRefs.current[rows.length - 1]?.focus(); }
  }, [rows.length]);

  if (!options.data || (editId && !existing.data)) return <Center h={300}><Loader /></Center>;
  const o = options.data;
  const item = existing.data?.item;
  if (item && item.status !== "draft") {
    return <Alert color="paille" mt="md">Bon validé : il ne se modifie plus (annulez-le puis corrigez une copie).{" "}
      <AppLink href={`/delivery-notes/${item.id}`}>Retour au bon</AppLink></Alert>;
  }
  const set = (patch: Partial<Header>) => setHeader((h) => ({ ...h, ...patch }));
  const setRow = (index: number, patch: Partial<DeliveryLineRow>) => setRows((r) => r.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  const pick = (index: number, id: string | null) => {
    const product = o.products.find((p) => p.value === id);
    setRow(index, product ? { product_id: product.value, label: product.label, unit: product.unit, unit_price: "" }
      : { product_id: "" });
  };
  const addLine = () => { focusLast.current = true; setRows((r) => [...r, EMPTY_LINE]); };
  const address = o.clients.find((c) => c.value === header.entity_id)?.address;
  const lastNote = last.data?.item;

  const submit = async (deliver: boolean) => {
    setSaving(deliver ? "deliver" : "draft"); setError(null);
    const body = { ...header, lines: rows };
    try {
      const saved = editId
        ? await api.patch<{ item: DeliveryNoteDetail; notices: Notice[] }>(`/api/v1/delivery-notes/${editId}`, body)
        : await api.post<{ item: DeliveryNoteDetail; notices: Notice[] }>("/api/v1/delivery-notes", body);
      let notices = saved.notices;
      if (deliver) {
        try {
          notices = (await api.post<{ notices: Notice[] }>(`/api/v1/delivery-notes/${saved.item.id}/deliver`)).notices;
        } catch (e) {  // brouillon enregistré, validation refusée : on l'affiche sur la fiche
          showNotices([...saved.notices, { level: "warning", message: e instanceof Error ? e.message : "Validation impossible." }]);
          void client.invalidateQueries({ queryKey: DELIVERIES_KEY });
          goTo(`/delivery-notes/${saved.item.id}`);
          return;
        }
      }
      showNotices(notices);
      void client.invalidateQueries({ queryKey: DELIVERIES_KEY });
      goTo(`/delivery-notes/${saved.item.id}`);
    } catch (e) {
      setError(e instanceof ApiError || e instanceof Error ? e.message : "Erreur inattendue.");
    } finally {
      setSaving(null);
    }
  };

  return (
    <>
      <PageHeader title={editId ? "Bon de livraison brouillon" : "Nouveau bon de livraison"}
        description="Le prix est facultatif : à défaut, celui du catalogue est repris à la facturation."
        actions={<Button variant="default" component={AppLink} href={editId ? `/delivery-notes/${editId}` : "/delivery-notes/"}>Annuler</Button>} />
      <form onSubmit={(e) => { e.preventDefault(); void submit(true); }}>
        <Stack maw={900}>
          {error && <Alert color="brique" role="alert">{error}</Alert>}
          <Paper p="md">
            <Stack>
              <Select label="Client" required searchable data={o.clients} value={header.entity_id || null} disabled={!!item?.order}
                description={address ? `Livré à : ${formatAddress(address) || "adresse à compléter (fiche du tiers)"}` : undefined}
                onChange={(v) => set({ entity_id: v ?? "" })} />
              {!editId && (openOrders.data?.items.length ?? 0) > 0 && (
                <Alert color="ardoise" p="xs">
                  <Text size="sm" mb={4}>Commandes à livrer de ce client :</Text>
                  <Group gap="xs">{openOrders.data!.items.map((order) => (
                    <Button key={order.id} size="compact-sm" loading={preparing === order.id} onClick={() => void deliverOrder(order.id)}>
                      Livrer {order.number}{order.requested_date ? ` (souhaitée le ${formatDate(order.requested_date)})` : ""}</Button>))}</Group>
                </Alert>
              )}
              {!editId && lastNote && (
                <Group gap="xs">
                  <Button size="compact-sm" variant="light" leftSection={<Copy size={14} />}
                    onClick={() => setRows(lastNote.lines.map(({ id: _id, catalog_price: _c, order_line_id: _o, ...row }) => row))}>
                    Reprendre le dernier bon</Button>
                  <Text size="xs" c="dimmed">{lastNote.number ?? "brouillon"} du {formatDate(lastNote.delivered_on)} — {lastNote.lines.length} ligne(s)</Text>
                </Group>
              )}
              <SimpleGrid cols={{ base: 1, sm: 3 }}>
                <TextInput type="date" label="Date de livraison" required value={header.delivered_on}
                  onChange={(e) => set({ delivered_on: e.currentTarget.value })} />
                <TextInput label="Référence du client" placeholder="N° de commande" value={header.customer_reference}
                  onChange={(e) => set({ customer_reference: e.currentTarget.value })} />
                <Stack gap={4}>
                  <Text size="sm" fw={500}>Livraison</Text>
                  <SegmentedControl data={o.modes} value={header.mode} onChange={(mode) => set({ mode })} />
                </Stack>
              </SimpleGrid>
              {header.mode === "carrier" && <TextInput label="Transporteur" value={header.carrier_name}
                onChange={(e) => set({ carrier_name: e.currentTarget.value })} />}
            </Stack>
          </Paper>

          <Stack gap="xs" aria-label="Lignes du bon">
            {rows.map((row, index) => (
              <Paper key={index} p="sm" withBorder>
                <Group align="flex-start" wrap="nowrap" gap="xs">
                  <Stack gap={6} style={{ flex: 1 }}>
                    <Select aria-label={`Produit (ligne ${index + 1})`} data={o.products} value={row.product_id || null} searchable clearable
                      placeholder="Produit du catalogue" onChange={(id) => pick(index, id)} />
                    {!row.product_id && <TextInput aria-label={`Désignation (ligne ${index + 1})`} placeholder="ou désignation libre"
                      value={row.label} onChange={(e) => setRow(index, { label: e.currentTarget.value })} />}
                    <SimpleGrid cols={3} spacing="xs">
                      <TextInput aria-label={`Quantité (ligne ${index + 1})`} placeholder="Quantité" inputMode="decimal"
                        classNames={{ input: "lv-num" }} value={row.quantity} ref={(el) => { quantityRefs.current[index] = el; }}
                        onChange={(e) => setRow(index, { quantity: e.currentTarget.value })}
                        onKeyDown={(e) => { if (e.key === "Enter" && index === rows.length - 1) { e.preventDefault(); addLine(); } }} />
                      <Autocomplete aria-label={`Unité (ligne ${index + 1})`} placeholder="Unité" data={o.units} value={row.unit}
                        onChange={(unit) => setRow(index, { unit })} />
                      <TextInput aria-label={`Prix unitaire HT (ligne ${index + 1})`} inputMode="decimal" classNames={{ input: "lv-num" }}
                        placeholder={o.products.find((p) => p.value === row.product_id)?.price || "Prix HT"} value={row.unit_price}
                        onChange={(e) => setRow(index, { unit_price: e.currentTarget.value })} />
                    </SimpleGrid>
                    <TextInput aria-label={`Précision (ligne ${index + 1})`} placeholder="Lot, calibre… (facultatif)" size="xs"
                      value={row.description} onChange={(e) => setRow(index, { description: e.currentTarget.value })} />
                  </Stack>
                  <ActionIcon variant="subtle" color="red" aria-label={`Supprimer la ligne ${index + 1}`}
                    onClick={() => setRows((r) => (r.length > 1 ? r.filter((_, i) => i !== index) : [EMPTY_LINE]))}><X size={16} /></ActionIcon>
                </Group>
              </Paper>
            ))}
            <Group><Button variant="default" leftSection={<Plus size={14} />} onClick={addLine}>Ajouter une ligne</Button></Group>
          </Stack>

          <Paper p="md">
            <Stack>
              <Textarea label="Note" autosize minRows={1} value={header.note} onChange={(e) => set({ note: e.currentTarget.value })} />
              <Checkbox label="Imprimer les prix sur le bon" checked={header.show_prices}
                onChange={(e) => set({ show_prices: e.currentTarget.checked })} />
            </Stack>
          </Paper>
          <Group>
            <Button type="submit" loading={saving === "deliver"} disabled={!!saving}>Enregistrer et valider</Button>
            <Button variant="default" loading={saving === "draft"} disabled={!!saving} onClick={() => void submit(false)}>Enregistrer le brouillon</Button>
          </Group>
          <Text size="sm" c="dimmed">À la validation, le bon reçoit son numéro et son PDF ; il ne se modifie plus.</Text>
        </Stack>
      </form>
    </>
  );
}

export default writeOnly(DeliveryNoteFormPage, "Bon de livraison", { href: "/delivery-notes/", label: "Bons de livraison" });
