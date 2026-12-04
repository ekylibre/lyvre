// Compta › Emprunts (F7a) : registre, création d'une fiche, rapprochement de l'exercice (capital restant dû
// contre le solde du compte d'emprunt, intérêts des échéances contre le compte d'intérêts).
import { useState } from "react";
import { Alert, Anchor, Button, Paper, Table, Text, Title } from "@mantine/core";
import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";
import { Can } from "../../components/Can";
import { DataGrid, type GridColumn } from "../../components/DataGrid";
import { FormModal } from "../../components/FormModal";
import { MoneyText } from "../../components/Money";
import { PageHeader } from "../../components/PageHeader";
import { formatDate } from "../../lib/format";
import { AppLink, useGoTo } from "../../app/navigation";
import { CalculatorLink } from "../tools/CalculatorLink";
import { LoanForm } from "./LoanForm";
import { LOANS_KEY, type LoanItem, type LoansMeta, type Reconciliation, type ReconciliationRow } from "./types";

const rate = (v: number) => `${v.toLocaleString("fr-FR", { maximumFractionDigits: 4 })} %`;

const COLUMNS: GridColumn<LoanItem>[] = [
  { accessor: "label", title: "Emprunt", hideable: false, render: (l) => <Anchor component={AppLink} href={`/loans/${l.id}`} size="sm">{l.label}</Anchor> },
  { accessor: "lender", title: "Prêteur", render: (l) => <Text size="sm">{l.lender ?? ""}{l.number ? ` · ${l.number}` : ""}</Text> },
  { accessor: "account", title: "Compte", render: (l) => <span className="lv-num">{l.account.code}</span> },
  { accessor: "principal_cents", title: "Capital", textAlign: "right", render: (l) => <MoneyText cents={l.principal_cents} /> },
  { accessor: "rate_percent", title: "Taux", textAlign: "right", render: (l) => <span className="lv-num">{rate(l.rate_percent)}</span> },
  { accessor: "duration_periods", title: "Durée", render: (l) => <Text size="sm">{l.duration_periods} échéances · {l.period_label.toLowerCase()}</Text> },
  { accessor: "end_date", title: "Fin", render: (l) => <span className="lv-num">{formatDate(l.end_date ?? "")}</span> },
  { accessor: "next_due", title: "Prochaine échéance", textAlign: "right", render: (l) => l.next_due
    ? <Text size="sm"><span className="lv-num">{formatDate(l.next_due.date)}</span> · <MoneyText cents={l.next_due.total_cents} /></Text> : null },
  { accessor: "remaining_cents", title: "Restant dû", textAlign: "right", render: (l) => <MoneyText cents={l.remaining_cents} /> },
];

function ReconciliationTable({ title, rows, note }: { title: string; rows: ReconciliationRow[]; note: string }) {
  if (!rows.length) return null;
  return (
    <>
      <Text fw={600} size="sm" mt="sm">{title}</Text>
      <Table>
        <Table.Thead><Table.Tr><Table.Th>Compte</Table.Th><Table.Th>Emprunts</Table.Th><Table.Th ta="right">Tableaux</Table.Th>
          <Table.Th ta="right">Comptabilité</Table.Th><Table.Th ta="right">Écart</Table.Th></Table.Tr></Table.Thead>
        <Table.Tbody>{rows.map((r) => (
          <Table.Tr key={r.account.id}>
            <Table.Td><span className="lv-num">{r.account.code}</span> {r.account.label}</Table.Td>
            <Table.Td>{r.loans.join(", ")}</Table.Td>
            <Table.Td ta="right"><MoneyText cents={r.schedule_cents} /></Table.Td>
            <Table.Td ta="right"><MoneyText cents={r.ledger_cents} /></Table.Td>
            <Table.Td ta="right" c={r.gap_cents ? "red" : undefined}>{r.gap_cents ? <MoneyText cents={r.gap_cents} /> : "—"}</Table.Td>
          </Table.Tr>))}</Table.Tbody>
      </Table>
      <Text size="xs" c="dimmed">{note}</Text>
    </>
  );
}

export default function LoansPage() {
  const { data, isFetching } = useQuery({ queryKey: [...LOANS_KEY, "list"],
    queryFn: () => api.get<{ items: LoanItem[]; meta: LoansMeta; reconciliation: Reconciliation | null }>("/api/v1/loans") });
  const [creating, setCreating] = useState(false);
  const goTo = useGoTo();
  const rec = data?.reconciliation;
  const gaps = rec ? [...rec.capital, ...rec.interest].filter((r) => r.gap_cents).length : 0;
  return (
    <>
      <PageHeader title="Emprunts" description="Registre des emprunts : tableau d'amortissement calculé ou importé de la banque, rapproché de la comptabilité."
        actions={<><CalculatorLink code="emprunt" label="Simuler un emprunt" />
          <Can><Button onClick={() => setCreating(true)} disabled={!data?.meta.loan_accounts.length}>Nouvel emprunt</Button></Can></>} />
      {data && !data.meta.loan_accounts.length && <Alert color="paille" variant="light" mb="sm">Aucun compte d'emprunt (16…) dans le plan comptable :
        créez-en un avant la première fiche.</Alert>}
      <DataGrid id="loans" records={data?.items} columns={COLUMNS} fetching={isFetching} emptyText="Aucun emprunt." />
      {rec && (
        <Paper p="md" mt="md">
          <Title order={3} size="h4">Rapprochement {rec.fiscal_year.label}</Title>
          <Text size="sm" c={gaps ? "red" : "dimmed"}>{gaps ? `${gaps} écart${gaps > 1 ? "s" : ""} entre les tableaux et la comptabilité.`
            : "Les tableaux concordent avec la comptabilité."}</Text>
          <ReconciliationTable title={`Capital restant dû au ${formatDate(rec.fiscal_year.end_date)}`} rows={rec.capital}
            note="Un écart vient souvent d'une échéance non passée en écriture ou d'un déblocage en plusieurs fois." />
          <ReconciliationTable title="Intérêts des échéances de l'exercice" rows={rec.interest}
            note="Le compte d'intérêts peut porter d'autres charges (découvert, intérêts courus) : l'écart est un signal, pas une erreur." />
        </Paper>)}
      <FormModal opened={creating} onClose={() => setCreating(false)} title="Nouvel emprunt" size="xl">
        {creating && data?.meta && <LoanForm loan={null} meta={data.meta} onDone={(item) => { setCreating(false); if (item) goTo(`/loans/${item.id}`); }} />}
      </FormModal>
    </>
  );
}
