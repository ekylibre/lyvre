# Conception : Balance — tri des comptes et totaux (lot A)

Besoins : [besoins_editions_comptables_exports.md](besoins_editions_comptables_exports.md), § F3 (tri et totaux),
lot A du § 7. Statut : **conception**, à valider avant l'implémentation.

## 1. Existant relevé

| Élément | Où | Constat |
|---|---|---|
| Calcul | `app/services/ledger.py` `trial_balance(fy_id)` | Comptes mouvementés de l'exercice, triés par `Account.code` (SQL). Pour chaque compte : débit, crédit, solde débiteur ou créditeur (un seul des deux est non nul). |
| API | `app/api/reports.py` `GET /reports/balance?fy_id=` | Renvoie `items` (un objet par compte) et `meta`. Lu par `BalancePage` et par le test `tests/api/test_compta.py`. |
| Écran | `frontend/src/features/reports/BalancePage.tsx` | `DataGrid` en tri **local**. Le total débit et crédit est affiché dans la barre d'outils seulement, sans total des soldes. |
| Tri | `frontend/src/lib/format.ts` `compareValues` | `Intl.Collator("fr", { numeric: true })` : les chiffres sont comparés comme des **nombres**, donc `703` passe avant `40109`. Même défaut sur la colonne Code du plan comptable (`AccountsPage.tsx`). |
| Tableau | `frontend/src/components/DataGrid.tsx` | Tri local ou contrôlé (`sort` et `onSortChange`). Pas de style par ligne. |
| Libellés | Comptes d'en-tête (`Account.is_header`) chargés avec le plan | Classes `1` à `7` (et `8` pour les associations), regroupements à 3 chiffres (`401` « Fournisseurs »…) présents en base pour les quatre référentiels. |

## 2. Principes

1. **Le serveur calcule les lignes de la balance**, y compris les sous-totaux, le total et l'ordre d'affichage.
   L'écran affiche ces lignes. Les exports du lot B réutiliseront la **même fonction** : l'écran et les fichiers
   ne peuvent pas diverger (F2.3, NF2).
2. **Le tri devient contrôlé** : la colonne et le sens sont dans l'URL (`sort=code`, `sort=-debit_cents`…) et
   envoyés à l'API. Le volume est faible (quelques centaines de comptes) et chaque tri déclenche un appel.
3. **L'ordre des comptes est l'ordre du plan** : comparaison des codes caractère par caractère, sans ordre
   numérique. En Python, c'est la comparaison native des chaînes.
4. **L'API reste compatible** : `items` garde sa forme actuelle ; les nouvelles données arrivent à côté.

## 3. Service — `app/services/balance.py` (nouveau)

```python
SORTS = ("code", "label", "debit_cents", "credit_cents", "balance_debit_cents", "balance_credit_cents")
SUBTOTALS = ("class", "group")          # classe (1 chiffre), regroupement (3 chiffres)

@dataclass(frozen=True)
class Sums:
    debit_cents: int = 0
    credit_cents: int = 0
    balance_debit_cents: int = 0
    balance_credit_cents: int = 0
    def __add__(self, other: "Sums") -> "Sums": ...

@dataclass(frozen=True)
class Line:
    kind: str            # "account" | "group" | "class" | "total"
    key: str             # "a:<account_id>" | "g:401" | "c:4" | "total" (unique, sert d'identifiant de ligne)
    code: str            # code du compte, du regroupement ou de la classe ; "" pour le total
    label: str
    sums: Sums
    account_id: int | None = None

@dataclass(frozen=True)
class Balance:
    accounts: list[Line]          # comptes seuls, ordre du plan (forme de `items`)
    lines: list[Line]             # lignes affichées : comptes, sous-totaux, total, dans l'ordre demandé
    total: Sums
    balanced: bool                # débit = crédit et solde débiteur = solde créditeur
    gaps: dict[str, int]          # {"movements": débit − crédit, "balances": SD − SC}, en centimes

def build(fy_id: int, sort: str = "code", descending: bool = False,
          subtotals: frozenset[str] = frozenset()) -> Balance: ...

def parse_sort(value: str | None) -> tuple[str, bool]: ...        # "-debit_cents" → ("debit_cents", True)
def parse_subtotals(value: str | None) -> frozenset[str]: ...     # "class,group" → {"class", "group"}
```

Règles de `build` :

- **Source** : `ledger.trial_balance(fy_id)`, sans le modifier. Les comptes sont triés à nouveau en Python, par
  `account.code`, pour ne pas dépendre de la collation de la base.
- **Tri** :
  - `code` et `label` : comparaison de chaînes. Pour le libellé, la comparaison ignore la casse et les accents
    (`unicodedata`), avec le code comme clé secondaire.
  - colonnes de montants : tri numérique, avec le code comme clé secondaire.
- **Sous-totaux**, seulement si `sort == "code"` (F3.6). Pour tout autre tri, `subtotals` est ignoré, et la
  réponse l'indique (`meta.subtotals_applied = []`).
  - **Regroupement** (`group`) : le préfixe `code[:3]`. Une ligne « Total 401 — Fournisseurs » est placée
    **après** les comptes du regroupement, et seulement si le regroupement compte **au moins deux comptes**.
    Un sous-total d'un seul compte répéterait la ligne (décision D1).
  - **Classe** (`class`) : le premier chiffre. Une ligne « Total classe 4 — Comptes de tiers » est placée après
    les lignes de la classe, et après le dernier sous-total de regroupement de cette classe.
  - **Libellés** : le compte d'en-tête de même code (`Account.is_header`, code `401` ou `4`). Sinon, le
    regroupement porte son code seul (« Total 401 »).
  - **Ordre décroissant** sur le code : les comptes et les groupes sont inversés, mais chaque sous-total reste
    **sous** son groupe. On lit donc toujours le détail, puis son total.
- **Montants des sous-totaux et du total** : somme des colonnes des comptes. Les soldes débiteurs et créditeurs
  sont additionnés **séparément**, sans compensation (usage des balances). Ils ne sont pas recalculés à partir
  de débit − crédit.
- **Total général** : toujours la dernière ligne (`kind="total"`), quel que soit le tri.
- **Contrôle** : `balanced` est vrai si débit = crédit **et** total des soldes débiteurs = total des soldes
  créditeurs. Sinon, les écarts sont donnés dans `gaps`. Les deux égalités vont ensemble ; le second écart ne
  peut apparaître sans le premier que si une écriture est déséquilibrée.

Pas de cache : le calcul repose sur une seule requête SQL groupée, comme aujourd'hui.

## 4. API — `GET /api/v1/reports/balance`

Paramètres : `fy_id` (inchangé), `sort` (défaut `code`), `subtotals` (liste séparée par des virgules, défaut
vide). Une valeur de `sort` inconnue renvoie **422** `validation_error` (convention de l'API) sur le champ `sort`. Une valeur de `subtotals`
inconnue est ignorée.

```json
{
  "items": [ { "account_id": 12, "code": "401098", "label": "…", "debit_cents": 0, "credit_cents": 0,
               "balance_debit_cents": 0, "balance_credit_cents": 0 } ],
  "lines": [ { "kind": "account", "key": "a:12", "code": "401098", "label": "…", "account_id": 12,
               "debit_cents": 0, "credit_cents": 0, "balance_debit_cents": 0, "balance_credit_cents": 0 },
             { "kind": "group", "key": "g:401", "code": "401", "label": "Fournisseurs", "account_id": null, "…": 0 },
             { "kind": "class", "key": "c:4", "code": "4", "label": "Comptes de tiers", "account_id": null, "…": 0 },
             { "kind": "total", "key": "total", "code": "", "label": "Total général", "account_id": null, "…": 0 } ],
  "totals": { "debit_cents": 0, "credit_cents": 0, "balance_debit_cents": 0, "balance_credit_cents": 0,
              "balanced": true, "gaps": { "movements": 0, "balances": 0 } },
  "meta": { "fiscal_years": [], "fiscal_year": {}, "sort": "code", "subtotals_applied": ["class", "group"] }
}
```

- `items` : forme et ordre (plan) inchangés. Ils servent au test existant, à l'assistant et aux autres
  lecteurs éventuels.
- Les libellés de classe du plan sont en majuscules (« COMPTES DE TIERS ») ; ils sont mis en forme de phrase
  à l'affichage.

## 5. Écran — `BalancePage.tsx`

```
┌ Balance ─────────────────────────────── [Exercice ▾] ─┐
│ Sous-totaux : [✓] par classe  [✓] par compte à 3 chiffres │   (désactivés + infobulle si tri ≠ Compte)
│ ⚠ Balance déséquilibrée : écart de 12,00 € (débit − crédit)   (seulement si balanced = false)
├────────┬──────────────────────┬───────┬───────┬────────┬────────┤
│ Compte │ Libellé              │ Débit │Crédit │ Solde D│ Solde C│
│ 401001 │ Coop                 │  …    │  …    │        │   …    │
│ 401098 │ …                    │  …    │  …    │        │   …    │
│ Total 401 — Fournisseurs      │  …    │  …    │        │   …    │  ← gras, fond teinté
│ Total classe 4 — Comptes de tiers │ … │  …    │   …    │   …    │  ← gras, filet au-dessus
│ Total général                 │  …    │  …    │   …    │   …    │  ← gras, fond plus marqué
└───────────────────────────────┴───────┴───────┴────────┴────────┘
```

- `useUrlParams({ fy_id: "", sort: "code", subtotals: "class,group" })`. Les deux sous-totaux sont cochés par
  défaut (demandés dans les besoins, D6). Le dernier choix est mémorisé dans les préférences
  (`preferences.reports.balance.subtotals`) et l'URL prime sur la préférence.
- `DataGrid` en **tri contrôlé** (`sort`, `onSortChange` → `setParams({ sort })`), avec `records = lines` et
  `idAccessor = "key"`.
- Lignes de sous-total et de total :
  - le libellé occupe les colonnes Compte et Libellé (colonne Compte vide, libellé « Total 401 — Fournisseurs ») ;
  - styles par `rowClassName` : `lv-row-subtotal`, `lv-row-class`, `lv-row-total` ;
  - une ligne de total n'est pas cliquable.
- Le rappel « Total débit · crédit » de la barre d'outils est supprimé : la ligne de total le remplace.
- Alerte (`Alert` orange) si `totals.balanced` est faux, avec les écarts en euros.

### 5.1 `DataGrid` — deux ajouts génériques

- `rowClassName?: (record: T) => string | undefined`, transmis tel quel à `mantine-datatable` (9.4 le prend en
  charge).
- `compare?: (a: unknown, b: unknown) => number` sur `GridColumn`, utilisé par le **tri local** à la place de
  `compareValues`. Cet ajout sert au plan comptable (§ 5.2). La Balance n'en a plus besoin, puisqu'elle est
  triée par le serveur.

### 5.2 Ordre des codes ailleurs

- `format.ts` : `compareCodes(a, b)`, comparaison simple de chaînes (`a < b ? -1 : a > b ? 1 : 0`), sans
  collateur.
- `AccountsPage.tsx` : la colonne Code prend `compare: compareCodes`. Le défaut y est le même que dans la
  Balance.
- `compareValues` n'est **pas** modifié : l'ordre naturel reste voulu pour les références (`F2`, `F10`) et les
  numéros de pièces.

## 6. Préparation du lot B

`balance.build(...)` renvoie des `Line` typées et indépendantes de la sortie : le moteur d'export (PDF, XLSX,
ODS, CSV) recevra la même liste avec les mêmes paramètres `sort` et `subtotals`. Le `kind` d'une ligne
donnera son style dans le PDF et le tableur, et la colonne « Type » du CSV (F2.5).

## 7. Décisions

| | Décision | Raison |
|---|---|---|
| D1 | Pas de sous-total pour un regroupement à un seul compte | La ligne répéterait le compte, sans information |
| D2 | Tri fait par le serveur | Une seule fonction pour l'écran et les exports (F2.3) |
| D3 | Soldes additionnés séparément dans les totaux | Usage des balances : le total des soldes débiteurs égale celui des soldes créditeurs |
| D4 | `items` conservé, `lines` ajouté | Aucun lecteur actuel de l'API n'est cassé |
| D5 | `compareValues` inchangé, `compareCodes` dédié | L'ordre naturel reste juste pour les numéros de pièces |
| D6 | Sous-totaux cochés par défaut | Demandés explicitement ; on peut les décocher, et le choix est mémorisé |

## 8. Tests

**Python** :
- `tests/services/test_balance.py` (nouveau) :
  - l'ordre des comptes `401`, `40109`, `4011`, `411`, `6…`, `703` ;
  - les sous-totaux de regroupement et de classe : position, montants, libellés, absence pour un regroupement
    d'un seul compte ;
  - le tri décroissant, avec chaque sous-total sous son groupe ;
  - le tri sur une colonne de montant : pas de sous-totaux, total en dernier ;
  - le total général et le contrôle : une balance déséquilibrée fabriquée donne `balanced=False` et les écarts.
- `tests/api/test_compta.py` :
  - `items` inchangé ;
  - `lines` et `totals` présents ;
  - `sort` invalide → 422 ;
  - `meta.subtotals_applied` vide quand le tri ne porte pas sur le code.

**Front (Vitest)** :
- `BalancePage` :
  - affichage des lignes de sous-total et de total ;
  - cases désactivées quand le tri ne porte pas sur le compte ;
  - alerte si la balance est déséquilibrée ;
  - le tri met l'URL à jour.
- `format.test.ts` : `compareCodes` (`703` après `40109`).
- `DataGrid` : `compare` utilisé par le tri local, `rowClassName` appliqué.

**Contrôle réel** : la Balance 2025 de Graines et Pépins (instance locale), où les 401… précèdent les 411… et
`703…` vient après la classe 6. Le total général débit est égal au crédit.

## 9. Fichiers touchés

| Fichier | Changement |
|---|---|
| `app/services/balance.py` | nouveau : `build`, `parse_sort`, `parse_subtotals`, `Line`, `Sums`, `Balance` |
| `app/api/reports.py` | `report_balance` : paramètres `sort` et `subtotals`, ajout de `lines`, `totals` et `meta` |
| `frontend/src/features/reports/BalancePage.tsx` | tri contrôlé, cases des sous-totaux, lignes de total, alerte |
| `frontend/src/components/DataGrid.tsx` | `rowClassName`, `GridColumn.compare` |
| `frontend/src/lib/format.ts` | `compareCodes` |
| `frontend/src/features/accounts/AccountsPage.tsx` | colonne Code : `compare: compareCodes` |
| styles (feuille commune des tableaux) | `lv-row-subtotal`, `lv-row-class`, `lv-row-total` |
| `doc/reports.md` | Balance : ordre des comptes, sous-totaux, contrôle |
| tests (§ 8) | |

Aucune migration de base. Estimation : environ une journée, tests compris.
