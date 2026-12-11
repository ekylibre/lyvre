---
id: LY-01
titre: Se connecter à Lyvre
produit: lyvre
mots_cles: [connexion, se connecter, identifiant, mot de passe, mot de passe oublié, compte Ekylibre, login, accès refusé, compte désactivé, réinitialiser]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/login, /password/forgot, /password, /select-instance]
---

## Résumé

Sur la plateforme Ekylibre, on se connecte avec le bouton **Se connecter avec mon compte Ekylibre** : pas de mot de passe propre à Lyvre. Sur une installation autonome de Lyvre, on se connecte avec son e-mail et son mot de passe ; le lien **Mot de passe oublié ?** envoie un lien de réinitialisation par e-mail.

## Avec un compte Ekylibre (plateforme Ekylibre)

1. Ouvrez la page de connexion de Lyvre.
2. Cliquez sur **Se connecter avec mon compte Ekylibre**.
3. Identifiez-vous sur la page du compte Ekylibre.
4. Vous revenez dans Lyvre, connecté.

Le mot de passe de votre compte Ekylibre ne se gère pas dans Lyvre : le menu utilisateur ne propose donc pas **Changer mon mot de passe** (sauf aux administrateurs du logiciel).

Invité par un collaborateur dans une structure (voir LY-03) ? Connectez-vous avec un compte Ekylibre qui a accès à Lyvre, sous la **même adresse e-mail** que celle de l'invitation : la structure s'ouvre à la première connexion.

Le lien **Administration de Lyvre : connexion par mot de passe** sert aux administrateurs du logiciel. Un client de la plateforme qui l'utilise reçoit le message « Connectez-vous avec votre compte Ekylibre. »

## Avec un e-mail et un mot de passe (installation autonome)

1. Saisissez votre **Email** et votre **Mot de passe**.
2. Cliquez sur **Se connecter**.

Si un administrateur vous a créé un compte avec un mot de passe initial, Lyvre vous demande d'en choisir un nouveau dès la première connexion (8 caractères au moins).

Pour changer de mot de passe plus tard : menu utilisateur (votre e-mail, en haut à droite) › **Changer mon mot de passe**.

### Mot de passe oublié

1. Sur la page de connexion, cliquez sur **Mot de passe oublié ?**.
2. Saisissez l'e-mail de votre compte, puis **Recevoir le lien**.
3. Ouvrez l'e-mail reçu et choisissez un nouveau mot de passe.

Le lien est valable une heure et ne sert qu'une fois. Un seul e-mail est envoyé toutes les 5 minutes pour un même compte. Lyvre affiche la même réponse que l'adresse corresponde à un compte ou non.

## Après la connexion : choisir la structure

Si vous avez accès à une seule structure, elle s'ouvre directement. Sinon, l'écran **Choisir une instance** vous demande laquelle ouvrir (voir LY-02).

## Problèmes fréquents

| Message | Ce qu'il veut dire | Que faire |
|---|---|---|
| « Email ou mot de passe incorrect. » | E-mail inconnu ou mot de passe faux. | Vérifiez la saisie, ou utilisez **Mot de passe oublié ?**. |
| « Compte désactivé. Contactez un administrateur. » | Le compte a été désactivé. | Demandez à l'administrateur de le réactiver. |
| « Connectez-vous avec votre compte Ekylibre. » | Sur la plateforme, la connexion par mot de passe est réservée aux administrateurs du logiciel. | Utilisez **Se connecter avec mon compte Ekylibre**. |
| « Votre compte Ekylibre n'a pas d'accès à Lyvre. » | Votre compte Ekylibre n'a pas d'abonnement à Lyvre. | Contactez le support d'Ekylibre (lien **Écrire au support** de la page de connexion, s'il est affiché). |
| « Adresse e-mail du compte Ekylibre non vérifiée. » | L'e-mail du compte Ekylibre n'a pas été confirmé. | Confirmez votre adresse e-mail, puis réessayez. |
| « Connexion par le compte Ekylibre échouée : réessayez. » | L'échange avec le compte Ekylibre a échoué. | Relancez la connexion depuis la page de Lyvre. |
| « Aucune instance ne vous est accessible… » | Vous êtes connecté mais aucune structure ne vous est ouverte. | Demandez un accès à l'administrateur de la structure (voir LY-03). |

Pas d'e-mail de réinitialisation ? Regardez dans les courriers indésirables. Sans e-mail, contactez un administrateur.
