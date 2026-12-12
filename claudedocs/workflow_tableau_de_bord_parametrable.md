# Plan d'implémentation — tableau de bord paramétrable et menu réduit

Besoins : `claudedocs/besoins_tableau_de_bord_parametrable.md` (D-1 à D-12).
Conception : `claudedocs/design_tableau_de_bord_parametrable.md` (DT-1 à DT-6, validée le 12/12/2026).
Statut : **plan**, à exécuter lot par lot avec `/sc:implement`.

**Contrainte de calendrier (D-12)** : livré avant l'invitation de Nouste Ekilili sur le staging (L9.3).
Chemin le plus court : **TB1 → MN1 → TB2**, soit environ 5,5 jours, puis une version publiée et la recette
redéployée. TB3 et TB4 complètent le catalogue ; on peut les livrer avant ou juste après L9 (point de décision § 4).

---

## 0. Règles communes à tous les lots

- **Une branche et une PR par lot** depuis `main` : `feat/tb1-cellules`, `feat/mn1-menu-reduit`,
  `feat/tb2-modifier`, `feat/tb3-nouvelles-cellules`, `feat/tb4-calculettes`, `feat/tb5-recette`.
- **Avant chaque PR** : `make check` au vert (`front-check` : `tsc` + `vitest` ; `test` : `pytest -q` ; `site-check`).
- **Pas de régression visible avant TB2** : après TB1, l'utilisateur voit le même tableau qu'aujourd'hui,
  simplement rendu par cellules.
- **CHANGELOG** : une entrée par lot visible dans `data/changelog.yml` (TB1 n'en a pas besoin : rien de visible).
- **Données de test** : la structure locale `nouste` (`instance/gep-local`, agri, partie double) et une asso
  (instance fabriquée par les fixtures pytest).

## 1. Lots, ordre et dépendances

```mermaid
flowchart LR
  TB1[TB1 Catalogue et rendu par cellule<br/>2 j] --> MN1[MN1 Menu réduit<br/>1,5 j]
  TB1 --> TB2[TB2 Mode Modifier<br/>2 j]
  TB1 --> TB3[TB3 Nouvelles cellules<br/>2 j]
  TB1 --> TB4[TB4 Calculettes<br/>1,5 j]
  MN1 --> R1{{Version + recette<br/>redéployée}}
  TB2 --> R1
  TB3 --> TB5[TB5 Recette et doc<br/>1 j]
  TB4 --> TB5
  R1 --> TB5
  TB5 --> L9[L9.3 Invitation<br/>Nouste Ekilili]
```

MN1 ne dépend de TB1 que pour la table `user_settings` (favoris). TB2, TB3 et TB4 sont indépendants entre eux une
fois TB1 fusionné, et peuvent avancer en parallèle (un fichier de cellules par lot pour éviter les conflits).

---

### TB1 — Catalogue et rendu par cellule · ~2 j · aucun préalable

Objectif : le serveur devient le catalogue ; le tableau actuel est rendu par cellules, à l'identique.

**Serveur**

1. Modèle `UserSettings` (`app/models/user_settings.py`) et **migration Alembic** après `c4d6e8f0a2b4` :
   `user_settings(id, user_id unique, user_email, dashboard, nav_favorites, calculator_inputs, updated_at)`
   (conception § 3.1). Ajout à `app/models/__init__.py`.
2. `app/services/user_settings.py` : `for_current_user()` avec la **règle de reconnaissance** (`user_id` +
   courriel ; courriel seul → réattachement ; `user_id` seul → ignoré), `save(**fields)`, `delete_for(user_id)`
   (appelé au retrait d'un accès).
3. `app/services/dashboard/catalog.py` : `CellType`, registre, `context()` (référentiel, tenue, options,
   intégrations, rôle, `permissions`). Types **existants seulement** : `todo`, `agenda_week`, `result`, `invoiced`,
   `receivables`, `overdue`, `odoo_sales`, `stancer_payouts`, `members`, `budget`, `chart_result`, `chart_sales`,
   `chart_bank` (`period = fy` seulement), `deliveries_todo`.
4. `app/services/dashboard/cells/` : fonctions `data()` qui appellent les services de l'actuel `GET /dashboard`
   (`dashboard_data`, `receivables_summary`, `draft_counts`, `agent_review.counts`, `_stale_deliveries` déplacé dans
   un service).
5. `app/services/dashboard/defaults.py` : défauts par référentiel × rôle. Pour TB1, le défaut **reproduit l'ordre
   du tableau actuel** ; les défauts définitifs (conception § 6.1) arrivent en TB5, quand toutes les cellules
   existent.
6. `app/services/dashboard/layout.py` : lecture (défaut si `null`), filtrage des indisponibles (C-3), validation
   (types, tailles, réglages, 30 cellules, 8 Ko), JSON illisible → défaut + avertissement au journal.
7. `app/api/dashboard.py` (nouveau blueprint) : `GET /dashboard/layout`, `GET /dashboard/cells/<type>`. 404 si le
   type est indisponible. `GET /dashboard` (ancienne) **conservée** jusqu'à TB5.

**Interface**

8. `features/dashboard/cells/registry.tsx` + un composant par type ; `StatTile`, `ChartCard`, `BudgetCard`,
   `AttentionCard`, `AgendaWeekCard` **déplacés** dans `cells/`.
9. `DashboardPage` : `GET /dashboard/layout`, grille CSS 12 colonnes (S = 3, M = 6, L = 12 ; une colonne sous
   768 px), une `useQuery` par cellule (squelette, erreur locale), type inconnu ignoré.

**Tests**

- pytest `tests/test_dashboard_layout.py` : défaut par référentiel et rôle ; filtrage C-3 (intégration désactivée,
  module retiré) ; validation 422 ; JSON illisible → défaut ; livreur → `deliveries_todo` seulement ; 404 sur un
  type indisponible (NFR-5).
- pytest `tests/test_user_settings.py` : les trois cas de la règle de reconnaissance, dont « même `user_id`, autre
  courriel » → jamais lu.
- pytest : chaque `GET /dashboard/cells/<type>` renvoie les **mêmes valeurs** que l'ancien `GET /dashboard` sur la
  même structure (test de non-régression, supprimé avec l'ancienne API en TB5).
- pytest `tests/test_instance_backup.py` étendu : la sauvegarde .zip contient `user_settings`.
- vitest : rendu de la grille depuis un layout simulé ; une cellule en erreur n'empêche pas les autres.
- Migration : `scripts/migrate_instances.py` sur une **copie** de `instance/gep-local` passe sans erreur.

**Point de contrôle TB1** : sur `nouste` et sur une asso, le tableau est identique à l'actuel (comparaison
visuelle) ; temps de chargement mesuré sur `nouste` ; `make check` au vert.

---

### MN1 — Menu réduit, « Toutes les fonctions », favoris · ~1,5 j · après TB1

**Serveur**

1. `app/menu_config.py` : `ESSENTIALS` par référentiel (conception § 6.2), résolution de `a|b`, clés absentes
   ignorées ; fonction `essential_keys(nav, chart, role)`.
2. `session_payload()` : ajoute `nav_essential` et `nav_favorites` (lus dans `user_settings`, nettoyés des clés
   absentes de `nav`) ; `nav` inchangé. Livreur : `nav_essential = null` (l'interface garde son arbre actuel).
3. `PUT /me/nav-favorites` (`app/api/session.py`) : clés de `nav` seulement, 30 au plus ; démo → session Flask.

**Interface**

4. `AppLayout.tsx` : barre latérale = essentiel (libellés de l'arbre, DT-2), section **Favoris**, puis
   **Toutes les fonctions** (`layout-grid`) ; même liste dans le rail NV4 (FR-13). Page active hors liste →
   « Toutes les fonctions » marquée active (FR-12).
5. Page `/fonctions` (`features/functions/FunctionsPage.tsx`, endpoint `functions.index` dans `spa_routes.json`) :
   arbre complet en cartes (pastilles I3), recherche avec repliement des accents (reprendre `fold` de
   `Spotlight.tsx`), épingle par entrée.
6. Palette Ctrl+K : **inchangée** (vérifier qu'elle lit toujours `session.nav`).

**Tests**

- pytest `tests/test_menu_config.py` étendu : `ESSENTIALS` agri en partie double (`entries`) et en simplifiée
  (`simple_operations`) ; clé absente ignorée ; asso, SCI, société.
- pytest : `nav_essential` et `nav_favorites` dans la session ; `PUT /me/nav-favorites` refuse une clé inconnue ;
  favoris propres à chaque structure (récit 4).
- vitest : barre latérale avec essentiel + favoris ; recherche « fermage » dans `/fonctions` ; épingler fait
  apparaître l'entrée.
- e2e (`frontend/e2e/agri.spec.ts`) : le menu d'une exploitation compte 8 entrées + « Toutes les fonctions » ;
  une adresse hors menu reste accessible (FR-11).

**Point de contrôle MN1** : récits 5 et 6 des besoins validés à la main sur `nouste` ; `make check` au vert.

---

### TB2 — Mode « Modifier » · ~2 j · après TB1

**Serveur**

1. `PUT /dashboard/layout` (validation de `layout.py`, 422 avec `fields`), `DELETE /dashboard/layout`.
2. `GET /dashboard/settings-options` : comptes bancaires, emprunts, activités, campagnes, calculettes (listes
   vides permises).
3. Démo (`LYVRE_DEMO`) : `PUT`/`DELETE` écrivent dans la session Flask (au plus 30 cellules), jamais en base.

**Interface**

4. Dépendance `@dnd-kit/core` + `@dnd-kit/sortable` (DT-5) dans `frontend/package.json`.
5. Bouton **Modifier** (`pencil`) → brouillon local ; barre par cellule : poignée, ↑ ↓, taille S M L (tailles
   permises seulement), ⚙ réglages (formulaire généré depuis `settings_schema`), ✕.
6. Tiroir **Ajouter une cellule** : catalogue par famille, descriptions, pastille « Nouveau » (`since` comparé à
   `preferences.changelog_seen`).
7. Barre collante : **Enregistrer**, **Annuler**, **Revenir au tableau par défaut** (confirmation) ; confirmation
   en quittant la page avec un brouillon modifié.
8. Accessibilité : capteur clavier de dnd-kit, annonces en français, libellés des boutons (NFR-3).

**Tests**

- pytest : `PUT` valide puis `GET` identique ; `PUT` d'un type indisponible → 422 ; `DELETE` → défaut ; démo :
  le `PUT` d'un visiteur ne change pas la base.
- vitest : ajouter, retirer, déplacer (↑ ↓), changer de taille, Annuler sans trace, Revenir au défaut.
- e2e : récits 2, 3 et 8 (viewport mobile, ordre modifié par les boutons).

**Point de contrôle TB2** : récits 2, 3, 4 et 8 validés ; mode édition utilisable au clavier seul de bout en
bout ; `make check` au vert.

---

### Jalon R1 — Version et recette redéployée · ~¼ j · après MN1 et TB2

1. Version suivante (`2026.12.4` ou après) : CHANGELOG, `release.py check`, tag.
2. Redéploiement de la recette Lyvre du staging (elle n'a pas encore été redéployée en 2026.12.3).
3. Restauration de Nouste Ekilili **sur la recette** avec cette version (script ou Imports › Sauvegarde Ekylibre,
   administrateur global), puis contrôle du rapport (mêmes contrôles qu'en local le 12/12).

**Point de contrôle R1** : Nouste Ekilili ouvert sur la recette avec le menu réduit et le tableau modifiable.

---

### TB3 — Nouvelles cellules · ~2 j · après TB1 (parallèle à TB2, TB4)

Une sous-étape par cellule, chacune avec `available()`, `data()`, composant, et un test pytest de valeur sur des
données fabriquées :

1. `bank_balance` par compte (`bank_balance.bank_balance`) et `chart_bank` par compte.
2. `vat_due` : solde 4455x − 44567 (`cash.ledger_balance`), assujettis en partie double.
3. `stock` : `stock_tax.totals(fy)`, agri en partie double, inventaire saisi.
4. `pac_aids` : montants attendu et reçu de la campagne (service des aides).
5. `loans` : `loans.remaining_at` + prochaine échéance ; tous ou un emprunt.
6. `chart_margins` : marges par activité (service de `activities.margins`).
7. `period = rolling12` : variante de `dashboard_data` sur 12 mois glissants, pour `chart_result`, `chart_sales`,
   `chart_bank`.

**Point de contrôle TB3** : sur `nouste`, chaque nouvelle cellule affiche une valeur égale à celle de son écran de
détail (solde du compte, inventaire, emprunts…) ; `make check` au vert.

---

### TB4 — Cellules calculettes · ~1,5 j · après TB1 (parallèle à TB2, TB3)

1. `Result.due: date | None` (`app/services/calculators/__init__.py`) ; renseigné par Certiphyto, DUER, TO-DE,
   zonages (`reglementaire.py`, `cartographie.py`).
2. Mémorisation : la route qui exécute une calculette (`app/api/calculators.py`) enregistre
   `calculator_inputs[code] = {values, at}` après un calcul réussi (démo → session) ; plafond 64 Ko, les plus
   anciennes retirées.
3. Type `calculator` (réglage `code`) : groupe A si le module a `prefill` (données manquantes → message et lien,
   sinon `compute`) ; sinon dernières valeurs → `compute` ; aucune valeur → invitation au premier calcul.
   « Aides PAC » et « Sous-activité » en groupe C (DT-4).
4. Composant : titre, 1 ou 2 valeurs de `headline`, date du calcul, ton d'échéance (lichen > 90 j, paille ≤ 90 j,
   brique dépassée), lien vers la calculette ; dans le tiroir, calculettes par catégorie avec leur groupe.

**Tests** : pytest par groupe (A avec données, A avec données manquantes, B avec échéance proche et dépassée,
C sans puis avec simulation) ; la mémorisation garde les valeurs saisies, pas le résultat ; vitest du composant.

**Point de contrôle TB4** : sur `nouste`, cellules « Acomptes de TVA du RSA » (A), « Validité du Certiphyto » (B)
et « Dose de semis » (C) correctes ; `make check` au vert.

---

### TB5 — Défauts définitifs, recette et documentation · ~1 j · après TB3, TB4 et R1

1. `defaults.py` : défauts définitifs de la conception § 6.1 (agri, asso, SCI, société, livreur).
2. Retrait de `GET /dashboard` (DT-6) après vérification : recherche des appels dans l'assistant, le serveur MCP
   (`app/services/agent_tools.py`) et l'interface ; suppression du test de non-régression de TB1.
3. `doc/support/` : fiche « Personnaliser son tableau de bord » et fiche « Retrouver une fonction et épingler un
   favori » (format des fiches LY-xx, statut `publie` après relecture).
4. `doc/multi_tenant.md` : table `user_settings` et règle de reconnaissance.
5. Recette des **8 récits** des besoins, sur `nouste` (agri) et sur une asso, puis sur la recette du staging.
6. Version suivante, redéploiement de la recette, mise à jour du plan de staging (préalable de L9 levé).

**Point de contrôle TB5** : les 8 récits validés sur la recette du staging ; L9.3 peut commencer.

## 2. Récapitulatif

| Lot | Charge | Dépend de | Parallèle avec | Visible pour l'utilisateur |
|---|---|---|---|---|
| TB1 | 2 j | — | — | non (même tableau) |
| MN1 | 1,5 j | TB1 | TB2, TB3, TB4 | menu réduit, `/fonctions`, favoris |
| TB2 | 2 j | TB1 | MN1, TB3, TB4 | « Modifier » |
| R1 | ¼ j | MN1, TB2 | TB3, TB4 | recette redéployée, Nouste restauré |
| TB3 | 2 j | TB1 | MN1, TB2, TB4 | 6 cellules, 12 mois glissants |
| TB4 | 1,5 j | TB1 | MN1, TB2, TB3 | cellules calculettes |
| TB5 | 1 j | TB3, TB4, R1 | — | défauts définitifs, doc |
| **Total** | **~10 j** | | | |

## 3. Risques

| Risque | Effet | Parade |
|---|---|---|
| Valeurs d'une cellule différentes de l'ancien tableau | perte de confiance à la bascule | test de non-régression cellule par cellule contre `GET /dashboard` (TB1), retiré en TB5 seulement |
| Réglages d'un autre utilisateur après restauration ou transfert | fuite de préférences | règle de reconnaissance (`user_id` + courriel) testée dans les trois cas (TB1) |
| Trop de requêtes au chargement (une par cellule) | tableau plus lent (NFR-1) | défauts de 7 à 8 cellules ; mesure sur `nouste` au point de contrôle TB1 ; regroupement possible plus tard sans changer l'interface des cellules |
| Glisser-déposer pénible au doigt ou au clavier | NFR-2, NFR-3 non tenus | boutons ↑ ↓ toujours présents ; capteur clavier de dnd-kit ; e2e mobile |
| Démo : un visiteur modifie le tableau partagé | tableau cassé pour les autres visiteurs | écritures en session en `LYVRE_DEMO`, tests dédiés (TB2, TB4) |
| Conflits entre TB2, TB3, TB4 dans `catalog.py` | fusions pénibles | un fichier de cellules par lot dans `cells/`, enregistrement en une ligne dans `catalog.py` |
| Calendrier L9 | Nouste attend | livrer R1 dès TB1 + MN1 + TB2 ; décider ensuite si TB3 et TB4 attendent (§ 4) |

## 4. Points de décision pendant l'exécution

1. **Après R1** : inviter Nouste Ekilili tout de suite (TB3 et TB4 livrés ensuite), ou attendre TB5 ?
2. **Après le point de contrôle TB1** : si le chargement par cellule est sensiblement plus lent, regrouper les
   cellules simples en une requête (sans changer le catalogue).
