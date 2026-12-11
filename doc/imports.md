# Guide des imports

## Import bancaire OFX

### Qu'est-ce que l'OFX ?

OFX (Open Financial Exchange) est le format standard d'export de relevés bancaires. La plupart des banques françaises proposent l'export dans ce format (parfois appelé `.qfx`).

Il existe deux variantes :
- **OFX 1.x** (SGML) — format le plus courant pour les banques françaises (CIC, Crédit Agricole, BNP, etc.)
- **OFX 2.x** (XML) — format plus récent, parfois proposé par les banques en ligne

Les deux sont supportés par `ofxtools`.

### Prérequis

Avant d'importer un fichier OFX, il faut qu'un **compte bancaire** soit créé en base (table `bank_accounts`), lié à un compte GL `512xxx` du plan comptable.

Voir [Installation — Configuration des comptes bancaires](installation.md#configuration-des-comptes-bancaires).

### Procédure

1. Aller sur **Imports → Fichier OFX**
2. Sélectionner le compte bancaire dans la liste
3. Choisir le fichier `.ofx` ou `.qfx` exporté depuis votre banque
4. Cliquer sur **Importer**

### Résultat

L'import affiche :
- **Nouvelles transactions** : lignes insérées dans `bank_transactions`
- **Doublons ignorés** : transactions dont le `FITID` est déjà présent (réimport sans effet)
- **Erreurs** : lignes non parsées (format inattendu)

### Factures d'achat réglées par l'import

Après un import qui amène de nouvelles transactions, l'application cherche le paiement des
**factures d'achat saisies** comptabilisées et pas encore réglées : un débit unique du montant TTC
entre la date de facture − 5 jours et l'échéance + 60 jours règle la facture (écriture 401 / banque
rapprochée) ; le message de l'import indique le nombre de factures réglées. Plusieurs débits
possibles : choix sur la fiche de la facture. Voir [Factures d'achat](achats.md#factures-payées-hors-qonto-relevé-ofx).

### Règles de catégorisation après l'import

Comme après une synchronisation Qonto, les **règles de catégorisation** actives s'appliquent ensuite
aux transactions nouvellement importées (`rules_engine.apply_rules`), après le règlement des factures
d'achat et l'encaissement des factures de vente (une transaction qui paie une facture n'est pas prise
par une règle) : tiers, catégorie et, si la règle porte un compte, écritures passées et rapprochées.
Le résultat (`rules_matched`, `rules_posted`) et ses erreurs s'affichent avec ceux de l'import.

### Déduplication

Le champ `FITID` (Financial Transaction ID) est unique par transaction dans un fichier OFX. L'application utilise la contrainte `UNIQUE(bank_account_id, fitid)` pour garantir qu'un même relevé peut être réimporté plusieurs fois sans créer de doublons.

### Ce qui est importé

Pour chaque transaction OFX :

| Champ OFX | Champ base | Description |
|-----------|-----------|-------------|
| `<FITID>` | `fitid` | Identifiant unique |
| `<DTPOSTED>` | `transaction_date` | Date de l'opération |
| `<DTAVAIL>` | `value_date` | Date de valeur (optionnelle) |
| `<TRNAMT>` | `amount_cents` | Montant signé (négatif = débit) |
| `<MEMO>` ou `<NAME>` | `label` | Libellé de l'opération |
| `<TRNTYPE>` | `raw_type` | Type : DEBIT, CREDIT, INT, etc. |

### Important

**L'import OFX ne crée d'écritures que par les automatismes communs à Qonto** : règlement des factures d'achat et de vente qu'il paie, écritures des règles de catégorisation qui portent un compte. Les autres transactions atterrissent dans la table `bank_transactions` en attente de rapprochement. Une caisse (compte 53) n'accepte pas d'OFX : ses mouvements se saisissent dans Banque › Comptes et caisses, bouton Mouvements.

---

## Import Odoo (lignes de vente)

### Format attendu

L'application attend un CSV correspondant à l'export **"Lignes de facturation"** d'Odoo (menu Comptabilité → Clients → Factures → Exporter).

### Colonnes attendues

| Colonne CSV Odoo | Obligatoire | Description |
|-----------------|-------------|-------------|
| `name` | oui | Numéro de facture (ex : `INV/2024/001`) |
| `invoice_date` | oui | Date de la facture |
| `partner_id/name` | non | Nom du client |
| `product_id/name` | non | Désignation du produit |
| `price_subtotal` | oui | Montant HT |
| `price_total` | oui | Montant TTC |
| `account_id/code` | non | Code compte comptable Odoo |

> Les colonnes supplémentaires sont ignorées. Les colonnes manquantes sont traitées comme vides.

### Encodage

Le fichier est lu en `UTF-8`. En cas d'erreur d'encodage, l'application bascule automatiquement sur `latin-1` (Windows-1252).

### Procédure

1. Dans Odoo : Comptabilité → Clients → Factures → sélectionner les factures → **Exporter** → choisir les colonnes listées ci-dessus → télécharger en CSV
2. Dans l'application : aller sur **Imports → Export Odoo**
3. Saisir un nom de lot (ou laisser vide pour un nom automatique)
4. Uploader le fichier CSV
5. Vérifier l'aperçu des 5 premières lignes
6. Cliquer sur **Voir toutes les lignes du lot** pour contrôler l'import complet

### Table de staging

Les lignes importées arrivent dans `odoo_import_lines` avec le statut **"En attente"**. Elles ne sont pas encore dans la comptabilité.

Cette étape permet :
- De contrôler le mapping des codes compte (`account_code`)
- De corriger d'éventuelles erreurs avant comptabilisation
- De regrouper plusieurs imports en lots distincts

### Comptabilisation

> La comptabilisation automatique (conversion des lignes Odoo en écritures `JournalEntry`) est prévue dans une prochaine version. En attendant, les lignes servent de référence pour la saisie manuelle dans le journal des ventes.

### Lots

Chaque import porte un **nom de lot** (ex : `odoo-2024-11`). La page de liste Odoo affiche tous les lots avec leur nombre de lignes. On peut consulter le détail de chaque lot.

### Exemple de fichier CSV Odoo valide

```csv
name,invoice_date,partner_id/name,product_id/name,price_subtotal,price_total,account_id/code
INV/2024/001,2024-01-15,Association Dupont,Cotisation annuelle,100.00,100.00,756
INV/2024/002,2024-01-20,Fondation ABC,Formation Python,800.00,960.00,706
INV/2024/002,2024-01-20,Fondation ABC,TVA 20%,0.00,160.00,44571
```

---

## Synchronisation Qonto

Pour un compte Qonto, plus besoin de fichier OFX : les transactions sont lues par l'API (clé API,
lecture seule). Guide d'utilisation :

1. **Configurer** (admin) : Configuration › Intégrations › Qonto — identifiant (login), clé secrète ;
   le jeton de bac à sable est réservé aux essais. Le test affiche l'organisation et son nombre de comptes.
   Saisir les identifiants **dans l'instance concernée** : le repli `.env` vaut pour toutes les instances.
2. **Rattacher** (admin) : Comptes bancaires › Comptes Qonto. Chaque compte Qonto est rattaché à un
   compte bancaire existant (même IBAN proposé) ou créé sur un compte `512…`, avec une date de début.
3. **Synchroniser** : bouton « Synchroniser Qonto » dans la vue du compte bancaire. La synchro tourne en
   arrière-plan ; le résumé indique les transactions nouvelles, mises à jour, annulées et les erreurs.
   - Première synchro : toutes les transactions réglées depuis la date de début (lecture mois par mois).
   - Ensuite : seulement ce qui a changé dans Qonto (marge de 10 minutes, sans doublon).
   - Une synchro relancée ne crée jamais de doublon ; une note, un justificatif ou une **catégorie
     Qonto** (catégorie, catégorie et sous-catégorie de trésorerie) ajoutés dans Qonto sont repris, mais
     jamais le montant, la date, le rapprochement, le tiers ni la catégorie posée par une règle de Lyvre.
   - Transactions importées avant la lecture des catégories Qonto : la synchro suivante relit une fois
     toute la période depuis la date de début pour les compléter.
   - Date : la date de règlement en heure de Paris. Montant : négatif pour un débit.
4. **Après la synchro**, automatiquement : règlement des transactions qui paient une **facture
   d'achat** comptabilisée (401 / banque, voir [Factures d'achat](achats.md)), puis règles de
   catégorisation sur les autres nouvelles transactions (le type d'opération Qonto est dans « Type »,
   utilisable par les règles), encaissement des factures de vente dont le restant dû égale un seul
   crédit, puis rattachement aux tiers de même nom ; enfin récupération des **relevés de compte PDF**
   nouveaux ou modifiés (voir ci-dessous).
5. **Contreparties à valider** : les débits restés sans tiers sont regroupés ; créer le fournisseur,
   rattacher à un tiers existant ou ignorer. Les frais Qonto, rémunérations et encaissements ne sont
   pas proposés.
6. **Contrôles** : feux de la [liste des transactions](saisie_rapprochement.md#liste-des-transactions-dun-compte)
   (« À traiter » regroupe les transactions à rapprocher et les justificatifs manquants) et filtre « Débit
   sans facture » ; une transaction **annulée** par Qonto est marquée « Annulée » et ne peut plus être
   rapprochée ; si elle l'était déjà, elle passe au feu rouge et un bandeau le signale (rapprochement et
   écriture à revoir à la main).

### Relevés de compte (PDF)

Carte **Relevés de compte** de Banque › Transactions : les mois de l'exercice en cours, avec leur relevé
ou « Manquant », et le PDF qui s'ouvre dans le navigateur.

- **Compte Qonto** : « Récupérer les relevés » télécharge les relevés des mois **terminés** de l'exercice
  en cours ; chaque synchronisation le fait aussi. Un relevé inchangé n'est pas retéléchargé ; un relevé
  modifié par Qonto **remplace** le précédent récupéré de Qonto. Un relevé **déposé à la main** n'est jamais
  remplacé : s'il diffère de celui de Qonto, il est gardé et l'écart signalé. Lecture seule chez Qonto ; une
  erreur sur les relevés n'empêche pas la synchronisation.
- **Déposer des relevés** (issue #3) : un ou plusieurs PDF de 10 Mo au plus, un par mois, pour **tout mois
  passé**, que l'exercice soit ouvert, clôturé ou antérieur au premier exercice. Le mois est lu dans le nom du
  fichier (`2024-05`, `202405`, `05-2024`, `mai 2024`…) et se corrige avant l'envoi. Sur un compte Qonto, seuls
  les mois **antérieurs au premier relevé récupéré de Qonto** se déposent.
- **Remplacement** : sur un exercice ouvert, un dépôt pour un mois déjà rempli le remplace. Sur un exercice
  **clôturé**, le dépôt est en ajout seul : il faut d'abord **retirer** le relevé.
- **Retirer** un relevé : motif obligatoire ; le relevé sort du mois mais reste conservé (ligne et fichier) ;
  l'administrateur le retrouve sous « Relevés retirés ». Un nouveau relevé peut alors être déposé.
- Les relevés sont rangés dans le dossier de l'instance (`uploads/<instance>/releves/`), compris dans les
  sauvegardes. **Personne ne les supprime** ; un compte qui a des relevés ne se supprime plus. Le
  comptable les consulte, sans récupérer, déposer ni retirer.
- L'[archive pour l'expert-comptable](cloture.md) les reprend avec le FEC.

## Après les imports : le rapprochement

Une fois les transactions importées (OFX ou Qonto) et les écritures saisies (manuellement ou via Odoo), procéder au [rapprochement bancaire](reports.md#rapprochement-bancaire).

---

## Reprise d'historique (FEC, tableur)

**Imports › Reprise d'historique** (administrateur de la structure, comptabilité en partie double).
Rien n'est importé tant qu'une anomalie subsiste (tout-ou-rien).

### FEC d'un autre logiciel

1. Déposer le fichier (tabulation ou barre verticale ; UTF-8, ISO-8859-15 ou Windows-1252 ;
   montants `Debit` / `Credit` ou `Montant` / `Sens`). L'analyse donne le nombre d'écritures, la
   période, les lettrages et les anomalies (écriture déséquilibrée, date illisible).
2. **Comptes** : un compte de même code est repris ; sinon il est créé, rattaché à son compte de
   regroupement. Les comptes **auxiliaires** (`CompAuxNum`) deviennent des sous-comptes de tiers
   (401NNN, 411NNN…) avec leur fiche de tiers. Chaque compte peut être mis en **correspondance**
   avec un compte existant ; les correspondances sont mémorisées pour les imports suivants.
3. **Que reprendre ?**
   - **Historique complet** : l'exercice (dates proposées d'après le fichier) est créé, ses
     écritures importées et **validées**, les lettrages repris, l'exercice clôturé
     provisoirement et verrouillé. Les à-nouveaux de l'exercice suivant se génèrent ensuite avec
     l'assistant de clôture. Refusé si l'exercice existe déjà avec des écritures.
   - **Soldes d'ouverture** : seuls les soldes de fin (classes 1 à 5) sont repris en à-nouveaux au
     premier jour de l'exercice choisi ; les comptes lettrables ligne par ligne (lignes non lettrées),
     le résultat en 120 / 129.

Contrôle : un FEC produit par Lyvre, réimporté, redonne la même balance et le même fichier.

**Archive « FEC + pièces »** (issue #3) : au lieu du FEC seul, déposer un zip qui contient le FEC (`.txt` ou
`.csv`) et les pièces (PDF, JPEG, PNG), nommées d'après leur référence de pièce (`PieceRef`) : `F123.pdf`,
`F123-2.pdf` pour une seconde pièce. L'analyse indique les pièces appariées, celles qui visent plusieurs écritures
(ambiguës) et celles sans écriture. Après l'import de l'historique complet, les pièces appariées sont jointes aux
écritures ; les autres se rattachent ensuite depuis **Écritures › Déposer des pièces**.

### Pièces en masse (Écritures › Déposer des pièces)

Sur un exercice existant, repris ou non : déposer des pièces ou des archives zip. Chaque fichier est apparié à
l'écriture dont la référence de pièce est son nom sans l'extension (casse et espaces ignorés ; un suffixe `-N` est
retiré au besoin). Un écran de contrôle montre les pièces appariées (cochées), ambiguës (écriture à choisir), sans
écriture (à rechercher ou à laisser), déjà jointes et refusées. **Rien n'est rattaché avant « Rattacher »**. Les
pièces jointes ainsi apparaissent sur la fiche de l'écriture (voir [Pièces justificatives](saisie_rapprochement.md#pièces-justificatives)).

### Écritures d'un tableur (CSV, XLSX)

Une ligne de fichier par ligne d'écriture. Les colonnes (date, journal, pièce, compte, libellé,
débit, crédit — ou un montant signé) sont reconnues d'après leur en-tête et se corrigent ; on peut
les **mémoriser** sous un nom (profil). Les lignes d'une même pièce (sinon même date et même
libellé) forment une écriture ; elles sont importées **en brouillard** dans l'exercice ouvert de
leur date (journal OD si la colonne manque).

---

## Restaurer une sauvegarde Ekylibre (Imports › Sauvegarde Ekylibre)

Pour une structure **vide** (aucune écriture) : déposer l'archive `.zip` de sauvegarde Ekylibre (dump et pièces,
4 Go au plus), lancer l'**analyse à blanc** puis, si les contrôles passent, l'**import**. Les deux tournent en tâche de
fond ; le rapport (contrôles, correspondances de comptes et de tiers, remarques) se lit à l'écran et se télécharge.
L'import est tout-ou-rien : en cas d'échec, rien n'est gardé, pas même les pièces rangées.

Le profil est détecté (SCI, exploitation agricole…) :

- exercices et **à-nouveaux calculés** ;
- écritures et TVA des achats et des ventes ;
- tiers aux noms uniques, avec leur adresse, leur **e-mail** (l'adresse par défaut ; les autres en copie des envois
  de factures) et leurs **téléphones** (dans les notes de la fiche) ;
- comptes bancaires et **caisse** en espèces (compte 53) ;
- pièces de la période : factures d'achat, relevés, et **PDF des ventes émises** par Ekylibre (la plus ancienne
  impression de chaque facture, devis ou avoir, retrouvée par sa pièce jointe ou par son numéro) : la facture
  ouverte dans Lyvre est celle qu'Ekylibre a produite. Une vente émise sans PDF dans la sauvegarde garde le PDF de
  Lyvre ;
- **articles vendus** dans la période : un produit de vente par article (unité, dernier prix, compte et TVA), lié
  aux lignes de facture ;
- emprunts : une fiche par emprunt non soldé avec le tableau d'échéances d'Ekylibre (`doc/emprunts.md`), comparé
  au solde du compte d'emprunt au rapport ;
- TVA étrangère (OSS) ;
- pour une exploitation : activités, campagnes, surfaces et dernier inventaire, avec le contrôle des comptes de stock
  et leur reclassement ;
- **bons de livraison** (colis sortants, hors SCI) : ceux facturés sur une vente reprise, liés à leur facture (ligne
  à ligne, par l'article quand Ekylibre n'a pas noté la ligne de vente) ; les non facturés de l'exercice en cours,
  livrés (partis) ou brouillons ; les articles deviennent des produits de vente (unité, prix, compte et TVA de leur
  dernière vente). Les bons jamais facturés plus anciens sont seulement comptés au rapport. Le module Livraisons est
  activé dès qu'un bon est repris (`claudedocs/design_livraisons.md` § 9).

Le même moteur sert aux scripts (`scripts/restore_ekylibre.py`, `scripts/import_ekylibre_sci.py`,
`app/services/ekylibre/`).

Ouverture du premier jour repris : une écriture de report d'Ekylibre datée du premier jour d'un exercice en tient
lieu, qu'elle soit dans le journal de report (`RG`, `REPO`) ou saisie en OD par le centre comptable
(« A nouveau CER 1.1.2025 », reconnue à son intitulé). Elle est reprise telle quelle et **aucun à-nouveau n'est
calculé** : sinon les soldes seraient comptés deux fois (constat sur Graines et Pépins le 04/12/2026 : bilan 2025
gonflé à 1,3 M€ au lieu de 241 k€, perte 2024 restée au 129).

Sans écriture de report au premier jour, les à-nouveaux sont calculés par cumul des écritures antérieures, **à
partir du dernier report d'Ekylibre** (exercice clôturé ou à-nouveau du centre comptable) : les écritures qui le
précèdent y sont résumées.

À-nouveaux calculés, deux cas de sauvegardes réelles :

- **écart d'arrondi** : des lignes d'Ekylibre à plus de deux décimales, arrondies au centime, peuvent déséquilibrer
  une écriture ancienne. Un écart cumulé de 1,00 € au plus va aux résultats antérieurs (report à nouveau), signalé
  au rapport ; au-delà, le contrôle reste bloquant ;
- **écriture antérieure aberrante** (un inventaire saisi avec une quantité ou un prix faux, par exemple) : le script
  l'écarte du calcul avec `--exclude-entry NUMERO` (répétable), noté au rapport. Seules les écritures antérieures à
  la période reprise peuvent être écartées.

```bash
.venv/bin/python scripts/restore_ekylibre.py ARCHIVE.zip --exclude-entry CLOT000001 --dry-run --report rapport.md
```

## Reprise de la SCI Chênes Verts depuis Ekylibre (ponctuel, avant la mise en production)

Script : `scripts/import_ekylibre_sci.py` (besoins et conception : `claudedocs/besoins_import_ekylibre_sci.md`,
`claudedocs/design_import_ekylibre_sci.md`). Lit l'export du tenant Ekylibre (archive `.zip` : dump SQL et
pièces) sans PostgreSQL.

```bash
# Analyse à blanc : contrôles, correspondances de comptes et de tiers, rapport ; rien n'est écrit
.venv/bin/python scripts/import_ekylibre_sci.py EXPORT.zip --dry-run --report rapport.md
# Import dans une nouvelle instance (tout-ou-rien), à côté de la méta-base indiquée
.venv/bin/python scripts/import_ekylibre_sci.py EXPORT.zip --meta-url sqlite:////chemin/meta.db \
    [--until 2026-06-30] [--attachments-from 2026] [--replace] --report rapport.md
```

Repris : exercices 2025 et 2026 (jusqu'à `--until`), à-nouveaux, écritures (brouillard, validées si
confirmées dans Ekylibre ; TVA des achats intégrée à la charge), lettrages, registre et comptes courants
des associés, compte bancaire, relevés rapprochés, factures d'achat et règlements (banque, compte
courant d'associé), pièces de vente et encaissements, immobilisations (terrains reclassés en 211),
pièces des achats à partir de `--attachments-from`, fiche de la structure ; règles : identifiants des
fournisseurs lus dans les pièces, compte par défaut par fournisseur, règles bancaires (motif ≥ 6
caractères, ≥ 2 paiements, un seul fournisseur). Le rapport liste contrôles, corrections, règles et
remarques ; la balance de Lyvre est comparée compte par compte à celle d'Ekylibre (échec sinon).

