# Micro-BA en partie double et pièces sur les écritures — besoins

Issues : [#2](https://github.com/ekylibre/lyvre/issues/2) (micro-BA : reprise FEC impossible) et
[#3](https://github.com/ekylibre/lyvre/issues/3) (pièce justificative sur une écriture, relevés sur exercice clos).

Décisions du 04/12/2026 :

- #2 : on **dissocie le mode de tenue du régime**. Pas de conversion FEC → recettes et dépenses.
- #3 : on retient les quatre voies : pièce jointe à une écriture, archive « FEC + pièces », dépôt groupé
  après coup, relevés sur un exercice clos.
- Une pièce retirée est **conservée et le retrait est tracé**.
- Les **rôles comptables** peuvent joindre une pièce, même sur un exercice clos.
- Au micro-BA en partie double, le résultat fiscal réel est montré **en simulation**, à côté du forfait.
- Les pièces en masse s'apparient sur **`PieceRef` seul**.
- L'écriture sans pièce reste un **simple filtre** : elle n'est pas contrôlée à la clôture.
- Un relevé bancaire se dépose même pour un mois **antérieur au premier exercice**.
- Sur un compte **Qonto**, on peut déposer à la main les relevés antérieurs à la connexion.

## 1. Constat

### 1.1 Micro-BA (#2)

- Le régime fiscal est déjà **stocké à part** du mode de tenue :
  - le régime est daté, dans `tax_profiles` (`ba_regime`) ;
  - le mode de tenue est sur l'instance (`Instance.bookkeeping`).
- **Seule la création** les lie : `agri_setup.FarmProfile.bookkeeping` fait du micro-BA une comptabilité
  simplifiée.
- Par la suite, l'administrateur peut déjà passer l'instance en partie double. Le message affiché suppose
  pourtant une **sortie** du micro-BA (`instances_update`, lot AG1.d), ce qui est faux si le régime reste micro.
- Le reste du code lit déjà l'un ou l'autre selon le besoin :
  - lisent **le régime** : MSA (`msa.py`), alertes de seuil (`agenda_checks._micro`), règles d'échéances
    (`deadlines`, conditions `ba_regime` et `bookkeeping` distinctes) ;
  - lisent **le mode de tenue** :
    - états du micro-BA (`simple_reports._micro_year`, registre des recettes) ;
    - exercice civil imposé (`fiscal_years_create`) ;
    - clôture refusée (`fiscal_years_close`) ;
    - menu (la reprise d'historique est réservée à la partie double).

### 1.2 Pièces (#3)

- Une pièce se rattache seulement à :
  - un enregistrement métier, par ses colonnes `attachment_*` : achat, mouvement de parts, décompte de
    coopérative, RFA, inventaire ;
  - un relevé bancaire mensuel (`bank_statements`).
- Rien ne se rattache directement à une écriture (`journal_entries`).
- Une écriture reprise par FEC ne garde de la pièce que sa référence : `PieceRef` devient
  `JournalEntry.reference`.
- `bank_statements.upload_months` refuse tout mois qui n'appartient pas à un exercice ouvert. Le dépôt
  **remplace** le relevé du mois.

## 2. Objectifs

- O1 Une exploitation au micro-BA dont l'historique est en partie double peut le **reprendre par FEC**, tout
  en restant au micro-BA pour le fisc et la MSA.
- O2 Toute écriture, quel que soit son statut et même dans un exercice clos, peut recevoir ses **justificatifs**,
  sans qu'aucun montant ne change.
- O3 Un historique repris reçoit ses pièces **en masse** : avec le FEC, ou après coup.
- O4 Un relevé bancaire se dépose sur **n'importe quel mois passé**, même d'un exercice clos.

## 3. Exigences fonctionnelles

### MB — Micro-BA en partie double (#2)

- MB1 **Création d'une exploitation** : au choix du micro-BA, le mode de tenue est proposé.
  - Le défaut est la comptabilité simplifiée.
  - Le choix « partie double » est expliqué : c'est la tenue à retenir pour reprendre un historique d'un autre
    logiciel ou d'un comptable. Elle demande plus de saisie.
  - Le réel (simplifié ou normal) impose toujours la partie double.
- MB2 **Changement de mode de tenue** : le message de passage à la partie double ne parle de « sortie du
  micro-BA » que si le régime en cours n'est plus micro.
  - Sinon, il confirme que le régime reste le micro-BA et que la reprise d'historique est désormais
    disponible.
  - La règle actuelle du retour vers le simplifié ne change pas : il est refusé dès qu'une écriture sort des
    classes 5, 6 et 7.
- MB3 **Écrans fiscaux** : ils suivent le **régime**, jamais le mode de tenue.
  - En partie double au micro-BA, la MSA signale l'assiette forfaitaire (déjà le cas).
  - Le récapitulatif des recettes et le suivi du seuil du micro-BA sont disponibles, calculés depuis les
    comptes 70 à 75 (les mêmes recettes que le registre simplifié).
  - Le résultat fiscal réel, la liasse 2139 et l'étalement 75-0 A y sont montrés **en simulation**, titrés
    « Si vous étiez au réel ».
    - Ils sont présentés à côté du bénéfice forfaitaire, pour aider à décider d'une option pour le réel
      (`ba_regimes`, simulation micro ou réel).
    - Ils ne sont jamais proposés au dépôt.
- MB4 **Exercice** : au micro-BA, l'exercice reste l'année civile, quel que soit le mode de tenue. Le contrôle
  passe du mode de tenue au régime.
- MB5 **Clôture** : en partie double au micro-BA, la clôture et le FEC fonctionnent comme au réel, car rien
  n'interdit de les tenir. Les étapes fiscales du réel (liasse, résultat fiscal) sont sans objet et le disent.
- MB6 **Reprise d'historique** : la reprise FEC et la sauvegarde Ekylibre sont ouvertes à toute instance en
  partie double, quel que soit le régime (déjà le cas par le menu une fois la tenue changée).

### PJ — Pièces sur une écriture (#3)

- PJ1 **Joindre** une ou plusieurs pièces (PDF, JPEG, PNG, 10 Mo comme ailleurs) à une écriture :
  - en brouillon, validée, ou dans un exercice clôturé, même définitivement ;
  - depuis la fiche de l'écriture, et depuis les lignes du grand livre et du journal.
- PJ2 **Intangibilité** : joindre ou retirer une pièce ne modifie ni l'écriture, ni ses lignes, ni sa
  validation, ni le FEC figé.
- PJ3 **Traçabilité** : chaque pièce porte :
  - son auteur et sa date de dépôt ;
  - son empreinte SHA-256, son nom d'origine, son type et sa taille.
- PJ4 **Retrait tracé** : une pièce retirée disparaît de la vue courante, mais le fichier est **conservé**.
  - Le retrait enregistre qui, quand et un motif obligatoire.
  - L'historique des pièces d'une écriture montre les pièces retirées à l'administrateur de l'instance.
- PJ5 **Pièces déjà liées** : l'écriture d'un achat, d'un décompte ou d'une RFA montre aussi, en lecture, la
  pièce de l'enregistrement d'origine. On ne les duplique pas.
- PJ6 **Filtre** : le journal et le grand livre proposent un filtre « sans pièce ». Il n'entre ni dans le
  contrôle de clôture ni dans les alertes. Les écritures qui n'en ont pas besoin ne sont pas signalées : à-nouveaux, clôture,
  inventaire, OD de lettrage.
- PJ7 **Droits** : joindre une pièce relève des rôles qui saisissent la comptabilité de l'instance. Le retrait
  relève des mêmes rôles. Consulter une pièce relève des rôles qui voient la comptabilité.
- PJ8 **Export** : l'archive pour l'expert-comptable (`accountant_archive`) inclut les pièces des écritures
  de l'exercice, classées par journal et numéro de pièce, avec un index CSV (écriture, `PieceRef`, fichier,
  empreinte).

### PA — Pièces en masse, appariées par `PieceRef` (#3)

- PA1 **Archive FEC + pièces** : la reprise d'historique accepte un zip contenant un FEC et des fichiers.
  - Chaque fichier est apparié à une écriture par son nom sans l'extension, comparé à `PieceRef` seul.
  - La comparaison ignore la casse et les espaces en bord.
  - L'analyse préalable (`fec_import.analyze`) affiche, avant import :
    - le nombre de pièces appariées ;
    - les pièces sans écriture ;
    - les `PieceRef` ambigus (plusieurs écritures).
- PA2 **Dépôt groupé après coup** : sur un exercice existant (repris ou non), dépôt de plusieurs fichiers ou
  d'un zip, apparié de la même façon.
  - Un écran de contrôle montre les appariements trouvés, les ambiguïtés et les orphelins.
  - Rien n'est rattaché avant confirmation.
- PA3 **Orphelins et ambiguïtés** : un fichier non apparié ou ambigu se rattache à la main, ou n'est pas
  rattaché du tout. Un fichier déjà joint (même empreinte sur la même écriture) est ignoré et signalé.
- PA4 Plusieurs fichiers pour une même `PieceRef` se rattachent tous à l'écriture.
  - Exemple : `F123.pdf`, `F123-1.pdf`, `F123-2.pdf`.
  - Un suffixe `-N` n'est retiré que si le nom complet ne correspond à aucune `PieceRef`.

### RB — Relevés bancaires sur exercice clos (#3)

- RB1 Un relevé se dépose pour **tout mois passé** d'un compte bancaire, que l'exercice soit ouvert, clôturé
  ou absent : un relevé antérieur au premier exercice reste un justificatif.
- RB1bis **Compte Qonto** : le dépôt manuel est permis pour les mois qui précèdent le premier relevé récupéré
  de Qonto. Les mois suivants restent alimentés par Qonto.
  - La synchronisation ne remplace jamais un relevé déposé à la main.
  - Si Qonto fournit un relevé pour un mois déjà déposé, le relevé déposé est conservé et l'écart est
    signalé.
- RB2 Sur un mois d'un exercice **clôturé**, le dépôt est en **ajout seul** :
  - un relevé déjà présent n'est pas remplacé ;
  - il faut un retrait tracé (PJ4) puis un nouveau dépôt.
  Sur un exercice ouvert, le remplacement actuel reste.
- RB3 Le dépôt groupé de relevés (un fichier par mois, mois lu dans le nom ou choisi) est souhaitable pour un
  historique de plusieurs années.

## 4. Exigences non fonctionnelles

- NF1 **Conformité** : rien de cette fonction ne touche aux écritures validées (PCG art. 921-3, 921-4). Le
  justificatif reste cité par l'écriture (PCG 922-1) et conservé (C. com. L123-22, LPF L102 B).
- NF2 **Stockage** : fichiers dans `instance/uploads/<slug>/`, sous des chemins construits par le service
  `attachments` (jamais par le formulaire), comme les pièces d'achat. Les pièces retirées restent sur le disque.
- NF3 **Volume** : un historique de 5 ans, soit environ 25 000 pièces et quelques Go, s'importe sans délai
  dépassé. Au-delà d'un seuil, le traitement passe en arrière-plan.
- NF4 **Sauvegarde et restauration** de l'instance : elles emportent les pièces, comme les autres fichiers du
  dossier de l'instance.
- NF5 **Tests** :
  - pièce jointe à une écriture validée d'un exercice clos définitivement, avec le FEC et les lignes
    inchangés ;
  - retrait tracé ;
  - appariement par `PieceRef` : simple, ambigu, orphelin, multiple ;
  - relevé sur un mois clos, sans remplacement ;
  - création micro-BA en partie double, puis reprise FEC, puis MSA à l'assiette forfaitaire.

## 5. Critères d'acceptation

- [ ] On crée une exploitation au micro-BA en partie double. On y reprend un FEC de trois exercices. La MSA et
      le suivi du seuil restent ceux du micro-BA.
- [ ] Sur une instance au micro-BA passée en partie double, aucun message ne parle de sortie du micro-BA.
- [ ] Une pièce se joint à une écriture validée d'un exercice clôturé définitivement. L'empreinte du FEC figé
      ne change pas.
- [ ] Une pièce retirée n'apparaît plus sur l'écriture. Elle reste dans l'historique, avec son auteur, sa date
      et son motif.
- [ ] Un zip FEC + pièces rattache chaque fichier `<PieceRef>.pdf` à son écriture. Les orphelins et les
      ambiguïtés sont listés avant l'import.
- [ ] Un relevé PDF se dépose sur un mois d'un exercice clôturé. Un second dépôt sur le même mois est refusé
      tant que le premier n'est pas retiré.
- [ ] L'archive pour l'expert-comptable contient les pièces des écritures et leur index.

## 6. Questions ouvertes

Aucune : les cinq questions du premier jet sont tranchées (voir les décisions en tête).
