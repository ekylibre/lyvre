---
id: LY-00
titre: Documentation utilisateur de Lyvre (support)
produit: lyvre
mots_cles: [aide, support, sommaire, documentation]
statut: brouillon
verifie_le: 2026-12-11
---

## Résumé

Ce dossier contient la documentation utilisateur de Lyvre : une fiche par question ou par tâche, écrite pour la personne qui utilise le logiciel (exploitant, trésorier, gérant, expert-comptable). Il sert aussi de base documentaire à l'agent de support Hermes, qui répond aux messages reçus dans Zammad.

## Règles pour les fiches

- **Un fichier `.md` par sujet**, rangé dans le sous-dossier de son thème.
- **En-tête YAML** avec au moins :
  - `id` : identifiant stable `LY-xx`, jamais réutilisé ;
  - `titre` ;
  - `produit: lyvre` ;
  - `mots_cles` : les mots qu'un utilisateur emploierait dans sa question ;
  - `statut` : `brouillon` ou `publie`. **Hermes n'utilise que les fiches au statut `publie`** ;
  - `verifie_le` : date de la dernière vérification dans le logiciel ;
  - `ecrans` (facultatif) : adresses des pages concernées ;
  - `structures` (facultatif) : `asso`, `sci`, `agri`, `societe`, si la fiche ne vaut que pour certains types de structure.
- **Sections** : `## Résumé` d'abord (deux à quatre phrases qui répondent à la question), puis le détail (`## Étapes`, `## À savoir`, `## Problèmes fréquents`…).
- Les chemins dans le menu s'écrivent avec des chevrons : **Banque › Rapprochement**.
- Pas de donnée réelle (structure, client, personne), pas de secret, pas de détail d'exploitation (serveurs, déploiement) : ces sujets restent dans `doc/` hors de `support/`.
- Une fiche fait au plus 600 mots environ. Un sujet plus long se découpe.

Le reste de `doc/` (conception, modèles, routes, exploitation) s'adresse aux développeurs et n'est pas indexé par Hermes. `doc/base_documentaire/` reste la base comptable de l'assistant intégré à Lyvre.

## Sommaire

| Thème | Dossier |
|---|---|
| Démarrer, compte et accès | [demarrer/](demarrer/) |
| Banque et rapprochement | [banque/](banque/) |
| Saisie, achats et ventes | [saisie/](saisie/) |
| Clôture, éditions, fiscalité et exploitation agricole | [cloture/](cloture/) |
