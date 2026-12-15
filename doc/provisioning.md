# Plateforme Ekylibre : provisioning par billing et connexion par le compte Ekylibre

Sur la plateforme Ekylibre (recette et production), le service **billing** crée et gère les
Instances Lyvre de ses clients en appelant Lyvre. Billing n'écrit jamais dans les bases de Lyvre :
il passe par l'API décrite ici, qui suit le **contrat commun v1** des applications de la plateforme
(conception du staging, §5 ; même contrat que Fourmy). Une installation libre de Lyvre n'en a pas
besoin : sans `OIDC_ISSUER`, ces routes répondent `404` et la connexion reste par mot de passe.

Code : `app/provisioning/` (jeton, comptes, opérations, jeu d'exemple, export et import, purge),
`app/oidc.py` (connexion), `app/api/data_mode.py` (garde C-13), `app/models/provisioning.py`.

## Réglages

| Variable | Rôle | Défaut |
|---|---|---|
| `OIDC_ISSUER` | émetteur Keycloak (connexion et provisioning) ; ouvre le provisioning | absent : fermé |
| `OIDC_CLIENT_ID` / `OIDC_CLIENT_SECRET` | client Keycloak `lyvre` ; le secret ouvre la connexion | `lyvre` / absent |
| `PASSWORD_LOGIN` | `admin` : mot de passe réservé aux administrateurs globaux de Lyvre | `all` |
| `PROVISIONING_AUDIENCE` | audience attendue du jeton de billing | `lyvre` |
| `PROVISIONING_CLIENT` | client Keycloak de billing (`azp`) | `billing-provisioning` |
| `OIDC_JWKS_URL` | clés publiques du realm | `<issuer>/protocol/openid-connect/certs` |
| `EXPORT_SIGNING_KEY` | clé des liens de téléchargement des exports | `SECRET_KEY` |
| `ASSISTANT_PLATFORM_API_KEY` | clé de l'API Claude fournie par la plateforme, **seulement** aux Instances dont billing a activé l'assistant (recette) | absent |

Le realm suit `APP_ENVIRONMENT` : `…/realms/ekylibre-dev` en recette, `…/realms/ekylibre-farm` en
production ; un autre realm arrête Lyvre au démarrage (`app/environment.py`). Un jeton ou une
connexion de recette ne vaut donc jamais en production, et l'inverse.

## Connexion par le compte Ekylibre

`/auth/oidc/login` → Keycloak (code d'autorisation, PKCE S256, Authlib) → `/auth/oidc/callback`.

- Seuls les membres du groupe Keycloak `app:lyvre` (posé par billing à la souscription), à l'e-mail
  vérifié, entrent ; sinon retour à `/login?sso_error=…`, sans compte créé.
- Le compte Lyvre est retrouvé par `(issuer, sub)` (table `oidc_identities`), jamais par l'e-mail
  ensuite. Première connexion : compte créé, ou compte existant de même e-mail relié, **sauf un
  administrateur global** (les comptes locaux d'administration ne s'ouvrent jamais par Keycloak).
- Avec `PASSWORD_LOGIN=admin`, `POST /api/v1/session/login` refuse (`403 sso_required`) tout compte qui
  n'est pas administrateur global ; la page de connexion propose le bouton « Se connecter avec mon
  compte Ekylibre » et cache le mot de passe derrière « Administration de Lyvre ». La session expose
  `ekylibre_accounts: true` : le menu utilisateur n'offre plus « Changer mon mot de passe » aux comptes
  qui ne sont pas administrateurs globaux (leur mot de passe Lyvre, aléatoire, ne sert jamais).
- **Inviter un collaborateur** (Configuration › Accès, fiche instance) avec `PASSWORD_LOGIN=admin` : pas
  de mot de passe initial. Sans compte pour cet e-mail, Lyvre crée le compte avec un mot de passe aléatoire
  inutilisable et l'accès au rôle choisi (`app/services/instance_access.py`, `add_member`). À sa première
  connexion par le compte Ekylibre, au même e-mail vérifié, le compte est relié (règle ci-dessus).
- **Accès donné par billing** (`BILLING_SUPPORT_URL` et `BILLING_ACCESS_API_KEY` réglés, instance créée par
  billing ; `app/services/billing_access.py`) : avant de créer le membre, Lyvre appelle
  `POST {BILLING_SUPPORT_URL}/internal/access/farms/{farm_id}/grants` (en-tête `X-Billing-Access-Key`)
  avec l'e-mail, le nom et l'identité Ekylibre (`issuer`, `sub`) de l'administrateur qui invite. Billing
  retrouve le compte Ekylibre de l'adresse ou le crée et l'invite, puis lui ouvre `app:lyvre`. Rien n'est
  créé dans Lyvre si billing refuse ou ne répond pas (message à l'administrateur). Un administrateur sans
  identité Ekylibre ne peut pas inviter (`403 ekylibre_account_required`). Retrait : le membre est retiré
  dans Lyvre, puis `DELETE …/grants?app=lyvre&email=…` au mieux (échec journalisé) ; le rapprochement
  horaire de billing (`GET /accounts/{farm_id}/members`) rattrape un appel perdu. La clé désigne le mode
  de billing (`ak_test_` en recette, `ak_live_` en production), vérifiée au démarrage. Sans clé, la
  personne doit déjà avoir un compte Ekylibre membre de `app:lyvre`.
- **Aide** : le lien (`ZAMMAD_HELP_URL`) et le formulaire identifié (`BILLING_SUPPORT_URL`,
  `BILLING_SUPPORT_API_KEY`, ticket créé par billing) s'affichent dès qu'ils sont réglés, en recette comme
  en production (`app/environment.py`). Billing choisit son mode au préfixe de la clé (`sk_test_` en
  recette, `sk_live_` en production), vérifié au démarrage ; la demande ne porte pas d'autre champ
  d'environnement.

## Authentification de billing

Billing obtient un jeton « client credentials » auprès du realm et l'envoie dans
`Authorization: Bearer <jeton>`. Lyvre vérifie :

| Contrôle | Valeur attendue | Refus |
|---|---|---|
| signature | clés publiques du realm (relues une fois si la clé a tourné) | `401` |
| `iss` | `OIDC_ISSUER`, exactement | `401` |
| `aud` | `lyvre` | `401` |
| `exp` | non expiré (30 s de marge) | `401` |
| `azp` | `billing-provisioning` | `403` |
| `scope` | contient `provisioning:lyvre` | `403` |

Une session d'utilisateur Lyvre ou une clé d'API `lyv_…` est refusée (`401`) : le préfixe
`/api/v1/provisioning/` n'est pas lu comme une clé d'API (`app/api_auth.py`), ni soumis au CSRF.

## Routes

Toutes sous `/api/v1/provisioning`. Erreurs en `application/problem+json`.

### `GET /health` (sans jeton)

`200 {"version": "…", "contract": 1, "enabled": true}`

### `POST /accounts`

```json
{ "idempotency_key": "sub-…", "farm_id": "<uuid billing>",
  "holder": {"issuer": "https://id.ekylibre.farm/realms/ekylibre-dev", "sub": "…", "email": "…", "name": "…"},
  "farm": {"siret": "12345678901234", "legal_name": "…"},
  "options": [], "quotas": {"users": 3} }
```

- Instance `f-<8 premiers caractères du farm_id>`, plan comptable `agri`, libellé `farm.legal_name`,
  base SQLite neuve (`instance/tenants/<slug>.db`), intégrations recommandées ; `data_mode: "empty"`.
- Le titulaire devient administrateur de l'Instance. Lyvre le retrouve par `(issuer, sub)`, sinon par
  l'e-mail donné par billing, sinon le crée sans mot de passe utilisable (il se connecte par Keycloak).
- `201 {"external_id", "url", "data_mode", "slug"}` ; le même appel rejoué : `200`, la même Instance.
- `400` : champ manquant, `farm_id` qui n'est pas un UUID, titulaire d'un autre realm.
- `409` : clé d'idempotence déjà servie pour une autre ferme, slug déjà pris hors billing, compte de
  même e-mail relié à une autre identité Ekylibre.

### `GET /accounts/{farm_id}`

`200 {"status": "active"|"suspended", "data_mode", "created_at", "options", "quotas"}` ; `404` si
l'Instance n'a pas été créée par billing ; `410` si elle a été purgée.

### `PATCH /accounts/{farm_id}`

`{"status"?, "options"?, "quotas"?}` (au moins un champ). `suspended` met l'Instance inactive :
plus aucun accès de ses membres (connexion, choix d'instance, API), rien n'est perdu ; `active` la rend.

### `GET /accounts/{farm_id}/usage`

```json
{ "last_login_at": "…", "active_users_7d": 1, "active_users_30d": 2,
  "counters": {"entries": 0, "documents": 0, "invoices_issued": 0, "reconciliations": 0},
  "storage_bytes": 12345, "last_export_at": null }
```

Chiffres agrégés, sans libellé ni montant ; connexions des membres de l'Instance (mot de passe ou
Keycloak) ; `storage_bytes` : base (avec WAL) et pièces jointes.

`counters` porte aussi l'assistant Claude (nombres à plat, aucun texte de conversation) :
`assistant_messages_total`, `assistant_messages_month` (questions des utilisateurs), `assistant_users_30d`
(utilisateurs distincts), `assistant_input_tokens_total`, `assistant_output_tokens_total`,
`assistant_cache_read_tokens_total`, `assistant_cache_write_tokens_total`, `assistant_cost_cents_total`,
`assistant_cost_cents_month` (centimes d'euro, aux prix donnés par billing ; `0` sans assistant de la
plateforme) et `assistant_cap_cents` (plafond mensuel ; `0` : assistant non fourni par la plateforme).

### `GET` et `PATCH /accounts/{farm_id}/assistant`

Assistant Claude fourni par la plateforme (recette) :

```json
{"platform": true, "monthly_cap_cents": 500, "prices_version": "2026-12-15",
 "prices": {"claude-haiku-5-5": {"input": 9.2, "output": 46, "cache_write": 11.5, "cache_read": 0.92}}}
```

- `prices` : centimes d'euro par million de jetons et par modèle (table tenue par billing) ; un modèle
  absent est compté au prix le plus élevé de la table ;
- l'Instance utilise alors `ASSISTANT_PLATFORM_API_KEY` ; l'écran Intégrations montre « fournie par
  Ekylibre », en lecture seule, et l'intégration ne se désactive pas ;
- coût du mois civil ≥ `monthly_cap_cents` : l'assistant (et la pré-rédaction de l'annexe) refuse les
  nouvelles questions jusqu'au 1er du mois ou jusqu'à un plafond relevé ; le quota en jetons de
  l'Instance s'applique en plus ;
- `{"platform": false}` retire le réglage. Réponse : `{"platform", "monthly_cap_cents", "prices_version",
  "key_available"}` (jamais la clé). `PATCH /accounts/{farm_id}` sur `quotas` garde ce réglage.

### `GET /accounts/{farm_id}/members`

```json
{ "items": [ {"email": "paul@asso.fr", "role": "accountant", "is_active": true,
              "identities": [{"issuer": "https://id…/realms/ekylibre-dev", "sub": "…"}]} ] }
```

Membres de l'Instance, par e-mail (en minuscules) : rôle, compte actif, identités Ekylibre liées (vide
avant la première connexion). Les administrateurs globaux n'y figurent pas. Sert au rapprochement
horaire des accès de billing : un accès que billing tient encore pour une adresse absente d'ici est
retiré.

### `POST /accounts/{farm_id}/sample`

`{"action": "load"|"clear", "ref"?: "2026.12.2"}` → `202 {"job_id"}` (en-tête `Location`).

- `load` remplace la base de l'Instance par le GAEC JOULIN ([ekylibre/demo-data](https://github.com/ekylibre/demo-data),
  étiquette `ref`, `latest` par défaut), décalé à aujourd'hui, avec ses pièces jointes, par le chargeur
  de la démo (`flask demo load --instance <slug> [--ref …]` en ligne de commande). Le chargement se fait
  dans une Instance de passage, puis la base est remplacée d'un coup : un échec ne touche à rien.
  L'Instance garde sa ligne, son nom, ses membres et ses accès ; ni compte de démonstration ni clé.
  Chaque Instance a sa propre base : les autres (et la démo publique) ne sont pas touchées.
- `clear` remet une base neuve, efface les pièces jointes et repasse l'Instance en `empty`.
- Les deux sont **refusés** (`409`) sur une Instance `real` : billing n'efface jamais les données d'un client.

### `GET /jobs/{job_id}`

`{"job_id", "farm_id", "kind", "state": "queued"|"running"|"done"|"failed", "result", "error", "created_at", "finished_at"}`.
Les opérations tournent dans un fil du processus (un seul processus gunicorn) ; une opération coupée
par un redémarrage passe en `failed` à sa lecture suivante : billing la redemande.

## Données de l'Instance (`data_mode`)

| Mode | Sens | Passage |
|---|---|---|
| `empty` | créée par billing, rien de saisi | → `real` à la première écriture réussie (session, choix d'instance, préférences ne comptent pas) ; → `sample` par `sample load` |
| `sample` | jeu d'exemple | → `empty` par `sample clear` ; → `real` par « Repartir à vide pour mes données » |
| `real` | données du client | définitif |

Exemple et réel ne se mélangent jamais (C-13) : dans une Instance `sample`, les imports (FEC, ISA,
OFX, tableur, Ekylibre, Odoo, relevés, stocks, temps, associés, restauration…) répondent `409
sample_mode`. Un bandeau « Jeu d'exemple » le rappelle ; l'administrateur de l'Instance y trouve
« Repartir à vide pour mes données » (`POST /api/v1/instance/start-fresh`) : base neuve, `real`.
Les Instances créées hors billing sont `real`.

## Export (`lyvre-instance/1`)

### `POST /accounts/{farm_id}/exports`

→ `202 {"export_id"}` (`Location: /api/v1/provisioning/exports/{export_id}`).

### `GET /exports/{export_id}`

`{"export_id", "farm_id", "state", "error", "size", "sha256", "manifest": {"format", "schema", "counts"}}` ;
une fois `done`, `download_url` et `download_expires_at` : lien signé, **24 h, à usage unique**, sans
jeton Keycloak. Chaque lecture donne un nouveau lien et annule le précédent ; lien utilisé ou expiré :
`410`. L'archive est gardée 7 jours dans `instance/exports/<farm_id>/` (volume `lyvre-data`).

### Format

Archive `.zip` (l'en-tête `x-content-sha256` et le champ `sha256` portent son empreinte) :

- `database.db` : copie cohérente de la base de l'Instance (API de sauvegarde de SQLite) ;
- `uploads/…` : pièces jointes ;
- `manifest.json` : `format`, version de Lyvre, `schema` (révision Alembic), Instance (slug, libellé,
  plan comptable, tenue, modules, intégrations, `data_mode`), `farm_id`, date, `counts` (lignes de
  chaque table) et `files` (SHA-256 de chaque fichier).

## Import (transfert d'une Instance)

`POST /accounts` avec `"import": {"url": "<download_url d'un export>", "sha256": "<sha256>"}` →
`202 {"external_id", "url", "data_mode", "import_id"}` (`Location: /api/v1/provisioning/imports/{import_id}`).

- L'Instance est créée vide, puis l'archive est téléchargée par son lien signé et vérifiée :
  empreinte de l'archive, membres (ni chemin absolu, ni `..`, ni lien), format, empreinte de chaque
  fichier, nombre de lignes de chaque table, intégrité SQLite, schéma.
- Schéma plus ancien : la base est migrée (`flask db upgrade`) ; plus récent ou inconnu : refusé.
- Seul un lien de téléchargement d'export Lyvre (`https://…/api/v1/provisioning/exports/{id}/download?token=…`)
  est suivi ; tout autre lien : `400`. Le lien n'est pas gardé en base.
- La base et les pièces jointes remplacent celles de l'Instance, qui garde son titulaire et ses
  accès ; elle prend le mode de l'Instance exportée (`real` pour un transfert).
- Rejeu (même `idempotency_key`) : `202` et le même `import_id`. Une Instance déjà créée sans import
  ne peut pas en recevoir un (`409`).

### `GET /imports/{import_id}`

`{"import_id", "farm_id", "state", "counts", "error", "finished_at"}` ; `counts` se compare aux
`counts` du manifeste de l'export.

## Reprise d'une sauvegarde Ekylibre (recette)

1. `PUT /uploads` : corps brut (`application/zip`, `Content-Length` obligatoire, 4 Go au plus) →
   `201 {"upload_id", "size", "sha256"}`. Écrit par morceaux dans `<instance>/provisioning-uploads/`,
   contrôlé (zip lisible contenant un `.sql`, sinon `422`) ; un dépôt inutilisé est effacé après 48 h.
2. `POST /accounts` avec `"restore": {"upload_id": "…"}` (exclusif avec `import`) → `202 {…,
   "restore_job_id"}` (`Location: /jobs/{id}`). L'Instance créée, l'archive rejoint son dossier de reprise
   (celui de l'écran Imports › Sauvegarde Ekylibre) et la tâche `restore_ekylibre` enchaîne l'analyse et,
   sans point bloquant, la reprise (réglages par défaut de l'écran). Rejeu : même tâche.
3. `GET /jobs/{id}` : `result.outcome` vaut `imported` (`stats`, `notes` ; `data_mode = real`, archive
   retirée) ou `blocked` (`blocking`, `checks` : libellés ; archive gardée). Le rapport se lit dans
   l'écran de reprise de l'Instance.
4. `POST /accounts/{farm_id}/restore` (`{}` ou `{"upload_id"}`) : relance sur l'archive déposée ; `409`
   si l'Instance a déjà des données réelles ou n'a pas d'archive.

## Purge

`DELETE /accounts/{farm_id}` : refusée (`409`) tant que l'Instance n'est pas suspendue. Sinon `202
{"job_id"}` : ligne de l'Instance et tout ce qui la cite dans la méta-base, base, pièces jointes et
exports supprimés ; les comptes venus d'un compte Ekylibre qui n'ont plus aucun accès sont supprimés.
La ligne de l'opération reste comme trace (et le journal de Lyvre) ; l'Instance répond ensuite `410`.

## Export nocturne

`flask provisioning export-all` exporte chaque Instance de billing aux données réelles dans
`instance/exports/<farm_id>/` (7 jours gardés). Le crochet d'`ek-backup` (dépôt ekylibre-supervision)
le lance chaque nuit avant restic ; ek-sonde lit l'âge du dernier export (volume `*lyvre*`) et
`last_export_at` (`/usage`) compte aussi ces exports.

## Vérification

`tests/test_provisioning.py` :

- jetons refusés : absent, illisible, mal signé, realm `ekylibre-farm`, autre audience, expiré, sans
  portée, autre client, clé d'API `lyv_…`, session d'un administrateur Lyvre ; realm imposé par
  `APP_ENVIRONMENT` ;
- création idempotente, conflits, titulaire relié, suspension (accès), usage ;
- passage `empty` → `real` à la première saisie ; jeu d'exemple chargé puis vidé sans toucher une autre
  Instance, C-13 (import refusé), « Repartir à vide » ;
- export (lien à usage unique), import dans une autre Instance aux mêmes comptages avec ses pièces
  jointes, rejeu, lien étranger refusé ; archive altérée refusée (empreinte, comptages, format, schéma
  plus récent) ; purge (`409`, `202`, puis `410`) ; export nocturne des seules Instances réelles ;
- connexion : groupe et e-mail vérifié exigés, lien `(issuer, sub)`, administrateur jamais relié,
  mot de passe réservé à l'administration.

Le banc de contrat de billing (`bin/check-provisioning-contract <url>`, lot L6.9) rejoue ces
vérifications contre lyvre.ekylibre-dev.com.
