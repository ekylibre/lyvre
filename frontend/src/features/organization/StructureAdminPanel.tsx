// Configuration › Structure, pour l'administrateur de la structure : passage de la comptabilité simplifiée à la partie
// double (plans asso et agri, irréversible ici) et téléchargement d'une sauvegarde .zip de la structure (base et pièces
// jointes). La restauration reste à l'administrateur global (Administration › Instances).
import { Button, Fieldset, Group, Stack, Text } from "@mantine/core";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { SESSION_KEY, useBookkeeping, useCan, useCurrentSession } from "../../api/session";
import { confirmAction } from "../../components/ConfirmButton";

const SIMPLE_CHARTS = ["asso", "agri"];

function doubleEntryMessage(farm: boolean): string {
  return "Ce changement est irréversible depuis Lyvre : seul l'administrateur du serveur peut revenir en arrière. "
    + "Les opérations déjà saisies sont des écritures en partie double : rien n'est ressaisi. Écritures, plan comptable, "
    + "lettrage, états complets, assistant de clôture et FEC deviennent disponibles ; Catégories, Opérations et Bilan "
    + "simplifiés disparaissent du menu. La première clôture reprend les soldes cumulés et les résultats antérieurs en "
    + "report à nouveau."
    + (farm ? " Au micro-BA, le régime ne change pas (bénéfice forfaitaire, exercice civil)." : "");
}

export function StructureAdminPanel({ backupAvailable }: { backupAvailable: boolean }) {
  const can = useCan();
  const chart = useCurrentSession().instance?.chart ?? "asso";
  const bookkeeping = useBookkeeping();
  const switchMode = useAction(() => api.post<{ bookkeeping: string; notices: Notice[] }>("/api/v1/organization/double-entry"),
    { invalidate: [SESSION_KEY] });
  if (!can.instanceAdmin) return null;
  const canSwitch = bookkeeping === "simple" && SIMPLE_CHARTS.includes(chart);
  return (
    <Fieldset legend="Tenue et données">
      <Stack>
        {canSwitch && (
          <Stack gap={4}>
            <Text size="sm">Comptabilité tenue en recettes et dépenses (simplifiée).</Text>
            <Group>
              <Button variant="default" loading={switchMode.isPending} onClick={() => confirmAction({
                title: "Passer en partie double ?", confirmLabel: "Passer en partie double", danger: false,
                message: doubleEntryMessage(chart === "agri"), onConfirm: () => switchMode.mutate(undefined),
              })}>Passer en partie double</Button>
            </Group>
          </Stack>
        )}
        <Stack gap={4}>
          <Text size="sm">
            Sauvegarde complète de la structure : archive .zip de la base et des pièces jointes, à conserver en lieu sûr
            (elle contient aussi les accès aux services connectés). La restauration se demande à l'administrateur du serveur.
          </Text>
          <Group>
            {backupAvailable
              ? <Button variant="default" component="a" href="/api/v1/organization/backup" download>Télécharger une sauvegarde</Button>
              : <Text size="sm" c="dimmed">Sauvegarde non disponible sur ce serveur : demandez-la à son administrateur.</Text>}
          </Group>
        </Stack>
      </Stack>
    </Fieldset>
  );
}
