// Fiche d'emprunt (F7a) : prêteur, capital, taux, périodicité, durée, différé, assurance, comptes.
import { useState } from "react";
import { Select, SimpleGrid, Text, TextInput, Textarea } from "@mantine/core";
import { useForm } from "@mantine/form";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { applyApiError, FormBody } from "../../components/ApiForm";
import { MoneyInput } from "../../components/Money";
import { LOANS_KEY, type LoanItem, type LoansMeta } from "./types";

const decimal = (v: number | null | undefined) => (v == null ? "" : String(v).replace(".", ","));

export function LoanForm({ loan, meta, onDone }: { loan: LoanItem | null; meta: LoansMeta; onDone: (item?: LoanItem) => void }) {
  const [error, setError] = useState<string | null>(null);
  const form = useForm({ initialValues: {
    label: loan?.label ?? "", lender: loan?.lender ?? "", number: loan?.number ?? "",
    principal_cents: loan?.principal_cents ?? (null as number | null), rate_percent: decimal(loan?.rate_percent),
    period: loan?.period ?? "month", duration_periods: loan ? String(loan.duration_periods) : "",
    start_date: loan?.start_date ?? new Date().toISOString().slice(0, 10), first_due_date: loan?.first_due_date ?? "",
    deferral_periods: loan ? String(loan.deferral_periods) : "0", deferral_kind: loan?.deferral_kind ?? "partial",
    method: loan?.method ?? "annuity", insurance_rate_percent: decimal(loan?.insurance_rate_percent),
    insurance_cents: loan?.insurance_cents ?? (null as number | null),
    account_id: loan ? String(loan.account.id) : (meta.loan_accounts[0]?.value ?? ""),
    interest_account_id: loan?.interest_account ? String(loan.interest_account.id) : (meta.interest_accounts[0]?.value ?? ""),
    insurance_account_id: loan?.insurance_account ? String(loan.insurance_account.id) : "",
    notes: loan?.notes ?? "",
  } });
  const save = useAction((v: typeof form.values) => {
    const body = { ...v, first_due_date: v.first_due_date || null, interest_account_id: v.interest_account_id || null,
      insurance_account_id: v.insurance_account_id || null, insurance_rate_percent: v.insurance_rate_percent || null };
    return loan ? api.patch<{ item: LoanItem; notices: Notice[] }>(`/api/v1/loans/${loan.id}`, body)
      : api.post<{ item: LoanItem; notices: Notice[] }>("/api/v1/loans", body);
  }, { invalidate: [LOANS_KEY], silent: true });
  const imported = loan && loan.schedule_source !== "computed";
  return (
    <form onSubmit={form.onSubmit((v) => save.mutate(v, { onSuccess: (r) => onDone(r.item), onError: (e) => setError(applyApiError(form, e)) }))}>
      <FormBody error={error} submitLabel={loan ? "Enregistrer" : "Créer l'emprunt"} onCancel={() => onDone()} loading={save.isPending}>
        <SimpleGrid cols={{ base: 1, sm: 3 }}>
          <TextInput label="Objet" required data-autofocus placeholder="Tracteur, bâtiment…" {...form.getInputProps("label")} />
          <TextInput label="Prêteur" {...form.getInputProps("lender")} />
          <TextInput label="Numéro du prêt" {...form.getInputProps("number")} />
        </SimpleGrid>
        <SimpleGrid cols={{ base: 2, sm: 4 }}>
          <MoneyInput label="Capital emprunté" required value={form.values.principal_cents}
            onChange={(c) => form.setFieldValue("principal_cents", c)} error={form.errors.principal_cents} />
          <TextInput label="Taux annuel (%)" required inputMode="decimal" {...form.getInputProps("rate_percent")} />
          <Select label="Périodicité" data={meta.periods} allowDeselect={false} {...form.getInputProps("period")} />
          <TextInput label="Nombre d'échéances" required inputMode="numeric" description="différé compris" {...form.getInputProps("duration_periods")} />
        </SimpleGrid>
        <SimpleGrid cols={{ base: 2, sm: 4 }}>
          <TextInput label="Déblocage" type="date" required {...form.getInputProps("start_date")} />
          <TextInput label="Première échéance" type="date" description="par défaut : une période après" {...form.getInputProps("first_due_date")} />
          <TextInput label="Différé (échéances)" inputMode="numeric" {...form.getInputProps("deferral_periods")} />
          <Select label="Type de différé" data={meta.deferrals} allowDeselect={false} disabled={form.values.deferral_periods === "0" || !form.values.deferral_periods}
            {...form.getInputProps("deferral_kind")} />
        </SimpleGrid>
        <SimpleGrid cols={{ base: 1, sm: 3 }}>
          <Select label="Remboursement" data={meta.methods} allowDeselect={false} {...form.getInputProps("method")} />
          <TextInput label="Assurance : taux annuel (%)" inputMode="decimal" description="sur le capital initial" {...form.getInputProps("insurance_rate_percent")} />
          <MoneyInput label="ou montant par échéance" value={form.values.insurance_cents}
            onChange={(c) => form.setFieldValue("insurance_cents", c)} error={form.errors.insurance_cents} />
        </SimpleGrid>
        <SimpleGrid cols={{ base: 1, sm: 3 }}>
          <Select label="Compte d'emprunt" required searchable data={meta.loan_accounts} {...form.getInputProps("account_id")} />
          <Select label="Compte d'intérêts" clearable searchable data={meta.interest_accounts} {...form.getInputProps("interest_account_id")} />
          <Select label="Compte d'assurance" clearable searchable data={meta.insurance_accounts} {...form.getInputProps("insurance_account_id")} />
        </SimpleGrid>
        <Textarea label="Notes" autosize minRows={2} {...form.getInputProps("notes")} />
        {imported && <Text size="xs" c="dimmed">Tableau {loan.schedule_source_label.toLowerCase()} : il fait foi et n'est pas recalculé
          par cette modification.</Text>}
      </FormBody>
    </form>
  );
}
