---
id: LY-11
titre: Importer un relevé bancaire OFX
produit: lyvre
mots_cles: [OFX, QFX, relevé, import, importer, fichier bancaire, transactions, doublons, fichier illisible, export banque, télécharger opérations]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/imports/ofx]
---

## Résumé

Pour faire entrer les opérations de votre banque dans Lyvre, exportez un fichier **OFX** (extension `.ofx` ou `.qfx`) depuis votre espace bancaire en ligne, puis déposez-le dans **Imports/Exports › Fichier OFX**. Les opérations déjà importées sont reconnues et ignorées : vous pouvez réimporter un fichier sans créer de doublons. L'import ne crée aucune écriture : les transactions attendent ensuite le rapprochement.

## Où trouver le fichier OFX dans sa banque

Dans l'espace en ligne de votre banque, cherchez l'export (ou le téléchargement) des opérations du compte et choisissez le format **OFX**. Choisissez la période voulue. Lyvre lit les deux variantes du format : OFX 1.x et OFX 2.x.

Un export CSV, Excel ou PDF ne convient pas : seul l'OFX (ou QFX) est accepté.

## Étapes

1. Ouvrez **Imports/Exports › Fichier OFX**. Raccourci : bouton **Importer un OFX** sur la ligne du compte, dans **Banque › Comptes et caisses**.
2. Choisissez le **Compte bancaire**.
3. Déposez le fichier dans la zone prévue, ou cliquez dessus pour le choisir.
4. Lisez le résultat : « N transaction(s) importée(s), N doublon(s) ignoré(s) ».
5. Suivez le lien **Rapprocher les transactions** (voir LY-13).

## Ce qui se passe après l'import

- Une **facture d'achat** saisie et comptabilisée, pas encore réglée, est réglée automatiquement si un seul débit de son montant TTC est trouvé entre la date de facture moins 5 jours et l'échéance plus 60 jours.
- Une **facture de vente** dont le restant dû égale un seul crédit est encaissée automatiquement.
- Les **règles de catégorisation** ne sont pas lancées par l'import OFX : appliquez-les depuis le rapprochement (touche `R`) ou **Tiers › Règles de catégorisation** (voir LY-14).

## Doublons

Chaque opération d'un fichier OFX porte un identifiant unique donné par la banque. Lyvre ignore toute opération dont l'identifiant existe déjà **sur le même compte bancaire**. Réimporter un mois, ou un fichier qui chevauche le précédent, est donc sans risque.

Attention : le contrôle se fait compte par compte. Un fichier importé sur le mauvais compte y crée de nouvelles transactions.

## Problèmes fréquents

| Message | Cause et solution |
|---|---|
| « Choisissez d'abord le compte bancaire. » | Sélectionnez le compte avant de déposer le fichier. |
| « Fichier refusé : .ofx ou .qfx attendu. » | Le fichier n'est pas un OFX (CSV, PDF…). Refaites l'export au format OFX. |
| « Fichier OFX illisible : … » | Le contenu n'a pas pu être lu. Refaites l'export depuis la banque, sans ouvrir ni modifier le fichier avant l'import. |
| Erreurs listées sous le résultat (« FITID … ») | Certaines lignes n'ont pas pu être lues ; les autres sont importées. |
| « Une caisse n'a pas de relevé… » | Une caisse ne reçoit pas d'OFX : saisissez ses mouvements (voir LY-10). |
| Le compte choisi est synchronisé avec Qonto | Un avertissement s'affiche : n'importez pas d'OFX sur ce compte, vous créeriez des doublons. Utilisez la synchronisation Qonto (voir LY-12). |

## À savoir

- Le profil expert-comptable (lecture seule) ne peut pas importer.
- Le solde bancaire affiché dans **Banque › Comptes et caisses** dépend des transactions importées : un mois non importé crée un écart (voir LY-16).

## Voir aussi

- LY-10 Ajouter un compte bancaire ou une caisse
- LY-13 Rapprocher les opérations bancaires
