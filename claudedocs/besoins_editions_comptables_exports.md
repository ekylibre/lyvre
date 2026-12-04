# Besoins — Éditions comptables : moteur PDF, exports, Balance, FEC

Date : 04/12/2026. Origine : vérification des exports sur la reprise Ekylibre de l'EARL Graines et Pépins
(instance locale). Écran concerné : Compta › Éditions comptables (`/reports/`). Ce document complète
[besoins_navigation.md](besoins_navigation.md) (N2, page d'accueil des éditions).

## 1. Objectifs

1. Avoir de **vrais PDF** des éditions, présentables à un expert-comptable ou à un contrôle.
   L'export actuel passe par l'impression du navigateur (`window.print()` dans `ReportFrame.tsx`) et ne donne
   pas satisfaction.
2. Proposer **quatre formats d'export (PDF, XLSX, ODS, CSV)** pour chaque édition. Aujourd'hui, seul le compte
   de résultat a un CSV et un ODS, et les états agricoles ont un classeur.
3. Corriger le **tri de la Balance** sur la colonne Compte et lui ajouter des **totaux**.
4. Ajouter une édition **Export FEC** utilisable à tout moment, sans valider les écritures.

## 2. État des lieux (constaté dans le code)

| Sujet | Situation actuelle |
|---|---|
| Éditions | Balance, Grand livre, Bilan, Compte de résultat, SIG (agricole), Actifs vivants (agricole) — `app/api/reports.py` |
| PDF | Impression du navigateur, rendu variable selon le navigateur, sans en-tête officiel ni pagination fiable |
| Bibliothèques déjà présentes | WeasyPrint (PDF), openpyxl (XLSX), odfpy (ODS) — `requirements.txt` |
| Tri du compte | `compareValues` (`frontend/src/lib/format.ts`) trie en ordre naturel numérique : `703` (nombre 703) passe avant `40109` (nombre 40109). Il faut l'ordre du plan comptable : comparaison caractère par caractère, `401` < `40109` < `4011` < `411` < `703`. |
| Total Balance | Seulement un rappel « Total débit · crédit » dans la barre d'outils ; aucune ligne de total ni total des soldes |
| FEC | Écran Exercice : `fec.build` **valide définitivement** les brouillards au moment où il produit le fichier ; `fec.preview` produit un essai à blanc avec une numérotation provisoire annulée (point de sauvegarde) |

## 3. Exigences fonctionnelles

### F1 — Moteur PDF côté serveur

- F1.1 Le serveur produit le PDF avec WeasyPrint et le renvoie en téléchargement. Le fichier est le même quel
  que soit le navigateur.
- F1.2 **En-tête** de chaque page : raison sociale, SIREN, nom de l'édition, exercice et période couverte.
- F1.3 **Pied de page** de chaque page : date et heure d'édition, « Page x / y », mention « Provisoire » si
  l'exercice n'est pas clôturé ou si l'édition contient des brouillards.
- F1.4 **Reports de page** (Q1 tranchée), sur le modèle du grand livre ISACOMPTA
  (`cultia_back/doc/spec/import_compta/36PONTI_GLCLY_Grand-Livre_202412.pdf`) :
  - **Grand livre** : report **par compte**. Quand un compte continue sur la page suivante, cette page reprend
    le bandeau du compte puis une ligne « Cumul antérieur » (débit, crédit, solde) ;
  - **Balance** : report général « À reporter » / « Report » des quatre colonnes de montants.
- F1.4 bis **Mise en forme du grand livre** (modèle ci-dessus) :
  - un bandeau gris par compte (numéro et intitulé) ;
  - colonnes : Journal, Pièce, Date, Contrepartie, Libellé, Lettrage, Débit, Crédit, Solde progressif (avec
    D/C) ;
  - pour chaque compte, deux lignes de pied sur fond bleu clair : « Total mouvements » et « Cumul à ce jour » ;
  - titre de l'état et mention **DÉFINITIF** ou **PROVISOIRE** en tête de chaque page.
- F1.4 ter **Logo** (Q3 tranchée) : le logo de la structure (`app/services/branding.py`) figure dans l'en-tête
  de chaque page et sur la couverture de la plaquette. S'il n'y a pas de logo, l'en-tête reste sobre, sans
  emplacement vide.
- F1.5 **Mise en page** :
  - format A4, en portrait ou en paysage selon le nombre de colonnes de l'édition ;
  - en-têtes de colonnes répétés sur chaque page ;
  - aucune ligne coupée entre deux pages ;
  - montants alignés à droite, au format français (espace pour les milliers, virgule décimale) ;
  - lignes de total et de sous-total visibles (gras, filet).
- F1.6 Le moteur est **commun** à toutes les éditions : un seul gabarit de page (en-tête, pied, reports) et
  un contenu propre à chaque édition. Il remplace le bouton « Imprimer » sur les éditions comptables.

### F2 — Exports PDF, XLSX, ODS, CSV pour chaque édition

- F2.1 Éditions concernées :
  - celles qui existent déjà : Balance, Grand livre, Bilan, Compte de résultat, SIG, Actifs vivants (cette
    dernière reste réservée aux instances agricoles) ;
  - les nouvelles éditions de F5 ;
  - la vue tableur du FEC (F4.7).

  La plaquette (F6) est produite en PDF seulement.
- F2.2 Les quatre formats sont proposés sur la page de l'édition et sur sa carte dans `/reports/`.
- F2.3 Le fichier **suit l'écran** : même exercice, mêmes filtres (compte et période du grand livre…), même
  tri.
- F2.4 **XLSX et ODS** :
  - les montants sont de vrais nombres, en euros, au format monétaire ;
  - les dates sont de vraies dates ;
  - les en-têtes sont figés et les colonnes ont une largeur adaptée ;
  - les lignes de total et de sous-total sont mises en forme ;
  - une zone en tête du fichier rappelle la structure, l'exercice et la date d'édition.
- F2.5 **CSV** :
  - séparateur `;`, encodage UTF-8 avec BOM (ouverture directe dans un tableur français) ;
  - montants à virgule décimale, sans séparateur de milliers ;
  - une ligne d'en-têtes de colonnes ;
  - pas de lignes de mise en forme ; les lignes de total sont présentes, repérées par une colonne « Type ».
- F2.6 Le nom de fichier est explicite : `<édition>_<slug>_<exercice>[_<filtre>].<ext>`, par exemple
  `balance_graines-et-pepins_2025.pdf`.
- F2.7 Les exports CSV et ODS déjà proposés pour le compte de résultat sont remplacés par le dispositif commun
  (mêmes URL ou redirection). Le classeur des états agricoles est conservé.

### F3 — Balance : tri et totaux

- F3.1 La colonne Compte se trie dans l'**ordre du plan comptable** (comparaison caractère par caractère), à
  l'écran comme dans les exports. Exemple attendu en ordre croissant : `401`, `40109`, `4011…`, `411`, `703`.
- F3.2 **Total général** : une ligne pour le débit, le crédit, le solde débiteur et le solde créditeur, avec
  le contrôle débit = crédit et total des soldes débiteurs = total des soldes créditeurs. Un écart est signalé.
- F3.3 **Sous-totaux par classe** (1 à 7, et 8 s'il y a des comptes spéciaux), avec le libellé de la classe.
- F3.4 **Sous-totaux par compte à 3 chiffres** (exemple : total 401 de tous les fournisseurs 401xxx).
- F3.5 L'utilisateur peut afficher ou masquer les sous-totaux (classe, 3 chiffres) ; le total général est
  toujours présent. Le choix vaut aussi pour les exports.
- F3.6 Les sous-totaux n'ont de sens que dans l'ordre des comptes. Si on trie sur une autre colonne (libellé,
  montant), ils sont masqués et seul le total général reste.

### F4 — Édition « Export FEC »

- F4.1 C'est une nouvelle carte dans `/reports/`. Elle est disponible à tout moment, y compris sur un exercice
  ouvert.
- F4.2 Deux choix : **validées et brouillards** (par défaut) ou **validées seulement**.
- F4.3 **Aucune écriture n'est validée** par cet export : les brouillards reçoivent un numéro provisoire qui
  n'est pas enregistré, comme dans l'essai à blanc actuel.
- F4.4 Le format est celui de l'article A47 A-1 du LPF (même moteur que `fec.build`). Si le fichier contient
  des brouillards ou si l'exercice est ouvert, il est marqué **provisoire** dans son nom
  (`<SIREN>FEC<AAAAMMJJ>_provisoire.txt`) et à l'écran.
- F4.5 Avant le téléchargement, l'écran affiche le nombre de lignes et d'écritures, les totaux débit et crédit,
  et les erreurs ou anomalies trouvées à la relecture (`fec.verify`).
- F4.6 Le FEC définitif (clôture, fichier figé avec empreinte SHA-256) reste dans l'écran Exercice, sans
  changement. Si l'exercice est clôturé, l'édition propose le fichier figé.
- F4.7 Formats (Q2 tranchée) : le FEC réglementaire (`.txt`, tabulation, ISO-8859-15) **et** une vue tableur
  des mêmes lignes et des mêmes 18 colonnes, en XLSX, ODS et CSV. Dans la vue tableur, les montants et les
  dates sont des valeurs typées. Elle sert au contrôle et n'est pas déposable.

### F5 — Nouvelles éditions (Q4 tranchée)

Toutes ont les quatre formats d'export (F2) et le moteur PDF (F1).

- F5.1 **Journaux** : écritures d'un journal ou de tous les journaux sur une période, regroupées par journal
  puis par écriture. Chaque écriture a son total, chaque journal aussi, et un report de page est fait par
  journal. Une **centralisation** (un total par journal et par mois) est proposée en option.
- F5.2 **Balance âgée des tiers** : clients (411) et fournisseurs (401), solde non lettré à une date donnée,
  réparti par ancienneté (non échu, 0-30, 31-60, 61-90, plus de 90 jours), avec un total par tiers et un total
  général.
- F5.3 **Liste des immobilisations** (registre), sur le modèle de la page 17 de la plaquette
  `Compta R25 - M. PARFAIT.pdf` :
  - un bandeau par compte d'immobilisation, puis une ligne par fiche : n°, désignation, date d'acquisition,
    valeur d'acquisition, durée, taux, mode, amortissement antérieur, de l'exercice, cumulé, valeur nette en
    fin d'exercice ;
  - un « Cumul du compte » par compte et un total général ;
  - les cessions de l'exercice sont repérées.
- F5.4 **Simulation des amortissements sur 6 ans** (page 22 du même modèle) : dotation prévue de l'exercice
  et des cinq suivants, par fiche et par compte, à partir du plan d'amortissement existant
  (`app/services/assets.py`, `schedule`).
- F5.5 **Détail des stocks** (page 25 du même modèle), pour les instances qui tiennent un inventaire
  (`app/services/stock_inventory.py`). Les lignes sont regroupées par famille, avec désignation, quantité,
  unité, prix unitaire et valeur, un cumul par famille et un total.

### F6 — Plaquette des comptes annuels (une par exercice)

Modèle : `cultia_back/doc/spec/import_compta/Compta R25 - M. PARFAIT.pdf` (plaquette ISACOMPTA d'un cabinet,
46 pages).

- F6.1 C'est une nouvelle carte « Plaquette des comptes annuels » dans `/reports/`, qui produit **un seul PDF**
  pour l'exercice choisi.
- F6.2 **Couverture** :
  - logo et nom de la structure, adresse ;
  - « Comptes annuels — Exercice du … au … » ;
  - mention « Provisoire » tant que l'exercice n'est pas clôturé.
- F6.3 **Sommaire** paginé, avec les numéros de page réels.
- F6.4 **Identification** : raison sociale, forme juridique, SIREN, NAF, adresse, capital, régime de TVA et
  régime fiscal (fiche de la structure, `Organization`), référentiel comptable, dates de l'exercice.
- F6.5 **États**, chacun commençant sur une nouvelle page :
  - compte de résultat : exercice N, N-1, variation en valeur et en % ;
  - bilan actif : brut, amortissements, net, N-1 ;
  - bilan passif : N et N-1 ;
  - soldes intermédiaires de gestion : N et N-1, avec le % du chiffre d'affaires et la variation ;
  - compte de résultat détaillé : rubriques, puis comptes à 8 chiffres avec intitulé, N, N-1, variation ;
  - liste des immobilisations (F5.3) ;
  - simulation des amortissements sur 6 ans (F5.4) ;
  - détail des stocks (F5.5), s'il y a un inventaire.
  
  Les états propres au référentiel suivent le référentiel de l'instance : bilan agricole et actifs vivants
  pour les instances agricoles.
- F6.6 **Pages optionnelles**, cochées au moment de produire la plaquette : balance, grand livre, journaux,
  balance âgée.
- F6.7 **Mise en page commune** (F1) : en-tête « titre de l'état / structure / Du … au … », pied
  « Page x / y » sur toute la plaquette. Les états sont présentés en euros sans centimes, comme dans le modèle.
  Le détail en centimes reste dans les éditions séparées.
- F6.8 **Hors périmètre de ce lot** :
  - **échéancier des emprunts** : Lyvre n'a pas de registre des emprunts, ce serait un module à créer ;
  - **dossier de gestion** (cultures, UGB, ratios, historique pluriannuel, passerelle gestion/comptable) ;
  - **commentaire de gestion** rédigé.

  L'échéancier et le dossier de gestion sont repris en F7 et F8 (Q6), le commentaire en F6.10.
- F6.9 **Archivage, juste après la clôture définitive** (Q7, Q9) : la plaquette est **figée comme le FEC**,
  mais dans une **étape à part**, qui suit la clôture.
  - La clôture définitive ne change pas : elle fige le FEC et ne dépend pas de la plaquette.
  - Une fois l'exercice clôturé, l'écran Exercice propose l'étape **« Archiver la plaquette »**, qui reste
    signalée comme à faire tant qu'elle n'est pas faite.
  - Cette étape exige que l'annexe (F6.10) soit **validée**. Une plaquette sans annexe reste possible si
    l'utilisateur la décoche explicitement.
  - Le PDF est produit puis conservé dans `instance/uploads/<slug>/plaquette/`. Son chemin et son empreinte
    SHA-256 sont enregistrés sur l'exercice, comme `fec_path` et `fec_sha256` (`fec.freeze`).
  - Après l'archivage, l'édition sert ce fichier figé et ne le régénère plus. L'empreinte est affichée.
  - Entre la clôture et l'archivage, la plaquette est régénérée à chaque fois, sur des écritures qui ne bougent
    plus, et porte la mention « À archiver ». Avant la clôture, elle porte la mention « Provisoire ».
  - L'archivage est définitif. Seule une réouverture de l'exercice, si Lyvre la permet, pourrait le défaire,
    et l'ancien fichier serait alors conservé.
- F6.10 **Annexe en texte libre, pré-rédigée par l'assistant** (Q8) :
  - Sections proposées : faits marquants de l'exercice, règles et méthodes comptables, événements postérieurs
    à la clôture, commentaire de gestion (lecture des SIG, de la rentabilité et de la trésorerie, sur le modèle
    des pages 40 à 46 du modèle).
  - La pré-rédaction se fait **seulement à la demande** (Q10) : un bouton « Pré-rédiger avec l'assistant »
    pour toute l'annexe, et un autre par section. Rien n'est généré à l'ouverture. Une nouvelle pré-rédaction
    d'une section déjà modifiée demande une confirmation, car elle remplace le texte.
  - L'**assistant IA de Lyvre** (`app/services/assistant/`) **pré-rédige** chaque section à partir des données
    de l'exercice : états N et N-1, variations marquantes, immobilisations acquises ou cédées, référentiel et
    méthodes d'amortissement. Comme ailleurs dans l'assistant, il ne produit que des **propositions en
    brouillon**.
  - L'utilisateur **relit, modifie** (éditeur de texte riche simple : titres, listes, gras) ou réécrit chaque
    section, puis **valide** l'annexe.
  - Statuts : brouillon, puis validée. Une annexe validée est figée. La rouvrir demande une action explicite,
    et c'est impossible une fois la plaquette archivée.
  - On voit pour chaque section qu'elle a été rédigée par l'assistant puis, le cas échéant, modifiée, avec qui
    l'a validée et quand. La plaquette n'affiche pas ces marques, seulement le texte validé.
  - Si l'assistant n'est pas configuré pour l'instance, les sections sont vides et se saisissent à la main.
  - L'assistant ne voit que les données de l'instance concernée, dans les mêmes conditions que la conversation
    existante.

### F7 — Registre des emprunts et échéancier (lot ultérieur, Q6)

- F7.1 Une fiche par emprunt :
  - prêteur, numéro, objet ;
  - capital, taux, durée, périodicité, date de début, différé ;
  - compte 164 associé ;
  - assurance.
- F7.2 Tableau d'amortissement calculé, avec la possibilité d'importer celui de la banque.
- F7.3 Rapprochement avec la comptabilité : capital restant dû contre solde du compte 164, et intérêts de
  l'exercice contre compte 661. Les écarts sont signalés.
- F7.4 Édition **Échéancier pluriannuel**, sur le modèle de la page 21 du modèle :
  - annuités de l'exercice et des cinq suivants, par emprunt ;
  - séparation entre emprunts à moyen et long terme et emprunts à court terme ;
  - totaux, en distinguant capital, intérêts et assurance.

  L'échéancier entre dans la plaquette.
- F7.5 Une reprise des emprunts d'Ekylibre (`loans`), si la sauvegarde en contient, est à étudier.

### F8 — Dossier de gestion agricole (lot ultérieur, Q6)

- F8.1 Pages 28 à 39 du modèle :
  - descriptif de l'exploitation ;
  - cultures de vente : surfaces, rendements, produit par culture ;
  - compte d'entreprise ;
  - SIG de gestion ;
  - tableau de financement et tableau des flux financiers ;
  - bilan économique ;
  - ratios ;
  - historique des résultats sur plusieurs exercices ;
  - passerelle entre le résultat de gestion et le résultat comptable.
- F8.2 Sources : l'analytique agricole de Lyvre (`claudedocs/design_analytique_agricole.md`), l'assolement et
  les données d'Ekylibre ou de Fourmy quand elles sont connectées.
- F8.3 Ce lot demande un recueil de besoins à part : quels ratios, quelles références de groupe, quel
  périmètre selon les productions.

## 4. Exigences non fonctionnelles

- NF1 Performance : le grand livre complet d'un exercice comme celui de Graines et Pépins (environ 4 700
  lignes) doit être produit en PDF en moins de 10 s. Au-delà, une génération en arrière-plan est à prévoir.
- NF2 Exactitude : les totaux des exports sont égaux à ceux de l'écran au centime près. Les montants sont
  calculés en centimes et arrondis une seule fois, à l'affichage.
- NF3 Droits : ce sont les mêmes que pour consulter l'édition. Le FEC est réservé aux rôles qui voient la
  comptabilité.
- NF4 Accessibilité : chaque bouton d'export a un libellé explicite (« Télécharger la balance en PDF »).
- NF5 Tests :
  - un test par format et par édition (fichier produit, en-têtes, totaux) ;
  - un test du tri des comptes ;
  - un test du FEC provisoire, qui vérifie qu'aucune écriture ne passe en validée.

## 5. Critères d'acceptation

- [ ] Dans la Balance de Graines et Pépins, en tri croissant sur Compte, tous les 401… précèdent les 411…, et
      `703…` vient après la classe 6.
- [ ] La Balance affiche le total général, ainsi que les sous-totaux par classe et par 3 chiffres quand ils sont
      activés. Le total général débit est égal au total crédit.
- [ ] Chaque édition se télécharge en PDF, XLSX, ODS et CSV.
- [ ] Les totaux de chaque fichier sont égaux à ceux de l'écran.
- [ ] Le PDF du grand livre a sur chaque page l'en-tête officiel, « Page x / y », les reports et les en-têtes de
      colonnes répétés, sans ligne coupée.
- [ ] Le CSV s'ouvre directement dans LibreOffice et Excel en français, accents et montants corrects.
- [ ] L'Export FEC d'un exercice 2026 ouvert, brouillards compris, produit un fichier marqué provisoire que
      `fec.verify` accepte. Après l'export, le nombre d'écritures validées en base n'a pas changé.
- [ ] Dans le PDF du grand livre, un compte qui continue sur la page suivante y reprend son bandeau et une ligne
      « Cumul antérieur » égale au cumul de la page précédente.
- [ ] La liste des immobilisations de Graines et Pépins compte 37 fiches pour un total brut de 754 227,03 €.
      Ses cumuls par compte sont égaux aux soldes des comptes 2x de la balance.
- [ ] La plaquette 2025 de Graines et Pépins tient en un seul PDF : couverture avec logo, sommaire dont les
      numéros de page sont exacts, identification, puis les états N / N-1. Son résultat est égal à celui du
      compte de résultat de l'écran.
- [ ] La clôture définitive se fait sans la plaquette. L'étape « Archiver la plaquette » apparaît ensuite.
      Une fois l'étape faite, le fichier est conservé et son empreinte SHA-256 est enregistrée, et la
      plaquette servie ne change plus.
- [ ] L'annexe pré-rédigée par l'assistant reste un brouillon tant qu'elle n'est pas validée. Une fois
      validée, la plaquette contient exactement le texte validé. L'archivage est refusé tant que l'annexe n'est
      pas validée, sauf si elle est décochée.
- [ ] Ouvrir l'annexe ne déclenche aucun appel à l'assistant : seuls les boutons « Pré-rédiger » le font.

## 6. Questions

Tranchées le 04/12/2026 :

| | Question | Décision |
|---|---|---|
| Q1 | Reports du grand livre | Par compte, avec une ligne « Cumul antérieur » en haut de page (modèle ISACOMPTA) |
| Q2 | FEC en tableur | Oui : XLSX, ODS et CSV en plus du `.txt` |
| Q3 | Logo dans les PDF | Oui |
| Q4 | Autres éditions | Oui : journaux, balance âgée, liste des immobilisations, plus une plaquette par exercice |
| Q5 | Colonnes d'à-nouveaux séparées dans la Balance | Non |
| Q6 | Emprunts et dossier de gestion | Oui, en lots ultérieurs (F7, F8) |
| Q7 | Plaquette figée à la clôture | Oui, archivée comme le FEC (F6.9) |
| Q8 | Annexe en texte libre | Oui : pré-rédigée par l'assistant IA, modifiable, puis validée (F6.10) |
| Q9 | Moment de l'archivage de la plaquette | Juste après la clôture définitive, dans une étape à part (F6.9) |
| Q10 | Déclenchement de l'assistant | Seulement à la demande, par un bouton « Pré-rédiger » (F6.10) |

Aucune question ouverte : le recueil des besoins est terminé.

## 7. Découpage proposé (à confirmer en conception)

1. **Lot A — Balance** (petit, livrable seul) : tri des comptes (F3.1), total et sous-totaux (F3.2 à F3.6).
2. **Lot B — Moteur d'export commun** : gabarit PDF WeasyPrint (F1, avec logo et reports) et XLSX, ODS, CSV
   (F2). D'abord sur la Balance et le Grand livre, puis sur le Bilan, le Compte de résultat, les SIG et les
   Actifs vivants.
3. **Lot C — Édition Export FEC** (F4), avec sa vue tableur.
4. **Lot D — Nouvelles éditions** (F5) : journaux, balance âgée, liste des immobilisations, simulation des
   amortissements, détail des stocks.
5. **Lot E — Plaquette des comptes annuels** (F6) : couverture, sommaire, identification, assemblage des
   éditions des lots B et D, compte de résultat détaillé, archivage à la clôture (F6.9).
6. **Lot F — Annexe pré-rédigée** (F6.10) : sections, pré-rédaction par l'assistant, édition, validation.
7. **Lots ultérieurs** : registre des emprunts et échéancier (F7), dossier de gestion agricole (F8, avec un
   recueil de besoins à part).
