---
id: LY-13
titre: Rapprocher les opérations bancaires
produit: lyvre
mots_cles: [rapprochement, rapprocher, rapprochement bancaire, suggestion, étoile, raccourcis clavier, rapprochement automatique, annuler, défaire, lettrage, facture, encaisser, régler, transaction à rapprocher]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/reconciliation/, /bank-accounts/]
---

## Résumé

Le rapprochement relie chaque transaction bancaire à son écriture comptable. Il se fait dans **Banque › Rapprochement** : à gauche les transactions non rapprochées du compte et du mois choisis, à droite les écritures candidates. La meilleure suggestion porte une étoile ★ ; la touche `Entrée` la valide. Une transaction sans écriture se traite avec `N` (créer l'écriture) ou `R` (appliquer les règles).

## Étapes

1. Ouvrez **Banque › Rapprochement**, choisissez le **Compte bancaire** et le mois.
2. Parcourez les transactions avec `↑` `↓`.
3. Pour chaque transaction :
   - une suggestion ★ : `Entrée` ;
   - plusieurs suggestions : `1` à `9` (ou bouton **Rapprocher** de la ligne) ;
   - aucune suggestion : `N` ouvre **Créer l'écriture**. L'écriture est créée et rapprochée en même temps.

Les candidates sont les écritures sur le compte comptable du compte bancaire, de **même montant et même sens**, non rapprochées, datées à 3 jours près. La ★ désigne la seule candidate de même date.

## Rapprochement en masse

Barre d'actions au-dessus de la liste :

- **Rapprocher les suggestions ★** : pour les transactions sélectionnées qui ont une suggestion unique ; les autres sont ignorées.
- **Appliquer les règles** (`R`) : catégorise la sélection, ou la transaction active (voir LY-14).
- **Rapprocher automatiquement** : seulement les cas sans ambiguïté (une seule candidate, de même date, candidate pour aucune autre transaction). Porte sur la sélection, sinon sur tout le compte.

## Raccourcis clavier

| Touche | Action |
|---|---|
| `↑` `↓` (ou `k` `j`) | Transaction précédente / suivante |
| `Entrée` | Rapprocher avec la suggestion ★ |
| `1` … `9` | Rapprocher avec la suggestion n° |
| `Espace` | Sélectionner / désélectionner |
| `Maj+↑` `Maj+↓` | Étendre la sélection |
| `Ctrl+A` / `Échap` | Tout sélectionner / tout désélectionner |
| `N` | Créer l'écriture de la transaction |
| `R` | Appliquer les règles |
| `Ctrl+Z` | Annuler la dernière action |

Le rappel s'affiche sous l'écran, lien **Raccourcis clavier**.

## Annuler

Après chaque action, un bandeau **Annuler (Ctrl+Z)** reste visible **10 secondes**. Annuler des règles supprime les écritures générées ; la catégorie et le tiers posés restent. Recharger la page fait perdre cette possibilité.

## Défaire un rapprochement plus tard

Passé les 10 secondes du bandeau **Annuler**, le bouton **Défaire le rapprochement** délie la transaction de son écriture. Il se trouve :

- sur la fiche de l'écriture (badge **Rapprochée**), en haut à droite ;
- dans la liste des transactions du compte (**Banque › Comptes et caisses**, clic sur le compte), colonne **Actions** de chaque transaction rapprochée (dans le menu **…** quand une autre action passe devant) ;
- dans le bandeau rouge des transactions annulées par la banque encore rapprochées.

Une confirmation est demandée. L'écriture est **conservée** ; la transaction redevient à rapprocher. Vous pouvez ensuite modifier l'écriture (en brouillard), la supprimer, ou la contrepasser (validée).

Autres façons de défaire le rapprochement, depuis la fiche de l'écriture :

- en brouillard : **Supprimer** l'écriture ; la transaction redevient à rapprocher ;
- validée : **Contrepasser** ; le rapprochement est défait.

Une écriture rapprochée ne peut pas être modifiée directement : défaites d'abord le rapprochement.

## Lettrage avec une facture

Une transaction qui paie une facture se traite depuis la liste des transactions du compte (**Banque › Comptes et caisses**, clic sur le compte), colonne **Actions** :

- **Encaisser** suivi du numéro de facture : une facture de vente ouverte dont le restant dû égale le montant est proposée ;
- **Rattacher à une facture** : débit → facture d'achat comptabilisée ; crédit → facture de vente. Le restant de la facture doit être au moins égal au montant. Une facture peut se régler en plusieurs lignes.

L'écriture de règlement est passée, rapprochée, et lettrée avec la facture. Depuis une facture d'achat, le bouton **Régler avec cette transaction** fait de même.

## Problèmes fréquents

- **« Aucune écriture correspondante »** : rien au même montant à 3 jours près. Vérifiez le montant et la date de l'écriture, ou créez-la avec `N`.
- **« Plusieurs suggestions équivalentes »** : choisissez avec `1` à `9`.
- **Rapprochement refusé** : transaction ou écriture déjà rapprochée, écriture sur un autre compte, montants différents, ou transaction annulée par la banque.

## À savoir

- Ce menu n'existe qu'en comptabilité en partie double. Il n'apparaît pas en comptabilité simplifiée (recettes et dépenses).
- Le profil expert-comptable (lecture seule) ne peut ni rapprocher ni défaire un rapprochement.

## Voir aussi

- LY-11 Importer un relevé OFX
- LY-14 Règles de catégorisation
- LY-16 Écart entre solde bancaire et solde comptable
