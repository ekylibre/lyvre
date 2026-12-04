# Conception : moteur d'export des éditions comptables (lot B)

Besoins : [besoins_editions_comptables_exports.md](besoins_editions_comptables_exports.md), § F1 (moteur PDF) et
§ F2 (exports PDF, XLSX, ODS, CSV), lot B du § 7. S'appuie sur le lot A
([design_editions_balance.md](design_editions_balance.md)). Statut : **conception**, implémentée avec le lot.

## 1. Existant relevé

| Élément | Où | Constat |
|---|---|---|
| PDF des éditions | `ReportFrame.tsx` | `window.print()` : rendu du navigateur, sans en-tête officiel, sans pagination maîtrisée |
| PDF ailleurs | `app/views/exports.py` (CA3), `app/views/activity_report.py` | WeasyPrint 69 à partir d'un gabarit Jinja ; police DejaVu dans l'image Docker |
| Tableurs | `app/views/exports.py` `_sheet` (openpyxl), `app/views/reports.py` `_build_cdr_ods` (odfpy) | Un code par fichier ; le compte de résultat a son CSV et son ODS |
| Droits | `app/views/*` : `@login_required` seulement | Les gardes de l'API (rôle livreur, clé d'API en lecture par domaine, expert-comptable) **ne s'appliquent pas** aux routes de fichiers de Flask |
| Données | `app/api/reports.py` | Bilan et compte de résultat : lignes `{kind, label, indent, n, p, gross?, depreciation?}` ; SIG : `{key, label, kind, n, p}` ; actifs vivants : groupes ; grand livre : un compte à la fois |
| Logo, structure | `app/services/branding.py` `logo_abspath()`, `Organization` | Nom, SIREN, adresse disponibles |

## 2. Principes

1. **Un modèle de document neutre** (`ReportDoc`) produit par une fonction par édition, puis **quatre rendus**
   (PDF, XLSX, ODS, CSV) qui ne connaissent aucune édition. Une nouvelle édition (lot D) n'écrit que son
   constructeur.
2. **Les données viennent des mêmes services que l'écran** : `balance.build` (lot A), `build_bilan`,
   `compte_resultat_rows`, `sig.compute`, `agri_reports.living_assets_table`, et le grand livre. Les totaux du
   fichier sont donc ceux de l'écran (NF2).
3. **La pagination du PDF est calculée en Python**, pas laissée au moteur. Chaque ligne a une hauteur fixe
   (libellé sur une ligne, coupé avec « … »), donc le nombre de lignes par page est connu. Cela permet les
   reports (« À reporter » / « Report », « Cumul antérieur » par compte), que WeasyPrint ne sait pas calculer.
   WeasyPrint met en page des pages déjà découpées : en-têtes, pieds (« Page x / y ») et logo par `@page`.
4. **Les routes de fichiers sont dans l'API** (`/api/v1/reports/<édition>/export.<format>`). Elles héritent de
   toutes les gardes : connexion, rôle livreur, clé d'API par domaine, journal des appels.

## 3. Modèle — `app/services/editions/model.py`

```python
@dataclass(frozen=True)
class Column:
    key: str
    title: str
    kind: str = "text"       # text | code | date | money | balance (montant signé affiché avec D / C)
    width: float = 0          # mm dans le PDF ; 0 = partage du reste

@dataclass
class Row:
    kind: str                 # row | section | subhead | group | class | total | result | band | footer
    cells: dict               # clé de colonne → valeur (centimes pour les montants, date, texte)
    indent: int = 0
    carry: bool = False       # entre dans les reports de page (lignes de détail seulement)

@dataclass
class Section:
    title: str | None = None  # bandeau (grand livre : « 401001  Coop »), répété en haut de page si coupé
    key: str | None = None    # « 401001 » (colonne Compte du CSV)
    rows: list[Row] = ...
    footer: list[Row] = ...   # « Total mouvements », « Cumul à ce jour »

@dataclass
class Block:
    columns: list[Column]
    sections: list[Section]
    title: str | None = None  # « Actif », « Passif »
    carry: str = "none"       # none | page (Balance) | section (grand livre)
    section_columns: tuple = ()  # colonnes ajoutées au CSV/tableur pour situer la section (Compte, Intitulé)

@dataclass
class ReportDoc:
    edition: str              # balance, grand_livre, bilan…
    title: str                # « Balance »
    status: str               # DÉFINITIF | PROVISOIRE
    organization: dict        # nom, SIREN, adresse
    period: tuple[date, date]
    fiscal_year: str
    blocks: list[Block]
    orientation: str = "portrait"
    filename: str = ""        # balance_graines-et-pepins_2025 (sans extension)
    generated_at: datetime = ...
```

**Statut** : DÉFINITIF si l'exercice est clôturé et n'a pas de brouillard, PROVISOIRE sinon (F1.3).

## 4. Constructeurs — `app/services/editions/editions.py`

| Édition | Paramètres (ceux de l'écran) | Contenu |
|---|---|---|
| `balance` | `fy_id`, `sort`, `subtotals` | `balance.build` ; une section ; `carry="page"` sur les lignes de compte |
| `grand_livre` | `fy_id`, `account_id` (facultatif) | Un compte, ou **tous les comptes mouvementés** si absent (grand livre complet). Une section par compte : Jnl, Pièce, Date, Contrepartie, Libellé, Let., Débit, Crédit, Solde (D/C). Pieds « Total mouvements » et « Cumul à ce jour ». `carry="section"` |
| `bilan` | `fy_id` | Deux blocs, Actif (Brut, Amort. et dépréc., Net N, N-1) et Passif (N, N-1). Lignes non réparties nulles masquées, comme à l'écran |
| `compte_resultat` | `fy_id` | `compte_resultat_rows` : sections, lignes indentées, totaux, résultat ; N et N-1 |
| `sig` | `fy_id` | `sig.compute` ; composantes indentées (même liste que l'écran) |
| `living_assets` | `fy_id` (agricole) | Groupes, total de groupe, total général ; ouverture et clôture |

**Contrepartie** du grand livre : le compte de l'autre ligne si l'écriture n'en a qu'une autre, sinon le compte
de plus fort montant de sens opposé (usage des grands livres).

**Lettrage** : le code de lettrage (`Lettering.code`).

## 5. Rendus — `app/services/editions/render_*.py`

### 5.1 PDF (`render_pdf.py`, gabarit `templates/editions/document.html`)

- **Page** : A4, marges 12 mm, police DejaVu Sans 7,5 pt.
- **En-tête courant** (`position: running(header)`) : logo, titre de l'édition, nom de la structure, SIREN,
  « Du … au … » et la mention DÉFINITIF ou PROVISOIRE.
- **Pied** (`@bottom-left` et `@bottom-right`) : « Édité le … à … — Lyvre » et « Page x / y »
  (`counter(page)` / `counter(pages)`).
- **Pagination** (`paginate(block, capacity)`) :
  - chaque ligne a une hauteur en unités (ligne = 1, bandeau = 1,5, section ou total = 1,2) et chaque page une
    capacité, selon l'orientation ;
  - chaque page est un `<table>` avec son `<thead>` ;
  - `carry="page"` : la ligne « Report » en haut de page (sauf la première) et la ligne « À reporter » en bas
    (sauf la dernière) font la somme des lignes `carry` déjà passées ;
  - `carry="section"` : une section coupée reprend, en haut de la page suivante, son bandeau et une ligne
    « Cumul antérieur » (débit, crédit, solde) ;
  - un bandeau n'est jamais laissé seul en bas de page, et les pieds de section restent avec leur section ;
  - les blocs successifs (Actif, Passif) commencent chacun sur une nouvelle page.
- **Hauteur fixe** : `white-space: nowrap; overflow: hidden; text-overflow: ellipsis`, avec `table-layout:
  fixed`. Le calcul et le rendu donnent ainsi le même nombre de pages, ce que vérifie un test (PyMuPDF).
- **Montants** au format français (espace insécable fine pour les milliers, virgule décimale), alignés à
  droite, sans signe pour les colonnes Débit et Crédit.

### 5.2 Tableurs (`render_tabular.py`)

Les trois formats partagent la même table de lignes à plat (`flatten(doc)`) :

- **Préambule** : structure, SIREN, édition, exercice et période, statut, date d'édition. Puis une ligne vide.
- **En-têtes** : colonnes de section (`Compte`, `Intitulé` pour le grand livre), puis colonnes du bloc. Un bloc
  par feuille en XLSX et ODS (« Actif », « Passif ») ; dans le CSV, les blocs se suivent et une colonne
  « Bloc » est ajoutée.
- **XLSX** (openpyxl) :
  - montants en euros, nombres au format `# ##0,00 €` ; dates de type date ;
  - volets figés sous les en-têtes, largeurs adaptées ;
  - lignes de total en gras sur fond teinté, bandeaux de section en gras.
- **ODS** (odfpy) : mêmes règles. Cellules `float` avec un style monétaire, dates `date`, styles gras et fond.
- **CSV** :
  - UTF-8 avec BOM, séparateur `;` ;
  - montants `1234,56` sans séparateur de milliers ; dates `JJ/MM/AAAA` ;
  - une colonne « Type » en tête (`ligne`, `sous-total`, `total`, `bandeau`, `pied`…) ;
  - pas de préambule, pour rester lisible par une machine.

## 6. API

`GET /api/v1/reports/<edition>/export.<fmt>`, avec `edition` ∈ {`balance`, `grand-livre`, `bilan`,
`compte-de-resultat`, `sig`, `living-assets`} et `fmt` ∈ {`pdf`, `xlsx`, `ods`, `csv`}.

- Paramètres de requête : ceux de l'écran (`fy_id`, `sort`, `subtotals`, `account_id`).
- Réponse : le fichier (`Content-Disposition: attachment`), nommé `<édition>_<slug>_<exercice>[_<compte>].<fmt>`.
- Erreurs :
  - 404 pour une édition inconnue, ou pour les actifs vivants hors instance agricole ;
  - 422 pour un paramètre invalide (même validation que l'écran).

`GET /reports/` (page d'accueil) : chaque carte reçoit les quatre exports. Le classeur des états agricoles est
gardé.

Les anciennes routes `/reports/compte-de-resultat.csv` et `.ods` **redirigent** (302) vers les nouvelles, ce qui
garde les favoris (F2.7) et fait passer ces fichiers par les gardes de l'API.

## 7. Front

- `ReportFrame` :
  - prop `exports: { base: string; params: Record<string, string> }` ;
  - un menu **« Exporter »** (PDF, Excel, LibreOffice, CSV), avec des liens `download` construits à partir des
    paramètres en cours ;
  - le bouton « Imprimer » disparaît.
- Chaque page passe son édition et ses paramètres. Le grand livre propose en plus « Grand livre complet (PDF) »
  quand aucun compte n'est choisi.
- `ReportsHubPage` affiche déjà `exports` : les quatre formats y apparaissent sans changement du composant.

## 8. Décisions

| | Décision | Raison |
|---|---|---|
| E1 | Pagination calculée en Python, lignes de hauteur fixe | Seul moyen d'avoir des reports exacts, et un rendu stable et testable |
| E2 | Routes de fichiers dans l'API | Hérite des gardes (livreur, clé d'API, expert-comptable) ; les vues Flask n'en ont pas |
| E3 | Modèle neutre et quatre rendus | Les éditions du lot D et la plaquette (lot E) réutilisent tout |
| E4 | Libellés coupés avec « … » dans le PDF, entiers dans les tableurs | Hauteur fixe ; le tableur garde l'information complète |
| E5 | Grand livre complet si aucun compte n'est choisi | C'est l'édition attendue d'un cabinet (modèle ISACOMPTA) |
| E6 | Les anciennes URL du compte de résultat redirigent | Favoris gardés, une seule implémentation |
| E7 | Pas de variation N / N-1 dans ce lot | Prévue pour la plaquette (lot E) |

## 9. Tests

- **Constructeurs** : pour chaque édition, les totaux sont égaux à ceux de l'API de l'écran.
- **Pagination** :
  - « Report » de la page n égal à « À reporter » de la page n-1 ;
  - « Cumul antérieur » égal au cumul du compte à la fin de la page précédente ;
  - pas de bandeau orphelin en bas de page.
- **PDF** :
  - le nombre de pages calculé est égal au nombre de pages produites (PyMuPDF) ;
  - le texte contient l'en-tête, « Page 1 / n » et le statut.
- **Tableurs** :
  - XLSX et ODS relus (openpyxl, odfpy) : nombres, dates, en-têtes ;
  - CSV : BOM, `;`, virgule décimale, colonne Type.
- **API** :
  - une route par édition et par format ;
  - 404 pour une édition inconnue, ou pour les actifs vivants hors instance agricole ;
  - redirection des anciennes URL ;
  - refus pour le rôle livreur.
- **Front** : menu Exporter (liens et paramètres), carte de la page d'accueil.
- **Performance** : grand livre complet de Graines et Pépins 2025 (environ 4 700 lignes) en PDF, en moins de 10 s
  (NF1).
