# Modèles de données

Toutes les tables sont gérées par SQLAlchemy. Les migrations du schéma comptable sont versionnées via Alembic (`migrations/`).

L'application sépare deux bases :
- **Méta-base** (`instance/meta.db`) — tables `users` + `instances` (modèles portant `__bind_key__ = "meta"`).
- **Bases tenant** (`instance/<slug>.db`) — toutes les autres tables, une base par instance/association.

Voir [multi_tenant.md](multi_tenant.md) pour l'architecture du routage par requête.

---

## Rule — Règle de catégorisation (tenant)

**Table :** `rules` (bind par défaut = tenant)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `position` | Integer NOT NULL (indexé) | Ordre d'évaluation croissant. Première règle qui matche → appliquée. |
| `name` | String(200) NOT NULL | Libellé affiché |
| `label_contains` | String(500) nullable | Sous-chaîne du libellé (case-insensitive) |
| `label_regex` | String(500) nullable | Regex Python (`re.IGNORECASE` appliqué) |
| `amount_min_cents` | Integer nullable | Montant min signé (centimes) |
| `amount_max_cents` | Integer nullable | Montant max signé (centimes) |
| `raw_type` | String(20) nullable | Type OFX brut (`DEBIT`, `CREDIT`, `INT`…) |
| `entity_name` | String(200) nullable | Nom de l'entité à rattacher (créée si absente) |
| `entity_type` | String(20) nullable | `CLIENT`/`FOURNISSEUR`/`SALARIE`/`ADHERENT`/`ORGANISME`/`AUTRE` |
| `category` | String(200) nullable | Étiquette libre posée sur la transaction |
| `account_code` | String(20) nullable | Code 6xx/7xx du plan comptable — déclenche la création d'écriture |
| `project_id` | Integer FK→projects SET NULL nullable | Projet porté sur la ligne 6xx/7xx de l'écriture générée (exige `account_code`) |
| `is_active` | Boolean default=True | Désactivable sans suppression |
| `created_at` / `updated_at` | DateTime | |

**Validations** (côté service `rules_engine.validate_rule_data`) :
- `name` obligatoire
- Au moins une condition (label_contains, label_regex, amount_min, amount_max, raw_type)
- `label_regex` doit compiler (`re.compile`)
- `account_code` doit commencer par 6 ou 7, exister, ne pas être un en-tête
- `amount_min_cents ≤ amount_max_cents` si les deux fournis

**Origine** : seed initial via `seed_rules.py` qui importe `data/rules.yml`. Idempotent. Appelé automatiquement par le provisioning de nouvelle instance au plan comptable associatif (pas pour une SCI).

---

## ExternalConnection — Credentials services externes (tenant)

**Table :** `external_connections` (bind par défaut = tenant)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `service` | String(30) NOT NULL (indexé) | `stancer`, `odoo`, `helloasso` |
| `key` | String(50) NOT NULL | `secret_key`, `mode`, `url`, `db`, `username`, `api_key`, `client_id`, `client_secret`, `org_slug`, `api_base` |
| `value` | Text nullable | Valeur en clair (ou NULL = non configurée) |
| `updated_at` | DateTime NOT NULL default=utcnow onupdate=utcnow | Horodatage de la dernière modification |

**Contrainte unique** : `(service, key)`.

**Sémantique** : chaque tenant gère ses propres credentials. Le helper `app.services.external_config` lit en base, puis tombe en repli sur le `.env` global si la ligne est absente — la migration vers la nouvelle UI est donc progressive (aucun big-bang).

**Clés attendues par service** (validation côté Python uniquement, voir `SERVICE_KEYS` / `SERVICE_REQUIRED_KEYS`) :

| `service` | Clés `key` | Origine `.env` (repli) |
|-----------|-----------|-------------------------|
| `stancer` | `secret_key`, `mode` | `STANCER_SECRET_KEY`, `STANCER_MODE` |
| `odoo` | `url`, `db`, `username`, `api_key` | `ODOO_URL`, `ODOO_DB`, `ODOO_USERNAME`, `ODOO_API_KEY` |
| `helloasso` | `client_id`, `client_secret`, `org_slug`, `api_base` | `HELLOASSO_CLIENT_ID`, `HELLOASSO_CLIENT_SECRET`, `HELLOASSO_ORG_SLUG`, `HELLOASSO_API_BASE` |
| `smtp` | `host`, `port`, `use_tls`, `username`, `password`, `sender` | `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_DEFAULT_SENDER` |
| `ga4` | `property_id`, `credentials_json` | `GA4_PROPERTY_ID`, `GA4_CREDENTIALS_JSON` |
| `facebook` | `page_id`, `page_token`, `app_id`, `app_secret` | `FACEBOOK_PAGE_ID`, `FACEBOOK_PAGE_TOKEN`, `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` |

---

## IntegrationState — Activation et dernier test d'une intégration (tenant)

**Table :** `integration_states` (bind par défaut = tenant ; migration `c3f8a1d5e297`)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `service` | String(30) NOT NULL UNIQUE | slug du service (`stancer`, `odoo`…) |
| `enabled` | Boolean NOT NULL default `True` | ancien interrupteur : lu une seule fois, à l'initialisation de `instances.integrations` (une intégration désactivée ici le reste) ; plus écrit |
| `checked_at` | DateTime nullable | date du dernier test (UTC) |
| `check_ok` | Boolean nullable | résultat ; `NULL` = jamais testé |
| `check_message` | Text nullable | message lisible, secrets masqués |
| `check_duration_ms` | Integer nullable | durée du test |
| `checked_fingerprint` | String(64) nullable | SHA-256 de la configuration effective testée : si elle a changé depuis (base ou `.env`), le statut redevient « Non testée » |
| `updated_at` | DateTime NOT NULL | |

**Ligne absente = intégration activée, jamais testée** : la table n'est remplie qu'au premier
changement d'interrupteur ou au premier test.

---

## User — Utilisateur (méta-base)

**Table :** `users` (bind `meta`)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `email` | String(200) UNIQUE NOT NULL | Login (case-insensitive) |
| `password_hash` | String(255) NOT NULL | Hash Werkzeug `pbkdf2:sha256` |
| `full_name` | String(200) nullable | Nom affiché |
| `is_admin` | Boolean default=False | Administrateur global : CRUD users + instances, administrateur de toutes les instances |
| `is_active` | Boolean default=True | Faux = login refusé, déconnexion forcée |
| `last_login_at` | DateTime nullable | Mis à jour à chaque login réussi |
| `preferences` | Text NOT NULL default=`{}` | Préférences d'interface de la SPA (JSON : `color_scheme`, `tables.<id>.hidden`…), modifiées par `PATCH /api/v1/me/preferences` |
| `must_change_password` | Boolean NOT NULL default=False | Mot de passe initial, ou fixé par un administrateur pour quelqu'un d'autre : à changer à la prochaine connexion (`app/services/instance_access.py`, `PATCH /api/v1/users/<id>`) |
| `created_at` | DateTime default=utcnow | |

Hérite de `flask_login.UserMixin`. Méthodes `set_password(p)` / `check_password(p)`.

### InstanceMembership — Accès d'un utilisateur à une instance

**Table :** `instance_memberships` (méta-base)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `user_id` | Integer FK→users ON DELETE CASCADE (indexé) | |
| `instance_id` | Integer FK→instances ON DELETE CASCADE (indexé) | |
| `role` | String(20) NOT NULL | `admin`, `treasurer`, `accountant` |
| `created_at` | DateTime NOT NULL | |
| `created_by_user_id` | Integer | Auteur de l'accès |

Contrainte `uq_membership_user_instance (user_id, instance_id)`. Un administrateur global n'a pas
besoin de ligne. Voir [multi_tenant.md](multi_tenant.md#accès-par-instance-et-rôles).

---

## Instance — Instance/Association (méta-base)

**Table :** `instances` (bind `meta`)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `slug` | String(50) UNIQUE NOT NULL | Identifiant URL-safe, sert de nom de fichier SQLite (`tenants/<slug>.db`) |
| `label` | String(200) NOT NULL | Nom affiché (ex : « Seconde Nature ») |
| `database_url` | String(500) NOT NULL | URL SQLAlchemy de la base tenant (SQLite relatif au dossier `instance/`, ou Postgres) |
| `chart` | String(20) NOT NULL default=`asso` | Plan comptable de l'instance : `asso` (associations), `sci` (SCI) ou `societe` (SAS, SASU). Choisi à la création, non modifiable ensuite ; pilote le référentiel chargé, les menus et la présentation du Bilan / Compte de résultat |
| `integrations` | Text nullable | Intégrations de l'instance (JSON) : `{"enabled": [...], "dismissed": [...]}` — interrupteurs et propositions écartées (« Ne plus proposer »). `NULL` = jamais initialisée : à la première ouverture, activées = intégrations de la structure paramétrées dans sa base (`external_config.ensure_initialized`). Non restaurée avec une sauvegarde |
| `has_associates` | Boolean NOT NULL default=False | Module « Associés » (sociétés) : menu et API `/associates`. Coché d'office à la création d'une instance au plan `sci` ou `societe` ; modifiable par l'administrateur de l'instance (Configuration › Structure) |
| `is_active` | Boolean default=True | Faux = retirée du sélecteur d'instance ; sortie de session forcée si elle était choisie |
| `created_at` | DateTime default=utcnow | |

`slug`, `database_url` et `chart` sont **immuables** en UI après création (édition `label` + `is_active` uniquement). Cette contrainte évite les fuites du cache d'engines (`app/tenant.py:_ENGINE_CACHE`).

La méta-base n'étant pas gérée par Alembic, `seed_meta.py` ajoute les colonnes `instances.chart` (valeur `asso`), `instances.has_associates` (valeur 0), `instances.integrations` (NULL), `users.preferences` (valeur `{}`) et `users.must_change_password` (valeur 0) aux bases existantes (`ALTER TABLE` idempotent, à chaque démarrage du conteneur).

---

## Diagramme des relations

```
FiscalYear ──────────────────── JournalEntry ──── JournalLine ──── Account
                                      │                │                │
                                      │                └── BankTransaction ──── Entity
                                      │
                              Journal │               BankAccount ──── Account
                                      │                    │
                              OdooImportLine         BankTransaction
```

---

## FiscalYear — Exercice comptable

**Table :** `fiscal_years`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `label` | String(50) NOT NULL | Ex : `"2024-2025"` |
| `start_date` | Date NOT NULL | |
| `end_date` | Date NOT NULL | |
| `closed` | Boolean default=False | Verrou lu par tous les contrôles d'écriture : vrai dès la clôture provisoire. Tenu à jour avec `status` à chaque enregistrement |
| `status` | String(12) NOT NULL default=`open` | `open`, `provisional` (clôture provisoire, réversible), `closed` (clôture définitive) |
| `provisional_at` · `closed_at` · `closed_by_user_id` | DateTime · DateTime · Integer | Horodatages de clôture et auteur (méta-base) |
| `fec_sha256` · `fec_path` | String | FEC figé à la clôture définitive (phase A.3) |
| `allocation_decided_on` · `allocation_body` | Date · String(100) | Décision d'affectation du résultat (phase A.5) |
| `vat_liable` | Boolean NOT NULL default=False | Soumis à la TVA : TVA des factures d'achat en 44566 ; sinon incluse dans la charge |
| `vat_period` | String(10) | Lot T3 (migration `d4f6b8c0e2a3`) : `monthly` = CA3 mensuelle préparée dans Lyvre (menu Déclarations de TVA) ; nul : aucune ; remis à nul si l'exercice n'est plus soumis |
| `created_at` | DateTime | |

**Relations :** `entries` → liste de `JournalEntry`

**Règle métier :** un exercice clôturé (`closed=True`) est immuable. Toute tentative de modification d'écriture lève une `LedgerError`.

---

## Account — Compte du plan comptable

**Table :** `accounts`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `code` | String(20) UNIQUE NOT NULL | Ex : `"512"`, `"6411"` |
| `label` | String(255) NOT NULL | Ex : `"Banque"` |
| `account_type` | String(20) | Voir tableau ci-dessous |
| `is_header` | Boolean default=False | `True` pour les comptes de regroupement (classe, sous-classe) |
| `parent_id` | Integer FK→accounts | Compte parent (lien par préfixe de code) |
| `created_at` | DateTime | |

**Types de compte (`account_type`) :**

| Valeur | Signification |
|--------|---------------|
| `ASSET` | Actif (classe 2, 3, 5) |
| `LIABILITY` | Passif |
| `EQUITY` | Capitaux propres (classe 1) |
| `EXPENSE` | Charges (classe 6) |
| `REVENUE` | Produits (classe 7) |
| `TIERS` | Comptes de tiers (classe 4) |
| `OFFBALANCE` | Hors bilan (classe 8 — contributions volontaires) |
| `OTHER` | Autre |

**Relations :**
- `parent` / `children` → hiérarchie self-référentielle par préfixe de code
- `journal_lines` → toutes les lignes comptabilisées sur ce compte
- `bank_accounts` → comptes bancaires liés à ce compte GL

**Propriété calculée :** `is_leaf` — retourne `True` si le compte n'a pas d'enfants.

---

## Journal — Journal comptable

**Table :** `journals`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `code` | String(10) UNIQUE NOT NULL | Ex : `"BQ"`, `"VT"` |
| `label` | String(100) NOT NULL | Ex : `"Banque"` |
| `created_at` | DateTime | |

**Journaux créés par défaut :**

| Code | Libellé | Usage |
|------|---------|-------|
| `BQ` | Banque | Opérations bancaires |
| `CA` | Caisse | Opérations en espèces |
| `VT` | Ventes | Factures de ventes / Odoo |
| `AC` | Achats | Factures fournisseurs |
| `OD` | Opérations diverses | Régularisations, paie |
| `AN` | À-nouveaux | Reprise des soldes en début d'exercice |

---

## JournalEntry — Écriture comptable (en-tête)

**Table :** `journal_entries`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `fiscal_year_id` | Integer FK→fiscal_years NOT NULL | |
| `journal_id` | Integer FK→journals NOT NULL | |
| `entry_date` | Date NOT NULL | |
| `reference` | String(50) | Auto-générée : `{CODE}-{ANNÉE}-{SÉQUENCE:04d}` ex : `BQ-2024-0001` |
| `description` | String(500) | Libellé libre |
| `is_balanced` | Boolean default=False | `True` si Σ débit = Σ crédit (validé au moment de la saisie) |
| `source` | String(20) default=`MANUAL` | `MANUAL`, `OFX_IMPORT`, `QONTO_IMPORT`, `ODOO_IMPORT`, `PURCHASE` (écriture d'achat) ; assistant de clôture (non modifiables ailleurs) : `INVENTORY`, `DEDICATED_FUND`, `OPENING`, `REVERSAL`, `ALLOCATION` |
| `source_ref` | String(200) | Référence d'origine (FITID OFX ou numéro de facture Odoo) |
| `created_at` | DateTime | |
| `validation_number` · `validated_at` | Integer · DateTime | **Validation** (lot F1) : numéro continu par journal et exercice (FEC), attribué par lot à la suite des numéros existants, jamais renuméroté ; renseigné = écriture validée, intangible |
| `validation_batch_id` | Integer FK→validation_batches ON DELETE SET NULL | Lot de validation |
| `reverses_entry_id` | Integer FK→journal_entries ON DELETE SET NULL | Écriture d'inventaire extournée, ou écriture contrepassée (source `CANCELLATION`) |
| `inventory_kind` | String(20) | `accrued_expense`, `accrued_income`, `prepaid_expense`, `deferred_income` |

Sources de clôture (`OPENING`, `REVERSAL`, `ALLOCATION`, `CLOSING`) : jamais proposées au rapprochement bancaire ;
ni une contrepassation (`CANCELLATION`) ni l'écriture qu'elle contrepasse.

**Garde** (`app/services/ledger_guard.py`, `before_flush`) : une écriture validée ne se modifie ni ne se
supprime, ses lignes ne changent pas (sauf `project_id`, `entity_id`, `lettering_id`) ; les colonnes de
validation ne changent que par `app/services/validation.py` ; aucune écriture (hors assistant de
clôture) ne se crée, ne change ni ne se supprime à une date ≤ `fiscal_years.locked_until` (lot F2,
migration `c2e4a6b8d0f1` : `locked_until`, `lock_before_close`). Refus : `LedgerGuardError` (API 409).

## EntryAttachment — Pièce justificative d'une écriture (issue #3)

Table `entry_attachments` (migration `e8f0a2c4b6d9`), à part de l'écriture : la joindre ou la retirer ne touche
ni l'écriture validée ni le FEC figé (`app/services/entry_attachments.py`).

| Colonne | Type | Notes |
|---|---|---|
| `entry_id` | Integer FK→journal_entries ON DELETE SET NULL | Écriture supprimée (brouillard) : la pièce reste, `entry_reference` garde sa référence |
| `path`, `name`, `mime`, `size`, `sha256` | | Fichier `ecritures/AAAA/MM/<écriture>-<pièce>-<nom>` du dossier de l'instance |
| `source` | String(20) | `upload`, `fec_archive`, `bulk` |
| `created_at`, `created_by_user_id` | | Dépôt |
| `removed_at`, `removed_by_user_id`, `removed_reason` | | Retrait tracé (motif obligatoire) ; la ligne et le fichier restent |

## Lettering / AccountRole — Lettrage (lot F3)

Migration `d3f5a7b9c1e3`. `accounts.lettrable` (défaut par préfixe : 40, 41, 42, 43, 441, 45, 467, 468 ;
posé aussi à la création d'un compte). `letterings` : `account_id`, `code` (A… ; minuscules si
partiel), `partial`, `balance_cents`, `lettered_on` (`DateLet`), `origin` (`document`, `auto`,
`manual`, `import`, `reversal`), `document_type` · `document_id` (vente / achat lettrés par document),
`gap_entry_id` (écriture d'écart, source `LETTERING`), `user_id`, `created_at`.
`journal_lines.lettering_id` (colonne libre : se change sur une écriture validée ou verrouillée),
`journal_lines.carried_from_line_id` (ligne d'à-nouveau → ligne d'origine non lettrée).
`account_roles(role, account_id)` : compte choisi pour un rôle ; défauts par référentiel dans
`data/account_roles.json`. `organization.lettering_gap_cents` (seuil d'écart, 100).

**Lot F4** (migration `e4a6b8c0d2f4`) : `purchases.service_start` · `service_end` et
`journal_lines.service_start` · `service_end` (période de service, charges et produits constatés
d'avance) ; `sales` les avait déjà.

## Asset / AssetDepreciation — Immobilisations (lot F5)

Migration `f5b7c9d1e3a5`. `assets` : `parent_id` (composant), `label`, `account_id` (2x), `depreciation_account_id`
(28x, créé au besoin), `expense_account_id` (sinon rôle `depreciation_expense`), `waiting_account_id` (23x),
`acquired_on`, `in_service_date`, `acquisition_cents`, `residual_cents`, `method` (`linear`, `regressive`,
`none`), `duration_months`, `fiscal_coefficient`, `prior_depreciation_cents` · `prior_as_of` (reprise),
`project_id`, `purchase_line_id`, `status` (`waiting`, `in_use`, `depreciated`, `sold`, `scrapped`),
`in_service_entry_id`, `disposal_date` · `disposal_price_cents` · `disposal_entry_id` · `sale_id`, `notes`.
`asset_depreciations` : dotation passée d'un exercice (`started_on`, `stopped_on`, `days` base 360,
`amount_cents`, `entry_id`), unique par (immobilisation, exercice). `organization.depreciation_enabled`
(None : oui pour une association ou une société, non pour une SCI). Source d'écriture `DEPRECIATION` (gérée par
l'assistant) ; mise en service et sortie : source `ASSET`.

## AccountMapping / ImportProfile — Reprise d'historique (lot F6)

Migration `a6c8e0f2b4d7`. `account_mappings(source_code unique, account_id)` : compte d'un autre logiciel
(`512`, ou `aux:<compte>:<auxiliaire>`) → compte Lyvre. `import_profiles(name unique, kind csv|xlsx,
columns_json, options_json)`. Sources d'écriture `FEC_IMPORT` (`source_ref` = journal + numéro d'origine)
et `SHEET_IMPORT`.

## ValidationBatch / EntryEvent — Validation et historique des écritures (lot F1)

`validation_batches` (migration `b1d3f5a7c9e2`) : `fiscal_year_id`, `kind` (`manual`, `until`,
`closing`, `auto` — pièces émises —, `lock`, `import`, `migration`), `until_date`, `entries`, `user_id`,
`at`, `undone_at` · `undone_by` · `undo_reason` (seul le dernier lot d'un exercice s'annule).
Reprise : un lot `migration` par exercice déjà numéroté ; écritures des ventes émises des exercices
ouverts validées d'office.

`entry_events` : `entry_id` (sans clé étrangère : survit à la suppression), `fiscal_year_id`,
`reference`, `action` (`create`, `update`, `delete`, `validate`, `unvalidate`, `reverse`),
`snapshot_json` (en-tête et lignes après l'action ; dernier état pour `delete`), `user_id`, `origin`
(`api:<endpoint>` ou `job`), `at`. Une création suivie de l'ajout de ses lignes dans la même
transaction donne un seul événement.

## VatReturn — Déclaration de TVA (lot T3)

**Table :** `vat_returns` (migration `d4f6b8c0e2a3`) : une ligne par mois **validé** (un mois non validé
se calcule à la volée). `fiscal_year_id`, `period_start` · `period_end`, `form` (`CA3`, unique avec
`period_start`), `status` (`validated`, `declared`), `boxes_json` (cases figées en euros, lignes du
formulaire et détail par code de TVA en centimes, millésime), `credit_carried_cents` (case 22),
`due_cents` (TD / 28) · `credit_cents` (27), `liquidation_entry_id` (écriture OD source `VAT_RETURN`,
gérée ; brouillard jusqu'au dépôt), `deadline`, `declared_on` · `declared_reference`,
`validated_at` · `validated_by_user_id`. Service : `app/services/vat_return.py` ; guide : [tva.md](tva.md).

## Organization — Identité de la structure

**Table :** `organization` (une ligne par base d'instance, créée à la première lecture avec le nom de l'instance)

| Colonne | Type | Description |
|---------|------|-------------|
| `name` | String(200) NOT NULL | Raison sociale |
| `siren` | String(9) | Contrôlé par la clé de Luhn ; nomme le FEC |
| `rna` | String(10) | `W` + 9 chiffres |
| `address_line1/2` · `postal_code` · `city` · `country` | String | Adresse du siège (`country` défaut `France` ; code postal français sur 5 chiffres) |
| `purpose` | Text | Objet |
| `signatory_name` · `signatory_title` · `signature_path` | String | Signataire des reçus fiscaux (lot B) |
| `legal_form` · `share_capital_cents` · `rcs_city` · `vat_number` | String / Integer | Mentions légales, seule source pour les factures et les baux (lot G2) ; mention d'immatriculation composée par `organization.rcs_mention` |
| `naf_code` · `naf_nomenclature` | String(8) / String(12) | Activité, code sans point comme Sirene (« 6820B »), affiché « 68.20B » |
| `vat_due_day` | Integer | Lot T3 : jour d'échéance de la CA3 (15 à 24) le mois suivant ; nul : 24 |
| `jei_since` | Date | Jeune entreprise innovante depuis cette date (sociétés, lot T1, migration `b2d4f6a8c0e1`) ; repris par la liasse et les crédits d'impôt (lot suivant) |

## BrevoLink — Adhérent ↔ contact Brevo

**Table :** `brevo_links` (lot B2, migration `e8f0a2c4b6d9`) : `entity_id` (unique, `ON DELETE SET
NULL` : le lien survit au tiers le temps de le retirer de la liste), `contact_id` (identifiant Brevo,
unique), `email` et `payload_hash` (dernier envoi : un contact inchangé n'est pas renvoyé), `in_list`,
`state` (`linked`, `conflict`, `removed`), `note` (motif), `synced_at`.

## ClosingStep / ClosingEvent — Assistant de clôture

`closing_steps(fiscal_year_id, step, state todo|done|skipped, note, user_id, updated_at)`, unique par
exercice et étape (`checks`, `inventory`, `dedicated_funds`, `result`, `fec`, `close`, `opening`,
`allocation`) ; `closing_events(fiscal_year_id, step, action, user_id, at, details_json)` : journal
d'audit. L'étape `close` est déduite du statut de l'exercice ; `opening` et
`allocation` sont marquées par l'assistant (remises à faire à la réouverture).

## Project — Projet / activité

**Table :** `projects` (lot C.1, migration `e7a4c2d9f531`) : `name` unique, `description`,
`start_date` · `end_date` (facultatives), `manager` (texte libre), `archived` (n'est plus proposé à la
saisie), `created_at`. Axe analytique unique (OA11), porté par `journal_lines`, `purchase_lines` et
`rules` (`project_id`, ON DELETE SET NULL). Un projet utilisé ne se supprime pas : on l'archive.

## BudgetLine — Budget

**Table :** `budget_lines` (lot C.2, migration `f2b6d8a3c147`) : `fiscal_year_id` CASCADE,
`account_id` (classe 6 ou 7, regroupement admis : le réalisé se calcule par préfixe), `project_id`
CASCADE (NULL : budget général), `month` (rang du mois dans l'exercice, 1 = premier mois ; NULL =
montant annuel réparti par douzièmes), `amount_cents` (≥ 0, dans le sens naturel du compte). Index
`(fiscal_year_id, project_id)`. Un projet qui a un budget ne se supprime pas (archivage).

## CashForecastItem — Saisie du prévisionnel

**Table :** `cash_forecast_items` (lot C.4, migration `a8c3e5f7b209`) : `date`, `label`, `amount_cents`
(positif : encaissement, négatif : décaissement), `bank_account_id` SET NULL (facultatif),
`repeat_monthly_until` (répétition mensuelle jusqu'à cette date), `created_at`. Le prévisionnel
lui-même est calculé à la demande (`services/cash_forecast.py`), sans stockage.

## ReceiptSettings — Paramètres des reçus fiscaux

**Table :** `receipt_settings` (une ligne, lot B.1, migration `c1e5a7b9d402`) : `enabled`,
`eligibility` (`general_interest` / `public_utility` / `other`), `eligibility_detail`, `rescrit_ref`,
`cgi_articles_json` (`["200", "238bis", "978"]`), `donation_prefixes_json` (défaut `["7541"]`),
`default_mode` (`annual` / `single`), `acknowledged_at` · `acknowledged_by_user_id` (déclaration de
responsabilité), `updated_at`. Signataire et signature : table `organization`
(`signatory_name`, `signatory_title`, `signature_path`).

## Reçus émis (lot B.2, migration `d3f7b9c1e504`)

- `receipt_counters(year PK, last_number)` : numérotation continue par année civile.
- `donation_receipts` : `number` unique `AAAA-NNNNN`, `year`, `entity_id`, `person_kind`, `mode`
  (`annual` / `single`), `total_cents`, `donor_json` (nom, adresse, SIREN figés à l'émission),
  `status` (`issued` / `cancelled`), `cancel_reason`, `replaced_by_id`, `pdf_path` · `pdf_sha256`,
  `issued_at` · `issued_by_user_id`, `sent_at` · `sent_to`. Jamais supprimé.
- `donation_receipt_items` : `receipt_id` CASCADE, `journal_line_id` ou `in_kind_id`, `date`,
  `amount_cents`, `nature` (`cash` / `securities` / `in_kind`), `form` (`manual`, `private_deed`,
  `authentic`, `other`), `payment_method` (`cash`, `check`, `transfer`, `none`). Une ligne de don ne
  figure que sur un seul reçu émis (contrôle applicatif : un reçu annulé la libère).
- `in_kind_donations` : `entity_id`, `date`, `description`, `valuation_cents`, `valuation_method`.

## SimpleCategory — Catégorie de la comptabilité simplifiée

**Table :** `simple_categories` (lot D.2, migration `f6b1d4e8a207`) : `code` unique, `label`, `kind`
(`income` / `expense`), `account_id` (compte 7 ou 6 du plan), `position`, `active`. Pré-remplie au
premier accès (cotisations 756, dons 7541, subventions 74, ventes 706…, achats 606…, locations 613,
salaires 64…). Le mode de tenue est dans la méta-base : `instances.bookkeeping` (`double` /
`simple`, colonne ajoutée par `seed_meta.py`).

## DedicatedFund / DedicatedFundMovement — Fonds dédiés

`dedicated_funds(label, kind subsidy|contribution|public_generosity, resource_account_id NULL,
entity_id NULL (financeur), project_id NULL (projet financé, lot C.5, migration `b9d4f6a8c310`),
origin_fiscal_year_id, amount_cents, created_at)` : ressource affectée
reçue. Comptes par nature (ANC 2018-06) : 6894 / 194 / 7894, 6895 / 195 / 7895, 6896 / 196 / 7896.
`dedicated_fund_movements(fund_id CASCADE, fiscal_year_id CASCADE, kind allocation|use, amount_cents,
entry_id SET NULL)` : dotation ou utilisation d'un exercice, avec son écriture
(`source='DEDICATED_FUND'`). Migration `d5f3b8e1a426` (phase A.6).

**Propriétés calculées :**
- `total_debit` — somme des `debit_cents` de toutes les lignes
- `total_credit` — somme des `credit_cents` de toutes les lignes

**Relations :** `lines` (cascade delete) → `JournalLine[]`, `odoo_lines` → `OdooImportLine[]`

---

## JournalLine — Ligne d'écriture

**Table :** `journal_lines`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `entry_id` | Integer FK→journal_entries ON DELETE CASCADE | |
| `account_id` | Integer FK→accounts | |
| `label` | String(300) | Libellé optionnel de la ligne |
| `debit_cents` | Integer default=0 | Montant débit **en centimes** |
| `credit_cents` | Integer default=0 | Montant crédit **en centimes** |
| `project_id` | Integer FK→projects SET NULL, indexé | Projet / activité (lot C.1) ; une ligne ventilée devient plusieurs lignes de même compte |
| `entity_id` | Integer FK→entities SET NULL | Donateur d'une ligne de don choisi explicitement (reçus fiscaux, lot B.2) |
| `vat_code` | String(16), indexé | Code de TVA (`data/vat_codes.json`, lot T2, migration `c3e5a7b9d1f2`) : sur une ligne de taxe (445…), ou sur la ligne de produit d'une vente sans TVA française |
| `vat_base_cents` | Integer | Base HT d'une ligne de taxe, toujours positive : son signe est celui de la ligne (contrepassation, avoir) |
| `vat_return_id` | FK→vat_returns SET NULL, indexé | Lot T3 : déclaration qui a retenu la ligne ; colonne libre de la garde (posée sur une écriture validée) |
| `created_at` | DateTime | |

> Les montants sont stockés en centimes entiers pour éviter les erreurs d'arrondi flottant. Ex : 1 234,56 € → `123456`.

---

## BankAccount — Compte bancaire

**Table :** `bank_accounts`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `label` | String(100) NOT NULL | Ex : `"CIC Compte courant"` |
| `iban` | String(34) | Ex : `"FR76 3000 6000 0112 3456 7890 189"` (aucun pour une caisse) |
| `kind` | String(8) default `bank` | `bank` (relevés OFX / Qonto, rapprochement) ou `cash` (caisse, compte 53x, mouvements saisis) — lot D.1, migration `e5a9c3d7f106` |
| `account_id` | Integer FK→accounts NOT NULL | Compte GL associé (ex : compte `512xxx`) |
| `qonto_account_id` | String(36) UNIQUE nullable | Compte Qonto rattaché (UUID) ; NULL = pas synchronisé avec Qonto |
| `qonto_sync_from` | Date nullable | Date de début de la synchronisation Qonto |
| `qonto_synced_at` | DateTime nullable | Curseur : début de la dernière synchronisation Qonto **réussie** (UTC) ; NULL = jamais (prochaine synchro complète) |
| `created_at` | DateTime | |

**Relations :** `transactions` → `BankTransaction[]` (lazy dynamic)

---

## BankStatement — Relevé de compte mensuel (PDF)

**Table :** `bank_statements` — un relevé **en vigueur** par compte et par mois (index unique partiel
`uq_bank_statements_active`, `removed_at IS NULL`), jamais supprimé depuis l'interface ; fichier dans
`uploads/<instance>/releves/<id du compte>/<AAAA-MM>.pdf` (`<AAAA-MM>-2.pdf`… après un retrait).

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `bank_account_id` | Integer FK→bank_accounts RESTRICT | Compte du relevé |
| `period` | Date NOT NULL | 1er jour du mois |
| `source` | String(10) | `qonto` (récupéré) ou `upload` (déposé) |
| `qonto_id` | String(36) nullable | Identifiant du relevé chez Qonto |
| `file_path` | String(255) NOT NULL | Relatif au dossier de l'instance |
| `file_name` / `file_size` / `sha256` | | Nom d'origine, taille, empreinte (remplacement si elle change) |
| `fetched_at` / `replaced_at` | DateTime | Récupération ou dépôt / dernier remplacement |
| `user_id` | Integer nullable | Auteur (nul pour la synchronisation automatique) |
| `removed_at` / `removed_by_user_id` / `removed_reason` | nullable | Retrait tracé (issue #3) : le relevé sort du mois, le fichier reste |

## BankTransaction — Transaction bancaire importée

**Table :** `bank_transactions`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `bank_account_id` | Integer FK→bank_accounts | |
| `fitid` | String(100) NOT NULL | Identifiant unique : `<FITID>` OFX, ou UUID de la transaction Qonto |
| `source` | String(10) NOT NULL default `ofx` | Origine : `ofx` ou `qonto` |
| `transaction_date` | Date NOT NULL | Date de l'opération (`<DTPOSTED>`) |
| `value_date` | Date | Date de valeur (`<DTAVAIL>`) |
| `amount_cents` | Integer NOT NULL | Signé : négatif = débit, positif = crédit |
| `label` | String(500) | Libellé (`<MEMO>` ou `<NAME>`) |
| `raw_type` | String(40) | Type OFX (`DEBIT`, `CREDIT`, `INT`…) ou `operation_type` Qonto (`transfer`, `card`, `qonto_fee`…) — filtrable par les règles |
| `reconciled` | Boolean default=False | `True` si liée à une ligne d'écriture |
| `journal_line_id` | Integer FK→journal_lines nullable | Lien de rapprochement |
| `entity_id` | Integer FK→entities nullable | Tiers assigné (par règle ou manuellement) |
| `category` | String(100) | Catégorie libre assignée par le moteur de règles |
| `imported_at` | DateTime | |
| `counterparty` | String(200) | Contrepartie normalisée (Qonto `clean_counterparty_name`) |
| `note` | Text | Note saisie dans Qonto |
| `is_reversed` | Boolean NOT NULL default=False | Annulée par la banque après règlement : plus rapprochable, ignorée par les règles |
| `attachment_count` | Integer nullable | Nombre de justificatifs dans Qonto (NULL pour l'OFX) |
| `attachment_required` / `attachment_lost` | Boolean nullable | Justificatif exigé / déclaré perdu (Qonto) |
| `source_updated_at` | DateTime nullable | `updated_at` Qonto de la dernière mise à jour reçue |
| `qonto_category` | String(60) nullable | Code de catégorie Qonto (`online_service`…) ; NULL = jamais lue, `""` = lue vide |
| `qonto_cashflow_category` / `qonto_cashflow_subcategory` | String(120) nullable | Catégorie et sous-catégorie de trésorerie Qonto (noms français) |

**Contrainte unique :** `(bank_account_id, fitid)` — empêche les doublons à la réimportation et entre deux synchronisations Qonto.

---

## Product — Produit / service du catalogue (tenant)

**Table :** `products` — `id`, `name` (String(200) UNIQUE), `reference`, `kind` (`purchase` / `sale` /
`both`), `purchase_account_id` (FK accounts, 6…), `sale_account_id` (FK accounts, 7…), `vat_rate_bp`
(Integer, points de base : 2000 = 20 %), `active` (archivé = faux), `created_at`.

---

## Purchase — Facture d'achat (tenant)

**Table :** `purchases` — facture fournisseur reçue dans Qonto (`source = qonto`) ou saisie dans
l'application (`manual`).

| Colonne | Type | Description |
|---------|------|-------------|
| `qonto_id` | String(36) UNIQUE nullable | `id` Qonto |
| `entity_id` | FK→entities ON DELETE SET NULL (indexé) | Fournisseur rattaché |
| `supplier_name`, `qonto_supplier_id`, `supplier_vat`, `supplier_siret`, `supplier_iban` | String | Instantané du fournisseur (Qonto ou facture lue) |
| `invoice_number`, `issue_date` (indexé), `due_date`, `payment_date`, `currency` | | |
| `total_cents` | Integer NOT NULL | TTC **positif** (avoir : `is_credit_note`) |
| `untaxed_cents`, `tax_cents`, `payable_cents` | Integer nullable | Souvent NULL hors facture électronique |
| `is_credit_note`, `is_einvoice` | Boolean | |
| `qonto_status` | String(20) (indexé) | `to_review`, `to_approve`, `awaiting_payment`, `pending`, `scheduled`, `paid`, `archived`, `rejected`, `discarded` |
| `is_hidden` | Boolean (indexé) | Rejetée, écartée ou non financière : jamais comptabilisée |
| `attachment_id`, `related_qonto_ids` | String / Text (JSON) | Pièce Qonto ; factures liées d'un avoir |
| `attachment_path`, `attachment_name`, `attachment_mime`, `attachment_size` | String / Integer | Pièce d'une facture saisie (chemin relatif au dossier de l'instance) |
| `idempotency_key`, `qonto_upload_status`, `qonto_upload_error` | String(36) / String(10) / Text | Envoi à Qonto d'une facture saisie : clé réutilisée au renvoi, NULL / `sent` / `failed` |
| `lines_edited` | Boolean | Lignes modifiées par le trésorier : plus régénérées |
| `journal_entry_id` | FK→journal_entries | Écriture d'achat (AC) = comptabilisée |
| `review_reason` | Text | Changement Qonto après comptabilisation, à revoir |
| `source_updated_at`, `raw_payload`, `created_at`, `updated_at` | | `raw_payload` : dernière réponse Qonto |

**`purchase_lines`** (CASCADE) : `position`, `product_id`, `account_id`, `label`, `untaxed_cents`,
`vat_rate_bp` (NULL = à confirmer), `vat_cents`, `total_cents`, `project_id` (repris sur la ligne de
charge à la comptabilisation).

**`purchase_payments`** (CASCADE) : `qonto_transaction_id` (UUID de la transaction = `fitid` ;
NULL pour un lien hors Qonto), `origin` (`qonto`, `match` automatique, `manual` choisi),
`bank_transaction_id` (résolu à l'import), `journal_entry_id` (règlement BQ) ; uniques
`(purchase_id, qonto_transaction_id)` et `(purchase_id, bank_transaction_id)`.

---

## SyncCursor — Curseur de synchronisation (tenant)

**Table :** `sync_cursors` — `key` (UNIQUE, ex. `qonto_supplier_invoices`), `sync_from` (date de
début), `synced_at` (début de la dernière synchronisation réussie, UTC).

---

## IgnoredCounterparty — Contrepartie à ne plus proposer (tenant)

**Table :** `ignored_counterparties` — `id`, `name_key` (String(200) UNIQUE, nom normalisé), `label`, `created_at`.
Une contrepartie de débit ignorée sur l'écran « Contreparties à valider » n'est plus jamais proposée
comme fournisseur, pour les transactions présentes et futures.

---

## Entity — Tiers (clients, fournisseurs, adhérents, salariés…)

**Table :** `entities`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `name` | String(200) UNIQUE NOT NULL | Nom affiché (ex : `"URSSAF"`, `"EDF"`) |
| `entity_type` | String(20) NOT NULL default=`AUTRE` | Type parmi les valeurs ci-dessous |
| `account_code` | String(20) nullable | Code compte GL associé ; fournisseur : `401NNN` (attribué et créé dans le plan à la première facture comptabilisée) |
| `email` | String(200) nullable (indexé) | Clé de rattachement HelloAsso / Odoo |
| `is_member` | Boolean default=False | `True` pour les adhérents (basculé auto par les syncs) |
| `notes` | Text nullable | Informations libres |
| `default_product_id` | FK→products ON DELETE SET NULL | Produit proposé sur les lignes de ses factures d'achat |
| `qonto_supplier_id` | String(36) (indexé) | Identifiant du fournisseur dans Qonto |
| `vat_number` / `siret` / `iban` | String(30) / String(14) (indexés) / String(34) | Reconnaissance du fournisseur : id Qonto → TVA → SIRET → IBAN → nom (`purchase_sync.find_supplier`) |
| `vat_regime` | String(8) NOT NULL default=`fr` | Régime TVA (lot T2) : `fr`, `eu`, `world` ; proposé d'après le n° de TVA ou le pays à la création (aussi par les synchronisations) ; `purchases.vat_regime` et `sales.vat_regime` le remplacent sur une pièce |
| `siren` | String(9) (indexé) | 9 premiers chiffres du SIRET, dérivés à chaque écriture du SIRET (`Entity._derive_siren`) ; peut exister seul (lot G2) |
| `naf_code` · `naf_nomenclature` | String(8) / String(12) | Activité du tiers (Sirene) |
| `address_line1` · `address_line2` · `postal_code` · `city` · `country` | String | Adresse du donateur (lot B.1, migration `c1e5a7b9d402`) ; exigée à l'émission d'un reçu, pas à la saisie |
| `person_kind` | String(12) nullable | `individual` (particulier) ou `company` (entreprise ou organisme) : modèle de reçu |
| `created_at` | DateTime | |

**Types d'entité (`entity_type`) :**

| Valeur | Signification |
|--------|---------------|
| `CLIENT` | Client (créé auto par sync POS / factures Odoo) |
| `FOURNISSEUR` | Fournisseur |
| `SALARIE` | Salarié |
| `ADHERENT` | Adhérent (basculé auto si item Membership HelloAsso ou ligne `Adhésion` POS) |
| `ORGANISME` | Organisme public ou social (URSSAF, DGFIP…) |
| `AUTRE` | Autre |

**Relations :**
- `transactions` → `BankTransaction[]` (lazy dynamic)
- côté inverse non déclaré, mais référencé via FK `entity_id` (ON DELETE SET NULL) par : `Order`, `CustomerInvoice`, `HelloAssoOrder`, `HelloAssoItem`.

**Helpers de résolution** (`app/services/entity_resolver.py`) :
- `entity_by_email(cache, email)` — recherche insensible à la casse avec cache local au sync.
- `unique_entity_name(base_name, email=None)` — garantit l'unicité de `Entity.name` (suffixe par email puis `#N`).

**Statut d'adhésion** (`app/services/membership_status.py`, fonctions pures) — la date anniversaire et le statut sont **calculés**, non stockés :
- `member_birthday(last_ha, last_pos)` → échéance = date d'adhésion la plus récente + 365 j (date du jour si aucune).
- `member_status(last_ha, last_pos)` → `{status, color, label, css}`. `status` ∈ `?`/`asha`/`ok` (présence de données) ; `color` ∈ `red` (échéance ≤ aujourd'hui) / `orange` (≤ +30 j) / `green` (à jour).
- `build_member_rows(...)`, `sort_member_rows(rows, sort_by, sort)` — utilisés par la liste, les exports et la relance.

---

## EmailTemplate — Gabarit d'email éditable

**Table :** `email_templates` (base tenant) — migration `b3e1a7c2d9f4`.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `key` | String(50) UNIQUE NOT NULL | Identifiant du gabarit (ex. `membership_reminder`) |
| `subject` | String(300) NOT NULL | Sujet (rendu Jinja) |
| `body_html` | Text NOT NULL | Corps HTML (rendu Jinja) |
| `updated_at` | DateTime | Dernière modification |

Variables de rendu de la relance : `{{ nom }}`, `{{ email }}`, `{{ date_anniversaire }}`, `{{ lien_helloasso }}`.
`EmailTemplate.get_or_default(key)` retourne le gabarit en base ou un objet par défaut non persisté.
Le gabarit `membership_reminder` est seedé par la migration.

---

## Payout — Versement Stancer

**Table :** `payouts`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `stancer_id` | String(64) UNIQUE NOT NULL | ID renvoyé par l'API Stancer (sert de clé d'idempotence à la sync) |
| `amount_cents` | Integer NOT NULL | Montant **net** versé en banque, en centimes (champ API `total`) |
| `currency` | String(3) NOT NULL default=`EUR` | Code ISO 4217 |
| `status` | String(20) NOT NULL default=`pending` | `pending`, `to_pay`, `in_progress`, `paid`, `done`, `failed` |
| `date_payout` | Date | Date d'émission du versement par Stancer (`date_paym`) |
| `date_bank` | Date | Date d'arrivée sur le compte bancaire |
| `statement_description` | String(200) | Libellé qui apparaîtra sur le relevé bancaire |
| `fees_cents` | Integer default=0 | Frais Stancer prélevés sur ce versement |
| `description` | String(500) | Référence Stancer (champ API `reference`, ex : `588927`) |
| `raw_payload` | Text | JSON brut renvoyé par l'API (utile pour debug et champs additionnels) |
| `bank_transaction_id` | Integer FK→bank_transactions ON DELETE SET NULL (indexé) | Lien automatique vers la transaction bancaire correspondante |
| `created_at` | DateTime | Horodatage Stancer (champ `created` de l'API) |
| `imported_at` | DateTime | Horodatage de la dernière synchro |

**Relations :**
- `payments` (lazy dynamic) → `Payment[]`
- `bank_transaction` → `BankTransaction` (rapprochement automatique au moment de la sync)

**Comportement :**
- *Upsert* sur la clé `stancer_id`. Les statuts évoluent typiquement de `pending` → `to_pay` → `paid` au fil des resyncs.
- À chaque *upsert*, si `bank_transaction_id` est nul, le service tente un appariement par référence Stancer dans le libellé OFX (voir `_match_bank_transaction` dans services.md). Le lien existant n'est jamais cassé.

---

## Payment — Paiement Stancer rattaché à un payout

**Table :** `payments`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `stancer_id` | String(64) UNIQUE NOT NULL | ID Stancer du paiement (clé d'idempotence) |
| `payout_id` | Integer FK→payouts ON DELETE SET NULL (indexé) | Payout dans lequel ce paiement a été inclus |
| `amount_cents` | Integer NOT NULL | Montant brut du paiement |
| `currency` | String(3) NOT NULL default=`EUR` | |
| `status` | String(20) | `authorized`, `to_capture`, `captured`, `paid`, `refused`, `expired`, `canceled`, `disputed`, `failed` |
| `method` | String(20) | Moyen de paiement (`card`, `sepa`, …) |
| `description` | String(500) | Description du paiement |
| `order_id` | String(64) | Identifiant de commande côté marchand |
| `unique_id` | String(64) | Identifiant unique fourni à la création |
| `customer_email` | String(200) | Email client (extrait de `customer.email`) |
| `customer_name` | String(200) | Nom client (extrait de `customer.name`) |
| `date_payment` | DateTime | Date du paiement |
| `raw_payload` | Text | JSON brut Stancer |
| `created_at` | DateTime | Horodatage Stancer |
| `imported_at` | DateTime | |

**Relation :** `payout` → `Payout`. Côté `Payout`, accès via `payout.payments` (lazy dynamic).

**Source :** route `GET /v2/payouts/{id}/payments` de l'API Stancer, appelée pendant `sync_payouts()` après l'*upsert* du payout parent.

---

## SyncJob — Job de synchronisation en arrière-plan

**Table :** `sync_jobs`

Suit l'exécution d'une synchronisation lancée en arrière-plan (thread daemon, voir `services/sync_jobs.py`) : Stancer, Qonto, et métriques (GA4 / Facebook, synchrones). Permet à la SPA d'afficher la progression (`GET /api/v1/jobs/<id>`, composant `JobStatus`) sans bloquer la requête HTTP.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `kind` | String(40) NOT NULL (indexé) | `payouts`, `payout_payments`, `qonto_transactions`, `qonto_supplier_invoices`, `metrics` |
| `payout_id` | Integer FK→payouts ON DELETE SET NULL (indexé) | Renseigné uniquement pour `kind='payout_payments'` |
| `bank_account_id` | Integer FK→bank_accounts ON DELETE SET NULL (indexé) | Renseigné pour `kind='qonto_transactions'` |
| `started_by_user_id` | Integer | Utilisateur (méta-base, sans clé étrangère) qui a lancé le job : destinataire de la notification de fin ; nul hors requête |
| `status` | String(20) NOT NULL default=`running` (indexé) | `running`, `done`, `failed` |
| `started_at` | DateTime NOT NULL | |
| `finished_at` | DateTime | Renseigné quand `status` passe à `done` ou `failed` |
| `progress_done` | Integer NOT NULL default=0 | Compteur d'éléments traités |
| `progress_total` | Integer | Total connu (peut être nul tant que la pagination n'est pas terminée) |
| `message` | Text | Dernier message de progression ou erreur |
| `result_json` | Text | Dictionnaire de résultats sérialisé (ex : `{"imported": 12, "updated": 3, ...}`) |

**Propriétés calculées :**
- `is_running` — `True` si `status == 'running'`
- `is_terminal` — `True` si `status in ('done', 'failed')`

**Idempotence :** `sync_jobs.start` refuse de créer un nouveau job si un job de même type et mêmes champs (`payout_id`, `bank_account_id`) est déjà `running` — il retourne le job existant. L'utilisateur peut donc cliquer plusieurs fois sans déclencher de doublon.

**Throttle :** la progression n'est persistée en DB qu'à chaque 5e tick du callback (`sync_jobs.PROGRESS_THROTTLE`) pour ne pas saturer SQLite. Le statut terminal (`done` / `failed`) est toujours écrit.

---

## Notification — Notification d'un utilisateur

**Table :** `notifications` (base de l'instance)

Créée à la fin d'une tâche en arrière-plan (`services/notifications.py`, appelé par `sync_jobs.run`), lue par `GET /api/v1/notifications`.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `user_id` | Integer (indexé) | Destinataire (utilisateur de la méta-base, sans clé étrangère) ; nul = tous les utilisateurs de l'instance |
| `kind` | String(40) NOT NULL | `job_done`, `job_failed` |
| `level` | String(10) NOT NULL | `success`, `info`, `warning` (job terminé avec des erreurs), `danger` (échec) |
| `title` | String(200) NOT NULL | « Synchronisation des transactions Qonto terminée » |
| `message` | Text | Résumé du résultat, ou message d'erreur du job |
| `url` | String(300) | Écran de la SPA concerné (`/bank-accounts/<id>/transactions`, `/payouts/`, `/purchases/`…) |
| `job_id` | Integer FK→sync_jobs ON DELETE SET NULL (indexé) | Job à l'origine |
| `created_at` | DateTime NOT NULL (indexé) | |
| `read_at` | DateTime | Nul tant que non lue |

Les notifications **lues** depuis plus de 90 jours (`notifications.RETENTION_DAYS`) sont supprimées à chaque création. Une notification destinée à toute l'instance (`user_id` nul) a un seul état de lecture, partagé.

---

## OdooImportLine — Ligne Odoo en staging

**Table :** `odoo_import_lines`

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `import_batch` | String(50) NOT NULL (indexé) | Nom du lot d'import, ex : `"odoo-20250115"` |
| `invoice_number` | String(100) | Numéro de facture Odoo |
| `invoice_date` | Date | |
| `partner_name` | String(200) | Nom du client/fournisseur |
| `product_name` | String(200) | Désignation du produit |
| `amount_ht_cents` | Integer | Montant HT en centimes |
| `tax_amount_cents` | Integer | Montant TVA en centimes |
| `amount_ttc_cents` | Integer | Montant TTC en centimes |
| `account_code` | String(20) | Code compte proposé par Odoo |
| `journal_entry_id` | Integer FK→journal_entries nullable | Lien après comptabilisation |
| `imported_at` | DateTime | |

**Flux :** Les lignes arrivent dans cette table en état "en attente". Elles sont examinées par le comptable, puis comptabilisées (création d'une `JournalEntry` liée).

---

## Order — Commande POS Odoo

**Table :** `orders` — miroir local du modèle Odoo `pos.order`, synchronisé via XML-RPC par `app/services/odoo_pos_sync.py`.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `odoo_id` | Integer UNIQUE NOT NULL (indexé) | ID Odoo — clé d'idempotence |
| `name` | String(200) | Nom Odoo (ex : `POS/0042`) |
| `pos_reference` | String(200) (indexé) | Référence POS |
| `state` | String(20) | `draft`, `paid`, `done`, `invoiced`, `cancel` |
| `session_id` / `session_name` | Integer / String(200) | Session POS |
| `partner_id` / `partner_name` / `partner_email` | Integer / String(200) / String(200) (indexé) | Partenaire Odoo |
| `entity_id` | Integer FK→entities ON DELETE SET NULL (indexé) | Tiers local rattaché par email |
| `user_id` / `user_name` | Integer / String(200) | Vendeur |
| `company_id` | Integer | Société Odoo |
| `date_order` | DateTime (indexé) | Date de la commande |
| `amount_total_cents` / `amount_tax_cents` / `amount_paid_cents` / `amount_return_cents` | Integer NOT NULL default=0 | Montants TTC / TVA / payé / rendu monnaie |
| `currency` | String(3) NOT NULL default `EUR` | |
| `note`, `raw_payload` | Text | Note + JSON brut de la réponse Odoo |
| `created_at`, `imported_at` | DateTime | |

**Relations :**
- `lines` (lazy dynamic, cascade) → `OrderLine[]`
- `payments` (lazy dynamic, cascade) → `OrderPayment[]`
- `entity` → `Entity` (par FK `entity_id`)

**Constantes** (`app/models/order.py`) :

```python
POS_ORDER_STATES = [
    ("draft", "Brouillon"), ("paid", "Payée"), ("done", "Comptabilisée"),
    ("invoiced", "Facturée"), ("cancel", "Annulée"),
]
```

---

## OrderLine — Ligne de commande POS

**Table :** `order_lines` (FK CASCADE depuis `orders`)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `odoo_id` | Integer UNIQUE NOT NULL (indexé) | `pos.order.line.id` |
| `order_id` | Integer FK→orders ON DELETE CASCADE (indexé) | |
| `product_id` / `product_name` / `full_product_name` | Integer / String(300) / String(500) | Produit |
| `qty` / `discount` | Float NOT NULL default=0 | |
| `price_unit_cents` / `price_subtotal_cents` / `price_subtotal_incl_cents` | Integer NOT NULL default=0 | |
| `tax_ids` | String(200) | CSV des IDs taxes Odoo |
| `note`, `raw_payload` | Text | |
| `imported_at` | DateTime | |

> Le matching d'adhérent utilise `LIKE '%adh%sion%'` sur `product_name` / `full_product_name` (insensible à la casse).

---

## OrderPayment — Paiement POS

**Table :** `order_payments` (FK CASCADE depuis `orders`)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `odoo_id` | Integer UNIQUE NOT NULL (indexé) | `pos.payment.id` |
| `order_id` | Integer FK→orders ON DELETE CASCADE (indexé) | |
| `name` | String(200) | |
| `payment_method_id` / `payment_method_name` | Integer / String(200) | |
| `amount_cents` | Integer NOT NULL default=0 | |
| `currency` | String(3) NOT NULL default `EUR` | |
| `payment_date` | DateTime (indexé) | |
| `card_type`, `transaction_id` | String | |
| `raw_payload` | Text | |
| `imported_at` | DateTime | |

---

## CustomerInvoice — Facture client Odoo

**Table :** `customer_invoices` — miroir local d'`account.move` filtré sur `move_type='out_invoice'`, synchronisé via XML-RPC par `app/services/odoo_invoice_sync.py`.

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `odoo_id` | Integer UNIQUE NOT NULL (indexé) | `account.move.id` — clé d'idempotence |
| `name` | String(100) (indexé) | Numéro de facture (ex : `INV/2026/00042`) |
| `ref` | String(200) | Référence libre |
| `state` | String(20) (indexé) | `draft`, `posted`, `cancel` |
| `payment_state` | String(20) (indexé) | `not_paid`, `in_payment`, `partial`, `paid`, `reversed`, `invoicing_legacy` |
| `partner_id` / `partner_name` / `partner_email` | Integer / String(200) / String(200) (indexé) | Client Odoo |
| `entity_id` | Integer FK→entities ON DELETE SET NULL (indexé) | Tiers local rattaché par email |
| `invoice_date` | Date (indexé) | Date d'émission |
| `invoice_date_due` | Date | Échéance |
| `currency` | String(3) NOT NULL default `EUR` | |
| `amount_untaxed_cents` / `amount_tax_cents` / `amount_total_cents` / `amount_residual_cents` | Integer NOT NULL default=0 | HT / TVA / TTC / Reste dû |
| `invoice_origin` | String(200) | Origine (ex : `SO/2026/0042`) |
| `journal_name` | String(100) | Nom du journal de ventes Odoo |
| `narration`, `raw_payload` | Text | Note bas de facture + JSON brut |
| `created_at`, `imported_at` | DateTime | |

**Relations :**
- `lines` (lazy dynamic, cascade) → `CustomerInvoiceLine[]`
- `entity` → `Entity` (par FK `entity_id`)

**Constantes** (`app/models/customer_invoice.py`) :

```python
CUSTOMER_INVOICE_STATES = [
    ("draft", "Brouillon"), ("posted", "Comptabilisée"), ("cancel", "Annulée"),
]
CUSTOMER_INVOICE_PAYMENT_STATES = [
    ("not_paid", "Non payée"), ("in_payment", "En cours de paiement"),
    ("partial", "Partiellement payée"), ("paid", "Payée"),
    ("reversed", "Annulée par avoir"), ("invoicing_legacy", "Hérité"),
]
```

> **Différence métier avec POS** : aucune notion de `is_member` n'est dérivée des factures clients. Le marquage d'adhérent reste exclusivement piloté par HelloAsso et les lignes `Adhésion` POS.

---

## CustomerInvoiceLine — Ligne de facture client

**Table :** `customer_invoice_lines` (FK CASCADE depuis `customer_invoices`)

| Colonne | Type | Description |
|---------|------|-------------|
| `id` | Integer PK | |
| `odoo_id` | Integer UNIQUE NOT NULL (indexé) | `account.move.line.id` |
| `invoice_id` | Integer FK→customer_invoices ON DELETE CASCADE (indexé) | |
| `product_id` / `product_name` | Integer / String(300) | |
| `description` | String(500) | Champ Odoo `name` (souvent verbeux) |
| `qty` / `discount` | Float NOT NULL default=0 | |
| `price_unit_cents` / `price_subtotal_cents` / `price_total_cents` | Integer NOT NULL default=0 | HT / TTC |
| `tax_ids` | String(200) | CSV des IDs taxes Odoo |
| `account_code` | String(20) | Préfixe extrait du nom de compte produit Odoo |
| `raw_payload` | Text | |
| `imported_at` | DateTime | |

**Filtrage** : seules les lignes "produit" sont synchronisées. Le filtre côté `odoo_invoice_sync._is_product_line()` accepte `display_type='product'` (Odoo ≥ 16) ou — en fallback — toute ligne ayant un `product_id` non vide.

---

## HelloAssoForm / Order / Item / Payment

**Tables :** `helloasso_forms`, `helloasso_orders`, `helloasso_items`, `helloasso_payments` — miroir des formulaires HelloAsso et de leurs commandes. Synchronisé par `app/services/helloasso_sync.py` (API v5, OAuth2 client_credentials).

Schéma simplifié :

| Table | FK | Champs notables |
|-------|-----|-----------------|
| `helloasso_forms` | — | `form_slug` (PK fonctionnelle), `form_type`, `title`, `currency` |
| `helloasso_orders` | `entity_id` ON DELETE SET NULL | `helloasso_id`, `date`, `amount_total_cents`, `payer_*`, `form_slug`/`form_type` |
| `helloasso_items` | `order_id` CASCADE + `entity_id` ON DELETE SET NULL | `helloasso_id`, `name`, `type` (`Membership`, `Donation`, ...), `state`, `amount_cents`, `user_first_name`/`user_last_name`/`user_email` |
| `helloasso_payments` | `order_id` CASCADE | `helloasso_id`, `payment_date`, `payment_means`, `state`, `amount_cents` |

**Règle métier** : toute Entity ayant ≥ 1 `helloasso_items.type='Membership'` (ou ligne POS `Adhésion`) bascule en `is_member=True` + `entity_type='ADHERENT'`. Cette logique est centralisée dans `helloasso_sync.py` (création) et `odoo_pos_sync._refresh_pos_member_flag` (rattrapage).

**Endpoints HelloAsso utilisés** :
- `POST /oauth2/token` (token ~30 min)
- `GET /v5/organizations/{slug}/forms`
- `GET /v5/organizations/{slug}/orders?withDetails=true` (items + payments embarqués, pagination `pageIndex`/`totalPages`)

Les montants HelloAsso sont **déjà en centimes entiers** dans l'API.

---

## Associate, ShareMovement, ShareMovementLine, AssociateExpense — Module « Associés »

Sociétés (SCI, entreprises) dont l'instance a `has_associates` (claudedocs/design_associes.md).

**`associates`** : un associé = une entité (`entity_id`, unique) et son compte courant (`account_id`,
unique, sous-compte 455 : 4551001… proposé). `interest_rate_bp` (null : taux de la structure,
`organization.associate_interest_rate_bp`, 0 par défaut), `notes`. Le solde du compte courant se
lit dans le grand livre (créditeur positif : la société doit à l'associé).

**`share_movements`** / **`share_movement_lines`** : registre des parts, hors comptabilité.
Mouvement daté (`kind` : `opening`, `subscription`, `transfer`, `donation`, `succession`, `reunion`,
`reduction` ; `nominal_cents`, `price_cents`, pièce jointe) ; lignes (associé, `nature` :
`full` / `usufruct` / `bare`, `parts` **signé**). La situation à une date est la somme des lignes
jusqu'à cette date ; parts du capital = pleine propriété + nue-propriété.

**`associate_expenses`** : note de frais d'un associé (charge, TVA, pièce, écriture).

**`purchase_payments.associate_id`** : règlement d'une facture par le compte courant d'un associé
(`origin = "associate"`, au plus un par facture).

## Sale, SaleLine, SaleCounter, SaleEmail, BillingSettings — Module « Ventes » (lot S1)

Migration `c3d5e7f9a1b4` (claudedocs/design_ventes.md).

| Table | Rôle |
|---|---|
| `sales` | Devis, factures, avoirs, modèles (`kind`) ; `status` (`draft`, `issued`, `partially_paid`, `paid`, `canceled`), `number` attribué à l'émission (unique par `kind`), `series_year` / `series_seq`, client figé à l'émission (`client_snapshot`, JSON), dates (émission, échéance, prestation), `operation_type` (`goods`, `services`, `both`), totaux en centimes, `vat_mode` figé à l'émission (`none` = art. 293 B, `receipts`, `debits`), `invoice_id` (avoir → facture), `credit_reason`, `journal_entry_id` (écriture VE), `pdf_path` (PDF Factur-X conservé), champs Qonto (lot S4) |
| `sale_lines` | Lignes : produit, désignation, description, `quantity_milli`, unité, `unit_price_cents` HT, `discount_bp`, HT, `vat_rate_bp`, TVA (calculée par taux puis répartie), compte de vente 7…, projet, `nature` (exigibilité de la TVA) |
| `sale_counters` | Dernier numéro par série (`D`, `F`, `AV`) et année civile ; avancé dans la transaction d'émission (pas de trou) |
| `sale_emails` | Envois par email (destinataires, objet, statut, erreur) |
| `billing_settings` | Une ligne : IBAN/BIC, délai de paiement, pénalités, indemnité de 40 €, escompte, pied de page, logo, message d'envoi. Les mentions légales (forme, capital, greffe, TVA) sont dans `organization` depuis le lot G2 (migration `f3b5d7e9a1c4`) |

Colonnes ajoutées : `entities.customer_account_code` (411NNN), `entities.billing_emails` (copies) ;
`products.description`, `unit`, `sale_price_cents`, `nature` ; `fiscal_years.vat_on_receipts`
(TVA des prestations à l'encaissement, sinon d'après les débits ; vrai par défaut).
Une écriture de source `SALE` n'est ni modifiable ni supprimable (on passe un avoir).

**`sale_payments`** (lot S2, migration `d4e6f8a0b2c5`) : encaissement d'une facture — `amount_cents`,
`paid_on`, `origin` (`bank` : transaction rapprochée ; `manual` : chèque, espèces…), `method`,
`bank_transaction_id`, `bank_account_id`, `journal_entry_id` (écriture `SALE_PAYMENT`, partagée par
les factures d'un même client payées par une transaction), `vat_released_cents` (TVA virée de 44574
à 44571), `qonto_marked` (lot S4). `sales.paid_cents` et le statut (`partially_paid`, `paid`) en
découlent ; supprimer l'écriture (Écritures ou « Défaire ») supprime l'encaissement.
`billing_settings` gagne `reminder_subject`, `reminder_body`.

Lot S4 (migration `e5f7a9b1c3d6`) : `entities.qonto_client_id`, `products.qonto_product_id` ; une pièce
émise par Qonto a `qonto_emit`, `qonto_id`, le numéro Qonto (`series_*` vides), `qonto_status`,
`qonto_attachment_id` (PDF récupéré en différé), `qonto_error` ; une pièce créée dans Qonto a
`source = qonto`.

Lot S5 (migration `f6a8b0c2d4e7`) : **`recurrences`** (modèle `sales.kind = template`, périodicité
mensuelle / trimestrielle / annuelle, jour d'échéance, début, fin, terme à échoir ou échu,
`next_date`, `qonto_emit`, `active`), **`sale_occurrences`** (une période préparée une seule fois :
unique `(recurrence_id, period_start)`), **`leases`** (locataire, désignation et adresse, dates, loyer
d'échéance, charges, jour d'échéance, dépôt de garantie et son écriture, comptes des loyers et des
charges, récurrence ; lot L1 : `status` brouillon / validé, `kind`, `premises_label`,
`signed_on_place`, lot L2 : `document_html`, `document_generated_at`, `document_edited`, révision `index_code`, `index_reference_period`, `index_reference_value`,
`revision_months`, `next_revision_date`, `revise_deposit`), **`lease_items`** (lignes du bail :
`letter`, `label`, `nature` bâtiment / sol / forfait, `area_m2`, `built_m2`, `billing_unit` m² / ha /
forfait, `unit_price_cents` annuel, `annual_cents`, `cadastral_refs`, `geometry`, `source`,
`partial`), **`lease_templates`** (lot L2 : `kind` unique, `title`, `body_html`, `version`, `reviewed`,
`updated_by_id`), **`lease_signatures`** (lot L4 : `submission_id`, `status` sent / completed /
declined / expired / cancelled, dates, PDF envoyé, signé et journal d'audit, `error`) et
**`lease_signers`** (`role`, `name`, `email`, associé ou tiers, `submitter_id`, `status`,
`signed_at`, `declined_at`), **`rent_indices`** (lot L5 : `code`, `period` 2026-Q2 / 2026, `value`, `source` insee / manual ; unique
code + période), **`lease_revisions`** (`due_date`, indices ancien et nouveau, loyer annuel et dépôt
avant / après, `status` pending / applied, `note`), **`rent_receipts`** (quittance ou reçu : période, loyer, charges, montant payé, PDF,
envoi) ; `sales.recurrence_id`, `sales.lease_id`. Lot L1 aussi : `associates.is_manager` (gérant,
signataire des baux), `organization.legal_form` et `rcs_city`.

Lot S6 (migration `a8c0e2f4b6d9`) : **`subscriptions`** (fournisseur, désignation, catégorie,
produit du catalogue, montant TTC attendu fixe ou estimé, périodicité, jour d'échéance, compte
prélevé, début, fin, reconduction, préavis, notes) et **`subscription_periods`** (échéance
attendue, unique par abonnement et date : facture d'achat et prélèvement rattachés ; statut
`expected`, `invoiced`, `paid`, `missing`, `skipped`). Aucune écriture.

Devis (lot S3, sans migration) : `sales.kind = quote`, statuts `draft`, `issued`, `accepted`, `refused`,
`invoiced` (« expiré » se lit : émis, `validity_date` passée) ; une facture issue d'un devis porte
`quote_id`.
