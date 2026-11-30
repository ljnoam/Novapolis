# Format des données

Tous les fichiers sont en CSV, encodés en UTF-8, avec `,` comme séparateur et une ligne d'en-tête obligatoire.
Le validateur (`python -m novapolis validate --data <dossier>`) rejette tout fichier non conforme, avec un message qui indique le fichier, la ligne et la cause.

## Jeux de données

| Dossier | Contenu | Nature |
|---|---|---|
| `petit/` | ~8–10 sites, résultats vérifiables à la main | Fait main |
| `realiste/` | ≥ 100 sites, documenté | À préciser : source et licence si les données sont externes, sinon mention **SYNTHÉTIQUE** |
| `genere/` | ≥ 1 000 sommets | **SYNTHÉTIQUE**, produit par `generator.py` (la graine est notée ci-dessous) |
| `tests_negatifs/` | Graphes avec circuit absorbant atteignable ou non atteignable | **ARTIFICIEL** : les poids négatifs ne sont pas des durées réelles |
| `scenarios/` | `scenarios.csv` | Fait main |

## sites.csv

| Champ | Type | Règle |
|---|---|---|
| `id` | str | unique, non vide |
| `nom` | str | |
| `type` | enum | `caserne`, `hopital`, `ecole`, `telecom`, `quartier` |
| `longitude`, `latitude` | float | |

## routes.csv (graphe orienté)

| Champ | Type | Règle |
|---|---|---|
| `u`, `v` | str | doivent exister dans `sites.csv`. Chaque ligne est un arc u→v |
| `temps_normal`, `temps_pointe` | float (min) | ≥ 0, sauf dans `tests_negatifs/` |
| `statut` | enum | `ouvert`, `ferme`, `travaux` |

Si une route est à double sens, elle s'écrit sur deux lignes : u→v et v→u.

## fibre.csv (graphe non orienté)

| Champ | Type | Règle |
|---|---|---|
| `u`, `v` | str | doivent exister dans `sites.csv` |
| `cost` | float (unité à fixer, ex. k€) | ≥ 0 |
| `statut` | enum | `ouvert`, `interdit`, `panne` |

## demandes.csv

| Champ | Type | Règle |
|---|---|---|
| `id` | str | unique |
| `origine` | str | site concerné par l'intervention (doit exister) |
| `type` | str | ex. `incendie`, `medical` |
| `priorite` | int | 1 (max) à 3 |

## scenarios/scenarios.csv

| Champ | Type | Règle |
|---|---|---|
| `scenario` | str | nom du scénario. `normal` est implicite et ne contient aucune ligne |
| `reseau` | enum | `route`, `fibre` |
| `u`, `v` | str | arc ou arête visé(e) |
| `action` | enum | `fermer`, `ouvrir`, `modifier` |
| `valeur` | str | pour `modifier` : `champ=valeur` (ex. `temps_normal=25`), vide sinon |

Les scénarios minimum à fournir sont `normal`, `fermeture_axe` et `panne_fibre`.

## Graines aléatoires

| Jeu | Commande | Graine |
|---|---|---|
| `genere/` | à compléter | à compléter |
