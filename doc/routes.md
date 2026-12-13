# Référence des routes

Toutes les routes nécessitent d'être authentifié (redirection vers `/login` sinon).  
Les formulaires POST sont protégés par un token CSRF (Flask-WTF).

---

## Paramètres communs des listes datées

Les 8 listes datées de l'application (`/entries/`, `/bank-accounts/<id>/transactions`, `/payouts/`, `/payouts/<id>`, `/orders/`, `/customer-invoices/`, `/reconciliation/`, `/imports/odoo/batch/<name>`) acceptent en plus de leurs filtres spécifiques :

| Paramètre | Valeur | Description |
|-----------|--------|-------------|
| `sort` | `asc` ou `desc` (défaut `desc`) | Sens de tri de la colonne date principale |
| `month` | `YYYY-MM` (ex : `2026-03`) | Filtre `WHERE date >= 1er du mois AND date < 1er du mois suivant` |

Le dropdown de mois est alimenté par les **12 mois de l'exercice comptable courant** (`FiscalYear.closed=False` le plus récent). Le clic sur l'en-tête de date bascule `asc ↔ desc` et conserve tous les autres filtres GET en cours (cf. macros `sortable_date_header` / `month_filter_select` dans `templates/_list_helpers.html`).

---

## À propos (`/about`)

Page publique (sans connexion) : présentation de Lyvre, fonctionnalités par domaine, comparaison
avec les logiciels cités par les comparatifs Pennylane (27/04/2026) et Independant.io, vérifiée sur
les sites et centres d'aide des éditeurs le 23/10/2026 (`features/about/competitors.ts` : par case,
note, justification en infobulle et lien vers la page source ; « · » = rien trouvé chez l'éditeur),
comparaison avec les logiciels open source (Dolibarr, Diacamma, Dokos, Tryton, enDI, Invoice Ninja,
Frappe Books ; `features/about/openSourceVendors.ts`, 7 critères en plus : SCI, lettrage, intangibilité,
immobilisations, TVA, facture électronique, SEPA / paiement en ligne ; détail dans
`doc/ref_compta/comparatif_oss_compta.md`), limites actuelles et sources. Liens depuis la page de connexion et le
pied du menu latéral.

---

## Authentification et sélection d'instance

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/login` | Page de la SPA (connexion) ; `?next=` suivi seulement s'il désigne une page de l'application |
| GET | `/select-instance` | Page de la SPA (choix de l'instance) ; connexion exigée |
| GET | `/password` | Page de la SPA (choix du mot de passe) ; connexion exigée ; imposée tant que `must_change_password` (menu utilisateur sinon) |
| GET | `/password/forgot` · `/password/reset?token=` | Pages publiques : demande du lien (« Mot de passe oublié ? » sur la connexion) ; nouveau mot de passe |
| POST | `/api/v1/session/password-forgot` | `{email}` : lien envoyé (SMTP du serveur, `APP_BASE_URL`) si compte actif, une fois toutes les 5 minutes ; réponse identique dans tous les cas |
| POST | `/api/v1/session/password-reset/check` · `/api/v1/session/password-reset` | `{token}` : lien valable ? (`valid`, `email`) · `{token, password}` : nouveau mot de passe (8 caractères au moins) ; jeton signé, 1 heure, une seule fois |
| GET | `/logout` | Détruit la session (login + instance), redirige vers `/login` (lien direct ; la SPA utilise `POST /api/v1/session/logout`) |

Connexion, déconnexion et choix d'instance passent par l'API (`/api/v1/session/*`, ci-dessous). La session ne liste que les instances accessibles à l'utilisateur et renvoie son `role` et ses `permissions` sur l'instance courante.

**Mot de passe à changer** (`users.must_change_password`, compte créé avec un mot de passe initial ou mot de passe fixé par un administrateur) : le hook tenant (`app/tenant.py`, `PASSWORD_CHANGE_ALLOWED`) refuse tout le reste — API 403 `password_change_required`, pages et exports redirigés vers `/password?next=` — sauf la session, la connexion et la déconnexion, `/password` et `POST /api/v1/me/password`, `/about`. La SPA y envoie aussi après la connexion.

## Pages de la SPA

Toutes les pages sont servies par la SPA React + Mantine et listées dans `app/spa_routes.json`
(règle Flask, nom d'endpoint d'origine, `public`). Flask y sert la coquille `templates/spa.html` en
GET ; le routeur React affiche la page, qui lit et écrit par l'API `/api/v1`. Les seules autres
routes Flask servent des fichiers (exports CSV / ODS / XLSX, PDF, pièces jointes, sauvegardes) et
`/logout`.

> Toutes les routes ci-dessous nécessitent d'avoir choisi une instance. Sinon, redirection vers `/select-instance`. Les routes `/users/*` et `/instances/*` font exception : elles ne tapent que dans la méta-base et restent accessibles sans instance sélectionnée.

---

## Utilisateurs (`/users/`) — admin uniquement

Pages de la SPA (liste ; la création / modification s'ouvre dans une fenêtre portée par l'URL) : `/users/`, `/users/new`, `/users/<id>/edit`. API (méta-base, sans instance) :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/users` | Utilisateurs (`is_me` pour le compte connecté, `memberships` : instance et rôle) ; `meta` : instances, rôles |
| POST | `/api/v1/users` | `email` (unique, en minuscules), `password` (obligatoire), `full_name`, `is_admin`, `is_active`, `memberships` (`[{instance_id, role}]`, remplace les accès) ; compte créé avec `must_change_password` |
| PATCH | `/api/v1/users/<id>` | Mêmes champs (`password` vide = inchangé ; fixé pour un autre compte : `must_change_password`) ; `{"is_active"}` seul = activer / désactiver |
| DELETE | `/api/v1/users/<id>` | Supprime (refusé sur soi-même, 409) |

Un admin ne peut pas retirer son propre `is_admin`, se désactiver, ni se supprimer. Les autres
utilisateurs reçoivent 403.

---

## Structure (`/configuration/organization`)

Page de la SPA `/configuration/organization` (modifiable par l'administrateur de l'instance, lisible par tous).

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/organization` | Identité de la structure (créée au besoin avec le nom de l'instance) ; `fec_ready` = SIREN renseigné |
| PUT | `/api/v1/organization` | `name`, `siren` (9 chiffres, clé de Luhn), `rna` (`W` + 9 chiffres), adresse, `purpose`, signataire ; `has_associates` (option de l'instance, base méta) et `associate_interest_rate` (0 à 20 %) ; désactiver le module avec des comptes courants non soldés renvoie un avertissement ; 422 `fields` ; administrateur de l'instance |
| POST | `/api/v1/organization/double-entry` | Passage de la comptabilité simplifiée à la partie double (plans `asso` et `agri`, service `bookkeeping_mode`) → `{bookkeeping, notices}` ; 409 si déjà en partie double ; pas de retour au simple ici ; administrateur de l'instance (403 sinon) ; refusé en démonstration |
| GET | `/api/v1/organization/backup` | Sauvegarde `.zip` (base + pièces jointes) de l'instance **courante** seulement (aucun paramètre), écrite dans un fichier temporaire non conservé puis envoyée en `application/zip` (`<slug>-AAAAMMJJ-HHMMSS.zip`) ; 409 hors SQLite ; journalisée (log applicatif) ; administrateur de l'instance (403 sinon). `GET /api/v1/organization` porte `backup_available` |

## Associés (`/associates/`)

Pages de la SPA `/associates/`, `/associates/new`, `/associates/<id>` ; menu « Associés » si
l'instance a l'option `has_associates`. API (404 `feature_disabled` sans l'option) :

| Méthode | Route | Description |
|---|---|---|
| GET | `/api/v1/associates?at=AAAA-MM-JJ` | Associés : compte courant, solde (créditeur positif), parts et % du capital par nature à la date ; `meta` : total des parts, total des comptes courants, prochain compte 4551…, tiers proposables |
| POST | `/api/v1/associates` | `{entity_id \| new_name, account_code?, interest_rate?, notes?}` ; compte 455 créé au besoin ; administrateur |
| GET | `/api/v1/associates/<id>` | Fiche ; `meta.can_delete`, `meta.account_locked` (compte avec écritures) |
| PATCH | `/api/v1/associates/<id>` | Compte (tant qu'il n'a pas d'écriture), taux, notes ; administrateur |
| DELETE | `/api/v1/associates/<id>` | Retire l'associé (tiers et compte conservés) ; 409 s'il a un historique ; administrateur |

Registre des parts : pages `/share-movements/` (`new`, `<id>/edit`), menu Associés › Registre des parts.

| Méthode | Route | Description |
|---|---|---|
| GET | `/api/v1/share-movements?at=&associate_id=` | Mouvements (jusqu'à la date ; d'un associé) ; `meta` : capital à la date (parts, nominal, capital, solde des 101, avertissements), situation par associé, types, natures, associés |
| POST | `/api/v1/share-movements/preview` | Situation juste après le mouvement saisi (rien n'est enregistré) ; 422 s'il est refusé ; administrateur |
| POST | `/api/v1/share-movements` | `{movement_date, kind, nominal, price, description, lines: [{associate_id, nature, parts signé}]}` en JSON, ou multipart (`payload` + `attachment`) ; erreurs `lines.<i>.<champ>` ; administrateur |
| PATCH / POST | `/api/v1/share-movements/<id>` | Modification (POST : multipart avec nouvelle pièce) ; administrateur |
| DELETE | `/api/v1/share-movements/<id>` | 409 si un mouvement postérieur s'appuie dessus ; administrateur |
| GET | `/api/v1/share-movements/<id>/attachment` | Pièce du mouvement (`parts/AAAA/MM/`) |

Opérations des comptes courants (lot A3) :

| Méthode | Route | Description |
|---|---|---|
| GET | `/api/v1/associates/<id>/statement?start=&end=` | Relevé du compte courant : lignes (origine, montant créditeur positif, solde progressif) |
| GET | `/api/v1/associates/balances-by-year` | Solde de chaque compte courant à la fin de chaque exercice (graphique) |
| POST | `/api/v1/purchases/<id>/associate-payment` | `{associate_id, paid_on}` : facture réglée par l'associé (journal AS, 401 / 455) ; trésorier ; le détail d'une facture porte `associate_payment` (`blocker`, associés) et le règlement (`origin = "associate"`) ; `DELETE /purchases/<id>/payments/<pid>` le défait |
| POST | `/api/v1/purchases` | `paid_by_associate: {associate_id, paid_on}` facultatif : réglée par l'associé après l'enregistrement si elle est comptabilisée (sinon avertissement) |
| GET | `/api/v1/entries/form?bt_id=&associate_id=` | Écriture préremplie depuis une transaction : apport 512 / 455, remboursement 455 / 512 |
| GET / POST | `/api/v1/associate-expenses` | Notes de frais (JSON ou multipart `payload` + `attachment`) : écriture AS charge (+ 44566) / 455 ; trésorier |
| DELETE | `/api/v1/associate-expenses/<id>` | Supprime la note et son écriture (exercice ouvert) |
| GET | `/api/v1/associate-expenses/<id>/attachment` | Justificatif (`frais/AAAA/MM/`) |
| GET | `/api/v1/fiscal-years/<id>/associate-interest` | Intérêts des comptes courants de l'exercice (taux, solde créditeur moyen, intérêts ; écritures passées) |
| POST | `/api/v1/fiscal-years/<id>/associate-interest` | Passe ou remplace les écritures d'intérêts (AS, 6615 / 455, dernier jour) ; exercice ouvert ; administrateur |
| GET | `/api/v1/associates/import/template` | Modèle CSV (`nom;compte;nature;parts;date;nominal;solde;taux`) |
| POST | `/api/v1/associates/import/preview` | Multipart `file` : analyse sans écriture (lignes et erreurs, associés créés ou repris, reprises au registre, soldes à passer ou ignorés, comptes de contrepartie proposés) ; administrateur |
| POST | `/api/v1/associates/import` | Multipart `file`, `counterpart_code` (si des soldes sont à passer) : import tout ou rien ; administrateur |
| GET | `/api/v1/fiscal-years/<id>/allocation-proposal` | Répartition proposée du résultat à affecter entre les associés (pleine propriété + usufruit à la clôture, plus fort reste) |

Page `/associates/import` (menu Associés › Importer (CSV), administrateur) : dépôt, analyse, contrepartie, import.

Clôture : panneau « Intérêts des comptes courants » à l'étape Écritures d'inventaire ; bouton « Répartir entre les
associés » à l'étape Affectation du résultat (lignes modifiables avant l'enregistrement).

Pages `/associate-expenses/` (menu Associés › Notes de frais, partie double) ; bouton « Réglée par un
associé » sur la fiche d'une facture d'achat, option « Payée par un associé » à la saisie, action
« Compte courant d'associé » au rapprochement.

## Accès à l'instance (`/configuration/access/`) — administrateur de l'instance

Page de la SPA `/configuration/access/`. API (instance courante, rôle `admin` ou administrateur global ; sinon 403) :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/access/members` | Membres de l'instance (administrateurs globaux compris, non modifiables) : rôle, compte actif ; `meta.roles` |
| POST | `/api/v1/access/members` | `{user_id \| email, role, full_name?, password?}` : compte existant, sinon créé avec le mot de passe initial (8 caractères au moins, sinon 422 ; à changer à la première connexion) → 201 |
| PATCH | `/api/v1/access/members/<user_id>` | `{role}` ; 409 si l'instance perdait son dernier administrateur |
| DELETE | `/api/v1/access/members/<user_id>` | Retire l'accès (le compte reste) ; même garde |

Rôles et lecture seule de l'expert-comptable : voir [multi_tenant.md](multi_tenant.md#accès-par-instance-et-rôles).

## Instances (`/instances/`) — admin uniquement

Pages de la SPA (méta-base seule, sans instance choisie) : `/instances/` (`/new` et `/<id>/edit` ouvrent la fenêtre de création ou de modification), `/instances/<id>` (`/restore` ouvre la restauration ; section **Accès** : membres et rôles, même instance désactivée), `/instances/import`. La création et l'import (création seulement) ont une section **Utilisateurs et rôles** : lignes « compte existant » (liste de `GET /api/v1/users`, sans les administrateurs globaux, comptes désactivés signalés) ou « nouveau compte » (email, nom, mot de passe initial), avertissement sans administrateur. L'URL d'une base est toujours renvoyée **sans son mot de passe** (`postgresql://u:***@hôte/base`). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/instances` | Instances (slug, libellé, base masquée, plan comptable, statut, SQLite ou non) ; `meta.charts` |
| POST | `/api/v1/instances` | Création (paramètres ci-dessous) → 201 ; 422 `fields` (slug invalide ou pris, libellé, URL en mode manuel, `members.<i>.<champ>`) ; `notices` : « … créée ; 1 compte créé, 2 accès donnés », avertissements (`warning`) |
| GET | `/api/v1/instances/<id>` | Instance et sauvegardes (`filename`, taille, date, pré-restauration, `database_only` pour les anciens `.db`, `download_url`) |
| PATCH | `/api/v1/instances/<id>` | `label`, `is_active`, `bookkeeping` (lot D.5 : simple → double sans reprise, plans `asso` et `agri` ; double → simple refusé, 409, dès qu'une écriture a une ligne hors classes 5, 6, 7) ; vide le cache d'engine de l'instance |
| POST | `/api/v1/instances/<id>/backups` | Sauvegarde `.zip` (base + pièces jointes) → 201 ; 409 hors SQLite |
| DELETE | `/api/v1/instances/<id>/backups/<filename>` | Supprime une sauvegarde (404 si nom invalide ou absent) |
| POST | `/api/v1/instances/<id>/restore` | Multipart `backup_file` + **`confirm` = slug de l'instance** (sinon 422) ; sauvegarde de sécurité `pre-restore-…` créée avant |
| POST | `/api/v1/instances/import` | Multipart `backup_file`, `slug` (déduit du nom sinon), `label`, `members` (JSON, comme à la création) : slug inconnu → **création** (201) avec ses utilisateurs ; slug existant → **restauration**, 409 `confirmation_required` tant que `confirm` ≠ slug ; `members` refusé (422) : une restauration ne touche pas aux accès |
| GET | `/api/v1/instances/<id>/members` | Membres de l'instance, active ou non (comme `/access/members`) ; `meta.roles` |
| POST | `/api/v1/instances/<id>/members` | `{user_id \| email, role, full_name?, password?}` → 201 (mêmes règles que la page Accès) |
| PATCH | `/api/v1/instances/<id>/members/<user_id>` | `{role}` ; 409 si l'instance perdait son dernier administrateur |
| DELETE | `/api/v1/instances/<id>/members/<user_id>` | Retire l'accès ; même garde |

Fichier servi par Flask : `GET /instances/<id>/backups/<filename>/download`. Le nom de fichier doit correspondre à `(pre-restore-)?<slug>-\d{8}-\d{6}\.(zip|db)` (pas de traversée de chemin).

Voir [doc/backups.md](backups.md) pour le workflow utilisateur détaillé.

## Intégrations (`/configuration/integrations/`) — admin uniquement

Pages de la SPA : `/configuration/integrations/`, `/configuration/integrations/<service>`. Services : `stancer`, `odoo`, `smtp`, `qonto` (toutes structures) ; `helloasso`, `ga4`, `facebook` (associations seulement : introuvables, 404, pour une autre structure). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/integrations` | Une entrée par intégration de la structure : statut (Opérationnelle, En erreur, Non testée, À configurer, Désactivée), dernier test, `recommended` (Qonto pour une SCI, HelloAsso pour une association). **Aucun appel réseau.** |
| GET | `/api/v1/integrations/<service>` | Fiche : statut, dernier test, dernière synchronisation suivie, champs (`label`, `input`, `help`, `required`, `secret`, `source` db/env/none, `value` — **toujours vide pour un secret** —, `env_value` pour un non-secret). 404 si service inconnu |
| PUT | `/api/v1/integrations/<service>` | `{values, clear}` : secret vide = valeur conservée, clé dans `clear` = effacée ; non-secret vide = ligne supprimée (repli `.env`). Si l'intégration est activée et complète, **lance son test** |
| POST | `/api/v1/integrations/<service>/enabled` | `{enabled}` : interrupteur de l'instance (base méta) ; prime sur les réglages |
| POST | `/api/v1/integrations/<service>/scopes` | `{scopes}` : périmètre de l'intégration (Qonto : `transactions`, `purchases`, `sales` ; défaut : relevés et achats) ; une partie décochée est traitée comme une intégration désactivée (409 `integration_required` avec `scope`) |
| POST | `/api/v1/integrations/<service>/dismiss` | « Ne plus proposer » une intégration recommandée (encart du tableau de bord) |
| POST | `/api/v1/integrations/<service>/check` | Test de fonctionnement (« Tester maintenant ») ; 409 si désactivée ou incomplète |
| GET | `/configuration/external-connections/` | Ancienne adresse : redirection 301 vers la page de la SPA |

Les actions renvoient la fiche à jour et `notices`. Une intégration est **désactivée par défaut** ; le
repli `.env` ne vaut qu'en développement (`INTEGRATIONS_ENV_FALLBACK`). Une action qui a besoin d'une
intégration répond 409 `integration_required` (avec `service`) si elle est désactivée, 409 `conflict` si
elle est activée mais non configurée (`api.require_integration`). Les méta des écrans exposent
`{enabled, available, message}` (`external_config.state`) : `message` est vide pour une intégration
désactivée (rien à afficher). Session : `instance.integrations = {enabled, proposed}` (`proposed` pour
l'administrateur de l'instance) ; menus « Versements Stancer » et « Odoo » si l'intégration est
activée. Création d'instance : `integrations` (défaut : recommandées), `meta.integrations_by_chart`. Un test (`tests/test_integrations_api.py::test_no_secret_in_any_api_response`) vérifie qu'aucun secret (base ou `.env`) ni mot de passe d'URL de base n'apparaît dans les réponses.

Les valeurs sont stockées dans `external_connections` de la base **tenant** (donc per-instance). Les variables d'environnement `STANCER_*`, `ODOO_*`, `HELLOASSO_*`, `MAIL_*` servent de **repli global** quand la table est vide. Service `smtp` : clés `host`, `port`, `use_tls`, `username`, `password`, `sender` (repli `MAIL_SERVER`/`MAIL_PORT`/`MAIL_USE_TLS`/`MAIL_USERNAME`/`MAIL_PASSWORD`/`MAIL_DEFAULT_SENDER`).

---

**Paramètres de `POST /api/v1/instances` (JSON) :**

| Champ | Obligatoire | Description |
|-------|-------------|-------------|
| `slug` | oui | `^[a-z0-9][a-z0-9-]{0,48}[a-z0-9]$`. Sert de nom de fichier SQLite. |
| `label` | oui | Libellé affiché |
| `provisioning_mode` | oui | `auto` (crée le SQLite local + migrations + seed) ou `manual` (URL fournie) |
| `database_url` | oui en mode manuel | URL SQLAlchemy (SQLite ou Postgres) pointant sur une base **déjà** prête |
| `chart` | non (défaut `asso`) | Plan comptable : `asso` (associations) ou `sci` (SCI). Mémorisé sur l'instance ; en mode `auto`, détermine le référentiel chargé |
| `members` | non | `[{user_id, role} \| {email, full_name?, password, role}]` : accès donnés à la création, comptes créés avec mot de passe initial à changer. Toute la liste est validée **avant** le provisioning (une ligne fausse : rien n'est créé) ; un échec ensuite supprime le fichier SQLite créé |

En mode `auto`, le service `instance_provisioning.provision_sqlite_database` exécute :

1. Validation du slug
2. Refus si `instance/tenants/<slug>.db` existe déjà avec du contenu
3. `flask db upgrade` (subprocess, `DATABASE_URL` surchargé)
4. `python seed_accounts.py <chart>` (subprocess) — charge le plan comptable choisi (783 comptes asso ou 576 comptes SCI) + 6 journaux

Voir [doc/multi_tenant.md](multi_tenant.md) pour le détail de l'architecture.

---

## Plan comptable (`/accounts/`)

Pages de la SPA (liste ; la création / modification s'ouvre dans une fenêtre portée par l'URL) : `/accounts/` (`?q=` : code ou mots du libellé), `/accounts/new`, `/accounts/<id>/edit`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/chart-of-accounts` | Tous les comptes (`is_header`, `parent_code`) ; `meta.types` |
| POST | `/api/v1/chart-of-accounts` | `code` (unique), `label`, `account_type` (`ASSET`, `LIABILITY`, `EQUITY`, `EXPENSE`, `REVENUE`, `TIERS`, `OFFBALANCE`, `OTHER`), `parent_code` |
| PATCH | `/api/v1/chart-of-accounts/<id>` | `label`, `account_type` (le code ne change pas) |

La recherche des listes de saisie reste `GET /api/v1/accounts?q=` (ci-dessous).

---

## Exercices comptables (`/fiscal-years/`)

Pages de la SPA : `/fiscal-years/` (liste ; la création s'ouvre dans une fenêtre portée par l'URL,
`/fiscal-years/new`) et `/fiscal-years/<id>/closing` (**assistant de clôture**, 8 étapes, ouvert par
« Clôturer… » ; consultable par l'expert-comptable). Guide : [Clôturer un exercice](cloture.md). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/fiscal-years` | Exercices, du plus récent au plus ancien |
| POST | `/api/v1/fiscal-years` | `label`, `start_date`, `end_date` (ISO, fin ≥ début), `vat_liable` |
| PATCH | `/api/v1/fiscal-years/<id>` | `vat_liable` (exercice ouvert ; vaut pour les comptabilisations suivantes) |
| GET | `/api/v1/fiscal-years/<id>/closing` | État de l'assistant : `steps` (état, motif, disponibilité), `checks` recalculés, `inventory`, `inventory_options`, `dedicated_funds`, `result`, `opening` (à-nouveaux prévus et portés), `allocation`, `next_fiscal_year`, `events` (historique) |
| POST | `/api/v1/fiscal-years/<id>/closing/<step>` | Étapes 1 à 5 : `{state: done\|skipped\|todo, note}` ; motif ≥ 5 caractères pour `skipped` ; « contrôles » fait refusé s'il reste une anomalie, « FEC » fait refusé si l'essai à blanc échoue |
| POST · DELETE | `/api/v1/fiscal-years/<id>/inventory[/<entry_id>]` | Écriture d'inventaire `{kind, account_code, amount_cents, label, counterpart_code?}` (OD, dernier jour) |
| POST · DELETE | `/api/v1/fiscal-years/<id>/dedicated-funds[/<fund_id>]` | Ressource affectée `{label, kind: subsidy\|contribution\|public_generosity, amount_cents, resource_account_code?, project_id?}` ; suppression si aucun mouvement |
| PUT | `/api/v1/fiscal-years/<id>/dedicated-funds/<fund_id>` | `{project_id}` : projet financé ; chaque fonds de `GET …/closing` porte alors une `suggestion` (dotation ou utilisation d'après les charges du projet) |
| POST | `/api/v1/fiscal-years/<id>/dedicated-funds/<fund_id>/movements` | `{kind: allocation\|use, amount_cents}` : dotation 689x / 19x ou utilisation 19x / 789x |
| DELETE | `/api/v1/fiscal-years/<id>/dedicated-fund-movements/<movement_id>` | Supprime le mouvement et son écriture |
| GET | `/api/v1/fiscal-years/<id>/fec/preview` | FEC à blanc sur l'exercice ouvert (numérotation provisoire annulée) : erreurs, avertissements, relecture, totaux |
| POST | `/api/v1/fiscal-years/<id>/close` | `{final: false}` **clôture provisoire** (trésorier, administrateur ; 422 si une étape 1-5 est à faire) : écritures verrouillées et numérotées. `{final: true}` **clôture définitive** (administrateur) : FEC figé (SHA-256), irréversible |
| POST | `/api/v1/fiscal-years/<id>/reopen` | Administrateur, `{reason}` : clôture provisoire rouverte, numéros retirés, à-nouveaux et extournes de l'exercice suivant supprimés ; 409 si le résultat est affecté ou l'exercice suivant clôturé |
| POST | `/api/v1/fiscal-years/<id>/opening` | `{create_next}` : à-nouveaux (journal AN) et extournes dans l'exercice suivant, créé au besoin ; regénération |
| POST · DELETE | `/api/v1/fiscal-years/<id>/allocation` | `{decided_on, body, lines: [{account_code, amount_cents}]}` : affectation du résultat (OD dans l'exercice suivant) ; DELETE l'annule |
| GET | `/api/v1/fiscal-years/<id>/fec/check` | Contrôles avant export (`errors` bloquantes : SIREN, exercice ouvert, écriture déséquilibrée ou hors dates ; `warnings` : à-nouveaux absents…), puis relecture du fichier produit (`problems`), totaux, nom, empreinte SHA-256, `download_url` |
| GET | `/fiscal-years/<id>/fec` (route Flask) | Téléchargement du FEC (tous les rôles) : fichier figé si l'exercice est clôturé définitivement (409 si son empreinte ne correspond plus), sinon produit à la demande (409 si un contrôle bloque) |

> Une écriture de l'assistant (`INVENTORY`, `DEDICATED_FUND`, `OPENING`, `REVERSAL`,
> `ALLOCATION`) ne se modifie ni ne se supprime depuis les écritures (409) : seulement depuis
> l'assistant.

---

## Journaux (`/journals/`)

Pages de la SPA (liste ; la création / modification s'ouvre dans une fenêtre portée par l'URL) : `/journals/`, `/journals/new`. API : `GET /api/v1/journals`, `POST /api/v1/journals`
(`code` unique, 10 caractères au plus, mis en capitales ; `label`).

---

## Écritures comptables (`/entries/`)

Pages de la SPA : `/entries/` (filtres `fy_id`, `journal_id`, `state` = `draft`|`validated`, `month`, `q`, `sort`, `page`),
`/entries/new` (`?bt_id=` : depuis une transaction bancaire, retour au rapprochement après
l'enregistrement), `/entries/<id>`, `/entries/<id>/edit` ([guide de saisie](saisie_rapprochement.md)). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/entries` | Liste paginée côté serveur (`page`, `per_page` ≤ 200 ; exercice ouvert le plus récent par défaut ; `state` ; `pieces=missing` : écritures sans pièce, hors à-nouveaux, clôture, inventaire, lettrage et contrepassations) ; `attachments` : nombre de pièces jointes ; `meta` : exercices, journaux, mois de l'exercice, `drafts` (brouillards, dont plus de 3 mois) |
| GET | `/api/v1/entries/form` | Préparation du formulaire : options (exercices ouverts, journaux, portée des comptes récents) et valeurs initiales ; `?entry_id=` modification (409 si exercice clôturé ou écriture rapprochée), `?bt_id=` création depuis une transaction (409 si déjà rapprochée) |
| POST | `/api/v1/entries/validate` | Validation à blanc |
| POST / PUT | `/api/v1/entries[/<id>]` | Création (`bank_transaction_id` facultatif : création et rapprochement atomiques) / modification |
| GET | `/api/v1/entries/<id>` | Fiche : journal, exercice, origine, lignes, totaux, `reconciled`, `editable`, `validated`, `validation_number`, `validated_at`, `reversal` / `reverses`, `reversible` |
| DELETE | `/api/v1/entries/<id>` | Supprime l'écriture et **défait d'abord ses rapprochements** (`ledger.delete_entries`) ; 409 si l'exercice est clôturé ou l'écriture validée |
| POST | `/api/v1/entries/validation` | **Valide** (lot F1) `{ids}` ou `{fiscal_year_id, until}` : un lot, numéros à la suite ; 409 `validation_refused` avec `problems` (déséquilibrée, hors exercice) |
| POST | `/api/v1/entries/<id>/reverse` | **Contrepasse** `{date?, reason}` : écriture inverse (source `CANCELLATION`), rapprochement défait ; 409 si vente émise, écriture de l'assistant, déjà contrepassée |
| GET | `/api/v1/entries/<id>/history` | Historique : instantanés (`create`, `update`, `delete`, `validate`, `unvalidate`, `reverse`), auteur, origine |
| GET | `/api/v1/entries/<id>/attachments` | Pièces justificatives (issue #3) : `items` (jointes ; `?removed=1` : aussi les retirées, administrateur), `linked` (pièce de la facture, du décompte, de la note de frais d'origine), `exempt` (écriture sans pièce attendue) |
| POST | `/api/v1/entries/<id>/attachments` | Joint `files` (multipart, PDF / JPEG / PNG, 10 Mo) **en ajout seul**, même sur une écriture validée ou d'un exercice clôturé ; 422 si même fichier déjà joint ou type refusé |
| POST | `/api/v1/entries/<id>/attachments/<pid>/remove` | Retrait tracé `{reason}` (obligatoire) : la pièce et son fichier restent |
| GET | `/api/v1/entries/<id>/attachments/<pid>/file` | Fichier de la pièce (`?download=1`) ; une pièce retirée n'est servie qu'à l'administrateur |
| GET | `/api/v1/fiscal-years/<id>/validation-batches` | Lots de validation (`undoable` : le dernier), `drafts` |
| POST | `/api/v1/fiscal-years/<id>/validation-batches/last/undo` | Administrateur : annule le dernier lot `{reason}` (motif obligatoire) |

| GET | `/api/v1/fiscal-years/<id>/period-lock` | Date de verrouillage (`locked_until`, `first_open_date`) ; `?until=` : aperçu (`drafts`, `problems`) |
| POST | `/api/v1/fiscal-years/<id>/period-lock` | `{until}` : verrouille (lot F2), brouillards de la période validés (lot `lock`) ; 422 si la date recule ou sort de l'exercice ; 409 avec `problems` |
| GET · POST | `/api/v1/fiscal-years/<id>/closing/prepaid` | Propositions de charges / produits constatés d'avance (lot F4) ; POST `{items: [{key, amount_cents?}]}` : écritures d'inventaire (`source_ref` = clé) |
| POST | `/api/v1/imports/fec/analyze` · `/api/v1/imports/fec` | Administrateur, multipart `file`, `mappings` (JSON `{clé: account_id}`) ; import : `mode=history` (`start_date`, `end_date`) ou `opening` (`fiscal_year_id`) ; 409 `import_refused` avec `problems` (lot F6). `file` peut être une archive zip « FEC + pièces » (issue #3) : analyse `pieces` (`matched`, `ambiguous`, `orphans`), import `pieces` (`attached`, `left`) |
| POST | `/api/v1/fiscal-years/<id>/attachments/match` | Dépôt groupé (issue #3) : `files` (fichiers ou zip) mis en attente et appariés par PieceRef ; `items` (`token`, `status` : `matched`, `ambiguous`, `orphan`, `duplicate`, `invalid`, `candidates`), `counts` ; rien n'est rattaché |
| POST | `/api/v1/fiscal-years/<id>/attachments/attach` | `{items: [{token, entry_id}]}` confirmés : `attached`, `skipped` (déjà jointes), `errors` |
| POST | `/api/v1/imports/sheet/analyze` · `/api/v1/imports/sheet` | Administrateur, multipart `file`, `columns` (JSON champ → en-tête), `mappings`, `profile_name` |
| GET · DELETE | `/api/v1/import-profiles[/<id>]`, `/api/v1/account-mappings[/<id>]` | Profils de colonnes et correspondances mémorisés |
| GET · POST | `/api/v1/assets` | Registre (fiches de premier niveau, `?status=`), création (lot F5) ; `meta` : comptes 2x, méthodes, états, `enabled` |
| GET · PATCH · DELETE | `/api/v1/assets/<id>` | Fiche avec tableau d'amortissement ; modification ; suppression (sans dotation ni écriture) |
| POST | `/api/v1/assets/<id>/in-service` | `{date, account_id}` : 2x / 23x |
| POST | `/api/v1/assets/<id>/dispose` | `{date, kind: sold\|scrapped, price_cents?, sale_id?}` |
| POST | `/api/v1/purchases/<id>/lines/<line_id>/asset` | Fiche préremplie depuis une ligne d'achat 2x |
| GET · POST · DELETE | `/api/v1/fiscal-years/<id>/closing/depreciation` | Dotations de l'exercice ; passer / repasser ; retirer |
| GET | `/api/v1/fiscal-years/<id>/assets/annex` | Tableau de l'annexe par compte |
| GET | `/api/v1/lettering/accounts` | Comptes lettrables mouvementés (`open_lines`, `open_balance_cents`), `gap_threshold_cents` (lot F3) |
| GET | `/api/v1/lettering/accounts/<id>/lines` | `?state=open\|lettered\|all` ; lignes avec leur lettrage, `open_balance_cents` |
| GET | `/api/v1/lettering/accounts/<id>/proposals` | Propositions (`pair`, `combination`) |
| POST · DELETE | `/api/v1/lettering[/<id>]` | `{line_ids, gap?, proposal?}` lettrer (409 : comptes différents, non lettrable, déjà lettrée, écart au-delà du seuil) ; délettrer |
| POST | `/api/v1/lettering/reprise` | Administrateur : lettrage des pièces déjà payées |
| GET · PUT | `/api/v1/account-roles` | Comptes par défaut `{roles: {role: account_id\|null}, lettering_gap_cents}` (PUT : administrateur) |
| POST | `/api/v1/fiscal-years/<id>/period-lock/rewind` | Administrateur : `{until \| null, reason}` recule ou retire le verrou |
| GET · POST | `/api/v1/loans` | Registre des emprunts (F7a), création ; `meta` : périodicités, modes, différés, comptes 16 / 66 / 61-62 ; `reconciliation` de l'exercice (`?fy_id=`) |
| GET · PATCH · DELETE | `/api/v1/loans/<id>` | Fiche avec tableau d'amortissement et totaux ; modification (régénère un tableau calculé) ; suppression |
| POST | `/api/v1/loans/<id>/bank-schedule` | Tableau de la banque collé `{text, dry_run?}` ; aperçu (`count`, `warnings`, `totals`) ou remplacement |
| POST | `/api/v1/loans/<id>/computed-schedule` | Retour au tableau calculé depuis la fiche |

Toute modification ou suppression d'une écriture validée, par n'importe quelle route, est refusée
(409, code `entry_validated`) par la garde `ledger_guard` ; une écriture datée dans la période
verrouillée aussi (409, code `period_locked`, `first_open_date`).
| PUT | `/api/v1/entries/<id>/lines/<line_id>/project` | `{project_id}` (null : aucun) : projet d'une ligne, même sur une écriture rapprochée ; 409 si exercice clôturé ou écriture de l'assistant |
| PUT | `/api/v1/entries/<id>/lines/<line_id>/vat` | `{vat_code, vat_base_cents}` (code vide : aucun) : code de TVA d'une ligne (lot T2), même rapprochée ; 422 code inconnu, 409 écriture validée (contrepasser) ou exercice clôturé |
| POST | `/api/v1/entries/<id>/lines/<line_id>/split` | **Ventilation** `{parts: [{project_id, amount_cents}]}` (≥ 2 parts, total = montant de la ligne) : lignes de même compte et même sens ; 409 sur la ligne rapprochée elle-même |
---

## Comptes bancaires (`/bank-accounts/`)

Pages de la SPA : `/bank-accounts/`, `/bank-accounts/new`, `/bank-accounts/<id>/edit` (fenêtre),
`/bank-accounts/<id>/transactions` (légende-filtre des feux `light`, filtre « Débit sans facture », mois ;
carte Qonto avec synchronisation, date de début, détachement ; carte Relevés de compte),
`/bank-accounts/<id>/counterparties`, `/bank-accounts/qonto` (admin). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/bank-accounts` | Comptes (compte 512, Qonto, nombre de transactions et à rapprocher) ; `meta.gl_accounts` (51… hors regroupement), état de Qonto |
| POST / PATCH | `/api/v1/bank-accounts[/<id>]` | `label`, `iban` (espaces retirés), `account_id` (compte 51…) |
| DELETE | `/api/v1/bank-accounts/<id>` | 409 si des transactions ou des relevés de compte y sont liés |
| GET | `/api/v1/bank-accounts/<id>` | Compte, dernière synchronisation Qonto (`qonto_job`), nombre de contreparties à valider, transactions annulées encore rapprochées, mois de l'exercice |
| GET | `/api/v1/bank-accounts/<id>/transactions` | `status` = `unreconciled` (défaut) / `reconciled` / `all`, `month`, `sort`, `missing=1`, `no_invoice=1`, `light=green\|orange\|red` ; chaque transaction porte justificatif, tiers, écriture, factures d'achat payées et de vente encaissées, `sale_proposals`, `light` / `light_reasons`, `category_display` ; `lights` = nombre de lignes par feu avant le filtre `light` |
| GET | `/api/v1/bank-accounts/<id>/statements` | Relevés : mois de l'exercice en cours (manquants compris) et relevés stockés, état de Qonto, `upload` (`first`, `last` en AAAA-MM, `qonto_from` ; nul pour une caisse), `removed` (relevés retirés, administrateur) |
| POST | `/api/v1/bank-accounts/<id>/statements/fetch` | Récupère les relevés Qonto des mois terminés de l'exercice (écriture) |
| POST | `/api/v1/bank-accounts/<id>/statements` | Dépôt d'un relevé PDF (multipart `period` AAAA-MM, `file`) pour tout mois passé (compte Qonto : avant son premier relevé Qonto) ; remplace celui du mois, sauf sur un exercice clôturé (422 : retrait d'abord) |
| POST | `/api/v1/bank-accounts/<id>/statements/<sid>/remove` | Retrait tracé (`{reason}` obligatoire) ; la ligne et le fichier restent (issue #3) |
| GET | `/bank-statements/<id>.pdf` | PDF du relevé (tous les rôles ; relevé retiré : administrateur) |
| GET | `/fiscal-years/<id>/accountant-archive.zip` | Archive pour l'expert-comptable : FEC (s'il peut être produit), relevés de l'exercice, LISEZMOI |
| GET | `/api/v1/qonto/accounts` | (admin) Comptes Qonto de l'organisation (lecture seule) avec rattachement et compte proposé (même IBAN) ; `error` lisible, secrets masqués |
| POST | `/api/v1/qonto/accounts/link` | (admin) `qonto_account_id`, `mode` = `existing` (+ `bank_account_id`) ou `new` (+ `label`, `gl_account_id`), `sync_from` |
| PATCH / DELETE | `/api/v1/bank-accounts/<id>/qonto` | (admin) Date de début (reculer relance une synchronisation complète, sans doublon) / détacher (transactions conservées) |
| POST | `/api/v1/bank-accounts/<id>/qonto/sync` | Synchronisation en arrière-plan (lecture des transactions Qonto) → `job`, suivi par `/api/v1/jobs/<id>` |
| GET | `/api/v1/bank-accounts/<id>/counterparties` | Contreparties de débits sans tiers, regroupées |
| POST | `/api/v1/counterparties` | `action` = `create` (+ `name`) / `link` (+ `entity_id`) / `ignore`, `key`, `label` |


**Caisses (lot D.1)** — un compte de nature `cash` (compte 53x, sans IBAN ni relevé) : page
`/bank-accounts/<id>/cash` (mouvements, solde courant, saisie, dépôt en banque). Les caisses sont
exclues du rapprochement, de l'import OFX et du rattachement Qonto. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/bank-accounts/<id>/cash` | `?start=&end=` : lignes du compte de caisse (à-nouveaux du premier exercice seulement), solde d'ouverture et courant, comptes bancaires de dépôt |
| POST | `/api/v1/bank-accounts/<id>/cash` | `{date, label, direction (in\|out), amount_cents, account_id, project_id?}` : écriture au journal CA (53x contre le compte choisi) ; refus si la caisse deviendrait négative ou si la contrepartie est un compte de trésorerie |
| POST | `/api/v1/bank-accounts/<id>/cash/deposit` | `{date, amount_cents, bank_account_id, label?}` : dépôt d'espèces en deux écritures par le compte 581 (CA : 581 / 53x ; BQ : 512 / 581) |

Les listes de comptes portent `kind`, `balance_cents` (solde comptable cumulé, à-nouveaux du premier
exercice compris) et `balance_at` (sa date : celle du solde bancaire, fin de l'exercice affiché au plus
aujourd'hui) ;
`meta.cash_accounts` propose les comptes 53x.
---

## Projets (`/projects/`)

Pages de la SPA : `/projects/`, `/projects/new`, `/projects/<id>/edit` (Compta › Projets). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/projects` | Projets (archivés en dernier) avec charges (6), produits (7), résultat et nombre de lignes ; `?fiscal_year_id=` limite à un exercice |
| GET | `/api/v1/projects/options` | Projets actifs pour les listes de choix |
| POST · PUT | `/api/v1/projects[/<id>]` | `{name, description, start_date, end_date, manager, archived}` ; nom unique (sans casse), fin ≥ début |
| GET · DELETE | `/api/v1/projects/<id>` | Fiche ; suppression refusée (409) si le projet est utilisé : l'archiver |
| GET | `/api/v1/projects/<id>/statement` | **Compte de résultat du projet** `?start=&end=` (défaut : dates du projet, sinon exercice en cours) : charges et produits par compte, détail des lignes avec la facture d'achat jointe (`document_url`), totaux, `export_url` |
| GET | `/projects/<id>/statement.xlsx` (route Flask) | Export tableur (feuilles « Compte de résultat » et « Détail ») ; page SPA `/projects/<id>/statement` imprimable (PDF) |

Le projet se saisit aussi dans l'éditeur d'écriture (colonne « Projet » si l'instance a des projets ;
`project_id` dans `lines` et dans `GET /api/v1/entries/form`), sur la fiche d'une écriture (affecter,
ventiler), sur les lignes de facture d'achat (`project_id` des `rows`, `meta.projects`) et dans les
règles.

---

## Prévisionnel de trésorerie (`/treasury/forecast`)

Page de la SPA (Banque › Prévisionnel) : 12 mois glissants à partir du mois en cours (graphique,
tableau mois × nature, détail d'un mois), saisies manuelles ; alerte de solde négatif aussi au
tableau de bord. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/cash-forecast` | `accounts` (solde comptable hors à-nouveaux + transactions non comptabilisées ; caisses 53), `opening_cents`, `months` (`inflows` / `outflows` par nature : factures clients, factures d'achat, budget restant, saisies manuelles ; `details`), `first_negative`, `items` ; `?today=` pour simuler une date |
| POST · PUT · DELETE | `/api/v1/cash-forecast/items[/<id>]` | `{date, label, amount_cents (positif : encaissement), repeat_monthly_until?, bank_account_id?}` |

---

## Reçus fiscaux — paramètres (`/configuration/receipts`)

Page de la SPA (Configuration › Reçus fiscaux, plan associatif seulement) : avertissement de
responsabilité, mentions requises (identité, adresse, objet, signataire, signature, éligibilité,
articles du CGI, comptes de dons), éligibilité, comptes de dons, mode d'émission, signature,
déclaration et activation. Lecture pour tous, modification par l'administrateur de l'instance ;
404 pour une SCI. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/receipts/settings` | Paramètres, `readiness` (mentions requises : `ok`, écran où compléter), comptes de dons couverts, options |
| PUT | `/api/v1/receipts/settings` | `{enabled, eligibility (general_interest\|public_utility\|other), eligibility_detail, rescrit_ref, cgi_articles (200, 238bis, 978), donation_prefixes (comptes 7…), default_mode (annual\|single), acknowledged}` ; activation refusée (422) tant qu'une mention manque ou sans déclaration ; changer l'éligibilité efface la déclaration |
| POST · DELETE | `/api/v1/receipts/settings/signature` | Image PNG / JPEG ≤ 500 Ko (`signature`, multipart) rangée dans `uploads/<slug>/recus/` ; la retirer désactive les reçus |
| GET | `/receipts/signature` (route Flask) | Image de la signature (aperçu) |

**Émission (B.2)** — page `/receipts/` (Dons › Reçus fiscaux : à émettre, reçus émis, dons en nature) :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/receipts?year=` | Reçus émis de l'année civile (numéro, donateur figé, montant, statut, `pdf_url`) ; `meta.enabled` |
| GET | `/api/v1/receipts/candidates?year=` | Dons non encore repris sur un reçu émis, par donateur (`problems` : nature, adresse, SIRET d'une entreprise) ; `unassigned` (lignes sans donateur) ; tiers proposés |
| POST | `/api/v1/receipts/issue` | `{year, entity_ids?, mode? (annual\|single)}` : contrôles immédiats puis émission **en arrière-plan** (202, job `donation_receipts`, notification de fin ; résultat `issued`, `refused`, `numbers`, `errors`) ; un reçu annuel par donateur ou un par don ; numéro `AAAA-NNNNN` réservé dans la transaction (pas de trou si l'émission échoue) ; PDF figé (SHA-256) |
| POST | `/api/v1/receipts/send` | `{ids}` ou `{year}` (reçus émis non envoyés dont le donateur a un email) : envoi par email, PDF joint, en arrière-plan (job `donation_receipts_send`) ; 409 si SMTP non configuré |
| POST | `/api/v1/receipts/<id>/cancel` | `{reason (≥ 5 caractères), reissue}` : annulation tracée, jamais de suppression ni de renumérotation ; les dons redeviennent à reprendre, ou sont aussitôt réémis sous un nouveau numéro (`replaced_by`) |
| GET | `/api/v1/receipts/summary?year=` | **État annuel** : reçus émis / annulés (nombre, montant), par type de donateur et nature, envoyés, dons comptabilisés = repris sur un reçu + encore à reprendre ; `export_url` |
| GET | `/receipts/summary.xlsx?year=` (route Flask) | État annuel en tableur (synthèse et liste des reçus) |
| PUT | `/api/v1/receipts/lines/<line_id>/donor` | `{entity_id}` : donateur d'une ligne de don (409 si déjà sur un reçu émis) |
| GET · POST · DELETE | `/api/v1/receipts/in-kind[/<id>]` | Dons en nature `{entity_id, date, description, valuation_cents, valuation_method}` (suppression refusée s'il figure sur un reçu émis) |
| GET | `/receipts/<id>.pdf` (route Flask) | PDF figé à l'émission ; 409 si son empreinte ne correspond plus |

---

## Comptabilité simplifiée — catégories (`/configuration/categories`)

Mode de tenue de l'instance (`instances.bookkeeping`, `double` / `simple`, choisi à la création ;
simple réservé aux plans associatif et agricole, `asso` et `agri` — micro-BA ; passage en partie
double par l'administrateur de la structure, `POST /api/v1/organization/double-entry`) : en mode simple, les menus de partie double (écritures,
journaux, plan comptable, balance, grand livre, bilan, compte de résultat, rapprochement, catalogue,
factures d'achat) sont masqués (`menu_config`, clé `bookkeeping`). La session porte
`instance.bookkeeping`. Page Configuration › Catégories (mode simple ; chaque catégorie correspond à un
compte du plan associatif ou agricole). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/simple-categories` | Catégories (créées depuis le plan au premier accès), `usage`, comptes 6 / 7 proposés |
| POST · PUT | `/api/v1/simple-categories[/<id>]` | `{label, kind (income\|expense), account_id, active}` ; recette sur un compte 7, dépense sur un compte 6 |
| POST | `/api/v1/simple-categories/<id>/move` | `{direction: up\|down}` |

---

## Recettes et dépenses (`/simple/`, comptabilité simplifiée)

Page de la SPA (menu « Recettes et dépenses », mode simple) : opérations de l'exercice ou du mois
(filtres sens, catégorie), totaux, saisie et modification en fenêtre sans débit ni crédit, onglet
« Relevé à catégoriser ». Dans le formulaire des règles, la catégorie remplace le compte. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/simple/operations` | `?fiscal_year_id=&month=AAAA-MM&kind=&category_id=&bank_account_id=&project_id=` : lignes 6 / 7 des écritures touchant la trésorerie (catégorie, compte, tiers, projet, rapprochée, modifiable) et totaux ; options de saisie |
| POST · PUT · DELETE | `/api/v1/simple/operations[/<entry_id>]` | `{date, label, amount_cents, category_id, bank_account_id, entity_id?, project_id?}` : écriture `SIMPLE` à deux lignes (trésorerie / compte de la catégorie) ; rapprochée : date, montant et compte figés, catégorie du même sens |
| GET | `/api/v1/simple/to-categorize` | Transactions bancaires importées non rapprochées |
| POST | `/api/v1/simple/to-categorize/<transaction_id>` | `{category_id, label?, entity_id?, project_id?}` : opération créée et rapprochée (encaissement → recette, débit → dépense) |

---

## États de la comptabilité simplifiée (`/simple/reports`)

Page de la SPA (menu « États », mode simple) : compte de résultat par catégorie (N / N-1) et
situation de trésorerie ; impression. Dans Compta › Paramètres comptables › Exercices, en mode simple, « Verrouiller » /
« Déverrouiller » remplacent l'assistant de clôture et le FEC. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/simple/reports/income-statement?fiscal_year_id=` | Recettes et dépenses par catégorie (comptes sans catégorie sous leur numéro), N et N-1, totaux, résultat |
| GET | `/api/v1/simple/reports/treasury?fiscal_year_id=` | Soldes début / fin d'exercice de chaque compte bancaire et caisse, cumulés depuis l'origine (hors à-nouveaux), résultat |
| POST | `/api/v1/fiscal-years/<id>/lock` | `{locked}` : verrouillage simple (mode simple seulement, 409 sinon) ; déverrouiller : administrateur de l'instance, refusé si un FEC a été figé. En mode simple, `/close` est refusé (409) |

---

## Budget (`/budget/`)

Pages de la SPA : `/budget/tracking?fiscal_year_id=&project_id=&as_of=` (Compta › Suivi budgétaire :
synthèse, graphique des charges, tableau par poste, impression, export ; carte « Budget » au tableau de
bord quand l'exercice a un budget général) et `/budget/?fiscal_year_id=&project_id=` (Compta › Budget) : grille comptes × mois,
budget général ou d'un projet, saisie annuelle (répartie par douzièmes) ou mensuelle, copie de
l'exercice précédent à relire avant d'enregistrer. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/budgets/<fy_id>` | `?project_id=` (vide : budget général) : `months`, `rows` (`mode` annual\|monthly, `months`, `total_cents`), `totals`, options de comptes (6 et 7, regroupements compris) et de projets |
| PUT | `/api/v1/budgets/<fy_id>` | `{project_id, rows: [{account_id, annual_cents} \| {account_id, months: [...]}]}` : remplace le budget du périmètre ; 422 si compte hors classes 6/7, doublon, ou compte qui en regroupe un autre |
| GET | `/api/v1/budgets/<fy_id>/tracking` | **Suivi** `?project_id=&as_of=` (défaut : aujourd'hui, borné à l'exercice) : par poste prévu (année), prévu à date (mois entamés), réalisé à date (par préfixe ; lignes du projet si filtré), écart, taux ; réalisé hors budget regroupé à 3 chiffres ; `summary`, `export_url` |
| GET | `/budget/tracking.xlsx` (route Flask) | Export tableur du suivi (`fiscal_year_id`, `project_id`, `as_of`) ; tous les rôles |
| GET | `/api/v1/budgets/<fy_id>/copy` | `?source=budget\|actual&project_id=` : grille proposée d'après l'exercice précédent (réalisé regroupé au compte à 3 chiffres), non enregistrée |

---

## Catalogue (`/products/`)

Pages de la SPA (liste ; la création / modification s'ouvre dans une fenêtre portée par l'URL) : `/products/` (`?archived=1`), `/products/new`, `/products/<id>/edit`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/products` | Produits actifs (`?archived=1` : archivés aussi), `usages` ; `meta` : sens, comptes 6 et 7 |
| POST | `/api/v1/products` | `name`, `reference`, `kind` (`purchase`/`sale`/`both`), `purchase_account_code` (6…), `sale_account_code` (7…), `vat_rate` (« 20 », « 5,5 ») |
| PATCH | `/api/v1/products/<id>` | Mêmes champs ; `{"active"}` seul = archiver / réactiver |
| DELETE | `/api/v1/products/<id>` | Supprime un produit **inutilisé** (sinon 409) |

---

## Factures d'achat (`/purchases/`)

Pages de la SPA : `/purchases/` (filtres `q`, `source` (`qonto` / `manual`), `state` (`to_complete`/`ready`/`posted`), `status` (statut Qonto), `entity_id`, `unpaid=1`, `no_supplier=1`, `hidden=1`, `month`, `sort`), `/purchases/new` (`?manual=1` : sans fichier), `/purchases/<id>`, `/purchases/<id>/edit`, `/purchases/settlements`, `/purchases/suppliers`. Les champs de saisie gardent le format texte du formulaire (montants « 39,99 », `entity_id` = id, `new` ou vide). API :

| Méthode | URL | Description |
|---|---|---|
| GET | `/api/v1/purchases` | Liste (mêmes filtres, 500 au plus) ; `meta` : compteurs des bandeaux (`to_complete`, `to_review`, `to_replace`, `supplier_proposals`, `hidden`, `without_supplier`, `ready`), fournisseurs, états, statuts Qonto, mois, synchronisation (`from`, `synced_at`, dernier `job`), état de Qonto |
| POST | `/api/v1/purchases/sync` | Synchronisation des factures Qonto en arrière-plan → `job` (409 si Qonto indisponible) |
| PATCH | `/api/v1/purchases/sync-from` | **Admin.** `sync_from` ; reculer la date remet le curseur à zéro (relecture complète, sans doublon) |
| POST | `/api/v1/purchases/post-ready` | Comptabilise toutes les factures prêtes (puis leurs règlements) |
| GET | `/api/v1/purchases/form-options` | Tiers, produits d'achat (compte, taux), comptes de charge, état de Qonto (`upload` : envoi possible) |
| POST | `/api/v1/purchases/read` | Multipart `invoice_file` (PDF, JPEG, PNG ≤ 10 Mo) : mise en attente et lecture → `token`, `preview` (`url`, `mime`), `form` (`values`, `checks` à vérifier, `rows`, `warnings`, `source` `facturx`/`text`/`ocr`/`none`) ; 422 si refusé |
| POST | `/api/v1/purchases/stage` | Multipart `invoice_file` : mise en attente sans lecture (remplacement de la pièce) → `token`, `preview` |
| POST | `/api/v1/purchases` | Création : en-tête (`entity_id`, `new_name`, `supplier_name`, `supplier_vat`, `supplier_siret`, `supplier_iban`, `invoice_number`, `issue_date`, `due_date`, `is_credit_note`, `untaxed`, `tax`, `total`), `rows` (`product_id`, `account_code`, `label`, `untaxed`, `vat_rate`, `vat`), `token` facultatif, `send_to_qonto` (dépôt de la pièce dans Qonto, si configuré) → 201 `item.url` ; 422 `fields.form` (liste) ; 409 `duplicate` + `duplicates`, sauf `confirm_duplicate` |
| GET | `/api/v1/vat-returns?fiscal_year_id=` | Lot T3 : mois de l'exercice déclarant (défaut : le plus récent) — statut (`to_prepare`, `in_progress`, `validated`, `declared`), échéance, retard, déclaration |
| GET | `/api/v1/vat-returns/preview?period=AAAA-MM` | Cases (figées si validée, sinon calculées), détail par code, contrôles, crédit reporté, TVA due ou crédit |
| GET | `/api/v1/vat-returns/lines?period=&box=` | Lignes d'écriture qui composent une case |
| POST | `/api/v1/vat-returns` | `{period}` : valider (brouillards validés, cases figées, liquidation) ; 409 si un contrôle bloque |
| POST | `/api/v1/vat-returns/<id>/unvalidate` · `/declare` | Annuler la dernière validation non déposée ; `{declared_on, reference}` déposée (liquidation validée, mois verrouillé, dans l'ordre) |
| GET (Flask) | `/vat-returns/<AAAA-MM>.pdf` · `.xlsx` | Déclaration à saisir sur TeleDEC (projet si non validée) |
| POST | `/api/v1/bank-transactions/<id>/purchase-draft` | Justificatif d'une transaction Qonto (débit, pièce jointe, sans facture ni rapprochement) téléchargé et lu : `token`, `preview`, `form` prérempli, `transaction` ; 409 si la transaction ne s'y prête pas, 502 si Qonto refuse. `POST /purchases` accepte ensuite `bank_transaction_id` (facture reliée avant comptabilisation, pas d'envoi à Qonto) ; les transactions listées portent `purchase_from_attachment` |
| PUT | `/api/v1/purchases/<id>/vat-regime` | `{vat_regime}` (`fr`, `eu`, `world`, vide : celui du fournisseur) d'une facture non comptabilisée (lot T2), puis comptabilisation si elle est prête ; 409 si comptabilisée |
| GET | `/api/v1/purchases/<id>` | Fiche : `item` (état et motifs, montants, pièce, écriture, envoi Qonto), exercice, `lines` (saisie) et `lines_view`, `payments` (état), `awaiting_payment` (restant à régler > 0), `paid_cents`, `remaining_cents`, `suggestions` (transactions d'un montant au plus égal au restant ; `exact` : égal au restant ; `rule` : déjà passée par une règle), `match_window`, `can_send` |
| GET | `/api/v1/purchases/<id>/header` | En-tête d'une facture saisie non comptabilisée (sinon 409), aperçu de la pièce, `can_replace_attachment` |
| PATCH | `/api/v1/purchases/<id>` | Modifie cet en-tête (mêmes champs et erreurs que la création ; `token` remplace la pièce, refusé si déjà envoyée à Qonto) |
| PUT | `/api/v1/purchases/<id>/lines` | `rows` ; 422 si invalide ; comptabilise si complète |
| POST | `/api/v1/purchases/<id>/post` | Comptabilise une facture prête (422 sinon) |
| POST | `/api/v1/purchases/<id>/unpost` | Supprime l'écriture d'achat et réapplique les données Qonto |
| DELETE | `/api/v1/purchases/<id>` | Supprime la facture, son écriture d'achat et sa pièce ; 409 si elle est validée dans Qonto, liée à un paiement ou à un avoir, ou dans un exercice clôturé |
| POST | `/api/v1/purchases/<id>/qonto` | **Écrit dans Qonto** : envoie (ou renvoie après échec) la pièce d'une facture saisie ; 409 si Qonto indisponible ou envoi impossible |
| POST | `/api/v1/purchases/<id>/payments` | `bank_transaction_ids` (ou `bank_transaction_id`) : règle une facture saisie par une ou plusieurs transactions (sens attendu, pas avant la date − 5 j, total ≤ restant) ; un règlement 401 / banque rapproché par transaction |
| DELETE | `/api/v1/purchases/<id>/payments/<payment_id>` | Défait un règlement hors Qonto (écriture supprimée, rapprochement défait) |
| GET | `/api/v1/purchases/settlements` | `replaceable` (écritures de règle) et `manual` (rapprochements manuels à vérifier) |
| POST | `/api/v1/purchases/settlements/replace` | `transaction_ids` : remplace les écritures de règle par des règlements 401 / banque |
| GET | `/api/v1/purchases/suppliers` | Fournisseurs des factures à valider (nom, nombre, total, période, TVA, IBAN, tiers proches) ; `meta.entities` |
| POST | `/api/v1/purchases/suppliers` | `{action: create\|link\|ignore, key, label, name?, entity_id?}` : vaut pour ses factures et ses transactions sans tiers |

Fichiers servis par Flask : `GET /purchases/<id>/attachment` (`inline` ; `?download=1` : téléchargement), `GET /purchases/staged/<token>` (pièce en attente).

## Imports (`/imports/`)

### Import OFX

Page de la SPA `/imports/ofx` (`?bank_account_id=` présélectionne le compte, dépôt glisser-déposer).
`POST /api/v1/imports/ofx` (multipart : `bank_account_id`, `ofx_file` `.ofx` / `.qfx`) insère les
transactions non dupliquées puis règle les factures d'achat saisies en attente dont le débit est
unique (`purchase_settlement.auto_match`), encaisse les factures de vente (`sale_settlement.auto_match`),
puis applique les règles de catégorisation aux nouvelles transactions (`rules_engine.apply_rules`, comme
la synchro Qonto) ; réponse `result` (`imported`, `duplicates`, `errors`, `matched`, `settled`,
`rules_matched`, `rules_posted`) et `notices`. Fichier illisible, ou caisse : 422.

### Import Odoo

Pages de la SPA : `/imports/odoo` (dépôt du CSV, lots importés), `/imports/odoo/batch/<batch_name>` (`?month=`, `?sort=`). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/imports/odoo` | Lots importés (`name`, `lines`, `url`) |
| POST | `/api/v1/imports/odoo` | Multipart `csv_file` (export Odoo : `name`, `invoice_date`, `partner_id/name`, `product_id/name`, `price_subtotal`, `price_total`, `account_id/code`), `batch_name` facultatif (généré si vide, 50 caractères) → `result` (`batch`, `imported`, `errors`, `preview`, `url`) ; 422 si fichier absent ou illisible |
| GET | `/api/v1/imports/odoo/batches/<batch_name>` | Lignes du lot (montants, compte, `entry_url` si comptabilisée) |

---

## Ventes (`/sales/`) — module Ventes, lot S1

Pages : `/sales/` (liste), `/sales/new`, `/sales/<id>`, `/sales/<id>/edit` ; réglages : Configuration ›
Structure, onglet Facturation (`/configuration/organization?tab=billing`). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/sales` | Factures et avoirs (`kind`, `status`, `entity_id`, `month`, `overdue=1`, `q`) ; totaux émis, brouillons |
| GET | `/api/v1/sales/form-options` | Clients, produits de vente, comptes 7…, projets, unités, mode de TVA du jour, délai de paiement |
| POST | `/api/v1/sales` | Brouillon de facture `{entity_id \| new_client_name, issue_date, due_date, service_start, service_end, operation_type, purchase_order, header, terms, footer, lines}` ; compte de vente : saisi, sinon du produit, sinon 706 |
| GET / PATCH / DELETE | `/api/v1/sales/<id>` | Fiche ; modification et suppression d'un brouillon seulement (409 sinon) |
| POST | `/api/v1/sales/<id>/issue` | Émission : numéro `F-AAAA-NNNN` / `AV-AAAA-NNNN`, écriture VE, PDF Factur-X ; 409 avec les motifs (mentions, adresse du client, exercice, chronologie, montant d'avoir) |
| POST | `/api/v1/sales/<id>/credit-note` | Brouillon d'avoir `{reason, line_ids?}` sur une facture émise |
| GET | `/api/v1/sales/<id>/pdf` | PDF émis (conservé) ou aperçu d'un brouillon ; `?download=1` |
| POST | `/api/v1/sales/<id>/send` | Envoi par email `{to, cc, subject, body}` (SMTP, PDF joint) ; 409 `integration_required` sans SMTP |
| POST | `/api/v1/sales/send` | Envoi des pièces choisies `{ids}` à l'adresse de leur client (50 au plus) |
| GET / PUT | `/api/v1/billing-settings` | Réglages de facturation (PUT : administrateur de l'instance) |
| POST / DELETE | `/api/v1/billing-settings/logo` | Logo PNG ou JPEG (500 Ko) |
| GET | `/api/v1/sales/<id>/payment-options` | Restant dû, crédits bancaires candidats (montant exact, même client, écriture de règle à remplacer), banques et caisses |
| POST | `/api/v1/sales/match` | `{bank_transaction_id, allocations: [{sale_id, amount_cents}]}` : une transaction encaisse des factures d'un seul client (somme = montant) ; écriture BQ 512 / 411 (+ 44574 → 44571), rapprochée |
| POST | `/api/v1/sales/<id>/match` | `{bank_transaction_ids}` : la facture est encaissée par une ou plusieurs transactions, chacune entièrement (total ≤ restant dû) ; une écriture par transaction, tout ou rien |
| POST | `/api/v1/sales/<id>/payments` | Encaissement saisi `{amount, paid_on, bank_account_id, method}` (BQ ou CA) |
| DELETE | `/api/v1/sale-payments/<id>` | Défaire : écriture supprimée, rapprochement défait |
| POST | `/api/v1/sales/auto-match` | Encaisse les factures au crédit candidat unique (aussi après un import OFX et une synchronisation Qonto) |
| POST | `/api/v1/sales/remind` | Relance des factures choisies non soldées `{ids}` (message de relance) |
| POST | `/api/v1/sales/<id>/remind` | Relance d'une facture, message modifiable `{to, cc, subject, body}` |
| POST | `/api/v1/sales` avec `kind: "quote"` | Brouillon de devis (`validity_date`, 30 jours par défaut) ; émission : numéro `D-AAAA-NNNN`, PDF (« Bon pour accord »), sans écriture ; `GET /api/v1/sales?kind=quote` (statuts : envoyé, accepté, refusé, expiré, facturé) |
| POST | `/api/v1/sales/<id>/quote-status` | `{status: accepted \| refused \| issued}` : réponse du client à un devis émis non facturé |
| GET / POST | `/api/v1/recurrences` | Factures récurrentes `{label, entity_id, frequency, due_day, start_date, end_date, in_advance, qonto_emit, active, lines}` (`{periode}` dans une désignation = période facturée) |
| GET / PATCH / DELETE | `/api/v1/recurrences/<id>` | Fiche, modification (lignes d'un loyer : par le bail), suppression (les factures restent) |
| GET | `/api/v1/sales/due` | Prépare les échéances arrivées en brouillon (une fois par période), liste les brouillons récurrents |
| POST | `/api/v1/sales/issue-batch` | `{ids, send}` : émission en lot, envoi par email si `send` |
| GET / POST | `/api/v1/leases` | Baux ; `draft: true` : étape 1 de l'assistant `{entity_id, kind, unit_label, premises_label, adresse, start_date, end_date, deposit, index_code, index_reference_period, index_reference_value, revision_months, revise_deposit, signed_on_place, notes}` (brouillon, sans récurrence) ; sinon bail en une fois avec `rent` (loyer d'échéance, une ligne forfaitaire) ; méta : `kinds`, `natures`, `units`, `indexes`, `frequencies` |
| GET / PATCH / DELETE | `/api/v1/leases/<id>` | Fiche (`items`, `annual_cents`, avis d'échéance, quittances), termes ; suppression d'un brouillon seulement |
| POST | `/api/v1/leases/<id>/items` | Ligne `{letter?, label, nature, area_m2, built_m2, billing_unit?, unit_price, cadastral_refs, partial, geometry?, source?}` (géométrie : Polygon / MultiPolygon WGS84 contrôlé ; `source` parcels / buildings / drawn / manual) ; renvoie `item` et `lease` |
| PATCH / DELETE | `/api/v1/leases/<id>/items/<item_id>` | Ligne ; bail validé : facture récurrente mise à jour (au moins une ligne) |
| GET | `/api/v1/leases/<id>/preview.pdf` | PDF du bail (texte figé, sinon modèle rendu à la volée) ; 422 sans type de bail ou champ inconnu |
| GET / PUT | `/api/v1/leases/<id>/document` | Texte du bail (pour la retouche) / `{body_html}` : texte retouché pour ce bail (assaini) |
| POST | `/api/v1/leases/<id>/document/regenerate` | Texte rédigé à nouveau depuis le modèle |
| GET | `/api/v1/lease-templates` | Admin d'instance : modèles (`kind`, `title`, `version`, `reviewed`), méta `fields` (champs insérables), `leases` (aperçu) |
| GET / PUT | `/api/v1/lease-templates/<kind>` | Modèle (`body_html`) / enregistrement (assaini, syntaxe vérifiée, `reviewed`, version + 1) |
| POST | `/api/v1/lease-templates/<kind>/reset` · `…/preview` | Modèle livré rétabli · `{body_html, lease_id}` : PDF du modèle appliqué à un bail |
| GET | `/api/v1/geo/organization` | Centre de la carte : adresse de la structure géocodée (IGN), sinon la France |
| GET | `/api/v1/geo/parcels?bbox=o,s,e,n` · `/api/v1/geo/buildings?bbox=` | Parcelles (IGN Parcellaire Express : `idu`, `ref`, `insee`, `area_m2`) / bâtiments (BD TOPO) de l'emprise (≤ 0,03°) ; 503 si le service ne répond pas |
| GET | `/api/v1/geo/parcel?lat=&lon=` · `?ref=<idu>` | Fiche Lexicon de la parcelle au point (surface, bâtiments, emprise) / parcelle par identifiant (contour IGN) |
| POST / DELETE | `/api/v1/leases/<id>/signature` | Envoyer à la signature (Documenso ; intégration requise ; 409 si bail non validé, sans gérant ou e-mail manquant, déjà envoyé ; 502 si Documenso refuse) / annuler l'envoi en cours |
| POST | `/api/v1/leases/<id>/signature/refresh` | Relire le statut ; signé : PDF signé et journal d'audit rangés |
| GET | `/api/v1/lease-signatures/<id>/<sent\|signed\|audit>.pdf` | PDF envoyé, signé, journal d'audit |
| GET / POST | `/api/v1/rent-indices` | Indices (ILC, ILAT, IRL : INSEE ; FERMAGES : saisie) / `{code, period, value}` : saisie ou correction (applique les révisions qui l'attendaient) |
| DELETE | `/api/v1/rent-indices/<id>` | Valeur saisie seulement (409 pour une valeur INSEE) |
| POST | `/api/v1/rent-indices/fetch` | Relit les séries INSEE (503 si indisponible) puis applique les révisions dues |
| POST | `/api/v1/lease-revisions/run` | Applique les révisions de loyer dues `{applied, pending}` (aussi fait par `GET /sales/due`, méta `revisions`) |
| GET | `/api/v1/lease-revisions/<id>/letter.pdf` | Courrier de révision au preneur (révision appliquée) |
| POST | `/api/v1/leases/<id>/activate` | Étape 3 `{frequency, due_day, in_advance, vat_rate, charges, rent_account_code, charges_account_code, qonto_emit}` : brouillon → validé (récurrence, une ligne par ligne de bail) ; bail validé : facturation enregistrée |
| POST | `/api/v1/leases/<id>/deposit` | `{paid_on, bank_account_id}` : dépôt de garantie encaissé (banque ou caisse / 165) |
| POST | `/api/v1/sales/<id>/rent-receipt` | Quittance (loyer de la période payé) ou reçu (paiement partiel) ; PDF conservé |
| GET / POST | `/api/v1/rent-receipts/<id>/pdf`, `/send` | PDF ; envoi au locataire (SMTP) |
| GET / POST | `/api/v1/subscriptions` | Abonnements d'achat (lot S6) ; GET crée les échéances arrivées et rattache factures et prélèvements, puis renvoie coûts mensuel / annuel, par catégorie, manquantes, préavis |
| GET / PATCH / DELETE | `/api/v1/subscriptions/<id>` | Fiche et échéances, modification (les échéances non rattachées sont recalculées), suppression |
| GET | `/api/v1/subscription-periods/<id>/candidates` | Factures du fournisseur et débits proches de l'échéance |
| POST | `/api/v1/subscription-periods/<id>/link`, `/skip` | Rattachement à la main `{purchase_id?, bank_transaction_id?}` ; échéance ignorée ou rétablie `{skipped}` |
| POST | `/api/v1/sales/sync` | Synchronisation des ventes Qonto (tâche de fond, lecture seule côté Qonto) : clients et produits rattachés ou importés, devis et factures créés dans Qonto importés (factures comptabilisées), statuts, PDF ; périmètre Ventes requis |
| POST | `/api/v1/sales/<id>/to-invoice` | Brouillon de facture reprenant le devis (lignes, textes, « Devis D-… » en référence) ; le devis devient « facturé » (il redevient accepté si ce brouillon est supprimé) |

`PATCH /api/v1/fiscal-years/<id>` accepte aussi `vat_on_receipts`. Le tableau de bord en tire les cellules
`invoiced`, `receivables` et `overdue` (CA facturé HT de l'exercice, encours clients, échues).

## Rapprochement bancaire (`/reconciliation/`)

Page de la SPA ([guide](saisie_rapprochement.md)) : `?bank_account_id=`, `?month=YYYY-MM`.
`GET /api/v1/reconciliation/context` donne les comptes bancaires, les mois de l'exercice et le
journal par défaut ; le panneau « Créer l'écriture » est préparé par
`GET /api/v1/entries/form?bt_id=`. Les actions (rapprocher, défaire, automatique, règles) sont
décrites dans la section API ci-dessous.

---

## Entités et adhérents (`/entities/`)

Pages de la SPA : `/entities/` (`?q=`), `/entities/new`, `/entities/<id>/edit` (panneau latéral),
`/entities/<id>` (fiche), `/entities/members` (filtres `q`, `date_from`, `date_to`, `sort_by`
= `name`/`birthday`/`status`, `sort`), `/entities/members/reminders`,
`/entities/members/reminder-template`. Fichiers servis par Flask :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/entities/members/export` | Export des adhérents — `?format=csv\|xlsx` (alias `xls`→`xlsx`), mêmes filtres + tri que la liste. Colonnes : Nom, Email, Adhérent, Bénévole, Dernière adh. HA, Dernière adh. POS, Date anniversaire, Statut, Couleur, Notes |
| GET | `/entities/members.csv` | Compat : redirige (302) vers `/members/export?format=csv` |

API (la recherche des listes de saisie reste `GET /api/v1/entities?q=`) :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/tiers` | Tiers hors adhérents (`?q=` nom ou email), dernières adhésions HelloAsso / caisse, nombre de transactions ; `meta` : types, produits d'achat, état des intégrations HelloAsso / Odoo / SMTP |
| POST | `/api/v1/tiers` | `name` (unique), `entity_type`, `account_code`, `email`, `is_member`, `is_benevole`, `notes`, `default_product_id`, `vat_number`, `siret` (14 chiffres, espaces et points tolérés), `iban` ; reçus fiscaux : `address_line1`, `address_line2`, `postal_code` (5 chiffres en France), `city`, `country`, `person_kind` (`individual` \| `company`), modifiés seulement s'ils sont envoyés |
| GET | `/api/v1/tiers/<id>` | Fiche : identité, solde du compte fournisseur, factures d'achat, commandes de caisse Odoo (lignes, paiements), factures clients, temps de travaux, HelloAsso (commandes, articles, paiements) |
| PATCH | `/api/v1/tiers/<id>` | Mêmes champs que la création |
| DELETE | `/api/v1/tiers/<id>` | Supprime (409 si des transactions y sont liées) |
| POST | `/api/v1/tiers/<id>/odoo-note` | Écrit la note d'adhésion dans « Notes interne » d'Odoo (409 si Odoo indisponible) |
| POST | `/api/v1/helloasso/sync` | Synchronisation HelloAsso (synchrone, voir [services.md](services.md#helloasso_syncpy--synchronisation-helloasso)) |
| GET | `/api/v1/members` | Adhérents filtrés et triés (`color` : `red` échue, `orange` sous 30 jours, `green` à jour) ; `meta.export_urls` |
| POST | `/api/v1/members/benevole` | `{ids, value}` : marque ou retire le statut bénévole |
| POST | `/api/v1/members/odoo-notes` | `{ids, filtres}` : notes d'adhésion des fiches Odoo choisies |
| GET / POST | `/api/v1/members/reminders` | Adhérents à relancer (échus, email connu) / `{ids, filtres}` : envoie la relance (409 si SMTP indisponible) |
| GET / PUT | `/api/v1/members/reminder-template` | Gabarit du message (`subject`, `body_html`, modèle `EmailTemplate` clé `membership_reminder`) |
| POST | `/api/v1/members/reminder-template/preview` | Rendu du gabarit (bac à sable Jinja) avec un adhérent réel ou fictif ; `error` si le gabarit est invalide |

## Temps de travaux (`/work-times/`)

Pages de la SPA : `/work-times/` (filtres `entity_id`, `task_type_id`, `month`, `sort`),
`/work-times/new`, `/work-times/<id>/edit`, `/work-times/import`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/work-times` | Temps filtrés ; `meta` : bénévoles, types de tâches, mois de l'exercice, `total_hours`, `total_valuation_cents` |
| POST / PATCH | `/api/v1/work-times[/<id>]` | `entity_id`, `task_type_id`, `work_date`, `hours` (0 à 24), `notes` |
| DELETE | `/api/v1/work-times/<id>` | Supprime le temps |
| POST | `/api/v1/work-times/import` | Fichier `file` CSV (séparateur `;`) ou XLSX : colonnes Bénévole, Type de tâche, Date, Heures, Notes |
---

## Moteur de règles (`/rules/`)

Pages de la SPA (liste ; la création / modification s'ouvre dans une fenêtre portée par l'URL) : `/rules/`, `/rules/new`, `/rules/<id>/edit` (panneau latéral, avec testeur d'expression). API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/rules` | Règles dans l'ordre d'évaluation ; `meta.entity_types`, `meta.projects` (champ `project_id` d'une règle : projet de la ligne 6xx/7xx générée) |
| POST | `/api/v1/rules` | Crée la règle (position = max + 1) |
| PATCH | `/api/v1/rules/<id>` | Met à jour ; `{"is_active"}` seul = activer / désactiver |
| DELETE | `/api/v1/rules/<id>` | Supprime |
| POST | `/api/v1/rules/<id>/move` | `{"direction": "up"\|"down"}` : échange avec la voisine ; renvoie la liste |
| POST | `/api/v1/rules/apply` | `{"overwrite": bool}` : applique aux transactions (catégorisées aussi si `overwrite`) ; `result` + `notices` |
| GET · POST | `/api/v1/rules/suggestions` | Règles proposées depuis un mois (`?period=AAAA-MM`, `bank_account_id`) : transactions réglées par une facture d'achat / de vente ou rapprochées d'une écriture saisie, par motif de libellé, statut `new` · `update` · `identical` · `conflict` · `too_short`, règle antérieure qui les masque ; POST `{period, patterns}` crée ou recrée (met à jour) les règles retenues, sans les appliquer |

**Champs d'une règle :**

| Champ | Obligatoire | Description |
|-------|-------------|-------------|
| `name` | oui | Libellé court |
| `label_contains` | non | Sous-chaîne (insensible à la casse) |
| `label_regex` | non | Regex Python (validée serveur via `re.compile`) |
| `amount_min_cents` / `amount_max_cents` | non | En centimes |
| `raw_type` | non | Filtre type OFX |
| `entity_name` / `entity_type` | non | Tiers à rattacher (créé si nécessaire) |
| `category` | non | Étiquette libre |
| `account_code` | non | Code 6xx/7xx du plan comptable — déclenche la génération d'écriture |
| `is_active` | non | Règle active (vrai par défaut) |

Au moins une condition (`label_contains`, `label_regex`, `amount_min_cents`, `amount_max_cents`, `raw_type`) est obligatoire (422 sinon).

**Effet sur les écritures :** pour chaque règle qui définit `account`, une écriture est créée dans le journal `BQ` :
- compte commençant par `6` (charge) → débit du compte 6xx, crédit du compte bancaire
- compte commençant par `7` (produit) → débit du compte bancaire, crédit du compte 7xx

La transaction bancaire est automatiquement rapprochée à la ligne d'écriture côté banque.

---

## Versements Stancer (`/payouts/`)

Pages de la SPA : `/payouts/` (`?month=`, `?sort=`), `/payouts/<id>`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/payouts` | Versements (montant, frais, paiements, opération bancaire, statut) ; `meta` : mois, état de Stancer, dernière synchronisation |
| GET | `/api/v1/payouts/<id>` | Versement et ses paiements (date, moyen, client, montant, statut) ; dernière synchronisation du versement |
| POST | `/api/v1/payouts/sync` | Synchronisation des versements en arrière-plan → `job` (409 si Stancer indisponible ; idempotent pendant qu'un job tourne) |
| POST | `/api/v1/payouts/<id>/sync-payments` | Synchronisation des paiements d'un versement → `job` |

---

## Commandes POS Odoo (`/orders/`)

Pages de la SPA : `/orders/` (`?month=`, `?sort=`), `/orders/<id>`. Synchronisations **synchrones** ; Odoo indisponible (non configurée ou désactivée) → bouton grisé et 409. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/orders` | Commandes (`pos.order`), 500 au plus : référence, session, client, montants, nombre de lignes et de paiements, statut ; `meta` : mois, état d'Odoo |
| GET | `/api/v1/orders/<id>` | Commande, lignes, paiements |
| POST | `/api/v1/orders/sync` | `sync_pos_orders()` (XML-RPC) → `result`, `notices` ; 409 Odoo indisponible, 502 erreur Odoo |

**Effets de la sync** :
- Upsert `pos.order` → `orders` (clé d'idempotence : `odoo_id`)
- Upsert `pos.order.line` → `order_lines` (CASCADE)
- Upsert `pos.payment` → `order_payments` (CASCADE)
- Création auto d'`Entity(entity_type='CLIENT')` par email pour chaque `res.partner` rencontré
- Bascule `is_member=True` + `entity_type='ADHERENT'` pour tout tiers ayant une ligne de commande "Adhésion" (matching `LIKE %adh%sion%`)

---

## Factures clients Odoo (`/customer-invoices/`)

Pages de la SPA : `/customer-invoices/` (filtres ci-dessous), `/customer-invoices/<id>`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/customer-invoices` | Factures (`account.move`, `out_invoice`), 500 au plus ; `meta` : états, états de paiement, mois, état d'Odoo |
| GET | `/api/v1/customer-invoices/<id>` | Facture et lignes ; `narration` en texte seul (le HTML d'Odoo n'est pas repris) |
| POST | `/api/v1/customer-invoices/sync` | `sync_customer_invoices()` (XML-RPC) → `result`, `notices` ; 409 / 502 comme les commandes |

**Filtres** :

| Param | Description |
|-------|-------------|
| `state` | `draft`, `posted`, `cancel` |
| `payment_state` | `not_paid`, `in_payment`, `partial`, `paid`, `reversed`, `invoicing_legacy` |
| `q` | Recherche insensible à la casse sur `name`, `partner_name`, `partner_email`, `ref` |
| `sort` / `month` | Voir paramètres communs en tête |

**Effets de la sync** :
- Upsert `account.move` → `customer_invoices`
- Upsert `account.move.line` filtré produit (`display_type='product'` ou `product_id` non vide) → `customer_invoice_lines` (CASCADE)
- Création auto d'`Entity(entity_type='CLIENT')` par email du partenaire (idempotent : si email déjà connu, le tiers existant est réutilisé)
- **Aucun** marquage `is_member` (les factures clients n'impliquent pas d'adhésion)

---

## Tableau de bord (`/`)

Page de la SPA (`?fy_id=`), composée de **cellules** par utilisateur et par structure (lots TB1 à TB5,
claudedocs/design_tableau_de_bord_parametrable.md) :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/dashboard/layout` | Tableau de l'utilisateur (défaut du référentiel et du rôle s'il n'en a pas), catalogue des cellules disponibles, exercices |
| PUT | `/api/v1/dashboard/layout` | Enregistre le tableau `{layout: {version, cells}}` (30 cellules au plus ; 422 avec `fields`) |
| DELETE | `/api/v1/dashboard/layout` | Revient au tableau par défaut |
| GET | `/api/v1/dashboard/cells/<type>` | Données d'une cellule (`?fy_id=` et ses réglages) ; `data` nul : rien à montrer ; 404 si indisponible |
| GET | `/api/v1/dashboard/settings-options` | Listes des réglages : comptes, emprunts, activités, campagnes, calculettes |
| PUT | `/api/v1/me/nav-favorites` | Favoris du menu réduit (clés de `nav`, 30 au plus) |

L'ancien `GET /api/v1/dashboard` est retiré (lot TB5). Les clés d'API n'ont pas accès au tableau de bord.

Graphiques **Mantine Charts** (résultat : barres et courbe ; ventes : barres ; solde : aire).
---

## États financiers (`/reports/`)

Pages de la SPA : `/reports/balance`, `/reports/grand-livre` (`?account_id=`), `/reports/bilan`,
`/reports/compte-de-resultat`, toutes avec `?fy_id=` (exercice ouvert le plus récent par défaut)
et un bouton « Imprimer » (`window.print()`, navigation masquée en `@media print`).

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/reports/balance` | Balance (comptes avec mouvements : débit, crédit, soldes) |
| GET | `/api/v1/reports/grand-livre` | Lignes d'un compte avec solde cumulé ; `meta.accounts` |
| GET | `/api/v1/reports/bilan` | Actif / passif selon le plan de l'instance, N et N-1 (lignes `section` / `row` / `total`) |
| GET | `/api/v1/reports/compte-de-resultat` | Lignes `section` / `subhead` / `row` / `total` / `result` avec `indent`, N et N-1 ; `meta.export_urls` |
| GET | `/reports/compte-de-resultat.csv` | Export CSV (séparateur `;`, UTF-8 BOM, virgule décimale) |
| GET | `/reports/compte-de-resultat.ods` | Export ODS avec formules de totaux (somme des cellules, lignes « dont » exclues), styles et format monétaire |
---

## Indicateurs — Visibilité & Impact (`/impact/`)

Menu **« Indicateurs »** (plan associatif). Pages de la SPA : `/impact/`, `/impact/report` (rapport imprimable : impression du navigateur), `/impact/manual` (`?month=`), `/impact/factors` (**admin**). Période : `?gran=month|quarter|year|custom`, `?month=`, `?quarter=AAAA-Qn`, `?year=`, `?start=&end=`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/impact` | Période (`label`, bornes), valeurs effectives du filtre (`current`), indicateurs phares, sections par dimension (valeur, évolution, tendance, source), fraîcheur des sources ; `meta` : mois, années, état de GA4 et Facebook, lien d'export XLSX |
| POST | `/api/v1/impact/sync` | `{scope: month, month}` ou `{scope: year, year}` : connecteurs externes (GA4, Facebook), **synchrone** |
| GET | `/api/v1/impact/manual?month=` | Métriques sans API du mois (valeurs en euros pour les montants) |
| PUT | `/api/v1/impact/manual` | `{month, values: {clé: valeur}}` ; vide = inchangé ; 422 `fields` si une valeur est invalide (rien n'est écrit) |
| GET | `/api/v1/impact/factors` | **Admin.** Facteurs d'impact (créés au besoin) |
| PUT | `/api/v1/impact/factors` | **Admin.** `{items: [{id, value, source_label, source_url}]}` ; adresse http(s) seulement |

Fichier servi par Flask : `GET /impact/export.xlsx` (mêmes paramètres de période).

> **Impact environnemental** : `CO₂ évité`, `poids réemployé`, `taux de réemploi`, `km voiture` sont calculés (`impact_engine.compute`) à partir des **tonnages éco-organismes** (table `eco_declarations`, cf. import ci-dessous), et **non** des ventes. Le dashboard et le rapport d'activité affichent donc le même CO₂.

## Indicateurs — Rapport d'activité (`/rapport-activite/`)

Pages de la SPA : `/rapport-activite/` (`?fy_id=`, `?prorata=0|1` : aperçu, PDF et exports), `/rapport-activite/edit` (**admin**, éditeur Tiptap + code HTML par bloc), `/rapport-activite/eco` (**admin**, aussi au menu **Imports/Exports**), `/rapport-activite/photos` (**admin**), `/rapport-activite/archives`. Sans exercice comptable : 409 `no_fiscal_year`. API :

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/activity-report` | Exercices, exercice retenu (le plus récent par défaut), mode éco, liens (aperçu, PDF, HTML, DOCX, ODT) |
| GET / PUT | `/api/v1/activity-report/texts` | **Admin.** Blocs narratifs (`key`, `title`, `body` HTML) et import du site disponible ; PUT `{fy_id, blocks}` (titre et contenu vides : bloc supprimé) |
| POST | `/api/v1/activity-report/texts/import-site` | **Admin.** `{fy_id, overwrite}` : pré-remplissage depuis le site |
| GET / PUT | `/api/v1/activity-report/eco` | **Admin.** Tonnages éco-organismes ; PUT `{rows: [{id, entrant_t, sortant_t, financing_cents, delete?}]}` |
| POST | `/api/v1/activity-report/eco/import` | **Admin.** Multipart `file` `.xlsx` (feuille `Bilan`) |
| GET / POST | `/api/v1/activity-report/photos` | **Admin.** Emplacements (couverture, sections) et logo ; POST multipart `fy_id`, `slot`, `file` (png, jpg, webp, gif) remplace la photo |
| PATCH / DELETE | `/api/v1/activity-report/photos/<id>` | **Admin.** Légende / suppression |
| POST / DELETE | `/api/v1/activity-report/logo` | **Admin.** Logo de la structure (png, jpg, svg, webp, gif) |
| GET | `/api/v1/activity-report/archives` | Versions archivées de l'exercice |
| POST / DELETE | `/api/v1/activity-report/archives[/<id>]` | **Admin.** `{fy_id, label, prorata}` fige un PDF (201) ; suppression |

Fichiers servis par Flask : `GET /rapport-activite/apercu` (HTML autonome, graphes SVG, `script-src 'none'` ; affiché dans un `iframe` en bac à sable), `/pdf` (weasyprint, inline), `/export/<html|docx|odt>`, `/photo/<id>`, `/logo-file`, `/archive/<id>`. Le PDF et les exports sont produits comme avant la refonte.

---

## API JSON (`/api/v1`)

Utilisée par la SPA. Mêmes règles que les pages : session Flask-Login
(**connexion exigée sur toute l'API** sauf `session/login` et `session/logout`), instance courante
(`app/tenant.py`), CSRF obligatoire en POST/PUT/PATCH/DELETE via l'en-tête `X-CSRFToken`. Montants
en **centimes entiers**, dates ISO `YYYY-MM-DD`. Les actions renvoient `item` (la ressource à jour)
et `notices` (`[{"level": "success|info|warning|danger", "message"}]`, affichés en notifications) ;
un refus métier est un 409 `conflict`.

**Erreurs** (format unique) :

```json
{"error": {"code": "validation_error", "message": "L'écriture contient des erreurs.",
           "fields": {"lines[1].account_id": "Compte obligatoire."}}}
```

Codes : `bad_request` / `csrf_error` (400), `unauthenticated` (401, jamais de redirection),
`forbidden` (403), `not_found` (404), `method_not_allowed` (405), `password_change_required` (403), `conflict` / `no_instance` (409),
`validation_error` (422), `server_error` (500).

| Méthode | URL | Description |
|---------|-----|-------------|
| GET | `/api/v1/session` | Utilisateur (dont `must_change_password`), instance courante, instances actives, menus (`nav`, URL résolues selon le plan et les droits), liens d'administration, préférences, jeton CSRF |
| POST | `/api/v1/session/login` | `{email, password}` → session (comme ci-dessus) ; 422 si identifiants faux ou compte désactivé ; une seule instance active : choisie d'office |
| POST | `/api/v1/session/logout` | Déconnexion (instance oubliée) |
| POST | `/api/v1/session/instance` | `{instance_id}` → session ; 422 si l'instance est inconnue ou désactivée |
| POST | `/api/v1/me/password` | `{current_password, new_password}` (8 caractères au moins, différent de l'actuel ; 422 sur le champ fautif) → session ; lève `must_change_password` ; permis à l'expert-comptable |
| PATCH | `/api/v1/me/preferences` | Fusion profonde dans `users.preferences` (`null` supprime une clé) ; `color_scheme` ∈ `light`/`dark`/`auto` ; 413 au-delà de 16 Ko |
| GET | `/api/v1/jobs/<id>` | État d'une tâche longue (`sync_jobs`) : statut, progression, résultat |
| GET | `/api/v1/notifications` | Notifications de l'utilisateur dans l'instance (les siennes et celles de toute l'instance), plus récentes d'abord : `level`, `title`, `message`, `url`, `job_id`, `read` ; `?unread=1`, `?limit=` (20, 100 au plus) ; `meta.unread` |
| POST | `/api/v1/notifications/read` | `{ids: [..]}` marque ces notifications comme lues (sans `ids` : toutes) → `marked`, `meta.unread` ; 422 si `ids` n'est pas une liste d'entiers |
| GET | `/api/v1/search?q=` | Palette Ctrl+K : tiers, factures d'achat, écritures (5 par groupe, 2 caractères au moins) |
| GET/POST | `/api/v1/task-types` | Types de tâches des temps de travaux (`name` unique, `hourly_rate_cents`, `is_active` ; `work_times` = temps saisis). Pages SPA `/work-times/task-types`, `…/new`, `…/<id>/edit` |
| PATCH/DELETE | `/api/v1/task-types/<id>` | Modifie ; supprime un type sans temps saisis (sinon 409) |
| GET | `/api/v1/accounts?q=&limit=20` | Comptes utilisables (hors regroupement) : début de code, puis mots du libellé (sans accents) |
| GET | `/api/v1/entities?q=&limit=20` | Tiers par nom ou email |
| POST | `/api/v1/entries/validate` | Validation à blanc : `{"errors": {champ: message}}`, rien n'est enregistré |
| POST | `/api/v1/entries` | Crée l'écriture (201 + `Location`) ; `bank_transaction_id` facultatif → création et rapprochement atomiques (409 si la ligne banque ne correspond pas ou si la transaction est déjà rapprochée) |
| GET | `/api/v1/entries/<id>` | Écriture avec ses lignes, `reconciled`, `editable` |
| PUT | `/api/v1/entries/<id>` | Modifie (409 si rapprochée ou exercice clôturé) |
| POST | `/api/v1/entries/bulk-delete` | `{"entry_ids": [...]}` : supprime en défaisant les rapprochements (annulation des règles) |
| GET | `/api/v1/bank-accounts/<id>/transactions` | `?status=unreconciled\|reconciled\|all&month=&sort=` → transactions + `counters` |
| GET | `/api/v1/bank-transactions/<id>/suggestions` | Lignes candidates avec `score` (2 = même date, 1 = ±3 jours) |
| POST | `/api/v1/reconciliations` | `{"items": [{bank_transaction_id, journal_line_id}]}` : rapproche, contrôle par élément |
| POST | `/api/v1/reconciliations/delete` | `{"bank_transaction_ids": [...]}` : défait des rapprochements (écritures conservées) ; `results`, `counters`, `undo`, `notices` |
| POST | `/api/v1/reconciliations/auto` | `{bank_account_id, bank_transaction_ids?, dry_run?}` : paires sans ambiguïté (même date, même montant) |
| POST | `/api/v1/bank-transactions/apply-rules` | `{"ids": [...]}` : applique les règles à la sélection |
| GET | `/api/v1/bank-transactions/<id>/open-invoices` | `{kind: purchase\|sale, amount_cents, items}` : factures existantes que la transaction peut régler (débit : achats saisis comptabilisés) ou encaisser (crédit : ventes, à défaut avoirs fournisseurs), restant ≥ montant ; liste des transactions : `can_link_invoice` |
| POST | `/api/v1/bank-transactions/<id>/entity` | `{"entity_id"}` : attribue un vrai tiers à une transaction passée par une règle (pièce et règlement repassés sur son compte) ; liste des transactions : `rule_tiers` |

Les écritures groupées renvoient `{"results": [...], "counters": {...}, "undo": {...}}` : `results`
donne le statut de chaque élément (`ok` / `error` + `message`) et `undo` la requête qui annule la
partie réussie (`{"method": "POST", "url": ..., "body": ...}`), rejouée par la SPA pour « Annuler ».
