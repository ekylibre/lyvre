# Factures d'achat

Les factures fournisseurs reçues dans **Qonto** (facture électronique, transfert par e-mail, dépôt)
arrivent dans l'application, y sont **comptabilisées en engagement** et **réglées** à partir des
paiements Qonto. Qonto reste maître de ces factures : l'application ne les modifie jamais côté Qonto.
Les autres factures se **saisissent** dans l'application à partir de leur fichier (voir
[Saisir une facture](#saisir-une-facture)).

Menu **Factures d'achat** (`/purchases/`). Pour les factures Qonto : intégration Qonto activée et
configurée (Configuration › Intégrations › Qonto) et compte Qonto rattaché à un compte bancaire pour
les règlements (voir [Imports › Synchronisation Qonto](imports.md#synchronisation-qonto)). Sans
Qonto, l'écran ne montre que les factures saisies, sans élément Qonto (voir [Intégrations](integrations.md)).

## Mise en place

1. **Exercice et TVA** — Compta › Paramètres comptables › Exercices : cochez **Soumis à la TVA** si l'organisation récupère la
   TVA sur l'exercice. Soumis : HT en charge, TVA en `44566` (à défaut `4456`). Non soumis (défaut) :
   charge TTC. Le changement ne vaut que pour les comptabilisations suivantes.
2. **Catalogue** — Compta › Catalogue : un produit ou service porte son compte de charge (6…), de
   produit (7…) et son taux de TVA par défaut (ex. « Électricité », 6061, 20 %). Un produit utilisé
   ne se supprime pas : archivez-le. « Achats divers » (6068 en association, 628 en SCI) est créé
   automatiquement et sert à défaut.
3. **Fournisseurs** — Tiers › Entités : sur la fiche, choisissez le **produit par défaut** ; il est
   repris sur les lignes de chaque nouvelle facture. Sans produit par défaut, le premier produit
   précis (autre qu'« Achats divers ») choisi sur une de ses factures le devient. L'identifiant Qonto, le n° de TVA, le SIRET,
   le SIREN (tiré du SIRET ou d'un n° de TVA français), l'IBAN puis le nom servent, dans cet ordre, à
   reconnaître le fournisseur d'une facture. À la saisie, « Chercher dans Sirene » trouve le
   fournisseur : un tiers connu est repris tel quel, un nouveau est créé avec sa fiche Sirene à
   l'enregistrement de la facture (voir [sirene.md](sirene.md)).
4. **Date de début** (administrateur) — sur la page Factures d'achat, avant la première
   synchronisation ; défaut : début de l'exercice ouvert. La reculer plus tard relit tout depuis
   cette date, sans doublon.

## Au quotidien

**Synchroniser les factures Qonto** : la synchronisation tourne en arrière-plan ; le résumé indique
les factures nouvelles, mises à jour, comptabilisées, les règlements passés, les factures masquées
et celles à compléter.

| État | Signification |
|------|---------------|
| **À compléter** | Il manque quelque chose : fournisseur à rattacher, taux de TVA à confirmer (exercice soumis), ligne sans compte, total des lignes ≠ TTC, exercice absent ou clôturé… (motifs en infobulle et sur la fiche) |
| **Prête** | Complète : comptabilisée automatiquement (bouton de rattrapage « Comptabiliser les factures prêtes ») |
| **Comptabilisée** | Écriture d'achat passée au journal AC |
| **Masquée** | Rejetée ou écartée dans Qonto, ou document non financier : jamais comptabilisée (case « Masquées ») |

### Lignes

Qonto ne donne pas de lignes de facture : l'application en crée **une par taux de TVA** (ou une seule
si Qonto n'a pas de ventilation), avec le produit par défaut du fournisseur. Sur la fiche d'une
facture, modifiez le produit (il préremplit compte et taux ; tapez un nom absent du catalogue puis
« + Créer « … » » pour le créer sur place, avec le compte et le taux de la ligne ; un compte de
charge absent du plan, ex. 6061, se crée dans la même fenêtre), le compte, le
libellé, le HT et le taux ;
la TVA laissée vide est calculée. Le total doit égaler le TTC de Qonto. Une fois enregistrées, les
lignes ne sont plus touchées par la synchronisation, et la facture est comptabilisée dès qu'elle est
complète.

### Écriture d'achat (journal AC, à la date de la facture)

| Compte | Débit | Crédit |
|--------|-------|--------|
| compte de chaque ligne (6…) | HT (soumis) ou TTC (non soumis) | |
| 44566 (soumis) | TVA | |
| compte du fournisseur 401NNN | | TTC |

Dans un exercice soumis à la TVA, la TVA est passée **par taux** et **par compte** : 44562 pour une
ligne d'immobilisation (classe 2), 44566 sinon. Chaque ligne de TVA porte un **code de TVA** (`D20`,
`D10`…) et sa base HT, que la déclaration de TVA reprend (lot T2).

**Fournisseur hors de France** (régime TVA « Union européenne » ou « Hors UE » sur sa fiche, proposé
d'après son n° de TVA) : **autoliquidation**. La facture est passée au HT (401 au HT) ; Lyvre ajoute la
TVA due au crédit de **4452** et la même TVA déductible au débit de 44566 (ou 44562), codées `AL_S`
(services) ou `AL_B` (biens achetés dans l'UE, selon la nature du produit). Le régime se change sur la
fiche de la facture tant qu'elle n'est pas comptabilisée ; une facture étrangère qui porte de la TVA
reste « à compléter » jusqu'à ce choix.

Un **avoir** produit l'écriture inverse. Le compte du fournisseur est celui de sa fiche (convention
`401NNN`, ex. `401001`) ; il est créé dans le plan comptable s'il n'existe pas, et un fournisseur sans
code reçoit le numéro suivant libre.

**Annuler la comptabilisation** (fiche de la facture) supprime l'écriture d'achat et reprend les
dernières données de Qonto ; c'est la marche à suivre pour une facture signalée **à revoir** (modifiée
dans Qonto après comptabilisation : l'écriture n'est jamais corrigée d'office).

### Fournisseurs inconnus

Une facture dont le fournisseur n'est reconnu ni par son identifiant Qonto, ni par son n° de TVA,
son SIRET, son IBAN ou son nom est **à compléter**. Le lien « N fournisseur(s) à valider » ouvre
`/purchases/suppliers` : **Créer** le fournisseur (n° de TVA, IBAN et identifiant Qonto repris),
**Rattacher** à un tiers existant (noms ou IBAN proches suggérés) ou **Ignorer**. Le choix vaut pour
toutes ses factures et ses transactions bancaires de même nom ; les factures devenues complètes sont
aussitôt comptabilisées et réglées.

## Saisir une facture

**Nouvelle facture** (page Factures d'achat) : déposez le fichier (PDF, JPEG ou PNG, 10 Mo maximum)
dans la zone de dépôt, ou cliquez-la pour le choisir ; il est lu aussitôt. L'application lit, dans cet ordre, la facture électronique **Factur-X**
jointe au PDF (valeurs exactes), le texte du PDF, ou l'image par **OCR** (scan, photo : quelques
secondes, 3 premières pages). Le formulaire s'ouvre prérempli, la pièce affichée à côté ; les champs
**à vérifier** (lus par OCR, devinés, déduits ou incohérents : HT + TVA ≠ TTC, HT nul, TVA trop
élevée) sont encadrés. Les montants retenus sont ceux qui se recoupent (HT + TVA = TTC), même quand
la facture les présente en colonnes. Un fournisseur déjà connu aide la lecture : ses taux de TVA
habituels et la forme de ses numéros de facture départagent les candidats. Rien n'est
enregistré avant **Enregistrer la facture**. **Saisir sans fichier** ouvre un formulaire vide.

- **Fournisseur** : reconnu par son n° de TVA, son SIRET, son IBAN ou son nom ; sinon « Créer un
  fournisseur » est proposé avec le nom lu (modifiable). Les identifiants lus complètent la fiche.
- **Lignes** : une par taux de TVA, avec le produit par défaut du fournisseur ; modifiables comme sur
  la fiche. Le total des lignes doit égaler le TTC.
- **Remise après le total** (points fidélité d'un ticket de caisse) : déduite du TTC, qui devient le
  montant payé, et portée en ligne négative au compte de rabais obtenus (6098, à défaut 609).
- **Doublon** : même fournisseur et même n° (ou, sans n°, même date et même TTC) → avertissement ;
  cochez « Ce n'est pas un doublon » pour enregistrer quand même.

**Envoyer à Qonto** (instances où l'intégration Qonto est disponible, case décochée par défaut,
fichier obligatoire) : cochée, la pièce est déposée dans Qonto à l'enregistrement. Laissez-la décochée
pour une facture payée par un autre compte. En cas d'échec, la facture reste enregistrée, marquée « envoi en échec » (motif
sur la fiche, badge dans la liste) : **Renvoyer à Qonto** recommence sans risque de doublon (même clé
d'idempotence). Quand Qonto renvoie la facture à la synchronisation, elle n'est pas recréée et **la
saisie l'emporte** : fournisseur, n°, dates, montants et lignes sont gardés ; Qonto complète les champs
vides et met à jour statut, date de paiement et transactions de paiement (règlement comme au lot 2a).
Une pièce envoyée ne se remplace plus.

La facture complète est comptabilisée aussitôt (journal AC). Tant qu'elle ne l'est pas, **Modifier
l'en-tête** (fiche) permet de corriger fournisseur, n°, dates, montants et de remplacer la pièce. La
pièce se consulte et se télécharge depuis la fiche ; elle est rangée dans le dossier de l'instance
(`instance/uploads/<instance>/achats/AAAA/MM/`). Filtre **Origine** de la liste : Qonto ou saisies.

### Depuis le justificatif d'une transaction Qonto

Un paiement Qonto (carte, prélèvement) qui porte un **justificatif** dans Qonto et n'est relié à aucune
facture affiche **« Créer la facture »** dans Banque › Transactions. Lyvre télécharge le justificatif
(API Qonto : transaction → `attachment_ids` → pièce jointe), le lit comme un dépôt (Factur-X, texte,
OCR) et ouvre le formulaire de saisie prérempli ; la transaction fait foi pour le montant payé (un
total lu différent est signalé), la date et le fournisseur (tiers de la transaction, sinon son nom
Qonto) complètent la lecture. À l'enregistrement, la facture est **reliée à cette transaction avant
d'être comptabilisée** : son règlement (401 / banque) porte sur elle, jamais sur un autre débit de
même montant. « Envoyer à Qonto » n'est pas proposé (la pièce y est déjà).

### Supprimer une facture

L'icône **corbeille** de la liste, ou le bouton **Supprimer** de la fiche, supprime la facture après confirmation, avec son écriture d'achat et sa
pièce jointe. La suppression est **refusée**, avec un message, si la facture :

- est **validée dans Qonto** (à payer, programmée, payée, archivée…) ;
- est liée à un **paiement** (transaction Qonto ou règlement hors Qonto : défaites-le d'abord) ;
- est un avoir lié à une facture, ou une facture qu'un avoir désigne ;
- a son écriture dans un **exercice clôturé**.

Une facture venue de Qonto (ou envoyée à Qonto) n'est supprimée que dans l'application : elle reste
dans Qonto et revient à la synchronisation si elle y est modifiée (ou si la date de début de
synchronisation est avancée). Supprimez-la aussi dans Qonto si vous ne voulez plus la voir revenir ; la
confirmation de suppression le rappelle. Une facture saisie mais jamais envoyée n'a pas ce message.

## Règlements

Qonto indique les transactions qui ont payé chaque facture. Quand la transaction est importée dans le
compte bancaire et que la facture est comptabilisée, l'application passe le **règlement** au journal
BQ — débit 401NNN du fournisseur, crédit banque (sens inverse pour un remboursement d'avoir) — et le
**rapproche**, quel que soit l'ordre d'arrivée de la facture et du paiement. Les **règles de
catégorisation ignorent** ces transactions : la charge est dans l'écriture d'achat, pas dans le
paiement.

La fiche de la facture montre chaque paiement : réglé, en attente de comptabilisation, pas encore
importé, annulé par la banque, ou passé par une autre écriture. Dans le compte bancaire, une
transaction liée porte un badge « Facture n° … » et le filtre **Débit sans facture** liste les
paiements sans justificatif comptable.

### Factures payées hors Qonto (relevé OFX)

Une facture **saisie** et comptabilisée attend son paiement : l'application cherche, sur les comptes
bancaires non rattachés à Qonto, un débit du montant TTC entre la date de facture − 5 jours et
l'échéance (à défaut la date) + 60 jours. **Un seul débit possible** (et propre à cette facture) :
le règlement 401 / banque est passé et rapproché automatiquement, à la comptabilisation de la facture
ou à l'import du relevé OFX qui le contient (message après l'import). **Plusieurs** : la fiche les
propose, même fournisseur en premier — **Régler avec cette transaction**. Un règlement hors Qonto se
**défait** depuis la fiche (écriture supprimée, transaction de nouveau à rapprocher). Un débit déjà
passé par une règle peut être choisi : ses écritures de règle sont remplacées (ci-dessous).

**Règlement en plusieurs fois** (acomptes, échéancier) : la fiche propose aussi les débits d'un montant
**inférieur** au restant à régler ; on en coche **un ou plusieurs** (total sélectionné et restant
affichés, un total supérieur au restant est refusé). Chaque débit reçoit son propre règlement 401 /
banque, rapproché ; la fiche affiche « Déjà réglé » et le **restant à régler**, et le lettrage du
fournisseur se complète au dernier règlement. Une ligne arrivée plus tard (hors de la fenêtre de
recherche) se rattache depuis la liste des transactions du compte (**Banque › Comptes et caisses**) → **Rattacher à une facture**. Le lien automatique
ne retient toujours qu'un débit **égal au restant**.

### Transactions déjà passées par une règle

En partie double, une règle de catégorisation passe une dépense par un compte de tiers : une pièce
au journal des achats (charge / **401000 « Fournisseurs divers »**, ou le compte du tiers de la règle)
et un règlement 401000 / banque, lettrés entre eux. Quand la facture arrive et est **comptabilisée**
avec la transaction qui la paie, ces deux écritures sont **remplacées automatiquement** par le
règlement du fournisseur (supprimées en brouillard, contrepassées si validées) : la charge n'est
jamais comptée deux fois.

Sans facture, le vrai tiers peut être attribué depuis **Banque › Transactions** : bouton
**Attribuer** (colonne Tiers) des transactions passées par une règle ; les deux écritures sont
repassées sur le compte du tiers (créé au besoin).

### Règlements à remplacer

Le bandeau rouge de la liste mène à `/purchases/settlements` : transactions liées à une facture
mais encore rapprochées d'une autre écriture (remplacement automatique impossible, par exemple
exercice clôturé). **Remplacer la sélection** retire les écritures de règle et passe les règlements
fournisseur, rapprochés. Un rapprochement saisi à la main n'est jamais remplacé : il est seulement
listé pour vérification.

**Facture payée par un associé** (sociétés avec le module Associés) : bouton **Réglée par un associé**
sur la fiche, ou option **Payée par un associé** à la saisie ; voir [Associés](associes.md#facture-payée-par-un-associé).

**Période couverte** (« Période du / au », facultative) : assurance, abonnement annuel… ; si elle dépasse la
clôture, l'assistant de clôture propose la charge constatée d'avance (voir [Clôturer un exercice](cloture.md)).

## Abonnements

Achats › **Abonnements** : contrats récurrents (internet, téléphone, assurance, banque, énergie,
logiciel…). Un abonnement : fournisseur, désignation, catégorie, montant TTC attendu (**fixe** ou
**estimé**), périodicité (mensuelle, trimestrielle, annuelle), jour d'échéance, compte prélevé,
début, fin, date de **reconduction** (tacite, chaque année) et **préavis** de résiliation, produit du
catalogue.

- À chaque échéance, une **échéance attendue** est créée (une seule fois). Elle se rattache seule à
  la **facture d'achat** du fournisseur la plus proche (même montant, ou ±30 % si le montant est
  estimé) et au **prélèvement** du même montant (même tiers, ou libellé citant le fournisseur).
- États : Attendue, Facture reçue, Payée, **Manquante** (rien 10 jours après l'échéance), Ignorée.
  Une échéance se rattache à la main (facture ou prélèvement proposés) ou s'ignore.
- Suivi : coût **mensuel** et **annuel**, total par catégorie, échéances manquantes, date limite de
  résiliation signalée **45 jours** avant.
- Aucune écriture propre : la facture réelle se comptabilise comme toute facture d'achat. Les frais
  prélevés sans facture continuent de passer par les règles de catégorisation.

## Limites

- **Lecture** : 3 premières pages ; OCR seulement si Tesseract (français) est installé (inclus dans
  l'image Docker, voir [installation](installation.md#prérequis)) ; un logo n'est pas lu (le nom du
  fournisseur vient alors de la mention légale, du bloc d'adresse ou du site web cité) ; un SIRET mal
  lu par l'OCR est écarté ; sur un scan, les petits caractères (mentions légales) sont souvent
  illisibles et une ligne encadrée peut échapper à l'OCR : les montants restent alors à vérifier.
- **Règlement hors Qonto** : en un ou plusieurs débits rapprochés (voir « Règlement en plusieurs
  fois ») ; factures en euros seulement.
- **Pièces** : 10 Mo, PDF / JPEG / PNG ; incluses dans les sauvegardes `.zip` de l'instance
  ([sauvegardes](backups.md)) ; les pièces des factures reçues dans Qonto ne sont pas téléchargées.
