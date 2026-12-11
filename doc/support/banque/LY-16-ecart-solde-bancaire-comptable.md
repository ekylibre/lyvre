---
id: LY-16
titre: Trouver un écart entre solde bancaire et solde comptable
produit: lyvre
mots_cles: [écart, solde, solde bancaire, solde comptable, différence, ne correspond pas, faux, 512, solde d'ouverture, rapprochement, transactions manquantes, doublon, contrôle banque]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/bank-accounts/, /reconciliation/]
---

## Résumé

Dans **Banque › Comptes et caisses**, deux colonnes peuvent différer : le **Solde bancaire** (solde d'ouverture + transactions importées) et le **Solde comptable** (écritures passées sur le compte 512…). Un écart vient presque toujours de l'une de ces causes : solde d'ouverture manquant ou faux, transactions non importées, transactions pas encore rapprochées, ou écritures au 512 sans transaction (doublon, chèque pas encore débité). Vérifiez-les dans l'ordre ci-dessous.

## Ce que montre chaque colonne

- **Solde bancaire** : solde d'ouverture saisi, plus les transactions importées (OFX ou Qonto) depuis sa date, hors transactions annulées par la banque. L'infobulle indique la date du solde.
- **Solde comptable** : somme des écritures passées sur le compte comptable du compte bancaire, à la même date. Les à-nouveaux de reprise (ceux du premier exercice tenu dans Lyvre) sont compris ; ceux des exercices suivants, qui reprennent un solde déjà compté, ne le sont pas. L'infobulle indique la date du solde.

Les deux soldes portent sur la **même date** : la fin de l'exercice affiché, au plus aujourd'hui.

## Étapes de contrôle

### 1. Le solde d'ouverture

Si la colonne affiche **Solde d'ouverture à saisir**, le solde bancaire n'est que la somme des transactions de l'exercice. Saisissez-le (voir LY-10). S'il existe, cliquez sur le montant pour vérifier la date et le montant : c'est le solde du relevé **au début** de la journée choisie.

### 2. Le solde bancaire contre votre vraie banque

Comparez le **Solde bancaire** de Lyvre avec celui de votre relevé, à la date indiquée dans l'infobulle.

- S'ils diffèrent, des transactions manquent. Importez les mois absents (voir LY-11) ou lancez **Synchroniser Qonto** (voir LY-12).
- Pour chercher le mois en cause, ouvrez le compte (clic sur son nom) et filtrez la liste des transactions par mois.

### 3. Les transactions pas encore rapprochées

La colonne **À rapprocher** compte les transactions sans écriture liée. Chacune pèse dans le solde bancaire mais, souvent, pas encore dans le solde comptable. Cliquez sur le nombre pour ouvrir **Banque › Rapprochement** et traitez-les (voir LY-13).

### 4. Les écritures au 512 sans transaction

Si tout est rapproché et que l'écart reste, des écritures sur le compte 512 ne correspondent à aucune transaction :

1. Ouvrez **Compta › Éditions comptables**, puis **Grand livre**, et choisissez le compte 512 concerné.
2. Ouvrez les écritures suspectes : celles sans badge **Rapprochée** ne sont liées à aucune transaction.
3. Causes courantes : écriture saisie deux fois (à la main et par une règle ou une facture), montant mal saisi, écriture sur le mauvais compte bancaire, chèque émis pas encore débité par la banque.

### 5. Les transactions annulées par la banque

Sur la page du compte, un bandeau rouge signale les transactions annulées par la banque mais encore rapprochées. Elles ne comptent plus dans le solde bancaire, mais leur écriture reste dans le solde comptable. Pour chacune, cliquez sur **Défaire le rapprochement** dans le bandeau, puis corrigez, supprimez ou contrepassez l'écriture liée (voir LY-13, « Défaire un rapprochement »).

## À savoir

- Les deux colonnes sont arrêtées à la même date : la fin de l'exercice affiché, au plus aujourd'hui. Comparez-les avec votre relevé à cette date (infobulle).
- Le solde de départ du compte 512 peut venir des à-nouveaux de reprise (soldes d'ouverture saisis au premier exercice) ou de l'écriture d'apport initial (voir LY-10). Les deux ne coexistent pas : l'écriture d'apport n'est pas proposée quand des à-nouveaux existent.
- Une caisse n'a pas de solde bancaire : seul son solde comptable s'affiche.

## Voir aussi

- LY-10 Ajouter un compte bancaire ou une caisse
- LY-11 Importer un relevé OFX
- LY-13 Rapprocher les opérations bancaires
