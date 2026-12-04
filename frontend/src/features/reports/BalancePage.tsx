// Compta › Balance : mouvements et soldes par compte, sous-totaux par classe et par compte à 3 chiffres,
// total général et contrôle (lot A, claudedocs/design_editions_balance.md). Lignes, ordre et totaux
// calculés par le serveur (app/services/balance.py), les mêmes que les exports.
import { Alert, Checkbox, Group, Text, Tooltip } from "@mantine/core";
import { usePreferences } from "../../api/session";
import { useList } from "../../api/resources";
import { DataGrid, formatSort, parseSort, type GridColumn } from "../../components/DataGrid";
import { useUrlParams } from "../../components/FilterBar";
import { MoneyText } from "../../components/Money";
import { formatEuros } from "../../lib/format";
import { ReportFrame, type ReportMeta } from "./ReportFrame";

type Kind = "account" | "group" | "class" | "total";

interface Line {
  kind: Kind; key: string; code: string; label: string; account_id: number | null;
  debit_cents: number; credit_cents: number; balance_debit_cents: number; balance_credit_cents: number;
}

interface Totals {
  debit_cents: number; credit_cents: number; balance_debit_cents: number; balance_credit_cents: number;
  balanced: boolean; gaps: { movements: number; balances: number };
}

interface BalanceMeta extends ReportMeta { sort: string; subtotals_applied: string[] }

interface BalanceResponse { items: unknown[]; lines: Line[]; totals: Totals; meta: BalanceMeta }

const SUBTOTALS = [{ value: "class", label: "par classe" }, { value: "group", label: "par compte à 3 chiffres" }];
const DEFAULT_SUBTOTALS = "class,group";
const NONE = "none"; // aucun sous-total : valeur explicite (une valeur vide reviendrait au défaut)

const ROW_CLASS: Record<Kind, string | undefined> = {
  account: undefined, group: "lv-row-subtotal", class: "lv-row-class", total: "lv-row-total",
};

const money = (key: keyof Line, title: string, hideEmpty = false): GridColumn<Line> => ({
  accessor: key, title, textAlign: "right", sortable: true,
  render: (r) => (hideEmpty && r.kind === "account" && !r[key] ? null : <MoneyText cents={r[key] as number} />),
});

const COLUMNS: GridColumn<Line>[] = [
  { accessor: "code", title: "Compte", sortable: true, hideable: false,
    render: (r) => (r.kind === "account" ? <span className="lv-num">{r.code}</span> : null) },
  { accessor: "label", title: "Libellé", sortable: true },
  money("debit_cents", "Débit"), money("credit_cents", "Crédit"),
  money("balance_debit_cents", "Solde débiteur", true), money("balance_credit_cents", "Solde créditeur", true),
];

function parseSubtotals(value: string): string[] {
  return value === NONE ? [] : value.split(",").filter((v) => SUBTOTALS.some((s) => s.value === v));
}

export default function BalancePage() {
  const [preferences, updatePreferences] = usePreferences();
  const remembered = (preferences.reports as { balance?: { subtotals?: string } } | undefined)?.balance?.subtotals;
  const [params, setParams] = useUrlParams({ fy_id: "", sort: "code", subtotals: remembered ?? DEFAULT_SUBTOTALS });
  const chosen = parseSubtotals(params.subtotals);
  const query = new URLSearchParams({ sort: params.sort, subtotals: chosen.join(",") });
  if (params.fy_id) query.set("fy_id", params.fy_id);
  const { data, isFetching } = useList<Line, BalanceMeta>(["reports", "balance"], `/api/v1/reports/balance?${query}`);
  const body = data as unknown as BalanceResponse | undefined;
  const totals = body?.totals;
  const byCode = (parseSort(params.sort)?.column ?? "code") === "code";

  const toggle = (value: string, checked: boolean) => {
    const next = SUBTOTALS.map((s) => s.value).filter((v) => (v === value ? checked : chosen.includes(v)));
    const encoded = next.length ? next.join(",") : NONE;
    setParams({ subtotals: encoded });
    updatePreferences({ reports: { balance: { subtotals: encoded } } });
  };

  return (
    <ReportFrame title="Balance" meta={body?.meta} fyId={params.fy_id} onFyChange={(fy_id) => setParams({ fy_id })}
      loading={isFetching}
      exports={[{ edition: "balance", params: { sort: params.sort, subtotals: chosen.join(",") } }]}>
      {totals && !totals.balanced && (
        <Alert color="orange" mb="sm" title="Balance déséquilibrée">
          Écart de {formatEuros(totals.gaps.movements)} entre le total débit et le total crédit
          {totals.gaps.balances !== totals.gaps.movements
            && `, de ${formatEuros(totals.gaps.balances)} entre les soldes débiteurs et créditeurs`}.
        </Alert>
      )}
      <DataGrid id="balance" records={body?.lines ?? []} columns={COLUMNS} fetching={isFetching} idAccessor="key"
        sort={parseSort(params.sort)} onSortChange={(s) => setParams({ sort: formatSort(s) })}
        rowClassName={(r) => ROW_CLASS[r.kind]} emptyText="Aucun mouvement sur l'exercice."
        toolbar={
          <Group gap="md">
            <Text size="sm">Sous-totaux :</Text>
            {SUBTOTALS.map((s) => (
              <Tooltip key={s.value} label="Disponibles avec le tri sur la colonne Compte" disabled={byCode}>
                <span>
                  <Checkbox size="xs" label={s.label} checked={byCode && chosen.includes(s.value)} disabled={!byCode}
                    onChange={(e) => toggle(s.value, e.currentTarget.checked)} />
                </span>
              </Tooltip>
            ))}
          </Group>
        } />
    </ReportFrame>
  );
}
