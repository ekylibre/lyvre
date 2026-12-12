---
id: LY-03
titre: Donner accès à une structure et choisir le rôle
produit: lyvre
mots_cles: [inviter, ajouter un utilisateur, donner un accès, collaborateur, rôle, droits, administrateur, trésorier, expert-comptable, comptable, lecture seule, livreur, retirer un accès, compte Ekylibre, mot de passe initial]
statut: publie
verifie_le: 2026-12-12
ecrans: [/configuration/access/]
---

## Résumé

L'administrateur de la structure donne un accès dans **Configuration › Accès**, bouton **Donner un accès**. Il saisit l'e-mail de la personne et choisit son rôle : **Administrateur**, **Trésorier**, **Expert-comptable** (lecture seule) ou **Livreur** (si le module Livraisons est activé). Lyvre n'envoie pas d'invitation par e-mail : c'est à vous de prévenir la personne.

## Les rôles

| Rôle | Ce qu'il permet |
|---|---|
| **Administrateur** | Tout, dont les accès, les intégrations et la clôture définitive. |
| **Trésorier** | Saisie, rapprochement, imports, clôture provisoire. |
| **Expert-comptable** | Consulte toute la comptabilité et exporte le FEC, sans rien modifier. Un badge **Lecture seule** s'affiche en haut de l'écran. |
| **Livreur** | Commandes et bons de livraison seulement : ni facturation, ni comptabilité. Proposé uniquement si le module Livraisons est activé. |

Le menu **Configuration** et certains imports (**Reprise d'historique**, **Sauvegarde Ekylibre**) sont réservés à l'administrateur.

## Donner un accès

1. Ouvrez **Configuration › Accès**.
2. Cliquez sur **Donner un accès**.
3. Saisissez l'**Email** de la personne.
4. Si elle n'a pas encore de compte Lyvre, remplissez aussi **Nom (nouveau compte)** et, sur une installation autonome, **Mot de passe initial (nouveau compte)** (8 caractères au moins).
5. Choisissez le **Rôle**, puis **Donner l'accès**.

Si la personne a déjà un compte Lyvre, l'accès est ajouté à son compte : elle verra la structure dans **Changer d'instance**.

### Sur la plateforme Ekylibre

Pas de mot de passe à saisir ni à transmettre : l'écran l'explique sous le champ **Email**. Pour donner un accès, connectez-vous vous-même avec votre compte Ekylibre.

Ekylibre ouvre Lyvre à la personne et lui écrit :

- si elle n'a pas encore de compte Ekylibre, il est créé à cette adresse et elle reçoit un e-mail pour vérifier son adresse et choisir son mot de passe (lien valable 7 jours) ; Lyvre affiche « Invitation envoyée » ;
- si elle a déjà un compte Ekylibre, elle reçoit un e-mail qui l'avertit de son nouvel accès ; Lyvre affiche « Accès donné ».

Elle se connecte ensuite avec **Se connecter avec mon compte Ekylibre** (voir LY-01), avec la **même adresse e-mail** que celle saisie dans **Donner un accès**. À sa première connexion, Lyvre relie son compte Ekylibre à l'accès préparé, avec le rôle choisi. Avec une autre adresse, elle n'aura pas accès à la structure : retirez l'accès et donnez-le à la bonne adresse.

Retirer l'accès dans Lyvre coupe aussi, côté Ekylibre, l'accès de la personne à Lyvre pour cette structure.

### Sur une installation autonome

Si un compte est créé, transmettez-lui vous-même le mot de passe initial ; elle devra le changer à sa première connexion.

## Changer un rôle ou retirer un accès

- **Changer le rôle** : choisissez un autre rôle dans la colonne **Rôle** de la liste ; le changement est immédiat.
- **Retirer l'accès** : bouton **Retirer** sur la ligne, puis confirmez. Le compte de la personne est conservé ; elle n'accède plus à cette structure.

## À savoir

- La page **Accès** est réservée à l'administrateur de la structure.
- Une structure garde toujours au moins un administrateur : Lyvre refuse de retirer ou de rétrograder le dernier (« L'instance doit garder au moins un administrateur. »).
- Les administrateurs du logiciel Lyvre apparaissent dans la liste avec la mention « toutes les instances » ; ils ne se modifient pas ici.
- Le rôle vaut pour une seule structure. Une même personne peut être trésorier dans une structure et expert-comptable dans une autre.

## Problèmes fréquents

| Message | Que faire |
|---|---|
| « Aucun compte avec cet email : saisissez un mot de passe initial (8 caractères au moins) pour le créer. » | Installation autonome : la personne n'a pas de compte, ajoutez un mot de passe initial. |
| La personne invitée ne voit pas la structure (plateforme Ekylibre) | Vérifiez qu'elle se connecte par son compte Ekylibre avec l'adresse e-mail de l'invitation. Sans e-mail d'Ekylibre, regardez ses indésirables. |
| « Pour donner un accès, connectez-vous avec votre compte Ekylibre. » | Déconnectez-vous, puis entrez avec **Se connecter avec mon compte Ekylibre**. |
| « Ekylibre ne répond pas : l'accès n'a pas été donné, réessayez dans quelques minutes. » | Rien n'a été créé : recommencez un peu plus tard. Si cela dure, écrivez au support. |
| « Lyvre n'est pas ouvert pour cette structure dans l'abonnement Ekylibre. » ou « … est suspendu … » | L'abonnement ou la période de test ne permet pas d'ajouter d'accès : écrivez au support. |
| « … a déjà accès à cette instance. » | Changez plutôt son rôle dans la liste. |
| « Administrateur global : il a déjà accès à toutes les instances. » | Rien à faire : cette personne a déjà accès. |
| « Compte désactivé » à la connexion de la personne | Son compte Lyvre est désactivé : seul un administrateur du logiciel peut le réactiver. |
