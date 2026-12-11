---
id: LY-02
titre: Structures (instances) — changer de structure, en créer une, plan comptable et tenue
produit: lyvre
mots_cles: [structure, instance, dossier, changer de structure, changer d'instance, plusieurs structures, créer une structure, plan comptable, association, SCI, exploitation agricole, société, partie double, comptabilité simplifiée, recettes et dépenses, passer en partie double, micro-BA]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/select-instance, /instances/, /configuration/organization]
---

## Résumé

Dans Lyvre, chaque structure (association, SCI, exploitation, société) est une **instance** : une base comptable séparée, avec ses propres données, accès et réglages. On passe d'une instance à l'autre par le nom de la structure en haut à gauche, ou par **Changer d'instance** dans le menu utilisateur. Le plan comptable et la tenue (partie double ou simplifiée) se choisissent à la création de l'instance ; l'administrateur de la structure peut ensuite passer de la tenue simplifiée à la partie double.

## Ce qu'est une instance

- Une instance = une structure = une base de données à part.
- Les données d'une instance ne sont jamais visibles depuis une autre.
- Une même personne peut avoir accès à plusieurs instances, avec un rôle différent dans chacune (voir LY-03).
- L'identité de la structure (raison sociale, SIREN, adresse…) se règle dans **Configuration › Structure** (administrateur de l'instance).

## Passer d'une structure à l'autre

- **En haut à gauche** : cliquez sur le nom de la structure, puis choisissez-en une autre sous **Changer d'instance**. La flèche n'apparaît que si vous avez accès à plusieurs instances.
- **Menu utilisateur** (votre e-mail, en haut à droite) › **Changer d'instance** : écran **Choisir une instance**, puis **Continuer**.
- **Palette de recherche** (Ctrl+K) : tapez « Changer d'instance ».

## Créer une structure

La création d'une instance est réservée aux **administrateurs du logiciel Lyvre** : menu utilisateur › **Instances** › **Nouvelle instance**. Un administrateur de structure ne peut pas en créer.

Sur la plateforme Ekylibre, l'instance est créée par la plateforme lors de la souscription : c'est une exploitation agricole, tenue en partie double, et son titulaire en est l'administrateur.

## Choisir le plan comptable

Le plan comptable pilote aussi les menus affichés.

| Choix affiché | Pour qui |
|---|---|
| Association (loi 1901) | associations ; menus en plus : Dons, Adhérents, Indicateurs… |
| SCI (société civile immobilière) | sociétés civiles immobilières |
| Société commerciale (SAS, SASU) | sociétés commerciales |
| Exploitation agricole (EI, EARL, GAEC, SCEA…) | exploitations ; menus en plus : activités, MSA, aides, coopératives… |

Pour une exploitation agricole, la création demande aussi la forme juridique, l'impôt sur les bénéfices, le régime des bénéfices agricoles et le premier exercice.

Le plan comptable ne se change pas depuis l'écran de modification d'une instance : seuls le libellé et l'état (active ou non) s'y modifient.

## Choisir la tenue : partie double ou simplifiée

- **Partie double** : écritures en débit et crédit, états complets, FEC. Possible pour toutes les structures.
- **Comptabilité simplifiée (recettes et dépenses)** : opérations classées par catégorie, sans débit ni crédit. Réservée aux **associations** et aux **exploitations agricoles au micro-BA**. Les menus **Recettes et dépenses** et **États** remplacent alors les menus de partie double.

Pour une exploitation au micro-BA, choisissez la partie double si vous reprenez un historique tenu dans un autre logiciel ou par un comptable (FEC, Ekylibre) : la reprise d'historique demande la partie double (voir LY-06).

### Passer de la tenue simplifiée à la partie double

Une association ou une exploitation au micro-BA tenue en comptabilité simplifiée peut passer en partie double à tout moment. Rien n'est ressaisi : les opérations déjà saisies sont reprises telles quelles.

- **Administrateur de la structure** : **Configuration › Structure**, onglet **Identité**, cadre **Tenue et données**, bouton **Passer en partie double**. Une fenêtre de confirmation rappelle ce qui change ; le changement est **irréversible** depuis cet écran.
- **Administrateur du logiciel** : même bouton sur la fiche de l'instance (menu utilisateur › **Instances**).

Ce qui change : les menus **Écritures**, plan comptable, lettrage, états complets, assistant de clôture et FEC apparaissent ; **Catégories**, **Opérations** et les états simplifiés disparaissent. La première clôture reprend les soldes cumulés et les résultats antérieurs en report à nouveau. Pour une exploitation au micro-BA, le régime ne change pas (bénéfice forfaitaire, exercice civil) et la reprise d'historique (FEC, Ekylibre) devient possible.

Le retour au simple n'est possible que pour un administrateur du logiciel, sur la fiche de l'instance, et il est refusé dès qu'une écriture ne se lit pas en recettes et dépenses (tiers, immobilisations, capitaux…).

## Problèmes fréquents

- **« Instance introuvable, désactivée ou non autorisée. »** : l'instance a été désactivée ou votre accès retiré. Voyez avec l'administrateur de la structure.
- **Un menu attendu n'apparaît pas** : il dépend du plan comptable, de la tenue, des options activées ou de votre rôle. Par exemple, le menu **Configuration** n'est visible que par l'administrateur.
