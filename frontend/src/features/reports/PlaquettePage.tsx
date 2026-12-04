// Plaquette des comptes annuels (lot E, F6) : un seul PDF (couverture, sommaire paginé, identification, états,
// pages optionnelles), `GET /api/v1/reports/plaquette.pdf`. Après la clôture définitive, l'administrateur
// l'archive (`POST /api/v1/reports/plaquette/archive`) : le fichier est figé, empreinte SHA-256 enregistrée.
import { useState } from "react";
import { Alert, Badge, Button, Checkbox, Group, List, Paper, Stack, Text, Title } from "@mantine/core";
import { Archive, Download } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { AppLink } from "../../app/navigation";
import { useUrlParams } from "../../components/FilterBar";
import { ReportFrame, type ReportMeta } from "./ReportFrame";

interface PlaquetteItem {
  final: boolean; archived: boolean; mention: string | null; sha256: string | null; archived_at: string | null;
  options: string[]; statements: string[]; optional: { value: string; label: string }[]; pdf_url: string;
  can_archive: boolean; annex_status: "draft" | "validated"; annex_url: string;
}
interface Response { item: PlaquetteItem | null; meta: ReportMeta }

export default function PlaquettePage() {
  const [params, setParams] = useUrlParams({ fy_id: "" });
  const [options, setOptions] = useState<string[]>([]);
  const [withoutAnnex, setWithoutAnnex] = useState(false);
  const query = params.fy_id ? `?fy_id=${params.fy_id}` : "";
  const key = ["reports", "plaquette", query];
  const { data, isFetching } = useQuery({
    queryKey: key, placeholderData: (prev) => prev,
    queryFn: () => api.get<Response>(`/api/v1/reports/plaquette${query}`),
  });
  const item = data?.item;
  const fyId = data?.meta?.fiscal_year?.id;
  const archive = useAction(() => api.post<{ notices: Notice[] }>("/api/v1/reports/plaquette/archive",
    { fy_id: fyId, options: options.join(","), without_annex: withoutAnnex }), { invalidate: [["reports", "plaquette"]] });
  const href = item && (item.archived || !options.length ? item.pdf_url
    : `${item.pdf_url}&options=${encodeURIComponent(options.join(","))}`);
  return (
    <ReportFrame title="Plaquette des comptes annuels" meta={data?.meta} fyId={params.fy_id}
      onFyChange={(fy_id) => setParams({ fy_id })} loading={isFetching}
      actions={item && href && (
        <Button component="a" href={href} download leftSection={<Download size={18} />}>Télécharger la plaquette</Button>
      )}>
      {item && (
        <Stack gap="md">
          <Group gap="sm">
            {item.archived ? <Badge color="green">Archivée</Badge>
              : <Badge color={item.mention === "Provisoire" ? "red" : "orange"}>{item.mention}</Badge>}
            {item.archived && <Text size="sm" c="dimmed">le {new Date(item.archived_at ?? "").toLocaleString("fr-FR")}
              — empreinte <code>{item.sha256?.slice(0, 16)}…</code></Text>}
          </Group>
          <Paper withBorder p="md">
            <Title order={3} size="h5" mb="xs">Contenu</Title>
            <List size="sm">
              <List.Item>Couverture, sommaire, identification</List.Item>
              {item.statements.map((s) => <List.Item key={s}>{s}</List.Item>)}
            </List>
            <Text size="xs" c="dimmed" mt="xs">États en euros sans centimes ; pied « Page x / y » sur toute la plaquette.</Text>
          </Paper>
          <Paper withBorder p="md">
            <Group justify="space-between">
              <Group gap="sm">
                <Title order={3} size="h5">Annexe</Title>
                {item.annex_status === "validated" ? <Badge color="green">Validée</Badge> : <Badge color="gray">Brouillon</Badge>}
              </Group>
              <Button size="compact-sm" variant="default" component={AppLink} href={item.annex_url}>
                {item.annex_status === "validated" ? "Voir l'annexe" : "Rédiger l'annexe"}</Button>
            </Group>
            {item.annex_status !== "validated" && <Text size="sm" c="dimmed" mt="xs">
              Seule une annexe validée figure dans la plaquette.</Text>}
          </Paper>
          {item.archived ? (
            item.options.length > 0 && <Text size="sm">Pages optionnelles archivées :{" "}
              {item.optional.filter((o) => item.options.includes(o.value)).map((o) => o.label).join(", ")}</Text>
          ) : (
            <Paper withBorder p="md">
              <Checkbox.Group label="Pages optionnelles" value={options} onChange={setOptions}>
                <Group mt="xs">{item.optional.map((o) => <Checkbox key={o.value} value={o.value} label={o.label} />)}</Group>
              </Checkbox.Group>
            </Paper>
          )}
          {!item.final && !item.archived && (
            <Alert color="gray">La plaquette s'archive après la clôture définitive de l'exercice.</Alert>
          )}
          {item.can_archive && (
            <Paper withBorder p="md">
              <Title order={3} size="h5" mb="xs">Archiver la plaquette</Title>
              <Text size="sm" mb="sm">Le PDF est figé avec les pages optionnelles cochées ; il ne sera plus régénéré.</Text>
              {item.annex_status !== "validated" && (
                <Checkbox label="Archiver sans annexe (l'annexe n'est pas validée)" checked={withoutAnnex}
                  onChange={(e) => setWithoutAnnex(e.currentTarget.checked)} mb="sm" />
              )}
              <Button leftSection={<Archive size={18} />} loading={archive.isPending}
                disabled={item.annex_status !== "validated" && !withoutAnnex}
                onClick={() => archive.mutate(undefined)}>Archiver</Button>
            </Paper>
          )}
        </Stack>
      )}
    </ReportFrame>
  );
}
