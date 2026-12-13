# Conception : tableau de bord paramétrable et menu réduit

Besoins : `claudedocs/besoins_tableau_de_bord_parametrable.md` (12/12/2026, décisions D-1 à D-12).
Statut : **conception validée** le 12/12/2026 (décisions DT-1 à DT-6, § 10).
Plan : `claudedocs/workflow_tableau_de_bord_parametrable.md`.
Contrainte de calendrier (D-12) : livré **avant l'invitation de Nouste Ekilili** sur le staging (lot L9).

---

## 1. Existant relevé

| Sujet | Où | Ce qu'on réutilise |
|---|---|---|
| Tableau de bord | `frontend/src/features/dashboard/DashboardPage.tsx`, `AttentionCard.tsx` ; API `GET /api/v1/dashboard` (`app/api/reports.py:563`) | `dashboard_data(fy)` (stats, séries mensuelles), `sale_settlement.receivables_summary`, `validation.draft_counts`, `agent_review.counts`, `_stale_deliveries` ; composants `StatTile`, `ChartCard`, `BudgetCard`, `AttentionCard` (`SignalRow`) |
| Échéancier de la semaine | `features/agenda/AgendaWeekCard.tsx` → `GET /api/v1/agenda/summary` | tel quel (il charge ses propres données) |
| Préférences | `users.preferences` (JSON, méta-base, 16 Ko max), `PATCH /api/v1/me/preferences` (fusion profonde), `usePreferences()` | thème, rail (`nav_rail`), sous-totaux de balance : **pas** pour le tableau (16 Ko pour toutes les structures d'un utilisateur ; voir § 3.1) |
| Menu | `app/menu_config.py` (`MENUS`, `build_nav`), `_resolve_nav` et `_delivery_nav` (`app/api/session.py`), rendu `app/AppShell/AppLayout.tsx` (barre et rail NV4) | arbre complet inchangé, filtré comme aujourd'hui (référentiel, tenue, option, rôle) |
| Palette Ctrl+K | `app/Spotlight.tsx` : indexe tout `session.nav` | inchangée : elle reste la recherche sur **toutes** les fonctions |
| Calculettes | `app/services/calculators/` : 55 modules, `Spec`, `Result.headline`, `run()` ; **9 ont un `prefill(ctx)`** tiré des données (acompte TVA, amortissement, coût matériel, DEP, fermage, marge brute, micro-BA, MSA, RFA) | `prefill` + `compute` pour le groupe A ; `compute` sur les dernières valeurs saisies pour les groupes B et C |
| Soldes et registres | `bank_balance.bank_balance(ba, fy)`, `cash.ledger_balance`, `loans.remaining_at`, `stock_tax.totals(fy)`, service des aides (`app/api/aids.py`) | données des nouvelles cellules |
| Rôles | `ROLES` (admin, treasurer, accountant, delivery) ; `permissions(role)` (`app/access.py`) | filtrage du catalogue (C-1) |
| Démo | `app/demo.py` : un **compte partagé** par tous les visiteurs, données remises à zéro chaque nuit | le tableau d'un visiteur ne doit pas changer celui des autres (NFR-8) |

## 2. Vue d'ensemble

```mermaid
flowchart LR
  subgraph SPA
    DP[DashboardPage] -->|GET layout| L[(layout + catalogue)]
    DP --> G[Grille de cellules]
    G -->|1 requête par cellule| C1[Cellule]
    DP -->|Modifier| E[Mode édition<br/>catalogue, ordre, taille, réglages]
    E -->|PUT layout| L
    NAV[Menu réduit<br/>essentiel + favoris] --> TF[Page Toutes les fonctions<br/>arbre complet, recherche, épingles]
  end
  subgraph Serveur
    API1[/api/v1/dashboard/layout/] --> CAT[dashboard.catalog<br/>types de cellules]
    API1 --> DEF[dashboard.defaults<br/>référentiel × rôle]
    API2[/api/v1/dashboard/cells/type/] --> CAT
    CAT --> SRV[services existants<br/>reports, bank_balance, loans,<br/>stock, aids, calculators]
    API1 --> TDB[(base de la structure : user_settings)]
    SESS[/api/v1/session/] -->|nav complet + nav_essential + favoris| NAV
  end
```

Principes :

- **Le serveur est le catalogue** : il décide quelles cellules existent, lesquelles sont disponibles pour la
  structure et le rôle (C-1), valide les réglages et calcule les données. L'interface associe à chaque type un
  composant d'affichage.
- **Une requête par cellule** (NFR-1) : une cellule lente ou en erreur n'empêche pas les autres de s'afficher.
- **Le défaut n'est pas recopié** : tant que l'utilisateur n'a rien enregistré, le serveur renvoie le défaut du
  moment (FR-2, « suggestion évolutive »).

## 3. Données

### 3.1 Où stocker : une table de la base de la structure (DT-1)

Nouvelle table **de l'instance** `user_settings` (modèle `UserSettings`, `app/models/user_settings.py`), une ligne
par utilisateur de la structure :

| Colonne | Type | Rôle |
|---|---|---|
| `id` | integer PK | |
| `user_id` | integer, **unique**, sans clé étrangère | utilisateur de la méta-base (même convention que `agenda_subscriptions` et `checklists`) |
| `user_email` | varchar(255) | courriel de l'utilisateur à l'enregistrement : sert à le reconnaître après une restauration (ci-dessous) |
| `dashboard` | TEXT (JSON) **nullable** | `null` : l'utilisateur suit le défaut (FR-2) |
| `nav_favorites` | TEXT (JSON) `'[]'` | clés de `menu_config`, dans l'ordre (D-8) |
| `calculator_inputs` | TEXT (JSON) `'{}'` | dernières valeurs saisies par calculette : `{code: {values, at}}` (CA-1) |
| `updated_at` | datetime | |

**Création** : migration Alembic de la base des instances (après `c4d6e8f0a2b4`), appliquée à toutes les
structures au démarrage par `scripts/migrate_instances.py`.

**Conséquences du choix (DT-1)** :

- Les réglages **suivent la structure** : sauvegarde .zip de la structure, restauration, et **transfert staging →
  production** (Q-6 : l'utilisateur retrouve son tableau en production). Le besoin NFR-7 (« n'ont pas à figurer
  dans la sauvegarde ») est levé.
- **Identifiants d'une autre plateforme** : après une restauration ou un transfert, `user_id` peut désigner une
  autre personne (méta-bases et realms distincts). La lecture applique donc cette règle :
  1. ligne dont `user_id` **et** `user_email` correspondent à l'utilisateur courant → utilisée ;
  2. sinon, ligne dont `user_email` correspond (insensible à la casse) → utilisée et **réattachée** (`user_id`
     mis à jour) ;
  3. sinon → défaut. Une ligne dont le `user_id` correspond mais pas le courriel n'est **jamais** utilisée : c'est
     une autre personne ; elle est remplacée au premier enregistrement.
  Un changement de courriel de l'utilisateur met `user_email` à jour au premier enregistrement suivant (cas 1
  manqué, mais cas 3 sans perte de sécurité : l'utilisateur retrouve le défaut).
- **Accès retiré** : la ligne reste dans la base de la structure, mais n'est plus lue (l'utilisateur n'entre plus
  dans la structure) ; elle est supprimée par le service des accès au retrait de l'accès, au mieux (base de la
  structure ouverte à ce moment-là).
- **Sauvegarde .zip** : le courriel des utilisateurs entre dans la sauvegarde ; il y figure déjà par ailleurs
  (auteurs, tiers) et la sauvegarde n'est accessible qu'à l'administrateur de la structure.

### 3.2 Format du tableau (`dashboard`)

```json
{
  "version": 1,
  "cells": [
    {"id": "c1", "type": "todo", "size": "large", "settings": {}},
    {"id": "c2", "type": "bank_balance", "size": "small", "settings": {"bank_account_id": 3}},
    {"id": "c3", "type": "calculator", "size": "medium", "settings": {"code": "acompte-tva"}}
  ]
}
```

- `id` : identifiant de cellule propre au tableau (C-2 : un type peut revenir plusieurs fois).
- `size` : `small` | `medium` | `large` (D-3), restreint aux tailles permises par le type.
- `settings` : validé par le type (§ 4) ; un réglage invalide (compte bancaire supprimé…) rend la cellule
  indisponible, pas le tableau.
- **Bornes** : 30 cellules au plus, 8 Ko de JSON au plus.
- `version` permet de faire évoluer le format ; une version inconnue ou un JSON illisible → défaut (NFR-4).

## 4. Catalogue des cellules (serveur)

### 4.1 Module `app/services/dashboard/`

| Fichier | Contenu |
|---|---|
| `catalog.py` | registre des **types de cellules** : `CellType(key, family, label, description, sizes, default_size, settings_schema, available(ctx), data(ctx, fy, settings), link(settings), since)` |
| `cells/*.py` | une fonction `data()` par famille, qui appelle les services existants |
| `defaults.py` | tableaux par défaut par référentiel et rôle (§ 6) |
| `layout.py` | lecture (défaut si `null`), validation, enregistrement, réinitialisation ; filtrage des cellules indisponibles (C-3) |

`ctx` = structure courante (référentiel, tenue, options et intégrations actives), rôle, `permissions(role)`.
`available(ctx)` reprend les conditions qui pilotent aujourd'hui l'affichage du tableau et du menu (mêmes
`feature`, `charts`, `bookkeeping`).

### 4.2 Types de cellules

S = petite (¼ de largeur), M = moyenne (½), L = large (pleine largeur).

| Clé | Famille | Tailles (défaut) | Réglages | Disponible si | Données | Lien |
|---|---|---|---|---|---|---|
| `todo` | À traiter | M, L (L) | — | toujours (contenu filtré par rôle) | drafts, agent, deliveries, receivables (échues), prévisionnel négatif — **existant** | selon le signal |
| `agenda_week` | Échéancier | M, L (M) | `horizon` : `week` \| `month` | `chart == agri` (Q-2 : l'API est réservée à l'agricole) | `/agenda/summary` — **existant** | `agenda.index` |
| `result` | Indicateurs | S, M (S) | — | rôle ≠ livreur | `dashboard_data(fy).stats` | `reports.index` |
| `invoiced` / `receivables` / `overdue` | Indicateurs | S (S) | — | factures émises dans l'exercice | `receivables_summary` | `sales.index` (filtré) |
| `odoo_sales` / `stancer_payouts` / `members` | Indicateurs | S (S) | — | intégration ou asso, comme aujourd'hui | `dashboard_data(fy).stats` | écran de l'intégration |
| `bank_balance` | Indicateurs | S, M (S) | `bank_account_id` (défaut : tous les comptes) | au moins un compte | `bank_balance.bank_balance(ba, fy)` | `bank_accounts.index` |
| `budget` | Indicateurs | M, L (M) | — | budget saisi pour l'exercice | composant `BudgetCard` — **existant** | `budgets.tracking` |
| `vat_due` | Indicateurs | S (S) | — | structure assujettie, partie double | solde des comptes 4455x − 44567 à la date du jour (`cash.ledger_balance`) | `vat_returns.index` |
| `stock` | Indicateurs | S, M (S) | — | `agri`, partie double, inventaire saisi | `stock_tax.totals(fy)` : valeur et date du dernier inventaire | `stock.index` |
| `pac_aids` | Indicateurs | S, M (S) | `campaign` (défaut : courante) | `agri` | service des aides : montant attendu et reçu de la campagne | `aids.index` |
| `loans` | Indicateurs | S, M (M) | `loan_id` (défaut : tous) | au moins un emprunt | `loans.remaining_at` + prochaine échéance du tableau d'amortissement | `loans.index` |
| `chart_result` | Graphiques | M, L (L) | `period` : `fy` \| `rolling12` | rôle ≠ livreur | séries mensuelles de `dashboard_data` | `reports.index` |
| `chart_sales` | Graphiques | M, L (M) | `period` | ventes dans l'exercice | idem | `sales.index` |
| `chart_bank` | Graphiques | M, L (M) | `bank_account_id`, `period` | au moins un compte | idem, par compte | `bank_accounts.index` |
| `chart_margins` | Graphiques | M, L (L) | `activity_id`, `campaign` | `agri` avec activités | service de `activities.margins` | `activities.margins` |
| `calculator` | Calculettes | S, M (M) | `code` | calculette du référentiel (`Spec.charts`) | § 5 | page de la calculette |
| `deliveries_todo` | À traiter | M, L (L) | — | module Livraisons ; **seule cellule du livreur** | commandes et bons à livrer | `deliveries.index` |

- `period = rolling12` demande une variante de `dashboard_data` sur 12 mois glissants (à écrire) ; `fy` est
  l'existant, piloté par le sélecteur d'exercice de la page (FR-4).
- Rôle **livreur** : catalogue réduit à `deliveries_todo` et `todo` (limité aux livraisons) (récit 6).
- Rôle **expert-comptable** : mêmes cellules qu'un trésorier, sans actions d'écriture dans `todo`.
- `since` (version d'apparition d'une cellule) permet une pastille « Nouveau » dans le catalogue pour les cellules
  plus récentes que la dernière version vue par l'utilisateur (`preferences.changelog_seen`) : réponse simple à Q-7.

## 5. Cellules calculettes

```mermaid
sequenceDiagram
  participant UI as Cellule calculette
  participant API as GET /dashboard/cells/calculator?code=…
  participant CAL as calculators
  participant META as user_settings (base de la structure)
  UI->>API: code, fy_id
  alt module avec prefill (groupe A)
    API->>CAL: prefill(ctx) puis compute(valeurs)
  else groupes B et C
    API->>META: dernières valeurs saisies[code]
    API->>CAL: compute(valeurs) (recalcul : barèmes et dates à jour)
  end
  CAL-->>API: Result (headline, warnings, due)
  API-->>UI: titre, 1 à 2 valeurs, date, état (ok, échéance proche, dépassée, données manquantes)
```

- **Groupe A = les modules qui ont un `prefill`** (9 aujourd'hui). Le classement suit le code, pas une liste :
  une calculette qui gagne un `prefill` passe d'elle-même dans le groupe A.
  *Écart avec les besoins § 3.2* : « Aides PAC de la campagne » et « Charges de sous-activité » n'ont pas de
  `prefill` ; elles se comportent en groupe C (DT-4 : pas de préremplissage ajouté dans ce chantier ; le montant
  des aides est par ailleurs couvert par la cellule `pac_aids`).
- **Données manquantes (CA-2)** : si `prefill` ne trouve pas une valeur obligatoire (pas de bail, pas
  d'exploitant), la cellule affiche l'entrée manquante et un lien vers l'écran de saisie, au lieu d'appeler
  `compute`.
- **Groupe B (réglementaires)** : on ajoute à `Result` un champ facultatif `due: date | None`, renseigné par les
  modules Certiphyto, DUER, TO-DE et zonages. La cellule affiche la date et un ton : `lichen` (> 90 jours),
  `paille` (≤ 90 jours), `brique` (dépassée). CA-3 (alimenter « À traiter ») est reporté : l'échéancier agricole
  porte déjà ces échéances, on évite ainsi un double affichage.
- **Mémoriser la dernière simulation (CA-1)** : la route existante qui exécute une calculette enregistre, après un
  calcul réussi, `calculator_inputs[code] = {values, at}` pour l'utilisateur et la structure. On garde les
  **valeurs saisies**, pas le résultat : la cellule recalcule, donc elle suit les barèmes datés
  (`regulatory-values`) et le décompte des échéances. Toutes les calculettes sont mémorisées, suivies ou non :
  ajouter une cellule plus tard montre tout de suite la dernière simulation. Taille bornée (55 × quelques
  centaines d'octets).

## 6. Tableaux par défaut et menu essentiel

### 6.1 Tableaux par défaut (`defaults.py`)

Les cellules indisponibles d'un défaut sont simplement omises (C-3), ce qui permet un défaut unique par rôle,
complété par référentiel.

| Référentiel | Rôle | Cellules, dans l'ordre (taille) |
|---|---|---|
| `agri` | admin, trésorier, expert-comptable | `todo` (L), `agenda_week` (M), `bank_balance` (S), `result` (S), `overdue` (S), `vat_due` (S), `chart_bank` (M), `chart_result` (L) |
| `asso` | admin, trésorier, expert-comptable | `todo` (L), `bank_balance` (S), `result` (S), `members` (S), `odoo_sales` (S), `budget` (M), `chart_result` (L) |
| `sci`, `societe` | admin, trésorier, expert-comptable | `todo` (L), `bank_balance` (S), `result` (S), `invoiced` (S), `overdue` (S), `chart_result` (L), `chart_bank` (M) |
| tous | livreur | `deliveries_todo` (L) |

Critère du récit 1 (exploitation) : `todo`, `agenda_week`, `bank_balance` et `result` sont présents, et le tout tient
sur un écran de portable (2 rangées de cellules S/M et un graphique).

### 6.2 Menu essentiel (`menu_config.py`)

Nouvelle constante, à côté de `MENUS` :

```python
ESSENTIALS = {
    "agri":    ["dashboard", "entries|simple_operations", "banque", "ventes", "achats", "agenda", "editions", "documents"],
    "asso":    ["dashboard", "entries|simple_operations", "banque", "ventes", "achats", "members", "editions", "documents"],
    "sci":     ["dashboard", "entries|simple_operations", "banque", "leases", "achats", "editions", "documents"],
    "societe": ["dashboard", "entries|simple_operations", "banque", "ventes", "achats", "editions", "documents"],
}
```

- Une clé désigne une **entrée** (`agenda`) ou un **menu entier** (`banque`, `ventes`, `achats` : gardés avec leurs
  sous-menus).
- `a|b` : la première clé présente dans l'arbre filtré (`entries` en partie double, `simple_operations` en
  comptabilité simplifiée : « Saisie » de D-10).
- Une clé absente de l'arbre filtré (option inactive, rôle) est ignorée : les filtres actuels restent la seule
  source de vérité des droits (FR-11).
- Libellés : ceux de l'arbre ; « Saisie » et « États » de D-10 restent « Écritures » et « Éditions comptables »
  (DT-2).
- Livreur : pas de menu essentiel ; il garde l'arbre réduit de `_delivery_nav`, sans « Toutes les fonctions ».
- Menu **Configuration** : hors du menu essentiel ; l'administrateur l'atteint par « Toutes les fonctions » et par
  le menu de l'utilisateur (les `admin_links` de la session).

### 6.3 Session

`session_payload()` garde `nav` (arbre complet filtré, utilisé par la palette et la page « Toutes les
fonctions ») et ajoute :

- `nav_essential` : liste des clés retenues (après résolution de `a|b` et des absences) ;
- `nav_favorites` : favoris de l'utilisateur pour la structure, nettoyés des clés absentes de `nav`.

L'interface construit la barre latérale et le rail à partir de `nav` + ces deux listes : aucune URL n'est
dupliquée côté serveur.

## 7. API

Toutes sous `/api/v1`, instance courante, `login_required`, CSRF comme le reste de la SPA.

| Méthode et route | Rôle | Réponse |
|---|---|---|
| `GET /dashboard/layout` | tableau de l'utilisateur ou défaut | `{layout: {version, cells}, is_default, catalog: [{key, family, label, description, sizes, default_size, settings_schema, since}]}` ; `cells` déjà filtrées des indisponibles ; le catalogue ne contient que les types disponibles |
| `PUT /dashboard/layout` | enregistrer (FR-3) | `{layout, is_default: false}` ; 422 avec `fields` si un type est inconnu ou indisponible, une taille interdite, un réglage invalide, plus de 30 cellules |
| `DELETE /dashboard/layout` | revenir au défaut (FR-3) | `{layout: défaut, is_default: true}` |
| `GET /dashboard/cells/<type>?fy_id=…&<réglages>` | données d'une cellule (NFR-1) | `{data, link}` ; 404 si le type est indisponible pour cette structure ou ce rôle (NFR-5) |
| `GET /dashboard/settings-options` | listes de choix des réglages : comptes bancaires, emprunts, activités, campagnes, calculettes | `{bank_accounts, loans, activities, campaigns, calculators}` |
| `PUT /me/nav-favorites` | favoris de la structure courante (FR-10) | `{nav_favorites}` ; clés inconnues refusées |

- `GET /dashboard` (actuelle) reste servie le temps de la bascule, puis est retirée une fois les cellules en place
  (vérifier avant que ni l'assistant ni le serveur MCP ne l'appellent).
- **Démo (NFR-8)** : en `LYVRE_DEMO`, `PUT` et `DELETE /dashboard/layout`, `PUT /me/nav-favorites` et la
  mémorisation des simulations écrivent dans la **session Flask** du visiteur (cookie signé, au plus 30 cellules,
  environ 2 Ko), jamais dans `user_settings` : le compte partagé garde le défaut pour tout le monde.

## 8. Interface

### 8.1 Page `DashboardPage`

```
PageHeader « Tableau de bord »  [Exercice ▾]  [✎ Modifier]
Grille CSS 12 colonnes : S = 3, M = 6, L = 12 ; < 768 px : 1 colonne dans l'ordre (NFR-2)
```

- `features/dashboard/cells/registry.tsx` : `type → composant`. Chaque composant appelle
  `GET /dashboard/cells/<type>` par `useQuery` (clé : type, réglages, exercice), avec un squelette pendant le
  chargement et un état d'erreur propre à la cellule. Les composants actuels (`StatTile`, `ChartCard`,
  `BudgetCard`, `AttentionCard`, `AgendaWeekCard`) sont **déplacés**, pas réécrits.
- Une cellule entière est un lien vers son écran (FR-5), sauf `todo` dont chaque signal a sa propre action.
- Type inconnu de l'interface (version plus ancienne en cache) : la cellule est ignorée (NFR-4).

### 8.2 Mode « Modifier » (FR-3)

- Le bouton **Modifier** (icône `pencil`) bascule la page dans un **brouillon local** du tableau ; les cellules
  restent affichées avec leurs données, chacune surmontée d'une barre : poignée de déplacement, ↑ ↓, sélecteur de
  taille (S M L, limité aux tailles permises), ⚙ réglages (fenêtre avec les champs de `settings_schema`), ✕ retirer.
- **Ajouter une cellule** ouvre un tiroir avec le catalogue groupé par famille (À traiter, Échéancier,
  Indicateurs, Graphiques, Calculettes), une description par type et une pastille « Nouveau » (`since`). La
  famille Calculettes liste les calculettes du référentiel par catégorie, avec leur groupe (« d'après vos
  données », « échéance », « dernière simulation »).
- Barre d'actions collante : **Enregistrer** (`PUT`), **Annuler** (abandon du brouillon), **Revenir au tableau par
  défaut** (confirmation, puis `DELETE`).
- **Glisser-déposer** : `@dnd-kit/core` + `@dnd-kit/sortable` (nouvelle dépendance, environ 15 Ko compressés) :
  capteurs pointeur, tactile et **clavier**, annonces pour lecteur d'écran en français (NFR-3). Les boutons ↑ ↓
  restent présents pour le mobile (NFR-2, récit 8). Mantine n'a pas de tri par glisser-déposer.
- Quitter la page avec un brouillon modifié : confirmation.

### 8.3 Menu réduit et « Toutes les fonctions »

- **Barre latérale** (`AppLayout.tsx`) : les entrées de `nav_essential`, puis une section **Favoris** (si non vide),
  puis **Toutes les fonctions** (icône `layout-grid`). Le rail NV4 affiche la même liste (FR-13).
- **Page `/fonctions`** (endpoint `functions.index`, ajouté à `spa_routes.json`) : l'arbre complet `nav` en
  cartes par menu (pastilles d'icônes, lot I3), un champ de recherche qui filtre les entrées (même repliement des
  accents que la palette), et une épingle par entrée (FR-10, `PUT /me/nav-favorites`).
- **Page active (FR-12)** : si l'URL courante n'appartient à aucune entrée affichée (essentiel ou favori),
  l'entrée « Toutes les fonctions » est marquée active ; le fil d'Ariane des en-têtes de page existe déjà.
- La palette Ctrl+K est inchangée : elle cherche dans tout `nav`.

## 9. Sécurité et robustesse

- **Droits (NFR-5)** : `GET /dashboard/cells/<type>` vérifie `available(ctx)` à chaque appel ; une cellule ne lit
  que ce que les écrans du même rôle lisent déjà (mêmes services). Un `PUT` ne peut pas ajouter un type
  indisponible.
- **Réglages** : identifiants (`bank_account_id`, `loan_id`, `activity_id`) vérifiés dans la base de la structure
  courante ; un identifiant d'une autre structure donne une cellule indisponible.
- **Taille** : 30 cellules, 8 Ko par tableau, 64 Ko pour `calculator_inputs` (les plus anciennes simulations
  sont retirées au-delà).
- **Robustesse (NFR-4)** : JSON illisible ou version inconnue → défaut, avec un avertissement dans le journal ;
  type retiré du catalogue → ignoré.
- **Réglages d'une autre personne** : la règle de reconnaissance (§ 3.1) n'utilise jamais une ligne dont le
  courriel ne correspond pas ; un tableau restauré ne peut donc pas montrer à quelqu'un les réglages d'un autre.
- **Accès retiré** : ligne non lue, puis supprimée au retrait de l'accès (§ 3.1).

## 10. Décisions de conception (12/12/2026)

| # | Sujet | Décision |
|---|---|---|
| DT-1 | Stockage | Table `user_settings` **dans la base de la structure** (et non la méta-base) : les réglages suivent la sauvegarde, la restauration et le transfert en production (Q-6) ; reconnaissance par `user_id` + courriel (§ 3.1). |
| DT-2 | Libellés | Le menu essentiel garde « **Écritures** » et « **Éditions comptables** » (pas de renommage en « Saisie » et « États »). |
| DT-3 | Hors agricole | Menus essentiels de l'asso, de la SCI et de la société **validés** tels que proposés (§ 6.2). |
| DT-4 | Groupe A | « Aides PAC » et « Sous-activité » restent en **simulation** (groupe C) tant qu'elles n'ont pas de `prefill` ; pas de préremplissage ajouté dans ce chantier. |
| DT-5 | Dépendance | `@dnd-kit/core` et `@dnd-kit/sortable` ajoutés pour le glisser-déposer accessible. |
| DT-6 | Ancienne API | `GET /dashboard` **retirée** après la bascule (après vérification de l'assistant et du serveur MCP). |

## 11. Découpage proposé (pour `/sc:workflow`)

Ordre choisi pour tenir D-12 : chaque lot est livrable seul, et le premier ne change rien pour l'utilisateur.

| Lot | Contenu | Estimation |
|---|---|---|
| **TB1** Catalogue et rendu par cellule | `app/services/dashboard/` (catalogue des cellules **existantes**, défauts), table `user_settings` (migration, règle de reconnaissance § 3.1), `GET /dashboard/layout`, `GET /dashboard/cells/<type>`, grille et `registry.tsx` ; défaut = tableau actuel réordonné | 2 j |
| **TB2** Mode « Modifier » | `PUT` / `DELETE`, brouillon, tiroir du catalogue, tailles, réglages, `@dnd-kit`, ↑ ↓, démo en session | 2 j |
| **TB3** Nouvelles cellules | `bank_balance` par compte, `vat_due`, `stock`, `pac_aids`, `loans`, `chart_margins`, `period = rolling12` | 2 j |
| **TB4** Calculettes | `Result.due`, mémorisation des simulations, cellule `calculator` (groupes A, B, C), données manquantes | 1,5 j |
| **MN1** Menu réduit | `ESSENTIALS`, `nav_essential` et `nav_favorites` dans la session, barre et rail, page `/fonctions`, épingles | 1,5 j |
| **TB5** Recette | récits 1 à 8 sur Nouste Ekilili (agri) et une asso ; doc `doc/support/` (fiche « Personnaliser son tableau de bord ») ; CHANGELOG | 1 j |

Total : environ **10 jours**. Le chemin le plus court vers Nouste Ekilili est TB1 → MN1 → TB2 (environ 5,5 j) ;
TB3 et TB4 peuvent suivre si L9 ne doit pas attendre.
