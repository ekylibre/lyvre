# États financiers

## Balance des comptes

**URL :** `/reports/balance`

Liste tous les comptes ayant au moins un mouvement sur l'exercice sélectionné.

**Colonnes :**

| Colonne | Description |
|---------|-------------|
| Code | Code du compte |
| Libellé | Libellé du compte |
| Débit | Total des mouvements débiteurs (en euros) |
| Crédit | Total des mouvements créditeurs (en euros) |
| Solde débiteur | `max(débit - crédit, 0)` |
| Solde créditeur | `max(crédit - débit, 0)` |

**Ordre des comptes :** celui du plan, en comparant les codes caractère par caractère (`401` < `40109` < `4011`
< `411` < `703`). Les codes ne sont jamais comparés comme des nombres, sinon `703` passerait avant `40109`.

**Tri :** au clic sur un en-tête. Le tri est fait par le serveur, et la colonne et le sens sont gardés dans
l'URL (`sort=code`, `sort=-debit_cents`…). À montant égal, l'ordre du plan est conservé.

**Sous-totaux** (cases « par classe » et « par compte à 3 chiffres », cochées par défaut, dernier choix mémorisé) :

- seulement quand le tri porte sur la colonne Compte. Pour un autre tri, les cases sont désactivées ;
- « Total 401 — Fournisseurs » sous les comptes d'un regroupement à 3 chiffres qui en compte au moins deux ;
- « Total classe 4 — Comptes de tiers » sous chaque classe ;
- libellés repris des comptes d'en-tête du plan ;
- en ordre décroissant, chaque sous-total reste sous son groupe.

**Total général :** toujours en dernière ligne. Les soldes débiteurs et créditeurs sont additionnés séparément.
Si Σ débit ≠ Σ crédit, ou si Σ soldes débiteurs ≠ Σ soldes créditeurs, un avertissement « Balance déséquilibrée »
donne l'écart.

**API :** `GET /api/v1/reports/balance?fy_id=&sort=&subtotals=class,group`. La réponse contient :

- `items` : les comptes, dans l'ordre du plan ;
- `lines` : les lignes affichées, avec leur `kind` (`account`, `group`, `class` ou `total`) ;
- `totals` : les sommes et le contrôle (`balanced`, `gaps`).

Un `sort` inconnu renvoie 422.

Calcul : `app/services/balance.py`. Conception : `claudedocs/design_editions_balance.md`.

---

## Grand livre

**URL :** `/reports/grand-livre?fy_id=X&account_id=Y`

Détail chronologique de tous les mouvements d'un compte sur un exercice, avec solde courant.

**Colonnes :**

| Colonne | Description |
|---------|-------------|
| Date | Date de l'écriture |
| Réf. | Référence de l'écriture (lien vers le détail) |
| Journal | Code du journal |
| Libellé | Libellé de la ligne ou de l'écriture |
| Débit | Montant débiteur |
| Crédit | Montant créditeur |
| Solde | Solde cumulé (débit - crédit) depuis le début de l'exercice |

Le solde est affiché en rouge quand il est négatif.

---

## Principes communs (Bilan et Compte de résultat)

Les deux états s'adaptent au **plan comptable de l'instance** (`Instance.chart`,
choisi à la création de l'instance) :

| Plan | Bilan / Compte de résultat |
|------|----------------------------|
| `asso` | Modèle du plan comptable des associations (règlement ANC 2018-06) : fonds propres, fonds reportés et dédiés, contributions volontaires en nature, ligne finale **EXCÉDENT / DÉFICIT** |
| `sci` | Plan comptable général présenté pour une SCI : capital, comptes courants d'associés, dépôts de garantie, loyers, taxe foncière, ligne finale **BÉNÉFICE / PERTE** |
| `societe` | PCG 2026 d'une société commerciale (SAS, SASU), postes de la liasse : bilan du **2050 / 2051** (frais de développement, réserve légale, avances conditionnées, comptes courants d'associés…), compte de résultat du **2052 / 2053** (production vendue biens / services, cessions d'immobilisations en exploitation 657 / 757, résultat exceptionnel limité aux 67 / 77), ligne finale **BÉNÉFICE / PERTE** |

Règles de calcul, identiques pour les deux plans (mises en page déclaratives
`BILAN_LAYOUTS` / `CDR_SECTIONS` dans `app/services/reports.py`) :

- **Chaque compte est compté une seule fois.** Les lignes sont définies par des préfixes de
  comptes, avec exclusions (`60 sauf 603, 607`) ; les préfixes sont disjoints et couvrent
  toutes les classes 1 à 7 des trois référentiels (vérifié par `tests/test_reports_charts.py`).
- **Lignes « dont »** (ventes de dons en nature, parrainages) : informatives, exclues des totaux.
- **Comptes de tiers et de trésorerie ventilés selon le sens de leur solde**, compte par compte :
  un solde débiteur va à l'actif (`[soldes débiteurs]`), un solde créditeur au passif
  (`[soldes créditeurs]`). Un fournisseur payé en trop devient une créance, un découvert
  bancaire un concours bancaire courant.
- **Valeurs nettes** : les amortissements et dépréciations (28, 29, 39, 49) viennent en déduction.
- **Résultat de l'exercice au bilan** = compte 12 **+ classes 6/7** de l'exercice : la clôture
  ne passe pas d'écriture de résultat, le bilan est donc équilibré à tout moment
  (**TOTAL ACTIF = TOTAL PASSIF**), à condition que l'exercice contienne les écritures
  d'à-nouveaux (seules les écritures de l'exercice affiché sont lues).
- Comparaison **N / N-1** avec l'exercice qui précède immédiatement (colonne vide sans N-1).

---

## Bilan

**URL :** `/reports/bilan`

### Association (`asso`) — actif

```
ACTIF IMMOBILISÉ
Immobilisations incorporelles
    Frais d'établissement                                 (201)
    Frais de recherche et développement                   (203)
    Donations temporaires d'usufruit                      (204)
    Concessions, brevets, licences…                       (205)
    Autres immobilisations incorporelles                  (20 sauf 201, 203, 204, 205)
    Immobilisations incorporelles en cours                (232, 237)
Immobilisations corporelles
    Terrains                                              (211, 212)
    Constructions                                         (213, 214)
    Installations techniques, matériel…                   (215)
    Autres immobilisations corporelles                    (21, 22 sauf 211, 212, 213, 214, 215)
    Immobilisations corporelles en cours                  (23 sauf 232, 237)
  Biens reçus par legs ou donations                       (24)
Immobilisations financières
    Participations et créances rattachées                 (26)
    Autres titres immobilisés                             (27 sauf 274, 275, 276)
    Prêts                                                 (274)
    Autres                                                (275, 276)
  Amortissements et dépréciations des immobilisations     (28, 29)
ACTIF CIRCULANT
  Stocks et en-cours                                      (3)
  Créances clients, usagers                               (41) [soldes débiteurs]
  Créances reçues par legs ou donations                   (461)
  Autres créances                                         (40, 42, 43, 44, 45, 46, 47 sauf 461, 466, 476, 477) [soldes débiteurs]
  Dépréciations des comptes de tiers                      (49)
  Valeurs mobilières de placement                         (50, 59)
  Instruments de trésorerie                               (52) [soldes débiteurs]
  Disponibilités                                          (51, 53, 54, 58) [soldes débiteurs]
  Charges constatées d'avance                             (486)
COMPTES DE RÉGULARISATION
  Frais d'émission des emprunts et charges à répartir     (48 sauf 486, 487)
  Primes de remboursement des emprunts                    (169)
  Écarts de conversion actif                              (476)
TOTAL ACTIF
```

### Association (`asso`) — passif

```
FONDS PROPRES
Fonds propres sans droit de reprise
    Fonds propres statutaires                             (1021, 1022)
    Fonds propres complémentaires                         (102 sauf 1021, 1022)
Fonds propres avec droit de reprise
    Fonds statutaires                                     (1032)
    Fonds propres complémentaires                         (103 sauf 1032)
  Écarts de réévaluation                                  (105)
Réserves
    Réserves statutaires ou contractuelles                (1063)
    Réserves pour projet de l'entité                      (10681)
    Autres réserves                                       (10 sauf 102, 103, 105, 1063, 10681, 108)
  Report à nouveau                                        (11)
  Excédent ou déficit de l'exercice                       (12, 6, 7)
  Fonds propres consomptibles                             (108)
  Subventions d'investissement                            (13)
  Provisions réglementées                                 (14)
FONDS REPORTÉS ET DÉDIÉS
  Fonds reportés liés aux legs ou donations               (191, 192)
  Fonds dédiés                                            (19 sauf 191, 192)
PROVISIONS
  Provisions pour risques                                 (151)
  Provisions pour charges                                 (15 sauf 151)
DETTES
  Emprunts obligataires et assimilés (titres associatifs) (161, 163)
  Emprunts établissements de crédit                       (164)
  Concours bancaires courants                             (51, 53, 54, 58) [soldes créditeurs]
  Emprunts et dettes financières diverses                 (16, 17, 18 sauf 161, 163, 164, 169)
  Dettes fournisseurs et comptes rattachés                (40 sauf 404, 405) [soldes créditeurs]
  Dettes des legs ou donations                            (466)
  Dettes sur immobilisations et comptes rattachés         (404, 405) [soldes créditeurs]
  Dettes fiscales et sociales                             (42, 43, 44) [soldes créditeurs]
  Autres dettes                                           (41, 45, 46, 47 sauf 461, 466, 476, 477) [soldes créditeurs]
  Instruments de trésorerie                               (52) [soldes créditeurs]
  Produits constatés d'avance                             (487)
  Écarts de conversion passif                             (477)
TOTAL PASSIF
```

### SCI (`sci`) — actif

```
  Capital souscrit non appelé                             (109)
ACTIF IMMOBILISÉ
  Immobilisations incorporelles                           (20, 232, 237)
  Terrains                                                (211, 212)
  Constructions                                           (213, 214)
  Autres immobilisations corporelles                      (21, 22 sauf 211, 212, 213, 214)
  Immobilisations corporelles en cours                    (23 sauf 232, 236, 237)
  Immobilisations financières                             (26, 27, 236)
  Amortissements et dépréciations                         (28, 29)
ACTIF CIRCULANT
  Stocks et en-cours                                      (3)
  Créances locataires et comptes rattachés                (41) [soldes débiteurs]
  Associés — comptes débiteurs                            (45) [soldes débiteurs]
  Autres créances                                         (40, 42, 43, 44, 46, 47) [soldes débiteurs]
  Dépréciations des comptes de tiers                      (49)
  Valeurs mobilières de placement                         (50, 59)
  Disponibilités                                          (51, 52, 53, 54, 58) [soldes débiteurs]
  Charges constatées d'avance                             (486)
  Charges à répartir sur plusieurs exercices              (48 sauf 486, 487)
  Primes de remboursement des obligations                 (169)
TOTAL ACTIF
```

### SCI (`sci`) — passif

```
CAPITAUX PROPRES
  Capital social                                          (101, 108)
  Primes liées au capital social                          (104)
  Écarts de réévaluation                                  (105)
  Réserves                                                (10 sauf 101, 104, 105, 108, 109)
  Report à nouveau                                        (11)
  Résultat de l'exercice                                  (12, 6, 7)
  Subventions d'investissement                            (13)
  Provisions réglementées                                 (14)
PROVISIONS
  Provisions pour risques et charges                      (15)
DETTES
  Emprunts auprès des établissements de crédit            (164)
  Concours bancaires courants                             (51, 52, 53, 54, 58) [soldes créditeurs]
  Dépôts de garantie reçus                                (165)
  Autres emprunts et dettes financières                   (16, 17, 18 sauf 164, 165, 169)
  Associés — comptes courants                             (45) [soldes créditeurs]
  Dettes fournisseurs et comptes rattachés                (40) [soldes créditeurs]
  Dettes fiscales et sociales                             (42, 43, 44) [soldes créditeurs]
  Autres dettes                                           (41, 46, 47) [soldes créditeurs]
  Produits constatés d'avance                             (487)
TOTAL PASSIF
```

---

## Compte de résultat

**URL :** `/reports/compte-de-resultat` — exports : voir [Exports des éditions](#exports-des-éditions)

Les deux plans partagent la même ossature :

```
PRODUITS D'EXPLOITATION (I) / CHARGES D'EXPLOITATION (II)
1 — RÉSULTAT D'EXPLOITATION (I - II)
PRODUITS FINANCIERS (III) / CHARGES FINANCIÈRES (IV)
2 — RÉSULTAT FINANCIER (III - IV)
3 — RÉSULTAT COURANT avant impôts (I - II + III - IV)
PRODUITS EXCEPTIONNELS (V) / CHARGES EXCEPTIONNELLES (VI)
4 — RÉSULTAT EXCEPTIONNEL (V - VI)
Participation des salariés aux résultats (VII)   (691)
Impôts sur les bénéfices (VIII)                  (69 sauf 691)
Total des produits (I+III+V)
Total des charges (II+IV+VI+VII+VIII)
EXCÉDENT / DÉFICIT (asso)  —  BÉNÉFICE / PERTE (sci)
```

### Association (`asso`)

À l'écran, les produits d'exploitation sont regroupés comme dans le modèle
(« Ventes de biens et services », « Produits de tiers financeurs »,
« Ressources liées à la générosité du public »).

```
PRODUITS D'EXPLOITATION (I)
  Cotisations                                             (756)
  Ventes de biens                                         (701, 702, 703, 707)
    dont ventes de dons en nature                         (7073)
  Ventes de prestations de services                       (70 sauf 701, 702, 703, 707)
    dont parrainages                                      (7063)
  Concours publics et subventions d'exploitation          (73, 74)
  Versements des fondateurs / dotation consomptible       (753)
  Dons manuels                                            (754 sauf 7542, 7543)
  Mécénats                                                (7542)
  Legs, donations et assurances-vie                       (7543)
  Contributions financières                               (755)
  Reprises sur amortissements, dépréciations, provisions et transferts de charges  (78, 79 sauf 786, 787, 789, 796, 797)
  Utilisations des fonds dédiés                           (789)
  Autres produits                                         (71, 72, 75 sauf 753, 754, 755, 756)
CHARGES D'EXPLOITATION (II)
  Achats de marchandises                                  (607)
  Variation de stocks                                     (603)
  Autres achats et charges externes                       (60, 61, 62 sauf 603, 607)
  Aides financières                                       (657)
  Impôts, taxes et versements assimilés                   (63)
  Salaires et traitements                                 (641, 642)
  Charges sociales                                        (64 sauf 641, 642)
  Dotations aux amortissements et aux dépréciations       (68 sauf 6815, 686, 687, 689)
  Dotations aux provisions                                (6815)
  Reports en fonds dédiés                                 (689)
  Autres charges                                          (65 sauf 657)
PRODUITS FINANCIERS (III)
  De participations                                       (761)
  D'autres valeurs mobilières et créances de l'actif immobilisé  (762, 763, 764)
  Autres intérêts et produits assimilés                   (76 sauf 761, 762, 763, 764, 766, 767)
  Reprises sur provisions et transferts de charges        (786, 796)
  Différences positives de change                         (766)
  Produits nets sur cessions de VMP                       (767)
CHARGES FINANCIÈRES (IV)
  Dotations aux amortissements, dépréciations et provisions  (686)
  Intérêts et charges assimilées                          (66 sauf 666, 667)
  Différences négatives de change                         (666)
  Charges nettes sur cessions de VMP                      (667)
PRODUITS EXCEPTIONNELS (V)
  Sur opérations de gestion                               (77 sauf 775, 777, 778)
  Sur opérations en capital                               (775, 777, 778)
  Reprises sur provisions et transferts de charges        (787, 797)
CHARGES EXCEPTIONNELLES (VI)
  Sur opérations de gestion                               (67 sauf 675, 678)
  Sur opérations en capital                               (675, 678)
  Dotations aux amortissements, dépréciations et provisions  (687)
CONTRIBUTIONS VOLONTAIRES EN NATURE
  Dons en nature                                          (870)
  Prestations en nature                                   (871)
  Bénévolat                                               (875)
CHARGES DES CONTRIBUTIONS VOLONTAIRES
  Secours en nature                                       (860)
  Mise à disposition gratuite de biens                    (861)
  Prestations en nature                                   (862)
  Personnel bénévole                                      (864)
```

> Les contributions volontaires en nature (classes 86 et 87) sont affichées **après** le résultat. Elles sont équilibrées entre elles (emplois = ressources) et n'impactent pas l'excédent ou le déficit. Cette section est obligatoire pour les associations dont le bénévolat est significatif.

### SCI (`sci`)

Les sous-comptes analytiques à 6 chiffres du référentiel SCI (lignes de la
déclaration 2072) sont agrégés dans la rubrique de leur compte parent.

```
PRODUITS D'EXPLOITATION (I)
  Loyers et fermages                                      (7083)
  Charges refacturées aux locataires                      (7085)
  Autres ventes et prestations de services                (70 sauf 7083, 7085)
  Subventions d'exploitation (ANAH…)                      (74)
  Reprises sur amortissements et provisions, transferts de charges  (78, 79 sauf 786, 787, 796, 797)
  Autres produits                                         (71, 72, 73, 75)
CHARGES D'EXPLOITATION (II)
  Achats et variation de stocks                           (60)
  Charges locatives et de copropriété                     (614)
  Entretien et réparations                                (615)
  Primes d'assurance                                      (616)
  Honoraires                                              (622)
  Autres charges externes                                 (61, 62 sauf 614, 615, 616, 622)
  Taxe foncière                                           (63512)
  Autres impôts et taxes                                  (63 sauf 63512)
  Charges de personnel                                    (64)
  Dotations aux amortissements et provisions              (68 sauf 686, 687)
  Autres charges de gestion courante                      (65)
PRODUITS FINANCIERS (III)
  Produits financiers                                     (76)
  Reprises sur provisions et transferts de charges        (786, 796)
CHARGES FINANCIÈRES (IV)
  Intérêts des emprunts                                   (661)
  Autres charges financières                              (66 sauf 661)
  Dotations financières aux amortissements et provisions  (686)
PRODUITS EXCEPTIONNELS (V)
  Sur opérations de gestion                               (77 sauf 775, 777, 778)
  Sur opérations en capital                               (775, 777, 778)
  Reprises sur provisions et transferts de charges        (787, 797)
CHARGES EXCEPTIONNELLES (VI)
  Sur opérations de gestion                               (67 sauf 675, 678)
  Sur opérations en capital                               (675, 678)
  Dotations aux amortissements et provisions              (687)
```

---

## Exports des éditions

Chaque édition (Balance, Grand livre, Bilan, Compte de résultat, SIG, et l'annexe des biens vivants pour une
exploitation agricole) a un menu **Exporter** : PDF, Excel (XLSX), LibreOffice (ODS) et CSV. Les cartes de
`/reports/` proposent les mêmes fichiers. Le fichier reprend l'exercice affiché et les réglages de l'écran
(tri et sous-totaux de la Balance, compte du Grand livre ; sans compte : grand livre complet).

**Route :** `GET /api/v1/reports/<édition>/export.<pdf|xlsx|ods|csv>?fy_id=…` (éditions `balance`, `grand-livre`,
`bilan`, `compte-de-resultat`, `sig`, `living-assets`). Elle passe par les gardes de l'API : connexion, rôle
(le livreur n'y a pas accès), domaines des clés d'API. Édition ou format inconnu, compte introuvable, état hors
référentiel : 404 ; tri invalide : 422. Les anciennes adresses `/reports/compte-de-resultat.csv` et `.ods`
redirigent vers cette route.

Code : `app/services/editions/` — `editions.py` construit un document neutre (`model.py`) à partir des mêmes
services que l'écran ; `paginate.py`, `render_pdf.py` et `app/templates/editions/document.html` produisent le PDF ;
`render_tabular.py` les tableurs.

### PDF

- En-tête officiel sur chaque page : logo, titre, structure et SIREN, exercice, statut **PROVISOIRE** (exercice
  ouvert ou brouillards présents) ou **DÉFINITIF** ; pied « Édité le … — Lyvre » et « Page x / y ».
- Pagination calculée par Lyvre (lignes de hauteur fixe, libellés coupés par « … ») :
  - Balance : « À reporter » en bas de page et « Report » en haut de la suivante ;
  - Grand livre : un bandeau par compte, répété en haut de page avec un « Cumul antérieur » quand le compte
    continue ; pieds « Total mouvements » et « Cumul à ce jour » ; jamais de bandeau seul en bas de page.
- Rendu WeasyPrint. Au-delà de 12 pages, le document est rendu par paquets dans des processus WeasyPrint
  parallèles (4 au plus) puis assemblé : grand livre complet de 83 pages en 6 s environ.

### Tableurs

- **XLSX / ODS** : trois lignes d'en-tête (structure, édition et période, statut), puis le tableau ; volets figés
  sous les en-têtes ; montants en nombres au format euro, vraies dates, totaux en gras ; une feuille par bloc
  (Actif et Passif pour le bilan). Les montants sont des valeurs, sans formules.
- **CSV** : UTF-8 avec BOM, séparateur `;`, virgule décimale, sans préambule ; colonne **Type** (ligne, total,
  sous-total…) ; plusieurs blocs à la suite, avec une colonne **Bloc**.
- Grand livre : colonnes **Compte** et **Intitulé du compte** répétées sur chaque ligne (filtrable) ; solde
  progressif signé, débit positif.

---

## Journaux, balance âgée, immobilisations, amortissements, emprunts, stocks

Six éditions, chacune avec un écran `/reports/editions/<édition>` et les exports PDF, XLSX, ODS et CSV
(`/api/v1/reports/<édition>/export.<format>`). L'écran affiche le document des exports
(`GET /api/v1/reports/<édition>/view`) : mêmes lignes, mêmes totaux. Code : `app/services/editions/registers.py`.

- **Journaux** (`journaux`) : écritures par journal puis par écriture, avec le total de chaque écriture et de
  chaque journal, puis le total général ; numéro de validation, ou « Brouillard ». Filtres : journal (tous par
  défaut), période dans l'exercice (`start`, `end`), **centralisation mensuelle** (`centralized=1` : un total par
  journal et par mois). PDF : bandeau par journal, répété en haut de page avec un « Cumul antérieur ».
- **Balance âgée des tiers** (`balance-agee`) : solde non lettré des clients (411) et des fournisseurs (401) à une
  date (`as_of`, clôture par défaut). Une ligne est ouverte si elle n'est pas lettrée, si son lettrage est partiel
  ou postérieur à la date. Ancienneté : non échu, 0 à 30 j, 31 à 60 j, 61 à 90 j, plus de 90 j, d'après
  l'échéance de la facture de vente ou d'achat, sinon la date de l'écriture ; une ligne reprise en à-nouveaux garde
  l'ancienneté de son écriture d'origine. Sur un compte collectif (411, 401), un tiers par fiche ; sinon le compte
  auxiliaire est le tiers. Clients et fournisseurs dans deux tableaux, chacun avec son total.
- **Liste des immobilisations** (`immobilisations`) : bandeau par compte, une ligne par fiche (n°, désignation,
  date d'acquisition, valeur d'origine, durée, taux, mode L / D / NA, amortissements antérieurs, dotation de
  l'exercice, cumulés, valeur nette), « Cumul du compte » et total général. Les cessions et mises au rebut de
  l'exercice sont repérées dans la désignation. Quand le brut d'un compte 20, 21, 22 ou 24 du grand livre diffère
  du registre (`assets.ledger_gaps`), un tableau « Rapprochement avec la comptabilité » termine l'édition.
- **Simulation des amortissements** (`amortissements`) : valeur nette à l'ouverture, puis dotation prévue de
  l'exercice et des cinq suivants, par fiche et par compte, d'après le plan (`assets.schedule`).
- **Échéancier des emprunts** (`echeancier`, F7b) : emprunts débloqués au plus tard à la clôture et non soldés à
  l'ouverture (`doc/emprunts.md`). Emprunts à moyen et long terme, puis à court terme (durée initiale d'un an au
  plus), chacun avec son total. Trois tableaux, sur l'exercice et les cinq suivants : **capital remboursé** (capital
  initial, taux, fin, restant dû au début, remboursements par exercice, restant dû ensuite), **intérêts**,
  **assurance** (s'il y en a) ; puis les **annuités totales**. Quand le capital restant dû à la clôture diffère du
  solde d'un compte d'emprunt, un tableau « Rapprochement » termine l'édition.
- **Détail des stocks** (`stocks`, exploitation agricole qui tient un inventaire) : par famille, compte,
  désignation, quantité, unité, prix unitaire, valeur, dépréciation, valeur nette ; cumul par famille et total.

---

## Export FEC

**URL :** `/reports/fec` (carte « Export FEC » des éditions comptables).

Le fichier des écritures comptables à tout moment, y compris sur un exercice ouvert, **sans valider aucune
écriture** : les brouillards reçoivent une numérotation provisoire, annulée après la production du fichier (le
même essai à blanc que dans l'écran Exercice).

- Choix des écritures : **validées et brouillards** (par défaut) ou **validées seulement**.
- Le fichier est **provisoire** si l'exercice est ouvert ou s'il contient des brouillards :
  `<SIREN>FEC<AAAAMMJJ>_provisoire.txt`, et un badge à l'écran.
- Avant le téléchargement, l'écran affiche le nombre de lignes et d'écritures, les totaux débit et crédit, les
  erreurs qui empêchent de produire le fichier (SIREN manquant, écriture déséquilibrée…), les anomalies de la
  relecture du fichier (`fec.verify`) et les avertissements.
- Exercice clôturé définitivement : l'édition sert le **fichier figé** à la clôture (empreinte SHA-256 vérifiée),
  sans choix des écritures. Le FEC de clôture reste aussi dans l'écran Exercice, inchangé.
- Formats : le FEC réglementaire (`.txt`, tabulation, ISO-8859-15) et une **vue tableur** de contrôle, non
  déposable, en XLSX, ODS et CSV : mêmes lignes, mêmes 18 colonnes, montants et dates typés ; le CSV n'a pas de
  colonne Type.

**API :** `GET /api/v1/reports/fec?fy_id=…&scope=all|validated` (synthèse) et
`GET /api/v1/reports/fec/export.<txt|xlsx|ods|csv>?fy_id=…&scope=…` (fichier). Choix inconnu : 422 ; FEC
impossible à produire : 409 ; format inconnu : 404. Code : `app/services/editions/fec_edition.py`.

## Plaquette des comptes annuels

**URL :** `/reports/plaquette` (carte « Plaquette des comptes annuels » des éditions comptables).

Un seul PDF par exercice, chaque partie sur une nouvelle page :

1. couverture (logo, raison sociale, SIREN, adresse, exercice) ;
2. sommaire, avec les **numéros de page réels** (et les signets du PDF) ;
3. identification : forme juridique, SIREN, NAF, adresse, capital, régimes de TVA et d'imposition (profil
   fiscal daté à la fin de l'exercice), référentiel comptable, dates et statut de l'exercice ;
4. les états : compte de résultat N / N-1 avec la variation en valeur et en %, bilan, soldes intermédiaires de
   gestion avec la part du chiffre d'affaires, **compte de résultat détaillé** (rubrique à deux chiffres puis
   compte par compte, N / N-1 / variation), biens vivants et en-cours (exploitation agricole), liste des
   immobilisations, simulation des amortissements, échéancier des emprunts (s'il y en a), détail des stocks
   (inventaire saisi) ;
5. pages optionnelles, à cocher : balance, grand livre, journaux, balance âgée des tiers.

Les états sont en **euros sans centimes** ; les pages optionnelles gardent les centimes. Le pied « Page x / y »
compte toute la plaquette. Le compte de résultat détaillé est aussi une édition à part entière
(`/api/v1/reports/compte-de-resultat-detaille/export.<fmt>`).

Mentions : « Provisoire » tant que l'exercice n'est pas clôturé définitivement, « À archiver » ensuite. Après la
clôture définitive, l'administrateur **archive** la plaquette : le PDF est conservé dans le dossier de l'instance
(`plaquette/`), son empreinte SHA-256 et les pages optionnelles retenues sont enregistrées sur l'exercice, et il
est ensuite servi tel quel (empreinte vérifiée, 409 si le fichier a été modifié). L'archivage exige l'**annexe
validée**, sauf si l'on coche « Archiver sans annexe ». L'écran Exercice signale l'étape : colonne « Plaquette »
(« À archiver », « Archivée ») et rappel en fin d'assistant de clôture.

**API :** `GET /api/v1/reports/plaquette?fy_id=…` (état), `GET /api/v1/reports/plaquette.pdf?fy_id=…&options=
balance,grand-livre,journaux,balance-agee` (PDF ; option inconnue : 422) et `POST /api/v1/reports/plaquette/archive`
`{fy_id, options, without_annex}` (administrateur : 403 sinon ; annexe non validée sans `without_annex: true` :
422 ; exercice non clôturé ou déjà archivé : 409).
Code : `app/services/editions/plaquette.py`, gabarit des pages de garde `app/templates/editions/plaquette_front.html`.

## Annexe des comptes annuels

**URL :** `/reports/annexe` (bouton « Annexe » de la plaquette, rappel de l'assistant de clôture).

Quatre sections en texte libre, par exercice : faits marquants de l'exercice, règles et méthodes comptables,
événements postérieurs à la clôture, commentaire de gestion. Éditeur simple : titres, gras, italique, listes.

- **Pré-rédaction par l'assistant, à la demande seulement** : « Pré-rédiger avec l'assistant » (toute
  l'annexe) ou « Pré-rédiger cette section ». Ouvrir l'écran n'appelle jamais l'assistant. Remplacer un texte
  existant demande une confirmation.
- L'assistant reçoit seulement les données de l'exercice de l'instance, mises en texte par Lyvre :
  identification, compte de résultat, SIG et bilan N / N-1, immobilisations acquises et cédées, modes
  d'amortissement. Ce qu'il ne sait pas, il l'écrit entre crochets, « [À compléter : …] ».
- Les textes proposés sont des **brouillons**. Chaque section indique son origine : pré-rédigée par l'assistant
  (à relire), pré-rédigée puis modifiée (par qui, quand), ou rédigée à la main.
- **Valider** fige l'annexe. Elle entre alors dans la plaquette, après les états et avant les pages
  optionnelles, avec le texte validé seulement, sans marque d'origine. **Rouvrir** la remet en brouillon et la
  retire de la plaquette ; c'est impossible une fois la plaquette archivée.
- Sans assistant configuré (intégration « Assistant Claude », exploitations agricoles), les sections se saisissent
  à la main.
- La pré-rédaction compte dans le quota mensuel et le rapport d'usage de l'assistant. Elle est enregistrée dans
  une conversation à part, qui n'apparaît pas dans la liste des conversations.
- L'expert-comptable (lecture seule) consulte l'annexe sans la modifier.

**API :** `GET /api/v1/reports/annexe?fy_id=…`, `PUT /api/v1/reports/annexe/sections/<section>` `{fy_id,
body_html}` (HTML nettoyé), `POST /api/v1/reports/annexe/draft` `{fy_id, keys?}`, `POST /api/v1/reports/annexe/validate`
et `POST /api/v1/reports/annexe/reopen` `{fy_id}`. Annexe validée et modification demandée : 409 ; annexe vide à la
validation : 422 ; assistant absent : 409 ; quota atteint ou assistant occupé : 429. Code :
`app/services/editions/annex.py`, gabarit `app/templates/editions/plaquette_annex.html`.

---

## Rapprochement bancaire

Voir [saisie_rapprochement.md](saisie_rapprochement.md#espace-de-rapprochement) (espace de
rapprochement au clavier, contrôles, rapprochement automatique, annulation).
