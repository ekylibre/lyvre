---
id: LY-24
titre: Bons de livraison et commandes clients
produit: lyvre
mots_cles: [bon de livraison, BL, livraison, livrer, à facturer, facturer les livraisons, facture récapitulative, facture du mois, commande client, accusé de commande, à livrer, reste à livrer, commande permanente, commande récurrente, livraison hebdomadaire, livreur, rôle livreur, activer les livraisons]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/delivery-notes/, /customer-orders/, /customer-orders/recurring]
---

## Résumé

Le module Livraisons ajoute le menu **Ventes › Livraisons** : bons de livraison, livraisons **À facturer**, **Commandes clients**, **À livrer** et **Commandes permanentes**. Un bon validé reçoit son numéro et son PDF ; il ne passe aucune écriture. On facture ensuite un ou plusieurs bons d'un même client et d'un même mois. Le rôle **Livreur** donne accès aux commandes et aux bons, sans facturation ni comptabilité.

## Activer le module

L'administrateur coche **Bons de livraison** dans **Configuration › Structure** (cadre Livraisons), puis enregistre.

## Faire un bon de livraison

1. **Ventes › Livraisons › Bons de livraison**, puis **Nouveau bon**.
2. Choisissez le **Client**. **Reprendre le dernier bon** recopie les lignes de son dernier bon.
3. Renseignez la **Date de livraison**, le mode de **Livraison** (par nos soins ou par un transporteur), la **Référence du client** si besoin.
4. Lignes : produit du catalogue ou désignation libre, quantité, unité. Le prix est **facultatif** : à défaut, celui du catalogue est repris à la facturation.
5. **Enregistrer et valider** (ou **Enregistrer le brouillon**).

Validé, le bon est numéroté `BL-AAAA-NNNN` et a un PDF avec un cadre de signature à la réception. Il ne se modifie plus :

- **Corriger** l'annule (avec un motif) et ouvre une copie à valider ;
- **Annuler le bon** (avec un motif), s'il n'est pas facturé.

**Envoyer** transmet le bon validé au client par e-mail, PDF joint.

## Facturer les livraisons

Une facture récapitulative ne porte que sur les bons **d'un même client et d'un même mois civil**.

- Depuis la liste : cochez les bons, puis **Les facturer**.
- Depuis la fiche d'un bon : **Facturer**.
- Depuis **À facturer** : choisissez le **Mois**, puis **Facturer le mois** ; Lyvre prépare une facture brouillon par client.

On obtient une facture **brouillon** ordinaire : relisez-la, puis émettez-la (voir LY-23). Une ligne sans prix bloque l'émission tant que le prix n'est pas saisi. Supprimer le brouillon remet ses bons « à facturer ».

**À facturer** liste les bons livrés non facturés, par client ; ceux de plus de 30 jours sont signalés.

## Commandes clients

Une commande est facultative : un bon peut toujours se faire sans commande.

1. **Ventes › Livraisons › Commandes clients**, puis **Nouvelle commande** (ou **Transformer en commande** depuis un devis émis).
2. Client, date, **Livraison souhaitée**, lignes et prix.
3. **Confirmer** : numéro `C-AAAA-NNNN` et accusé de commande en PDF, à **Envoyer**.
4. **Préparer la livraison** crée un bon brouillon avec le **reste à livrer** ; ajustez ce qui part réellement, puis validez.

Plusieurs bons par commande sont possibles : la commande passe « Livrée en partie », puis « Livrée ». **Solder** abandonne le reliquat (motif). On ne facture pas la commande, mais ses bons.

**À livrer** montre les commandes par date souhaitée (retards signalés) et le commandé non livré par produit et par semaine.

## Commandes permanentes

Pour la même commande à chaque livraison (un magasin chaque mardi, par exemple).

1. **Ventes › Livraisons › Commandes permanentes**, puis **Nouvelle commande permanente**.
2. Client, lignes, périodicité (hebdomadaire, toutes les deux semaines ou mensuelle), jour de livraison, début et fin.
3. Chaque livraison est préparée en commande brouillon une semaine avant, jamais deux fois. Dans **À confirmer**, ajustez les quantités, puis **Confirmer** en lot.

## Rôle Livreur

L'administrateur l'attribue dans **Configuration › Accès** ; il n'est proposé que si le module est activé. Le livreur voit **Bons de livraison**, **Commandes clients** et **À livrer** : il saisit, prépare, valide et envoie, sans facturation ni comptabilité.

## Problèmes fréquents

| Situation | Que faire |
|---|---|
| Menu Livraisons absent | Le module n'est pas activé (Configuration › Structure). |
| Facture impossible pour des bons de plusieurs mois | Lyvre propose une facture par mois : c'est la règle de la facture récapitulative. |
| Bon validé avec une erreur | **Corriger** (ou **Annuler le bon** s'il n'est pas facturé). |
| Facture brouillon qui ne s'émet pas | Une ligne est sans prix : saisissez-le sur la facture. |
