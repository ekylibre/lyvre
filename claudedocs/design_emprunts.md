# Registre des emprunts et échéancier (F7) — conception

Besoins : `claudedocs/besoins_editions_comptables_exports.md` § F7. Deux PR :

- **F7a** : fiches d'emprunt, tableau d'amortissement calculé ou importé de la banque, rapprochement avec la
  comptabilité (ce document, §§ 1 à 5).
- **F7b** : édition « Échéancier pluriannuel », dans la plaquette ; reprise des emprunts d'Ekylibre (§ 6).

## 1. Données

`loans` : une fiche par emprunt.

| Champ | Sens |
|---|---|
| `label` | objet (« Tracteur JD 6120 ») |
| `lender`, `number` | prêteur (texte libre), numéro du prêt |
| `principal_cents` | capital emprunté |
| `rate_percent` | taux annuel nominal, `Numeric(7, 4)` |
| `period` | `month`, `quarter`, `semester`, `year` |
| `duration_periods` | nombre d'échéances, différé compris |
| `start_date` | date du déblocage |
| `first_due_date` | première échéance ; par défaut, déblocage + une période |
| `deferral_periods`, `deferral_kind` | différé : `partial` (intérêts seuls) ou `total` (intérêts capitalisés) |
| `method` | `annuity` (échéances constantes) ou `linear` (amortissement constant du capital) |
| `insurance_rate_percent` ou `insurance_cents` | assurance : taux annuel sur le capital initial, ou montant par échéance |
| `account_id` | compte d'emprunt (16x), obligatoire |
| `interest_account_id`, `insurance_account_id` | comptes de charges (661x, 616x), pour le rapprochement |
| `schedule_source` | `computed`, `bank` (tableau importé), `ekylibre` (repris) |

`loan_installments` : le tableau, stocké. Position, date d'échéance, capital, intérêts, assurance, capital
restant dû après l'échéance. Le tableau calculé est régénéré à chaque modification de la fiche. Importé ou
repris, il fait foi et n'est plus recalculé, jusqu'au retour explicite au calcul.

## 2. Calcul (`app/services/loans.py`)

- Taux périodique `r = taux / 100 / échéances par an` (taux proportionnel, usage bancaire français).
- Différé partiel : les échéances du différé ne paient que les intérêts. Différé total : les intérêts
  s'ajoutent au capital, l'échéance ne paie que l'assurance.
- Échéance constante : `A = C × r / (1 − (1 + r)^−n)` sur les `n` échéances après le différé (`C / n` à taux
  nul). Intérêts arrondis au centime ; la dernière échéance solde le capital.
- Amortissement constant : capital `C / n` (la dernière échéance prend l'arrondi), intérêts sur le restant dû.
- Assurance : montant par échéance s'il est saisi, sinon `capital initial × taux / échéances par an`.
- Dates : même jour du mois que la première échéance, ramené au dernier jour du mois s'il n'existe pas.

## 3. Tableau de la banque

Texte collé depuis le tableur ou le PDF de la banque : une ligne par échéance,
`date ; capital ; intérêts ; assurance ; capital restant dû`. Séparateurs `;` ou tabulation ; nombres au
format français ou anglais ; dates `JJ/MM/AAAA` ou ISO. L'assurance et le restant dû sont facultatifs : sans
restant dû, Lyvre le calcule. Les lignes d'en-tête et les lignes vides sont ignorées. Un capital total
différent du capital de la fiche est signalé, sans bloquer.

## 4. Rapprochement (F7.3)

Pour un exercice, par compte :

- **capital restant dû** au dernier jour : restant après la dernière échéance de l'exercice (le capital entier
  si aucune échéance n'est encore passée, rien si l'emprunt n'est pas encore débloqué), comparé au solde
  créditeur du compte d'emprunt ;
- **intérêts** des échéances de l'exercice, comparés au solde débiteur du compte d'intérêts. Le compte 661 sert
  aussi à d'autres intérêts (découvert) : l'écart est un signal, pas une erreur.

Les écarts sont signalés sur la liste des emprunts.

## 5. Écrans

- `/loans/` : liste (capital, taux, durée, restant dû aujourd'hui, prochaine échéance) et rapprochement de
  l'exercice. Menu Compta › « Immobilisations, emprunts et stocks ».
- `/loans/<id>` : fiche, tableau d'amortissement avec ses totaux, import du tableau de la banque.

## 6. F7b

- Édition `echeancier` : annuités de l'exercice et des cinq suivants par emprunt, moyen et long terme séparés du
  court terme (durée initiale d'un an au plus), totaux capital, intérêts et assurance. Elle entre dans la
  plaquette, après la simulation des amortissements.
- Reprise d'Ekylibre : `loans` et `loan_repayments` deviennent des fiches au tableau `ekylibre` (étape
  `importer.step_loans`, comptes des emprunts ajoutés au plan de reprise).
