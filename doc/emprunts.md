# Emprunts

Compta › Immobilisations, emprunts et stocks › **Emprunts** (`/loans/`). Conception :
`claudedocs/design_emprunts.md` (lot F7a).

## Fiche

Objet, prêteur, numéro, capital, taux annuel nominal, périodicité (mensuelle, trimestrielle, semestrielle,
annuelle), nombre d'échéances (différé compris), date de déblocage, première échéance (par défaut une période
après), différé, mode de remboursement, assurance, comptes.

- **Différé** partiel : intérêts seuls. Différé total : intérêts capitalisés, seule l'assurance est payée.
- **Remboursement** : échéances constantes, ou amortissement constant du capital.
- **Assurance** : taux annuel sur le capital initial, ou montant par échéance (prioritaire).
- **Comptes** : emprunt (16…) obligatoire ; intérêts (66…) et assurance (61…, 62…) pour le rapprochement.

## Tableau d'amortissement

Calculé à l'enregistrement de la fiche : taux périodique proportionnel (taux annuel ÷ échéances par an),
intérêts arrondis au centime, la dernière échéance solde le capital. Les échéances tombent le même jour du
mois que la première, ou le dernier jour du mois s'il n'existe pas.

**Tableau de la banque** : il fait foi s'il diffère. Sur la fiche, « Importer le tableau de la banque » : coller
une ligne par échéance, `date ; capital ; intérêts ; assurance ; capital restant dû` (tabulations ou
points-virgules, nombres au format français ou anglais, assurance et restant dû facultatifs, en-têtes ignorés).
L'aperçu signale un capital total différent de la fiche et les restants dus qui ne suivent pas ; le restant dû
de la banque est retenu. Un tableau importé n'est plus recalculé quand la fiche change, jusqu'à « Revenir au
calcul ».

## Rapprochement

Sous la liste, pour l'exercice en cours, par compte :

- **capital restant dû** au dernier jour de l'exercice (selon les tableaux) contre le solde créditeur du
  compte d'emprunt ;
- **intérêts** des échéances de l'exercice contre le solde du compte d'intérêts. Ce compte porte aussi
  d'autres charges (découvert, intérêts courus) : l'écart est un signal.

## API

| Route | Rôle |
|---|---|
| `GET /api/v1/loans?fy_id=` | registre, listes de choix, rapprochement de l'exercice |
| `POST /api/v1/loans`, `GET`, `PATCH`, `DELETE /api/v1/loans/<id>` | fiche et tableau |
| `POST /api/v1/loans/<id>/bank-schedule` | tableau de la banque (`text`, `dry_run` pour l'aperçu) |
| `POST /api/v1/loans/<id>/computed-schedule` | retour au tableau calculé |

À venir (F7b) : échéancier pluriannuel dans les éditions et la plaquette, reprise des emprunts d'Ekylibre.
