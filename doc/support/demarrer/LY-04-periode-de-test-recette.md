---
id: LY-04
titre: Période de test sur la recette Ekylibre et jeu d'exemple
produit: lyvre
mots_cles: [recette, test, essai, période d'essai, environnement de test, jeu d'exemple, données d'exemple, GAEC JOULIN, repartir à vide, effacer l'exemple, import impossible, mode exemple, production, transfert]
statut: brouillon
verifie_le: 2026-12-11
structures: [agri]
---

## Résumé

La **recette** est l'environnement de test de la plateforme Ekylibre : un bandeau **Recette** en haut de chaque page le rappelle, et vos données y restent séparées de la production. Votre instance peut contenir un **jeu d'exemple** (GAEC JOULIN) pour découvrir Lyvre ; tant qu'il est là, les imports sont fermés. L'administrateur de l'instance clique sur **Repartir à vide pour mes données** pour effacer l'exemple et saisir ses propres données.

## Le bandeau « Recette »

Il indique : « environnement de test d'Ekylibre. Vos données y restent séparées de la production ; les e-mails partent de noreply@ekylibre-dev.com ». Il peut contenir le lien **Aide de la recette** (voir LY-05).

Un compte ou une connexion de la recette ne vaut pas en production, et inversement.

## Les trois états d'une instance de la plateforme

| État | Ce que vous voyez | Comment on en sort |
|---|---|---|
| Vide | Une instance neuve, rien de saisi. | Dès votre première saisie réussie, l'instance passe en « vos données ». |
| Jeu d'exemple | Bandeau **Jeu d'exemple** : les données du GAEC JOULIN. | **Repartir à vide pour mes données**. |
| Vos données | Pas de bandeau d'exemple. | État définitif : la plateforme ne recharge plus d'exemple par-dessus vos données. |

Le jeu d'exemple est chargé par la plateforme Ekylibre, pas depuis Lyvre.

## Avec le jeu d'exemple

- Vous pouvez parcourir les écrans et essayer la saisie.
- Les **imports** sont refusés (FEC, tableur, sauvegarde Ekylibre, relevés OFX, etc.) avec le message : « Instance en mode exemple : import impossible. Choisissez « Repartir à vide pour mes données » pour importer vos propres données. »
- Exemple et données réelles ne se mélangent jamais.

## Repartir à vide pour vos données

1. Connectez-vous avec le compte **administrateur** de l'instance (le bouton n'apparaît pas pour les autres rôles).
2. Dans le bandeau **Jeu d'exemple**, cliquez sur **Repartir à vide pour mes données**.
3. Confirmez : « Effacer le jeu d'exemple et repartir d'une instance vide pour vos données ? »

Résultat : la base est remplacée par une base neuve (même plan comptable), les pièces jointes de l'exemple sont effacées, et l'instance passe en « vos données ». Le nom de l'instance, ses membres et leurs accès sont conservés. **C'est irréversible** : le jeu d'exemple ne revient pas.

Vous pouvez ensuite saisir ou reprendre votre historique (voir LY-06).

## Fin du test et passage en production

La durée du test, les e-mails de rappel et la décision de passer en production relèvent de la plateforme Ekylibre, pas de Lyvre. Pour toute question sur ces points, écrivez au support (voir LY-05).

Côté Lyvre, une instance peut être transférée d'un environnement à l'autre : la plateforme exporte la base et les pièces jointes, puis les importe dans une nouvelle instance, qui garde son titulaire. Ce transfert est déclenché par la plateforme ; il n'y a pas de bouton dans Lyvre.

Si l'abonnement est suspendu, l'instance devient inaccessible à ses membres, mais rien n'est effacé tant qu'elle n'est pas supprimée par la plateforme.

## Problèmes fréquents

- **Je ne vois pas le bouton « Repartir à vide »** : seul l'administrateur de l'instance le voit.
- **Un import est refusé** : l'instance contient encore le jeu d'exemple ; repartez à vide d'abord.
