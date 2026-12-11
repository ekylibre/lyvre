# Lyvre — Documentation

Application web de comptabilité pour associations loi 1901 (plan comptable des associations), SCI (plan comptable général adapté aux SCI), sociétés commerciales (PCG 2026) et exploitations agricoles (plan « Exploitation agricole »). Le plan comptable est choisi par instance. Présentation, captures et démarrage rapide : [README du projet](../README.md) ; page publique **À propos** (`/about`) dans l'application.

## Sommaire

| Document | Contenu |
|----------|---------|
| [Installation](installation.md) | Prérequis, installation, premier démarrage |
| [Architecture](architecture.md) | Structure du projet, stack technique, flux de données |
| [Multi-tenant & users](multi_tenant.md) | Gestion des instances (1 DB par asso) et des utilisateurs |
| [Sauvegardes](backups.md) | Sauvegarde / restauration d'instances SQLite depuis l'UI |
| [Plateforme Ekylibre](provisioning.md) | Provisioning par billing, connexion par le compte Ekylibre, export et import d'Instances |
| [Docker](docker.md) | Déploiement conteneurisé (Dockerfile + docker-compose) |
| [Site lyvre.org](site.md) | Site public : contenu tiré de `data/`, captures, contact Brevo, déploiement Dokploy |
| [Modèles](models.md) | Schéma de base de données, tables, relations |
| [Routes](routes.md) | Référence complète de toutes les URLs |
| [Services](services.md) | Logique métier : comptabilité, imports, rapprochement |
| [Imports](imports.md) | Guide import OFX (banque) et CSV Odoo, relevés de compte (dépôt de tout mois passé, retrait tracé), reprise d'un FEC avec ses pièces, pièces en masse, restauration d'une sauvegarde Ekylibre |
| [Documentation utilisateur (support)](support/README.md) | Fiches pour les utilisateurs, une par question (démarrer, banque, saisie, clôture) ; base documentaire de l'agent de support Hermes, qui n'indexe que `doc/support/` et n'utilise que les fiches `publie` |
| [Base documentaire](base_documentaire/README.md) | Cadrage (sans code) d'une base de connaissances comptables par référentiel (PCG, ANC 2018-06, SCI) et d'un assistant contextuel : besoins, fiches, règles YAML, architecture, plan |
| [Déclarations de TVA](tva.md) | CA3 mensuelle calculée depuis les écritures codées (codes de TVA, autoliquidation, ventes hors de France), contrôles, liquidation 44551 / 44567, dépôt sur TeleDEC et verrouillage du mois |
| [Échéancier des exploitations](agenda.md) | Résumé du lundi par e-mail (commande `flask agenda send-weekly`, timer systemd ou cron, relais SMTP Brevo), destinataires et désabonnement |
| [Clôturer un exercice](cloture.md) | Assistant de clôture : contrôles, inventaire, fonds dédiés, FEC, clôture provisoire / définitive, à-nouveaux, affectation |
| [États financiers](reports.md) | Balance, grand livre, Bilan, Compte de résultat ; exports PDF, XLSX, ODS, CSV ; journaux, balance âgée, immobilisations, amortissements, échéancier des emprunts, stocks ; export FEC ; plaquette et annexe des comptes annuels |
| [Saisie et rapprochement](saisie_rapprochement.md) | Écrans au clavier : saisie d'écriture, pièces justificatives, espace de rapprochement, raccourcis |
| [Factures d'achat](achats.md) | Factures fournisseurs Qonto ou saisies (lecture Factur-X / PDF / OCR, pièce jointe) : catalogue, TVA de l'exercice, comptabilisation en engagement, règlements Qonto ou OFX |
| [Immobilisations](immobilisations.md) | Registre, composants, plans linéaire / dégressif (année de 360 jours, méthodes d'Ekylibre), dotations à la clôture, mise en service, cession et rebut, annexe |
| [Emprunts](emprunts.md) | Registre des emprunts, tableau d'amortissement calculé (différé, assurance) ou importé de la banque, rapprochement avec les comptes 16 et 66 |
| [Lettrage](lettrage.md) | Comptes de tiers : lettrage automatique des factures et règlements, à la main au clavier, partiel, écart, propositions, à-nouveaux détaillés, FEC |
| [Ventes](ventes.md) | Livraisons et commandes (bons facturés à plusieurs), devis, factures et avoirs (numérotation continue, PDF Factur-X, journal VE), encaissements et relances, factures récurrentes, baux et quittances, avec ou sans Qonto ; abonnements d'achat dans [Factures d'achat](achats.md#abonnements) |
| [Sirene](sirene.md) | API Sirene v4 de l'INSEE : pré-remplissage de la Structure et des tiers, quota, cache, nomenclatures |
| [Intégrations](integrations.md) | Qonto, SMTP, Stancer, Odoo, SUPER PDP (une seule plateforme agréée à la fois), HelloAsso, Google Analytics, Facebook : proposées selon la structure, désactivées par défaut, silencieuses quand elles sont désactivées, message quand une action en a besoin |
- [Signature électronique des baux : serveur Documenso](signature_documenso.md)
| [Accès API et MCP](api_mcp.md) | Clés d'API par structure et par utilisateur, domaines en lecture / écriture, serveur MCP pour un agent (Aiffel), brouillons à vérifier, journal et limites |
| [Associés](associes.md) | Sociétés (SCI, entreprises) : registre des parts (pleine propriété, usufruit, nue-propriété), comptes courants d'associés (factures payées par un associé, notes de frais, apports), intérêts et affectation du résultat à la clôture, import CSV |

## Fonctionnalités

- **Plan comptable** — choisi à la création de l'instance : **association** (783 comptes du PCA) ou **SCI** (576 comptes, dont les sous-comptes des lignes de la déclaration 2072) ; arborescence hiérarchique, recherche instantanée
- **Menus par plan comptable** — navigation déclarée dans `app/menu_config.py` ; les menus propres aux associations (adhérents, bénévolat, indicateurs) sont masqués pour une SCI ; Versements Stancer et Odoo suivent l'activation de l'intégration
- **Intégrations** — Proposées selon la structure (HelloAsso, Google Analytics et Facebook pour les associations), désactivées par défaut, recommandées proposées (page Intégrations, tableau de bord, création d'instance), logos ; une intégration désactivée ne montre ni alerte ni bouton, une action qui en a besoin le dit
- **Interface** — Application d'une seule page (React + Mantine, charte Lyvre claire / sombre) aux mêmes adresses que les anciennes pages : tableaux triables aux colonnes masquables (mémorisées dans le compte), filtres dans l'URL, fenêtres de saisie, palette de recherche **Ctrl+K**, messages en notifications ; lisible sur mobile
- **Notifications** — Cloche dans l'en-tête : fin des synchronisations en arrière-plan (Qonto, factures d'achat, Stancer) avec résumé, erreurs et lien vers l'écran, même si l'on a quitté la page ; message à l'arrivée
- **Saisie comptable** — Écritures en partie double dans un formulaire **entièrement au clavier** (autocomplétion des comptes, écart en direct, ligne d'équilibre préremplie, enregistrer et enchaîner), validation serveur par champ, génération automatique des références ; **validation** par lots (numéro définitif, écriture intangible, contrepassation, historique des modifications)
- **Import bancaire** — Fichiers OFX/QFX (banques françaises), déduplication automatique par FITID
- **Factures d'achat Qonto** — Synchronisation des factures fournisseurs, lignes issues d'un **catalogue** produits / services, comptabilisation automatique en engagement (journal AC, compte 401NNN par fournisseur, TVA selon l'exercice), règlements 401 / banque rapprochés à partir des paiements Qonto, remplacement en lot des écritures de règle antérieures
- **Saisie des factures d'achat** — Dépôt du PDF, du scan ou de la photo, lecture (Factur-X, texte, OCR Tesseract) et formulaire prérempli, fournisseur reconnu (TVA, SIRET, IBAN, nom), doublons signalés, pièce rangée par instance, envoi facultatif à Qonto, règlement automatique depuis l'import OFX ; sauvegardes `.zip` (base + pièces)
- **Ventes** — Devis, factures et avoirs émis par l'application (mentions légales, numérotation continue `F-`/`AV-`/`D-`, PDF Factur-X EN 16931), journal des ventes 411 / 7… / TVA à l'encaissement ou sur les débits, encaissements rapprochés des relevés, relances, factures récurrentes et baux (avis d'échéance, dépôt de garantie, quittances) ; émission, envoi et synchronisation par Qonto en option
- **Abonnements d'achat** — Contrats récurrents, échéances attendues rattachées à la facture et au prélèvement, manquantes signalées, coût mensuel et annuel, préavis de résiliation
- **Associés (sociétés)** — Registre des parts daté (souscription, cession, donation avec réserve d'usufruit, réunion), situation et capital à toute date, comptes courants 4551… (facture payée par un associé, notes de frais, apports et remboursements au rapprochement), relevé et graphique par exercice, intérêts et répartition du résultat à la clôture, import CSV (reprise Ekylibre)
- **Import Odoo** — CSV de lignes de facturation, table de staging avant comptabilisation
- **Comptabilité simplifiée** (associations) — Mode de tenue choisi par instance : recettes et dépenses par catégorie sans débit ni crédit (écritures en partie double générées), relevé importé catégorisé et rapproché, règles par catégorie ; écrans de partie double masqués
- **Caisse** — Compte de trésorerie en espèces (53x) à côté des comptes bancaires : mouvements saisis, solde courant, dépôt en banque par le compte 581 (ni recette ni dépense), contrôle de clôture des virements internes
- **Pièces justificatives** — PDF ou photo joints à une écriture, même validée ou d'un exercice clôturé ; dépôt groupé apparié par la référence de pièce (fichiers ou zip), archive « FEC + pièces » à la reprise, filtre « sans pièce », retrait tracé avec motif ; relevés de compte déposés pour tout mois passé, ajout seul sur un exercice clôturé
- **Emprunts** — Registre, tableau d'amortissement calculé (différé, assurance) ou importé de la banque, rapprochement avec les comptes 16 et 66, échéancier pluriannuel, reprise d'Ekylibre
- **Livraisons** — Bons de livraison facturés à plusieurs, commandes et commandes permanentes, écrans « À livrer » et « À facturer », rôle livreur, livraisons non facturées à la clôture
- **Rapprochement bancaire** — Espace de travail au clavier : suggestions notées (compte bancaire, montant, date), rapprochement en un geste ou en masse, création d'écriture en panneau latéral, règles sur la sélection, annulation (Ctrl+Z), contrôles de montant et de compte
- **États financiers** — Balance (ordre du plan, sous-totaux, total), grand livre, Bilan et Compte de résultat au format du plan de l'instance avec comparaison N/N-1, exportés en PDF, Excel, LibreOffice ou CSV ; journaux, balance âgée, immobilisations, amortissements, stocks ; export FEC à tout moment ; plaquette des comptes annuels et annexe ; chaque compte compté une seule fois, tiers ventilés selon le sens du solde, bilan équilibré avant comme après clôture
- **Projets / activités** — Axe analytique unique : projet sur les lignes d'écriture (saisie, fiche avec affectation et **ventilation** d'une ligne sur plusieurs projets, même rapprochée), les lignes de facture d'achat et les règles ; liste des projets avec charges, produits et résultat, par exercice
- **Reçus fiscaux** (associations) — paramètres (éligibilité déclarée avec déclaration de responsabilité, articles du CGI, comptes de dons, signataire et signature, mentions requises vérifiées avant activation) ; dons de l'année repris par donateur (résolu depuis la banque ou le compte de tiers, ou choisi), dons en nature ; émission annuelle ou par don en arrière-plan, numérotation continue sans trou, PDF figé aux mentions des Cerfa 11580*05 (particuliers) et 16216*01 (entreprises), envoi par email, annulation motivée et réémission, état annuel (export tableur) ; adresse et nature des donateurs dans la fiche des tiers
- **Prévisionnel de trésorerie** — 12 mois glissants : soldes actuels (banques, caisses), factures d'achat et clients non réglées, budget restant, saisies manuelles répétées ; graphique, détail par mois, alerte de solde négatif (aussi au tableau de bord)
- **Budget** — Grille comptes × mois par exercice, générale ou par projet : saisie annuelle (douzièmes) ou mensuelle, comptes de regroupement admis, copie du budget ou du réalisé N-1 ; colonne des comptes figée au défilement ; **suivi** prévu / réalisé / écart à date par poste et par projet (hors budget signalé), graphique, export tableur, carte au tableau de bord ; **compte de résultat d'un projet** sur une période pour un financeur (factures jointes, impression, tableur)
- **Clôture d'exercice** — Assistant en 8 étapes : contrôles avec liens, écritures d'inventaire extournées en N+1, fonds dédiés, résultat, FEC (art. A47 A-1 du LPF) contrôlé à blanc, clôture provisoire (écritures numérotées) puis définitive (FEC figé), réouverture motivée, à-nouveaux et affectation du résultat ; rôle expert-comptable en lecture seule
- **Entités** — Répertoire de tiers (clients, fournisseurs, salariés, organismes) liés aux transactions bancaires
- **Moteur de règles** — Fichier YAML de règles pour catégoriser automatiquement les transactions importées et générer les écritures comptables associées (charges 6xx / produits 7xx)
- **Tableau de bord** — Sélecteur d'exercice, indicateurs (écritures, transactions non rapprochées, écritures déséquilibrées), graphiques Mantine Charts (résultat mensuel, ventes mensuelles, solde bancaire cumulé)
- **Versements Stancer** — Synchronisation **asynchrone** (thread daemon + table `sync_jobs`) des Payouts via l'API REST v2 (`https://api.stancer.com/v2`) et de leurs Payments associés (route `/v2/payouts/{id}/payments`). Rapprochement automatique des payouts avec les transactions bancaires importées via la référence Stancer présente dans le libellé OFX (`No <ref>`). Avancement suivi en direct (tâche interrogée chaque seconde, `GET /api/v1/jobs/<id>`).
- **Commandes POS Odoo** — Synchronisation XML-RPC de `pos.order` + lignes + paiements. Création automatique d'entités CLIENT par email (`res.partner`), détection des adhérents via libellé d'article (`Adhésion`).
- **Factures clients Odoo** — Synchronisation XML-RPC de `account.move` (`move_type='out_invoice'`) + lignes produit. Affichage du double statut comptable (`state` : draft/posted/cancel) et paiement (`payment_state` : not_paid/in_payment/partial/paid/reversed). Création automatique d'entités CLIENT par email du partenaire.
- **HelloAsso** — Synchronisation OAuth2 des commandes et adhésions (`/v5/organizations/{slug}/orders`). Marquage automatique des adhérents.
- **Tri & filtre temporel** — Sur les 8 listes datées (écritures, transactions, versements, paiements, commandes POS, factures clients, rapprochement, lot Odoo) : clic sur l'en-tête `Date` pour basculer asc/desc et filtre par mois (les 12 mois de l'exercice courant), conservés dans l'URL.
- **Indicateurs — Visibilité & Impact** (`/impact`) — Tableau de bord 4 dimensions (visibilité, environnemental, social, économique). L'**impact environnemental** (CO₂ évité, poids réemployé, taux de réemploi) est calculé à partir des **tonnages déclarés aux éco-organismes** (`eco_declarations`). Connecteurs GA4 / Facebook + saisie manuelle.
- **Indicateurs — Rapport d'activité** (`/rapport-activite`) — Rapport annuel mis en page (identité Seconde Nature), blocs narratifs éditables en **WYSIWYG (Tiptap, avec accès au code HTML)**, photos, tonnages éco-organismes (import `.xlsx`), aperçu à l'écran (HTML produit par le serveur). Exports **PDF** (weasyprint), **HTML** autonome, **DOCX** et **ODT** (LibreOffice headless) avec styles.
- **Exports** — CSV (séparateur `;`, UTF-8 BOM, virgule décimale) et ODS (OpenDocument avec formules de totaux, références de cellules et styles) pour le compte de résultat ; impression PDF stylisée pour tous les états

## Démarrage rapide

```bash
cd ~/projects/compta-asso
source .venv/bin/activate
python run.py
# Accès : http://127.0.0.1:5000  —  Mot de passe : admin
```

## Stack technique

| Couche | Technologie |
|--------|-------------|
| Backend | Python 3 / Flask 3.1 |
| Base de données | SQLite (SQLAlchemy + Alembic) |
| Frontend | SPA React 19 + Mantine 9 + TypeScript (TanStack Query, react-router, mantine-datatable ; build Vite, Node 22 au build uniquement) ; tests Vitest et Playwright |
| Import OFX | ofxtools |
| Import CSV | pandas |
| Moteur de règles | PyYAML |
| Export ODS | odfpy |
| Rapport PDF | weasyprint (rendu serveur, graphes en SVG) |
| Export DOCX / ODT | LibreOffice headless (`soffice --convert-to`) depuis un HTML autonome |
| Éditeur de texte | Tiptap 3 via @mantine/tiptap (blocs du rapport d'activité, gabarit de relance) |
| Graphiques | Mantine Charts (tableau de bord, tendances des indicateurs) ; SVG serveur pour le rapport d'activité |
| API Stancer | requests + SDK officiel `stancer` |
| API Odoo | xmlrpc.client (stdlib) — endpoints `/xmlrpc/2/common` + `/xmlrpc/2/object` |
| API HelloAsso | requests — OAuth2 client_credentials v5 |
