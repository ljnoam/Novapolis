# Format des données

Tous les fichiers sont en CSV, encodés en UTF-8 (un BOM éventuel est accepté), avec `,` comme séparateur, `.` comme
séparateur décimal et une ligne d'en-tête obligatoire. Les lignes vides sont ignorées.
Le validateur (`python -m novapolis validate --data <dossier>`) rejette tout fichier non conforme, avec un message qui
indique le fichier, la ligne et la cause. Il signale **toutes** les erreurs d'un coup, pas seulement la première.

**Colonnes en plus** : le sujet autorise à enrichir le format. Une colonne supplémentaire (ex. `type_voie`,
`capacite` dans `routes.csv`) est acceptée. Dans `sites.csv`, elle est conservée dans les attributs du site ; dans
`routes.csv` et `fibre.csv`, elle est seulement informative (non chargée dans le graphe).

## Jeux de données

| Dossier | Contenu | Nature |
|---|---|---|
| `petit/` | 9 sites, résultats vérifiables à la main (voir `petit/README.md`) | Fait main |
| `realiste/` | 110 sites : ville en grille traversée par une rivière (voir `realiste/SYNTHETIQUE.md`) | **SYNTHÉTIQUE**, profil `ville` du générateur, aucune donnée externe |
| `genere/` | 1 000 sommets | **SYNTHÉTIQUE**, produit par `generator.py` (non versionné, à régénérer) |
| `tests_negatifs/` | Graphes avec circuit absorbant atteignable ou non atteignable | **ARTIFICIEL** : les poids négatifs ne sont pas des durées réelles |
| `scenarios/` | `scenarios.csv` : scénarios des jeux faits main (colonne `jeu`) | Fait main |

Un jeu synthétique contient un fichier `SYNTHETIQUE.md` (nature, commande, graine, paramètres). Le loader s'en sert
pour marquer le jeu comme synthétique.

## Fichiers obligatoires ou facultatifs

| Fichier | Obligatoire | Si absent |
|---|---|---|
| `sites.csv`, `routes.csv` | oui | erreur |
| `fibre.csv`, `demandes.csv` | non (ex. dans `tests_negatifs/`) | avertissement, considéré comme vide |
| `scenarios.csv` | non | seul `normal` est disponible |

## sites.csv

| Champ | Type | Règle |
|---|---|---|
| `id` | str | unique, non vide |
| `nom` | str | avertissement si vide |
| `type` | enum | `caserne`, `hopital`, `ecole`, `telecom`, `quartier` |
| `longitude`, `latitude` | float | dans [-180, 180] et [-90, 90] |

## routes.csv (graphe orienté)

| Champ | Type | Règle |
|---|---|---|
| `u`, `v` | str | doivent exister dans `sites.csv`. Chaque ligne est un arc u→v. Pas de boucle u→u, pas d'arc en double |
| `temps_normal`, `temps_pointe` | float (min) | ≥ 0, sauf dans un dossier `tests_negatifs/` ; avertissement si `temps_pointe < temps_normal` |
| `statut` | enum | `ouvert`, `ferme`, `travaux` |

Si une route est à double sens, elle s'écrit sur deux lignes : u→v et v→u (ce n'est pas un doublon).
**Seul le statut `ouvert` rend un arc utilisable** : `ferme` et `travaux` sont chargés mais ignorés par
`neighbors()` / `edges()`.

## fibre.csv (graphe non orienté)

| Champ | Type | Règle |
|---|---|---|
| `u`, `v` | str | doivent exister dans `sites.csv`. Pas de boucle ; `u,v` et `v,u` sont la **même** arête (doublon) |
| `cost` | float (**k€**) | ≥ 0, partout, y compris dans `tests_negatifs/` |
| `statut` | enum | `ouvert`, `interdit`, `panne` (seul `ouvert` est utilisable) |

## demandes.csv

| Champ | Type | Règle |
|---|---|---|
| `id` | str | unique |
| `origine` | str | site concerné par l'intervention (doit exister) |
| `type` | str | non vide, ex. `incendie`, `medical`, `accident` |
| `priorite` | int | 1 (max) à 3 |

## scenarios.csv

| Champ | Type | Règle |
|---|---|---|
| `scenario` | str | nom du scénario. `normal` est implicite et ne doit contenir aucune ligne |
| `reseau` | enum | `route`, `fibre` |
| `u`, `v` | str | arc (route) ou arête (fibre) **existant** dans le jeu visé |
| `action` | enum | `fermer`, `ouvrir`, `modifier` |
| `valeur` | str | `modifier` : `champ=nombre`, avec champ ∈ {`temps_normal`, `temps_pointe`} (route) ou {`cost`} (fibre). `fermer` : vide (→ `ferme` pour une route, `panne` pour la fibre) ou `statut=<statut fermé>` (ex. `statut=travaux`, `statut=interdit`). `ouvrir` : vide |
| `jeu` | str, **facultatif** | nom du dossier du jeu visé (ex. `petit`). Vide ou `*` : tous les jeux |

**Où le fichier est cherché** (sauf `--scenarios <fichier>`) : d'abord `<data>/scenarios.csv` (cas des jeux générés),
sinon `<data>/../scenarios/scenarios.csv` (fichier commun, filtré par la colonne `jeu`).

Les scénarios minimum à fournir sont `normal`, `fermeture_axe` et `panne_fibre` (avertissement s'ils manquent, sauf
dans `tests_negatifs/`). Un scénario s'applique toujours sur une **copie** du graphe : la référence ne change pas.

## Graines aléatoires

| Jeu | Commande | Graine |
|---|---|---|
| `realiste/` | `python -m novapolis generate --profil ville --seed 2026 --out data/realiste` | 2026 |
| `genere/` | `python -m novapolis generate --n 1000 --density 0.01 --seed 42 --out data/genere` | 42 |

Densité : routes `|A| / (n(n-1))`, fibre `|E| / (n(n-1)/2)` (`--fibre-density`, par défaut égale à `--density`).
Le générateur part d'un arbre couvrant (pour que les deux réseaux soient connexes), donc la densité minimale est
d'environ 2/n. La densité effective est notée dans `SYNTHETIQUE.md`. Mêmes paramètres et même graine : fichiers
identiques octet pour octet (vérifié par `tests/test_generator.py`).
