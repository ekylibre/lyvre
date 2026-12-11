---
id: LY-14
titre: Catégoriser automatiquement les transactions avec des règles
produit: lyvre
mots_cles: [règle, règles de catégorisation, catégoriser, catégorie, automatique, libellé contient, appliquer les règles, proposer depuis un mois, tiers par défaut, fournisseurs divers, clients divers]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/rules/, /reconciliation/, /imports/ofx]
---

## Résumé

Une règle reconnaît une transaction bancaire (par son libellé, son montant ou son type) et lui donne un tiers, une catégorie et, si vous indiquez un compte, l'écriture comptable correspondante, rapprochée d'office. Les règles se gèrent dans **Tiers › Règles de catégorisation**. Lyvre peut aussi vous **proposer** des règles à partir des transactions d'un mois déjà traité.

## Créer une règle

1. Ouvrez **Tiers › Règles de catégorisation**, cliquez sur **Créer une règle**.
2. Donnez un **Nom**.
3. **Conditions** (au moins une) :
   - **Le libellé contient** : sans tenir compte des majuscules ;
   - **Le libellé correspond à l'expression** : pour les utilisateurs avancés (un testeur est proposé) ;
   - **Montant minimum**, **Montant maximum** ;
   - **Type d'opération** (DEBIT, CREDIT…).
4. **Effets** :
   - **Tiers** (créé s'il n'existe pas) et **Type de tiers** ;
   - **Catégorie** : étiquette libre posée sur la transaction ;
   - **Compte de l'écriture** : un compte 6… (charge) ou 7… (produit). Sans compte, aucune écriture n'est passée. En comptabilité simplifiée, ce champ devient **Catégorie de l'opération** ;
   - au besoin **Projet** et **Affectation analytique**.
5. Laissez **Règle active** coché, puis **Créer la règle**.

Les règles sont évaluées dans l'ordre de la liste : **la première qui correspond s'applique**. Changez l'ordre avec les flèches **Monter** / **Descendre**.

## Se faire proposer des règles

1. Cliquez sur **Proposer depuis un mois**, choisissez le **Mois**.
2. Lyvre part des transactions du mois réglées par une facture ou rapprochées d'une écriture saisie, et propose une règle par libellé : « le libellé contient … » → tiers et compte.
3. Statuts : **À créer**, **À recréer** (le tiers ou le compte a changé), **Déjà en place**, **Ambigu**, **Motif trop court**.
4. Cochez les propositions voulues, puis **Créer ou recréer N règles**.

Les règles créées ne sont pas appliquées tout de suite.

## Appliquer les règles

- **Tiers › Règles de catégorisation**, bouton **Appliquer les règles** : traite les transactions sans catégorie ou sans tiers. Cochez **Réappliquer aux transactions déjà catégorisées** pour repasser sur toutes.
- **Banque › Rapprochement** : bouton **Appliquer les règles** ou touche `R`, sur la sélection ou la transaction active. Annulable 10 secondes avec `Ctrl+Z`.
- **Qonto** et **OFX** : les règles s'appliquent seules aux nouvelles transactions, après chaque synchronisation Qonto et après chaque import de fichier OFX (voir LY-11).

## Ce que la règle enregistre (partie double)

La règle ne passe pas la charge directement contre la banque. Elle passe une **pièce** (charge contre tiers, ou tiers contre produit) et un **règlement** tiers / banque, rapproché de la transaction. Le tiers est celui de la règle ; à défaut, **401000 Fournisseurs divers** ou **411000 Clients divers**.

- Quand la vraie facture arrive et qu'elle est liée à la transaction, elle remplace ces écritures.
- Sans facture, dans la liste des transactions du compte, l'action **Attribuer le tiers** (ou **Changer le tiers**) repasse les écritures sur le bon tiers.

En comptabilité simplifiée, la règle passe une seule écriture banque / charge ou produit.

## Problèmes fréquents

- **« Compte … (charge) incompatible avec un encaissement — règle non appliquée. »** (ou l'inverse) : un compte 6 ne s'applique pas à un crédit, un compte 7 pas à un débit. Ajoutez une condition de type ou de montant.
- **« Compte … introuvable dans le plan comptable. »** : créez le compte ou corrigez la règle.
- **Une transaction n'est pas prise** : une règle placée avant correspond déjà, ou la transaction paie une facture (elle se règle alors par la facture), ou elle a été annulée par la banque.

## Voir aussi

- LY-11 Importer un relevé OFX
- LY-13 Rapprocher les opérations bancaires
- LY-12 Connecter Qonto
