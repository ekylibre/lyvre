// « Défaire le rapprochement » hors de l'espace de rapprochement (fiche d'écriture, transactions d'un
// compte) : POST /reconciliations/delete, après confirmation. L'écriture est conservée ; la transaction
// redevient à rapprocher.
import type { QueryKey } from "@tanstack/react-query";
import { api } from "../../api/client";
import { useAction, type Notice } from "../../api/resources";
import { confirmAction } from "../ConfirmButton";

export const UNRECONCILE_LABEL = "Défaire le rapprochement";

export function useUnreconcile(invalidate: QueryKey[]) {
  return useAction((ids: number[]) => api.post<{ notices: Notice[] }>("/api/v1/reconciliations/delete",
    { bank_transaction_ids: ids }), { invalidate });
}

/** Demande confirmation, puis défait le rapprochement des transactions `ids`. */
export function confirmUnreconcile(ids: number[], onConfirm: (ids: number[]) => void, what = "la transaction") {
  confirmAction({
    title: `${UNRECONCILE_LABEL} ?`,
    message: `L'écriture est conservée ; ${what} redevient à rapprocher. Vous pourrez ensuite modifier, supprimer ou contrepasser l'écriture.`,
    confirmLabel: "Défaire", onConfirm: () => onConfirm(ids),
  });
}
