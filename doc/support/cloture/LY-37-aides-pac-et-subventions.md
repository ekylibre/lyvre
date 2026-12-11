---
id: LY-37
titre: Suivre les aides PAC et les subventions
produit: lyvre
mots_cles: [aides, PAC, subvention, aides PAC, DPB, écorégime, ASP, FranceAgriMer, Région, Telepac, campagne, dossier d'aide, montant notifié, versement, reste à percevoir, virement, rapprochement, subvention d'investissement]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/aids/]
structures: [agri]
---

## Résumé

Les aides se suivent dans **Compta › Fiscal et social › Aides et subventions**, un dossier par aide et par campagne. Chaque dossier porte le montant demandé, le montant notifié, les versements et le reste à percevoir. Les virements reçus se rattachent aux dossiers depuis la banque : les versements restent comptabilisés par la banque.

## Créer les dossiers d'une campagne

1. Choisissez la campagne en haut de la page.
2. **Nouvelle campagne PAC** : Lyvre propose des dossiers d'après le profil de l'exploitation (**Configuration › Structure**, onglet **Activités et démarches**). Cochez ceux qui vous concernent, puis **Créer les dossiers**.
3. Pour une autre aide : **Nouveau dossier**. Choisissez le **Dispositif**, la **Campagne**, le **Compte** et, si vous le connaissez, le **Montant demandé**. Puis **Créer le dossier**.

## Tenir un dossier à jour

Cliquez sur un dossier pour ouvrir sa fiche :

- **Demandé**, **Notifié** et **Notifié le** : saisissez le montant notifié dès que vous recevez la décision.
- **Statut** : Demandée, Attribuée, Soldée ou Refusée.
- Selon le dispositif : **Part d'investissement** (aide mixte), **Décision d'attribution**, **Date limite de la demande de paiement**, **Demande de paiement faite le**, **Fin d'engagement**.
- **Enregistrer**.

En haut de la page, trois totaux pour la campagne : **Acquis (notifié, sinon demandé)**, **Versé** et **Reste à percevoir**.

## Rattacher un virement reçu

1. Ouvrez **Banque › Comptes et caisses**, puis les transactions du compte.
2. Sur le virement de l'organisme payeur, choisissez l'action **Rattacher à une aide**.
3. Cochez le ou les dossiers, indiquez le montant pour chacun et le type de versement (avance, solde…).
4. Si le virement n'est pas encore comptabilisé, la case **Comptabiliser le virement sur les comptes des dossiers** passe l'écriture.
5. **Rattacher**.

Un virement déjà comptabilisé n'est jamais réécrit. Un versement peut aussi s'ajouter à la main dans la fiche (**Versé le**, **Montant**, **Type**, puis **Ajouter**).

## Après une reprise d'historique

Le bloc **Aides comptabilisées sans dossier** liste les écritures d'aides qu'aucun versement ne couvre. Choisissez-les, puis créez le dossier ou rattachez-les à un dossier existant. Aucune écriture n'est passée : le dossier pointe l'écriture existante. Une écriture globale (plusieurs aides en un virement) se ventile : on en rattache une part, le reste demeure.

## Contrôle avec les montants publiés

Si le bloc **Montants publiés par l'ASP** apparaît, il compare les aides publiées pour le SIREN de l'exploitation aux versements rattachés et aux comptes de subventions de l'année. **Relire dans Lexicon** met la lecture à jour. C'est une information : l'année publiée est une année de paiement, pas une campagne.

## À la clôture

Dans l'assistant de clôture (voir LY-30), étape **Écritures d'inventaire** :

- **Aides et subventions à la clôture** : Lyvre propose, dossier par dossier, les aides acquises et pas encore versées, et les aides versées d'avance. On peut modifier un montant ou écarter une proposition, avec un motif.
- **Reprise des subventions d'investissement** : la reprise au rythme de l'amortissement des biens financés.

L'étape **Contrôles** signale aussi les virements reçus d'un payeur d'aides (ASP, FranceAgriMer, Région…) qui ne sont rattachés à aucun dossier.

## Problèmes fréquents

- **« Aucun dossier ouvert avec un reste à percevoir »** au rattachement : créez d'abord le dossier dans **Aides et subventions**.
- **L'action Rattacher à une aide n'apparaît pas** : le virement est déjà entièrement ventilé, ou Lyvre n'a pas reconnu l'organisme payeur dans son libellé. Ajoutez alors le versement à la main dans la fiche du dossier.
- **Le traitement comptable d'une aide** (exploitation ou investissement, rattachement à l'exercice) se valide avec l'expert-comptable.
