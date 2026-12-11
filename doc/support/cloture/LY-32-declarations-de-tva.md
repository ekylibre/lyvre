---
id: LY-32
titre: Préparer les déclarations de TVA (CA3, CA12A)
produit: lyvre
mots_cles: [TVA, déclaration de TVA, CA3, CA12A, CA12, mensuelle, trimestrielle, annuelle, acomptes, 3525 bis, crédit de TVA, remboursement, TeleDEC, livres de TVA, régime simplifié agricole]
statut: brouillon
verifie_le: 2026-12-11
ecrans: [/vat-returns/, /vat-returns/books, /fiscal-years/]
---

## Résumé

Lyvre calcule la déclaration de TVA à partir des écritures, case par case. Vous la recopiez ensuite sur TeleDEC (ou impots.gouv), puis vous la marquez déposée dans Lyvre : **Lyvre ne télédéclare pas**. Trois rythmes existent : CA3 mensuelle, CA3 trimestrielle, et CA12A annuelle avec acomptes pour le régime simplifié agricole. La CA12 des autres entreprises n'est pas prise en charge.

## Mise en place

1. **Compta › Paramètres comptables › Exercices**, bouton **TVA** sur la ligne de l'exercice :
   - **Déclarer soumis** ;
   - pour les prestations de services, TVA à l'encaissement (par défaut) ou **Option TVA sur les débits** ;
   - le rythme : **Déclaration mensuelle (CA3)**, **Trimestrielle (CA3)** ou, pour une exploitation agricole, **Annuelle (CA12A)**.
2. **Configuration › Structure** (administrateur) : numéro de TVA intracommunautaire et **Échéance de la déclaration de TVA** (jour fixé par votre service des impôts).
3. Exploitation agricole : le régime de TVA se renseigne aussi dans **Configuration › Structure**, onglet **Fiscalité**. La page des déclarations rappelle le rythme attendu et propose **Paramétrer l'exercice**.

Le menu s'appelle **Déclarations de TVA**. Exploitation agricole : **Compta › Fiscal et social › Déclarations de TVA**. Autres structures : il apparaît dans **Compta** dès qu'un exercice prépare sa déclaration.

## Préparer et déposer une déclaration

1. Ouvrez **Déclarations de TVA** : chaque période de l'exercice a son statut, son échéance et le montant à payer ou le crédit. Les retards sont signalés.
2. Ouvrez la période : les cases du formulaire s'affichent dans l'ordre, avec leur code TeleDEC. Cliquez un montant pour voir les lignes d'écriture qui le composent.
3. Lisez les contrôles : période précédente pas encore validée (bloquant), écritures en brouillard, lignes de TVA sans code, taxe différente de base × taux.
4. **PDF** ou **XLSX** pour garder une copie.
5. **Valider** : les écritures en brouillard de la période sont validées, les cases figées, et l'écriture de liquidation est passée au dernier jour de la période.
6. Recopiez sur TeleDEC, puis **Marquer déposée** (date, référence facultative). La période est verrouillée.

Un crédit de TVA se reporte sur la période suivante. Seule la dernière déclaration validée et pas encore déposée peut être annulée (**Annuler la validation**). Une erreur découverte après le dépôt se corrige par une écriture de régularisation, reprise par la déclaration suivante.

## CA12A et acomptes (régime simplifié agricole)

- Sous la liste des déclarations, le panneau **Acomptes (3525 bis)** donne les acomptes de l'année, avec leur échéance.
- Lyvre propose le montant de chaque acompte à partir de la CA12A précédente. Sans CA12A dans Lyvre, saisissez la référence avec **Référence de l'année précédente**.
- **Enregistrer** un acompte, puis **Payé** quand il est réglé. Un montant différent du montant proposé demande un motif.
- La CA12A reprend les acomptes enregistrés. Un remboursement de crédit peut y être demandé.

## Livres de TVA

Le bouton **Livres de TVA** affiche le livre des ventes et le livre des achats d'une période, avec export XLSX et PDF. Sur la période de la CA12A, Lyvre compare les totaux aux lignes de la déclaration.

## Problèmes fréquents

- **Le menu Déclarations de TVA n'apparaît pas** : aucun exercice n'a de rythme de déclaration. Réglez-le avec le bouton **TVA** de l'exercice, après **Déclarer soumis**.
- **« Lignes de TVA sans code »** : ces lignes ne sont pas déclarées. Corrigez l'écriture en choisissant le code de TVA.
- **Impossible de changer de rythme** : des déclarations de l'exercice sont déjà validées ; annulez-les d'abord.
- **Montants, seuils ou choix de régime** : Lyvre calcule, mais le choix du régime et l'option se décident avec votre expert-comptable ou votre service des impôts.
