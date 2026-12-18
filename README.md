<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="frontend/src/assets/lyvre-symbole-inverse.svg">
  <img src="frontend/src/assets/lyvre-symbole.svg" alt="Lyvre" width="110">
</picture>

# Lyvre

**La comptabilité innovante, libre, sobre et souveraine** : association, SCI, exploitation agricole ou société.

De la saisie au bilan : banque et caisse, achats et ventes, adhésions et reçus fiscaux, baux,
inventaire agricole et résultat fiscal, TVA, immobilisations, clôture et FEC pour l'expert-comptable.
Hébergé chez vous.

**[lyvre.org](https://lyvre.org)** · **[Essayer la démo](https://demo.lyvre.org)** · [Installer](#démarrage-rapide)

<!-- version -->[![Version 2026.12.5](https://img.shields.io/badge/version-2026.12.5-2f6b4f)](CHANGELOG.md)<!-- /version -->
[![Site lyvre.org](https://img.shields.io/badge/site-lyvre.org-2f6b4f)](https://lyvre.org)
[![Licence AGPL-3.0](https://img.shields.io/badge/licence-AGPL--3.0-2f6b4f)](LICENSE)
[![Auto-hébergé](https://img.shields.io/badge/auto--h%C3%A9berg%C3%A9-Docker-3a4440)](doc/docker.md)
[![Factur-X](https://img.shields.io/badge/factures-Factur--X-a87b2c)](doc/ventes.md)
[![FEC](https://img.shields.io/badge/export-FEC-a87b2c)](doc/cloture.md)
[![Flask + React](https://img.shields.io/badge/Flask%203-React%2019%20%2B%20Mantine%209-1e2421)](doc/architecture.md)

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="doc/images/tableau-de-bord-sombre.png">
  <img src="doc/images/tableau-de-bord.png" alt="Tableau de bord de Lyvre : résultat, facturé, encours clients et graphique mensuel" width="900">
</picture>

[Pour qui](#pour-qui) · [Aperçu](#aperçu) · [Fonctionnalités](#fonctionnalités) · [Intégrations](#intégrations) · [Démarrage rapide](#démarrage-rapide) · [Nouveautés](CHANGELOG.md) · [Documentation](doc/README.md)

</div>

---

## En bref

<!-- highlights -->
<table>
  <tr>
    <td width="25%" valign="top"><b>📒 Comptabilité complète</b><br><sub>Partie double au clavier ou comptabilité simplifiée, plan associatif, SCI, agricole ou général, lettrage, immobilisations.</sub></td>
    <td width="25%" valign="top"><b>🏦 Banque sans ressaisie</b><br><sub>Qonto ou OFX, rapprochement au clavier avec suggestions, règles, factures lues automatiquement.</sub></td>
    <td width="25%" valign="top"><b>✅ Prêt pour l'expert-comptable</b><br><sub>Écritures validées intangibles, pièces jointes, clôture guidée, FEC conforme, éditions et plaquette en PDF, accès en lecture seule.</sub></td>
    <td width="25%" valign="top"><b>🔐 Libre et chez vous</b><br><sub>AGPL-3.0, une base par structure, sauvegardes avec les pièces, aucune donnée envoyée sans intégration activée.</sub></td>
  </tr>
</table>
<!-- /highlights -->

## Pour qui

<!-- audiences -->
<table>
  <tr>
    <td valign="top">
      <h3>🌱 Une association</h3>
      <ul>
        <li>Plan comptable associatif (règlement ANC 2018-06), contributions volontaires, fonds dédiés.</li>
        <li>Adhésions HelloAsso et caisse, échéances, relances par e-mail, bénévolat valorisé.</li>
        <li>Reçus fiscaux Cerfa numérotés, PDF figés, envoi et état annuel.</li>
        <li>Liste des adhérents synchronisée vers <b>Brevo</b>, sans doublon.</li>
      </ul>
    </td>
    <td valign="top"><img src="doc/images/adherents.png" alt="Liste des adhérents avec dates d'adhésion, échéances et statut"></td>
  </tr>
  <tr>
    <td valign="top"><img src="doc/images/bail-carte.png" alt="Carte d'un bail, photo aérienne et parcelles cadastrales de l'IGN"></td>
    <td valign="top">
      <h3>🏡 Une SCI</h3>
      <ul>
        <li>Associés : registre des parts (usufruit, nue-propriété), comptes courants, intérêts.</li>
        <li>Baux par lots, carte des parcelles et bâtiments (IGN), modèles relus, texte figé.</li>
        <li>Signature électronique (Documenso auto-hébergé), quittances, révision des loyers sur les indices INSEE.</li>
        <li>Reprise d'une comptabilité Ekylibre.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>🌾 Une exploitation agricole</h3>
      <ul>
        <li>Plan comptable agricole (EI, EARL, GAEC, SCEA), micro-BA ou réel, bilan et compte de résultat agricoles.</li>
        <li>Inventaire de clôture, avances aux cultures, biens vivants et lots d'animaux, valeur fiscale des stocks.</li>
        <li>Résultat fiscal, abattement jeune agriculteur, DEP, assiette des cotisations MSA, aide à la liasse BA.</li>
        <li>Aides PAC et subventions suivies jusqu'à la clôture, TVA agricole (CA12A, acomptes, remboursement forfaitaire), échéancier avec résumé du lundi et agenda iCal.</li>
      </ul>
    </td>
    <td valign="top"><img src="doc/images/agri-echeancier.png" alt="Échéancier d'une exploitation agricole, liste de contrôle d'automne et démarches à préciser"></td>
  </tr>
  <tr>
    <td colspan="2" valign="top">
      <h3>🏢 Une société</h3>
      <ul>
        <li>Plan comptable général 2026, bilan et compte de résultat présentés comme la liasse 2050.</li>
        <li>Codes de TVA sur les écritures, autoliquidation, déclarations CA3 calculées depuis les écritures.</li>
        <li>Facturation électronique (Factur-X, plateforme agréée), relevés de compte conservés.</li>
        <li>Statut de jeune entreprise innovante, archive de l'exercice pour l'expert-comptable.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td valign="top">
      <h3>🧮 L'expert-comptable</h3>
      <ul>
        <li>Accès en lecture seule à la structure, sans rien pouvoir modifier.</li>
        <li>Validation par lots, verrouillage de période, historique de chaque écriture.</li>
        <li>Assistant de clôture : contrôles, inventaire, CCA / PCA, dotations, résultat, FEC.</li>
        <li>Reprise d'historique depuis un FEC, un tableur ou une sauvegarde Ekylibre.</li>
      </ul>
    </td>
    <td valign="top"><img src="doc/images/cloture.png" alt="Assistant de clôture, étapes et contrôles"></td>
  </tr>
  <tr>
    <td valign="top"><img src="doc/images/integrations.png" alt="Page des intégrations"></td>
    <td valign="top">
      <h3>🛠️ L'hébergeur</h3>
      <ul>
        <li>Une image Docker, plusieurs structures, une base SQLite par structure.</li>
        <li>Migrations de toutes les bases au démarrage, sauvegardes <code>.zip</code> avec les pièces jointes.</li>
        <li>Intégrations activées structure par structure, testées depuis l'écran.</li>
        <li>Version et nouveautés dans l'application, changelog avec les actions requises.</li>
      </ul>
    </td>
  </tr>
</table>
<!-- /audiences -->

## Aperçu

<!-- overview -->
<table>
  <tr>
    <td width="50%"><img src="doc/images/rapprochement.png" alt="Rapprochement bancaire au clavier"><br><sub><b>Rapprochement</b> : suggestions classées, tout au clavier, annulable.</sub></td>
    <td width="50%"><img src="doc/images/ventes.png" alt="Liste des factures de vente"><br><sub><b>Ventes</b> : devis, factures et avoirs numérotés, restant dû, encaissements rapprochés.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="doc/images/facture.png" alt="Fiche d'une facture payée"><br><sub><b>Facture</b> : PDF Factur-X, écriture au journal des ventes, encaissement depuis la banque.</sub></td>
    <td width="50%"><img src="doc/images/bail.png" alt="Fiche d'un bail avec avis d'échéance et quittance"><br><sub><b>Bail</b> : avis d'échéance récurrents, dépôt de garantie, quittances en un clic.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="doc/images/sirene.png" alt="Compléter la structure depuis Sirene"><br><sub><b>Sirene</b> : structure et tiers complétés depuis l'INSEE, champ par champ.</sub></td>
    <td width="50%"><img src="doc/images/agri-echeancier.png" alt="Échéancier d'une exploitation agricole"><br><sub><b>Échéancier</b> : déclarations, paiements et démarches calculés depuis le profil, listes de contrôle de saison.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="doc/images/agri-resultat-fiscal.png" alt="Résultat fiscal d'une exploitation agricole et déduction pour épargne de précaution"><br><sub><b>Résultat fiscal</b> : du résultat comptable aux bénéfices agricoles, plafond DEP, répartition par associé.</sub></td>
    <td width="50%"><img src="doc/images/brevo.png" alt="Aperçu de la synchronisation Brevo"><br><sub><b>Brevo</b> : aperçu sans écriture, rattachements, désinscrits respectés.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="doc/images/abonnements.png" alt="Liste des abonnements d'achat"><br><sub><b>Abonnements</b> : coût mensuel, échéances manquantes, préavis de résiliation.</sub></td>
    <td width="50%"><img src="doc/images/nouveautes.png" alt="Page des nouveautés"><br><sub><b>Nouveautés</b> : chaque version expliquée dans l'application, actions requises en tête.</sub></td>
  </tr>
</table>
<!-- /overview -->

## Fonctionnalités

<!-- features -->
<details>
<summary><b>📒 Comptabilité</b></summary>

- **Plans comptables** : Plan associatif (ANC 2018-06), SCI, agricole (Recueil PCG 2026) ou général 2026, choisi à la création de la structure.
- **Partie double au clavier** : Journaux, grand livre, balance, bilan et compte de résultat N / N-1.
- **Comptabilité simplifiée** : Recettes et dépenses par catégorie, passage en partie double sans ressaisie.
- **Écritures intangibles** : Validation par lots, écritures corrigées par extourne, historique, verrouillage de période.
- **Lettrage et immobilisations** : Lettrage automatique ou au clavier, à-nouveaux détaillés, immobilisations et amortissements, charges et produits constatés d'avance, contributions volontaires en nature.
- **Pièces justificatives** : PDF ou photo joints à l'écriture, même validée ou d'un exercice clôturé, dépôt groupé apparié par la référence de pièce, filtre « sans pièce », retrait tracé avec motif, pièces dans l'archive de l'expert-comptable.
- **Emprunts** : Registre des emprunts, tableau d'amortissement calculé (différé, assurance) ou repris de la banque, rapprochement avec les comptes 16 et 66, échéancier pluriannuel.
</details>

<details>
<summary><b>🏦 Banque et caisse</b></summary>

- **Relevés importés** : Import OFX et synchronisation Qonto, dédoublonnés, opérations annulées gérées ; relevés de compte conservés, déposés pour tout mois passé, même d'un exercice clôturé.
- **Rapprochement au clavier** : Suggestions classées, rapprochement en masse et annulable, règles de catégorisation proposées depuis un mois.
- **Factures réglées en plusieurs fois** : Acomptes, échéanciers et virements échelonnés rattachés à une facture d'achat ou de vente.
- **Caisse et trésorerie** : Caisse en espèces et dépôts en banque, solde bancaire face au solde comptable, prévisionnel de trésorerie sur 12 mois.
</details>

<details>
<summary><b>🧾 Achats</b></summary>

- **Factures fournisseurs lues** : Qonto ou dépôt d'un fichier, lecture Factur-X, PDF ou photo (OCR), pièce conservée.
- **Catalogue et engagements** : Catalogue de produits, compte proposé par fournisseur, règlements rapprochés.
- **Abonnements** : Coût mensuel, échéances manquantes et préavis de résiliation suivis échéance par échéance.
</details>

<details>
<summary><b>💶 Ventes et facturation électronique</b></summary>

- **Devis, factures et avoirs** : Numérotés, PDF Factur-X, journal des ventes, envoi par e-mail, relances et factures récurrentes.
- **Encaissements rapprochés** : Facture encaissée depuis le relevé, TVA à l'encaissement ou sur les débits.
- **Facturation électronique** : Envoi et réception par une plateforme agréée (SUPER PDP), e-reporting, autofactures et décomptes de coopérative.
- **Livraisons et commandes** : Bons de livraison saisis au téléphone et facturés à plusieurs sur une facture, commandes et commandes permanentes, écrans « À livrer » et « À facturer », rôle livreur limité aux bons.
</details>

<details>
<summary><b>🏡 Baux et associés</b></summary>

- **Baux** : Assistant, modèles relus, carte IGN, avis d'échéance, dépôt de garantie, quittances en un clic.
- **Signature et révision** : Signature électronique Documenso, révision des loyers (ILC, ILAT, IRL, fermages) sur les indices INSEE.
- **Associés** : Registre des parts (usufruit, nue-propriété), comptes courants d'associés et intérêts.
</details>

<details>
<summary><b>🤝 Tiers, adhérents, dons</b></summary>

- **Tiers et Sirene** : Structure et tiers pré-remplis et mis à jour depuis l'API Sirene de l'INSEE (SIREN, adresse, NAF, TVA).
- **Adhésions** : Adhésions HelloAsso et caisse, échéances, relances, bénévolat, liste synchronisée vers Brevo.
- **Reçus fiscaux** : Particuliers (Cerfa 11580) et entreprises (16216), dons en nature, état annuel.
</details>

<details>
<summary><b>🌾 Exploitation agricole</b></summary>

- **Plan « Exploitation agricole »** : EI, EARL, GAEC, SCEA, création en trois étapes (forme, impôt et régime, premier exercice), bilan et compte de résultat agricoles, soldes intermédiaires de gestion, annexe des biens vivants.
- **Micro-BA ou réel** : Livre des recettes du micro-BA, récapitulatif sur trois ans et bénéfice forfaitaire, simulation micro-BA ou réel et alerte de changement de régime ; au micro-BA, tenue simplifiée ou en partie double, résultat fiscal et liasse en simulation.
- **Articles et règles agricoles** : Engrais, semences, aliments, animaux avec compte et taux de TVA proposés ; règles bancaires MSA, ASP, FranceAgriMer et fermages.
- **Inventaire de clôture** : Stocks ligne par ligne au coût réel, au coût standard ou au prix de détail, valeur fiscale (méthode forfaitaire, stock bloqué), écriture de stock sans extourne à l'ouverture.
- **Avances aux cultures** : Une fiche par culture en terre, valorisée sur vos barèmes par hectare et par mois ou au coût réel des charges retenues.
- **Lots d'animaux** : Naissances, achats, ventes, morts et passages d'un lot à l'autre ; écart entre l'effectif théorique et l'effectif compté.
- **Biens vivants** : Reproducteurs et plantations immobilisés, en-cours puis entrée en production, morts, sinistres, abattage sanitaire et provision pour hausse de valeur des vaches.
- **Résultat fiscal** : Du résultat comptable au bénéfice agricole, avec l'écart de valeur des stocks, la CSG non déductible, puis la répartition par associé.
- **DEP et abattement jeune agriculteur** : Plafond de la DEP calculé, registre des déductions et de leurs utilisations ; abattement JA pendant les 60 mois suivant l'installation aidée.
- **Plus-values et crédits d'impôt** : Plus-values à court et long terme, exonération de l'article 151 septies simulée, crédits d'impôt bio, HVE et remplacement.
- **Aide à la liasse** : Cases de la 2139 ou de la 2143 calculées depuis la comptabilité, avec contrôles d'équilibre ; exports tableur et PDF.
- **Cotisations MSA** : Assiette sociale par exploitant, historique, comparaison entre moyenne triennale et assiette annuelle.
- **Dossiers d'aide** : PAC, ICHN, MAEC, DJA et aides régionales par campagne, avec les montants demandés, notifiés et versés ; la campagne PAC se crée en une fois.
- **Virements et clôture** : Virements de l'ASP, de FranceAgriMer ou de la Région rattachés aux dossiers ; aides à recevoir ou reçues d'avance proposées à la clôture.
- **Subventions d'investissement** : Reprise calculée à la clôture au rythme de l'amortissement des biens financés ; montants publiés par l'ASP comparés aux versements.
- **Activités et marges** : Ateliers et productions par campagne, surfaces et effectifs, charges et produits ventilés, marges brutes ; lecture des activités d'Ekylibre.
- **Calculettes** : Micro-BA ou réel, plafond DEP, fermages, MSA, coût du matériel, acomptes de TVA et les outils de terrain, préremplis depuis le dossier.
- **Facture électronique agricole** : Autofactures reçues acceptées ou contestées, décomptes de coopérative en une écriture, e-reporting des ventes directes.
</details>

<details>
<summary><b>🏛️ TVA et fiscalité</b></summary>

- **Déclarations de TVA** : CA3 mensuelles calculées depuis les écritures, codes de TVA, autoliquidation, PDF et tableur pour la télédéclaration.
- **TVA agricole** : CA12A préparée dans l'ordre du formulaire, acomptes trimestriels, CA3 trimestrielle sur option, remboursement de crédit, remboursement forfaitaire, livres des ventes et des achats.
- **Échéancier** : Déclarations, paiements et démarches en liste ou en calendrier, listes de contrôle cochées d'après le dossier, prélèvements reconnus sur les relevés, résumé du lundi, agenda iCal.
- **Profil fiscal** : Forme juridique, régimes datés et options fiscales avec leur date limite de renonciation.
</details>

<details>
<summary><b>📊 Pilotage et clôture</b></summary>

- **Tableau de bord** : Résultat, facturé, encours, carte « À traiter » ; budget prévu / réalisé, comptabilité par projet, rapport d'activité.
- **Clôture guidée** : Assistant en étapes, clôture provisoire puis définitive, affectation du résultat, FEC et archive pour l'expert-comptable.
- **Éditions comptables** : Balance avec sous-totaux, grand livre, journaux et centralisateur, balance âgée, immobilisations et amortissements, stocks ; en PDF, Excel, LibreOffice ou CSV ; export FEC à tout moment, brouillards compris, sans rien valider.
- **Plaquette et annexe** : Comptes annuels en un PDF (couverture, sommaire, états N / N-1, compte de résultat détaillé), annexe rédigée ou pré-rédigée par l'assistant, archivée à la clôture.
- **Reprise d'historique** : FEC seul ou avec ses pièces dans une archive, tableur, export Ekylibre, restauration d'une sauvegarde Ekylibre (emprunts et livraisons compris).
</details>

<details>
<summary><b>🤖 Agents et API</b></summary>

- **Clés d'API** : Par structure et par utilisateur, domaines en lecture ou en écriture, expiration, révocation, journal des appels.
- **Serveur MCP** : Un agent pose ses questions sur le dossier et saisit achats et dépenses en brouillon, jamais comptabilisés sans vérification.
- **Assistant** : Questions sur le dossier depuis l'en-tête (intégration à activer), réponses tirées de la comptabilité et de l'échéancier.
</details>
<!-- /features -->

## Intégrations

Désactivées par défaut, proposées selon la structure, silencieuses tant qu'elles le restent
([doc/integrations.md](doc/integrations.md)).

<!-- integrations -->
| Service | Usage | Structures |
|---|---|---|
| **Qonto** | Comptes, transactions, relevés, factures d'achat, ventes | toutes |
| **HelloAsso** | Adhésions et formulaires | associations |
| **Brevo** | Liste de contacts des adhérents | associations |
| **Stancer** | Versements et paiements par carte | toutes |
| **Odoo** | Caisse, factures clients | toutes |
| **SMTP** | Relances, reçus, factures par e-mail | toutes |
| **Documenso** | Signature électronique des baux | toutes |
| **SUPER PDP** | Facture électronique : envoi des ventes, réception des achats (une seule plateforme agréée à la fois) | toutes |
| **Sirene (INSEE)** | Pré-remplissage de la structure et des tiers | toutes (clé du serveur) |
| **Claude** | Assistant de questions sur le dossier | toutes |
| **Google Analytics, Facebook** | Visibilité et impact | associations |
<!-- /integrations -->

## Démarrage rapide

Pour voir Lyvre sans l'installer : **[demo.lyvre.org](https://demo.lyvre.org)** (données fictives,
remises à zéro chaque nuit).

### Avec Docker

```bash
git clone https://github.com/ekylibre/lyvre.git
cd lyvre
cp .env.example .env      # puis renseigner SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --build
```

Ouvrez **http://localhost:5000** et connectez-vous avec `ADMIN_EMAIL` / `ADMIN_PASSWORD`.
Migrations et plan comptable sont appliqués au démarrage ; les données vont dans `./instance`.
Déploiement sur un serveur (Dokploy, proxy, sauvegardes) : [doc/docker.md](doc/docker.md).

### En local

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
FLASK_APP=run.py flask db upgrade
python seed_accounts.py            # ou : python seed_accounts.py sci
python seed_meta.py
npm --prefix frontend ci && npm --prefix frontend run build
python run.py
```

Prérequis : Python 3.10+, Node.js 22 pour le front, Tesseract (`fra`) en option pour l'OCR.
Détails dans [doc/installation.md](doc/installation.md).

## Nouveautés

Chaque version est datée au format `AAAA.MM.N` et décrite dans l'application (menu utilisateur ›
Nouveautés), sur [lyvre.org/nouveautes](https://lyvre.org/nouveautes/) (avec un flux RSS) et dans
[CHANGELOG.md](CHANGELOG.md), actions requises à la mise à jour en tête. Les dernières :

<!-- news -->
- **2026.12.5 — Tableau de bord à votre main** (13/12/2026)
  - Calculettes au tableau de bord — ajoutez une cellule par calculette.
  - Nouvelles cellules du tableau de bord — trésorerie (un compte ou tous), TVA due, stocks, aides PAC de la campagne, emprunts (restant dû et prochaine échéance) et marges par activité.
  - Tableau de bord à votre main — « Modifier » permet d'ajouter, retirer, déplacer et redimensionner les cellules du tableau de bord (glisser-déposer, flèches sur téléphone, clavier).
- **2026.12.4 — Invitations par Ekylibre** (12/12/2026)
  - Inviter sur la plateforme Ekylibre — « Donner un accès » crée au besoin le compte Ekylibre de la personne et lui envoie l'invitation (vérifier l'adresse, choisir son mot de passe).
  - ⚠️ Hébergeur — sur la plateforme Ekylibre, réglez BILLING_ACCESS_API_KEY (ak_test_ en recette, ak_live_ en production, sinon Lyvre refuse de démarrer) pour que « Donner un accès » passe par billing.
- **2026.12.3 — Libre-service et plateforme Ekylibre** (11/12/2026)
  - Connexion par le compte Ekylibre — sur la plateforme Ekylibre, on entre dans Lyvre avec son compte Ekylibre.
  - Aide — un lien « Aide » et un formulaire d'aide identifié (le message arrive au support avec votre structure) s'affichent quand l'hébergement les propose, en recette comme en production.
  - Passer en partie double — l'administrateur de la structure passe lui-même de la comptabilité simplifiée à la partie double, depuis Configuration › Structure (associations et exploitations agricoles).
- **2026.12.2 — Restauration Ekylibre plus complète** (05/12/2026)
  - Restauration d'une sauvegarde Ekylibre — elle reprend aussi l'e-mail des clients et fournisseurs (les autres adresses passent en copie des envois de factures) et leurs téléphones, la caisse en…
- **2026.12.1 — Éditions comptables, emprunts, livraisons et pièces justificatives** (05/12/2026)
  - Pièces justificatives des écritures — un PDF ou une photo se joint à une écriture depuis sa fiche, même validée ou d'un exercice clôturé, sans rien changer aux montants.
  - Pièces en masse — Écritures › « Déposer des pièces » rattache des fichiers ou des archives zip aux écritures de l'exercice d'après leur nom, qui reprend la référence de pièce (F123.pdf, F123-2.pdf…).
  - Éditions comptables — chaque édition (balance, grand livre, bilan, compte de résultat, SIG, biens vivants) s'exporte en PDF, Excel, LibreOffice ou CSV, avec l'en-tête officiel, la pagination et les…

Toutes les versions : [CHANGELOG.md](CHANGELOG.md) · [lyvre.org/nouveautes](https://lyvre.org/nouveautes/)
<!-- /news -->

## Contribuer

```bash
make check     # typage, tests du front, build et pytest
make e2e       # parcours de bout en bout (Playwright) sur une base jetable
```

- Une nouveauté s'ajoute sous `next` dans `data/changelog.yml` ; `python scripts/release.py publish`
  fixe le numéro et régénère CHANGELOG, `package.json` et les sections du README.
- La présentation (« En bref », « Pour qui », « Aperçu », « Fonctionnalités », « Intégrations ») vient de
  `data/features.yml` : la modifier, puis `python scripts/release.py build`. Les mêmes fichiers alimentent
  le site [lyvre.org](https://lyvre.org) (`site/`, [doc/site.md](doc/site.md)), reconstruit à chaque push sur `main`.
- `python scripts/release.py check` (lancé par `pytest`) échoue si le README n'est pas régénéré ou si un texte
  public contient un terme de la liste noire (`release.py denylist "terme"`).
- Les captures viennent de `make captures` (`scripts/readme_screenshots.mjs`, sur des données fabriquées).
- Architecture, modèles, routes : [doc/README.md](doc/README.md).

## Sous le capot

Flask + SQLAlchemy (une base SQLite par structure, migrations Alembic), interface React 19 +
Mantine 9 servie par Flask, WeasyPrint pour les PDF, [factur-x](https://github.com/akretion/factur-x)
pour la facture électronique, Gunicorn dans une image Docker unique.

## Licence

[GNU Affero General Public License v3.0](LICENSE), version 3 seulement (`AGPL-3.0-only`) — vous pouvez utiliser, modifier et héberger
Lyvre ; une version modifiée proposée en ligne doit publier son code source,
par exemple en réglant `LYVRE_SOURCE_URL` sur son propre dépôt (lien « Code source » du menu utilisateur).

Contribuer : chaque contributeur extérieur accepte une fois l'[accord de contribution](CLA.md) d'Ekylibre SAS, demandé par un robot sur sa première pull request. Il permet à Ekylibre SAS de défendre la licence pour tout le code de Lyvre.
