# Novapolis Résilience

Projet de théorie des graphes (ING-APP1-BDML, EFREI) : planification des secours et conception d'un réseau urbain résilient.
Le sujet complet est dans `consignes_projet_final.pdf`.

L'outil répond à trois questions, en s'appuyant sur deux graphes construits sur les mêmes sites :

1. Quels quartiers sont mal desservis par les casernes et les hôpitaux ? → **réseau routier**, graphe orienté pondéré par des temps.
2. Quels itinéraires recommander quand des routes sont fermées ? → **réseau routier**.
3. Comment déployer la fibre au moindre coût, avec une solution de secours en cas de panne ? → **réseau fibre**, graphe non orienté pondéré par des coûts.

> **Règle d'or du sujet.** Un résultat qui ne peut pas être **régénéré** avec les commandes de ce README, ou **expliqué** par n'importe lequel d'entre nous, n'est pas validé. La note peut être individualisée : chacun doit savoir expliquer **tous** les algorithmes, pas seulement les siens.

---

## État d'avancement (au 01/12)

| Partie | Responsable | État |
|---|---|---|
| Fondations : `Graph`, loader, validateur, scénarios, writer, générateur, CLI, jeux `petit` / `realiste` / `genere`, tests | Noam | **fait**, fusionné sur `main` (88 tests au vert) |
| Rapport : modélisation, données, architecture | Noam | brouillon dans `rapport/noam_modelisation.md` |
| Modules 1 à 3 : parcours, plus courts chemins, circuits absorbants, `data/tests_negatifs/` | Mardin | à faire : brancher `cmd_reach`, `cmd_routes`, `cmd_negcycle` dans `cli.py` |
| Modules 4 et 5, benchmarks, graphiques | Olivier | à faire : brancher `cmd_mst`, `cmd_resilience`, `cmd_bench` dans `cli.py` |

Pour démarrer : lire `data/petit/README.md` (schéma du petit jeu et résultats attendus, à vérifier à la main) et la
section « Utiliser les données dans son code » plus bas. `python -m novapolis run-all` indique quelles étapes sont
encore « en attente ».

---

## Installation

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate    |    macOS/Linux : source .venv/bin/activate
pip install -e ".[dev]"
```

Python 3.10 ou plus. Les algorithmes sont **codés à la main**. `networkx` n'est autorisé que dans `tests/`, pour comparer nos résultats.

## Utilisation (commandes cibles, à tenir à jour)

Les commandes marquées ✅ marchent déjà. Les autres répondent « pas encore implémenté » (code de sortie 3) tant que
leur responsable ne les a pas branchées.

```bash
python -m novapolis validate  --data data/petit data/realiste                 # ✅ validation (fichier, ligne, cause)
python -m novapolis info      --data data/petit --scenario fermeture_axe       # ✅ résumé du jeu et effet du scénario
python -m novapolis scenarios --data data/realiste --write                     # ✅ liste les scénarios et leurs modifications
python -m novapolis reach     --data data/realiste --scenario normal          # Module 1
python -m novapolis routes    --data data/realiste --scenario fermeture_axe --algo dijkstra   # Module 2
python -m novapolis negcycle  --data data/tests_negatifs                       # Module 3
python -m novapolis mst       --data data/realiste --scenario panne_fibre --algo kruskal      # Module 4
python -m novapolis resilience --data data/realiste                            # Module 5 : les 3 scénarios
python -m novapolis generate  --n 1000 --density 0.01 --seed 42 --out data/genere   # ✅ jeu synthétique ≥ 1000 sommets
python -m novapolis generate  --profil ville --seed 2026 --out data/realiste         # ✅ régénère le jeu réaliste (identique)
python -m novapolis bench     --seed 42 --repeats 5
python -m novapolis run-all   # ✅ régénère tout results/ ; les étapes pas encore branchées sont « en attente »
pytest                        # ✅
```

`python -m novapolis <opération> --help` détaille les options. Options communes : `--data` (dossier du jeu),
`--scenario` (défaut `normal`), `--scenarios` (autre fichier de scénarios), `--out` (défaut `results`).

### Utiliser les données dans son code (Mardin, Olivier)

```python
from novapolis.io.loader import load_dataset

ds = load_dataset("data/petit")              # valide d'abord, lève ValidationError avec le rapport complet
ds.road, ds.fibre                            # Graph orienté (temps_normal, temps_pointe) / non orienté (cost)
ds.demandes                                  # [{"id": "D1", "origine": "Q2", "type": "incendie", "priorite": 1}, ...]
ds.sites_of_type("caserne")                  # ["C1", "C2"]
road, fibre, changes = ds.scenario("fermeture_axe")   # COPIES modifiées + modifications lisibles ; ds.road intact
ds.scenarios()                               # ["normal", "fermeture_axe", "panne_fibre"]

for v, t in road.neighbors("C1", "temps_normal"): ...   # arcs ACTIFS seulement (statut "ouvert")
for u, v, cost in fibre.edges("cost"): ...              # chaque arête une seule fois, ordre déterministe
```

Interface de `Graph` : `nodes()`, `node_attrs(id)`, `neighbors(u, weight)`, `edges(weight)`, `n_nodes()`,
`n_edges()`, plus `has_node`, `has_edge`, `get_status`, `get_weight`, `all_edges()` (tous les arcs, même fermés),
`set_status`, `set_weight`, `copy()`. Les résultats attendus du petit jeu sont dans `data/petit/README.md`.

**Brancher sa sous-commande** : dans `src/novapolis/cli.py`, remplir le corps de `cmd_reach` / `cmd_routes` /
`cmd_negcycle` (Mardin) ou `cmd_mst` / `cmd_resilience` / `cmd_bench` (Olivier), marqués « À BRANCHER ». Les options
sont déjà déclarées. On affiche avec `format_table` et on écrit avec `write_csv` / `write_json` (`io/writer.py`, qui
écrit `inf` / `-inf` et les chemins `A>B>C`) dans `tables_dir(args)` ou `figures_dir(args)`. `run-all` les appelle
déjà.

---

## Arborescence

```
.
├── README.md                 # ce fichier
├── CONTRIBUTIONS.md          # relevé des contributions (livrable)
├── pyproject.toml / requirements.txt
├── data/
│   ├── FORMAT.md             # description des champs CSV : c'est le contrat des données
│   ├── petit/                # graphe vérifiable à la main
│   ├── petit/README.md       # schéma et résultats attendus du petit jeu
│   ├── realiste/             # SYNTHÉTIQUE, profil « ville » du générateur (graine 2026)
│   ├── genere/               # ≥ 1000 sommets (synthétique, non versionné, régénérable)
│   ├── tests_negatifs/       # circuits absorbants (artificiel)
│   └── scenarios/            # scenarios.csv
├── src/novapolis/
│   ├── io/                   # loader.py, validator.py, writer.py          — Noam
│   ├── graph/                # graph.py (contrat), scenario.py              — Noam
│   ├── algos/
│   │   ├── traversal.py      # DFS, BFS, cycles, accessibilité            — Mardin
│   │   ├── shortest_paths.py # Dijkstra, Bellman-Ford, Floyd-Warshall      — Mardin
│   │   ├── union_find.py     #                                            — Olivier
│   │   └── mst.py            # Kruskal, Prim, panne                       — Olivier
│   ├── analysis/
│   │   ├── routing.py        # itinéraires des demandes, avant/après       — Mardin
│   │   ├── indicators.py     # indicateurs de résilience                  — Olivier
│   │   ├── benchmark.py      #                                            — Olivier
│   │   └── plots.py          #                                            — Olivier
│   ├── generator.py          #                                            — Noam
│   └── cli.py / __main__.py  #                                            — Noam
├── tests/                    # test_<module>.py, chacun teste son code
├── results/                  # figures/ et tables/ : générés, non versionnés
└── rapport/                  # rapport de 10 pages + support de démo
```

---

## Répartition des rôles

| | Noam | Mardin | Olivier |
|---|---|---|---|
| **Rôle** | Données, graphe, scénarios, CLI | Parcours et plus courts chemins | Fibre, résilience, benchmarks |
| **Barème couvert** | Modélisation (2), reproductibilité (2), une partie des scénarios | DFS/BFS (1), chemins (4) | Kruskal/Prim/Union-Find (3), benchmarks (2), indicateurs (3) |
| **Relit le code de** | Mardin | Olivier | Noam |

### Noam : données, structure de graphe, scénarios, CLI

C'est la fondation dont dépendent les deux autres, donc **`Graph` doit être fini en premier**.

- [x] **`graph/graph.py`** : implémenter l'interface déjà définie (listes d'adjacence, `copy()` profonde). La justification du choix des structures de données va dans le rapport.
- [x] **`io/loader.py`** : charger les 5 CSV en un `Graph` routier, un `Graph` fibre et la liste des demandes.
- [x] **`io/validator.py`** :
  - colonnes présentes et bien typées ;
  - identifiants **uniques** ;
  - arcs et arêtes vers un site **inexistant** rejetés avec un message explicite (fichier, ligne, id fautif) ;
  - temps négatifs refusés hors de `tests_negatifs/`.
- [x] **`graph/scenario.py`** : appliquer les scénarios sur une **copie**. Un test doit vérifier que le graphe de base est inchangé après l'application.
- [x] **Données** :
  - `data/petit/` (~8–10 sites, avec au moins un site isolé et un cycle orienté) ;
  - `data/realiste/` (≥ 100 sites, documenté, source et licence si les données sont externes) ;
  - `data/scenarios/scenarios.csv` avec `fermeture_axe` et `panne_fibre` (+ `zone_travaux` sur le réaliste).
- [x] **`generator.py`** : génération de ≥ 1000 sommets avec une densité paramétrable et une **graine fixée**. Les données sont marquées comme synthétiques.
- [x] **`cli.py`** : `--data`, `--scenario`, `--op` (ou sous-commandes) et `run-all`. Les deux autres branchent leurs fonctions dessus.
- [x] Tests : `test_validator.py`, `test_graph.py`, `test_scenario.py` (+ `test_loader.py`, `test_generator.py`, `test_cli.py`).
- [ ] Rapport : modélisation, format des données, architecture, choix des structures (brouillon : `rapport/noam_modelisation.md`).

### Mardin : Modules 1, 2 et 3 (parcours et plus courts chemins)

- [ ] **`algos/traversal.py`** (Module 1) :
  - DFS et BFS ;
  - sites accessibles depuis **une ou plusieurs** casernes ;
  - composantes connexes du réseau fibre ;
  - chemin qui minimise le **nombre d'arcs** (BFS) ;
  - détection de **cycles orientés** ;
  - sites isolés ou non atteignables.
  - ⚠️ Dans le rapport, bien distinguer **accessibilité depuis une source**, **connexité** et **connexité forte**, et dire quelle notion est utilisée pour chaque indicateur.
- [ ] **`algos/shortest_paths.py`** (Modules 2 et 3) :
  - Dijkstra (tas binaire `heapq`), Bellman-Ford, Floyd-Warshall ;
  - reconstruction du chemin complet (prédécesseurs) ;
  - **circuits absorbants** : les détecter et dire s'ils sont **atteignables depuis la source**. Une distance qui peut diminuer indéfiniment s'affiche `-inf`, jamais comme un nombre fini.
- [ ] **`data/tests_negatifs/`** : un graphe avec circuit absorbant atteignable et un avec circuit absorbant **non** atteignable.
- [ ] **`analysis/routing.py`** : pour chaque demande, choisir la caserne retenue (règle à documenter, ex. la plus proche). Calculer :
  - le coût **avant et après** perturbation ;
  - le retard **absolu et relatif** ;
  - `accessible` / `inaccessible` ;
  - le chemin, sa durée, son nombre d'arcs et les fermetures appliquées.
- [ ] **Comparer** Dijkstra, Bellman-Ford et Floyd-Warshall sur les mêmes instances : ils doivent donner les mêmes distances.
- [ ] Tests : `test_traversal.py`, `test_shortest_paths.py` (petit graphe calculé à la main, cas des circuits absorbants, comparaison avec networkx).
- [ ] Rapport : Modules 1 à 3 et **limites du modèle** (un plus court chemin ne garantit pas une intervention réaliste).

### Olivier : Modules 4 et 5, benchmarks

- [ ] **`algos/union_find.py`** : union par rang et compression de chemin.
- [ ] **`algos/mst.py`** (Module 4) :
  - Kruskal et Prim (tas binaire) ;
  - **forêt couvrante** si le graphe n'est pas connexe ;
  - afficher les tronçons choisis, le coût total et les composantes non raccordées ;
  - comparer les deux algorithmes : même coût total, mais arbres pouvant différer ;
  - **coûts égaux** : départage déterministe, et explication de pourquoi plusieurs arbres couvrants minimaux peuvent exister ;
  - **panne** : retirer un tronçon de l'arbre, ce qui le coupe en deux composantes. Trouver l'arête **la moins chère qui reconnecte** les deux, parmi les arêtes disponibles du graphe initial.
- [ ] **`analysis/indicators.py`** (Module 5) : pour `normal`, `fermeture_axe` et `panne_fibre`, au moins 2 indicateurs parmi :
  - demandes devenues inaccessibles ;
  - hausse moyenne et maximale du temps ;
  - nombre de composantes fibre ;
  - coût de réparation ;
  - % de sites sensibles accessibles.
  - Visez-en 3 ou 4.
- [ ] **`analysis/benchmark.py`** :
  - DFS/BFS, Kruskal, Prim, Dijkstra et Bellman-Ford sur plusieurs **tailles et densités** ;
  - Floyd-Warshall sur des tailles plus petites seulement, en expliquant pourquoi (O(V³)) ;
  - **≥ 5 répétitions**, moyenne (et écart-type) ;
  - **graines fixées et documentées** ;
  - temps de chargement, de génération et d'affichage **exclus** de la mesure (`time.perf_counter` autour de l'appel seul).
- [ ] **`analysis/plots.py`** : **au moins 3 graphiques** avec unités, légendes et titres. Comparer aux complexités théoriques et discuter les écarts.
- [ ] Tests : `test_union_find.py`, `test_mst.py` (coûts égaux, graphe non connexe, panne).
- [ ] Rapport : Module 4, résultats du Module 5, benchmarks et analyse critique.

### Ensemble

- [ ] **Kick-off (avant de coder)** :
  - valider l'interface de `graph.py` et `data/FORMAT.md` ;
  - remplir `data/petit/` ;
  - calculer **à la main** les résultats attendus (BFS, distances, MST). Ils servent de référence aux tests de tout le monde.
- [ ] Relecture croisée de chaque PR, selon le tableau plus haut.
- [ ] Rapport de 10 pages : méthodes, résultats, limites, recommandations.
- [ ] Démo de 10 minutes : un script de commandes prêt, testé sur une machine propre.
- [ ] `CONTRIBUTIONS.md` rempli honnêtement par chacun.

---

## Conventions d'équipe

**Git**
- `main` doit toujours fonctionner. On ne pousse pas directement dessus.
- Une branche par tâche : `noam/validator`, `mardin/dijkstra`, `olivier/kruskal`…
- Une Pull Request par branche, relue par la personne indiquée dans le tableau des rôles. On merge seulement si `pytest` passe.
- Messages de commit courts, à l'impératif : `Ajoute Bellman-Ford avec détection de circuit absorbant`.

**Code**
- Les algorithmes n'utilisent **que** l'interface de `Graph`. On n'accède pas aux attributs internes.
- Les fonctions renvoient des données (dict, listes) et n'affichent rien. L'affichage se fait dans `cli.py` et l'écriture dans `io/writer.py`.
- Chaque fonction publique a une docstring : ce qu'elle fait, sa complexité, ce qu'elle renvoie quand il n'y a pas de chemin.
- Pour « pas de chemin », on utilise `math.inf`. Pour un circuit absorbant, on utilise `-math.inf`.
- Aucun chemin en dur : tout passe par `--data`.

**Reproductibilité**
- Toute figure ou table du rapport sort de `python -m novapolis run-all`.
- Toute graine est un paramètre et est notée dans `data/FORMAT.md` ou dans le rapport.

---

## Checklist finale du rendu

- [ ] Code organisé en modules, `pytest` au vert.
- [x] Données d'exemple, `FORMAT.md` et générateur reproductible (reste `data/tests_negatifs/`, Mardin).
- [x] Trois jeux de données : petit, réaliste (≥ 100) et généré (≥ 1000), avec le synthétique marqué comme tel.
- [x] Validateur avec messages explicites.
- [x] Trois scénarios appliqués sur des copies, avec la référence inchangée.
- [ ] README avec des commandes qui marchent sur une installation neuve.
- [ ] Au moins 3 graphiques avec unités et légendes.
- [ ] Rapport de 10 pages.
- [ ] Démo de 10 minutes.
- [ ] `CONTRIBUTIONS.md`.

## Barème (rappel)

| Critère | Pts |
|---|---|
| Modélisation, validation des données et architecture | 2 |
| DFS/BFS et diagnostic d'accessibilité | 1 |
| Dijkstra, Bellman-Ford, Floyd-Warshall et chemins | 4 |
| Kruskal, Prim, Union-Find et analyse des pannes | 3 |
| Scénarios et indicateurs de résilience | 3 |
| Tests, robustesse et reproductibilité | 2 |
| Benchmarks et analyse critique | 2 |
| Rapport, démonstration et contribution individuelle | 3 |
