# Rapport : modélisation, données et architecture (partie Noam, brouillon)

> Brouillon à intégrer au rapport de 10 pages. Prévoir environ 2 pages. Les chiffres viennent de
> `python -m novapolis run-all` (`results/tables/jeux_de_donnees.csv` et `results/tables/scenarios.csv`).

## 1. Modélisation

Novapolis est décrite par **un ensemble de sites** V (casernes, hôpitaux, écoles, centres télécom, quartiers),
partagé par **deux graphes** qui n'obéissent pas aux mêmes règles :

| | Réseau routier | Réseau fibre |
|---|---|---|
| Type | orienté, G_R = (V, A) | non orienté, G_F = (V, E) |
| Élément | arc u→v : trajet autorisé dans ce sens | arête u-v : tronçon réalisable |
| Poids | `temps_normal`, `temps_pointe` (minutes, ≥ 0) | `cost` (k€, ≥ 0) |
| Indisponibilité | statut `ferme` ou `travaux` | statut `interdit` ou `panne` |
| Questions | accessibilité, itinéraires (Modules 1 à 3) | arbre couvrant, pannes (Module 4) |

Une route à double sens correspond à **deux arcs**. On peut ainsi modéliser une rue à sens unique ou une fermeture
dans un seul sens (cas du cycle orienté Q1 → Q2 → Q3 → Q1 du petit jeu). Un tronçon de fibre n'a pas de sens :
c'est une seule arête.

**Statut plutôt que suppression.** Un arc fermé n'est pas supprimé : il garde son statut et les algorithmes ne le
voient pas, car `neighbors()` et `edges()` ne renvoient que les éléments `ouvert`. Cela permet de rouvrir un arc
dans un scénario, de compter ce qui est fermé, et de retrouver « les arêtes disponibles du graphe initial » pour
réparer une panne (Module 4).

**Scénarios.** Un scénario est une liste de modifications (`fermer`, `ouvrir`, `modifier`) appliquées à une
**copie profonde** du graphe de référence. La référence n'est jamais modifiée. Les tests vérifient que ses arcs,
ses poids, ses statuts et les fichiers CSV sont identiques après l'application de chaque scénario
(`tests/test_scenario.py`). `normal` n'a aucune ligne : c'est une copie identique.

## 2. Données

| Jeu | Sites | Nature | Rôle |
|---|---|---|---|
| `petit` | 9 | fait main | vérification à la main : site isolé Q4, cycle orienté, arc fermé, arête interdite, 4 arbres minimaux de même coût |
| `realiste` | 110 | **synthétique** (profil `ville`, graine 2026) | ville en grille avec une rivière, 3 ponts, périphérique, avenues, sens uniques, travaux |
| `genere` | 1 000 | **synthétique** (graine 42, densité 0,01) | expériences et benchmarks |
| `tests_negatifs` | à fournir par Mardin | **artificiel** | circuits absorbants (les poids négatifs ne sont pas des durées) |

Le jeu réaliste n'utilise **aucune donnée externe**. C'est une ville fictive construite par règles explicites,
listées dans `data/realiste/SYNTHETIQUE.md` (vitesse par type de voie, facteur de congestion en pointe, coût de
fibre au kilomètre, surcoût sous la rivière). Ces règles sont des **hypothèses de modélisation** et non des
mesures : c'est la première limite à rappeler dans le rapport.

Les scénarios du jeu réaliste sont construits pour avoir un effet mesurable :
- `fermeture_axe` ferme 4 segments de l'avenue centrale, dont le pont central, dans les deux sens. Le trafic se
  reporte sur le pont nord, dont le temps passe à 6 min ;
- `panne_fibre` met en panne le tronçon sous le pont central. C'est la traversée de la rivière **strictement la
  moins chère**. D'après la **propriété de coupure**, l'arête de poids minimal qui traverse une coupe appartient à
  tout arbre couvrant minimal : la panne force donc un raccordement plus cher (2 740 → 2 757 k€) ;
- `zone_travaux` interdit les 15 tronçons de fibre d'un bloc au nord-est. Les sites du bloc sont isolés et le réseau
  passe à 5 composantes.

**Validation.** `python -m novapolis validate` contrôle les colonnes, les types (nombre fini, point décimal), les
énumérations, l'unicité des identifiants, les références à des sites existants, les boucles, les doublons (u,v et
v,u sont la même arête de fibre), le signe des temps (négatifs seulement dans `tests_negatifs/`) et la cohérence
des scénarios (arc visé existant, champ modifiable). Chaque problème est signalé sous la forme
`fichier, ligne N : cause`, et **toutes** les erreurs sont listées en une passe. 34 tests couvrent ces cas
(`tests/test_validator.py`).

**Reproductibilité.** Le générateur n'utilise qu'un `random.Random(graine)` local. Les mêmes paramètres redonnent
des fichiers identiques octet pour octet (testé). Un test vérifie aussi que `data/realiste/` est exactement la
sortie de la commande documentée.

## 3. Architecture

```
io/         loader.py   validator.py   writer.py      lecture, validation, écriture
graph/      graph.py    scenario.py                   structure de graphe, scénarios sur copie
algos/      traversal.py  shortest_paths.py           parcours et plus courts chemins (Mardin)
            union_find.py  mst.py                     arbres couvrants (Olivier)
analysis/   routing.py  indicators.py  benchmark.py  plots.py
generator.py                                          jeux synthétiques
cli.py                                                interface : --data, --scenario, opération
```

Règles : les algorithmes ne passent **que** par l'interface de `Graph` ; les fonctions renvoient des données et
n'affichent rien ; seul `cli.py` affiche, seul `io/writer.py` écrit. `run-all` régénère toutes les tables et
figures du rapport. Pas de chemin d'accès en dur : tout passe par `--data`.

## 4. Choix des structures de données

| Besoin | Structure | Coût |
|---|---|---|
| attributs d'un site | `dict[id, dict]` | O(1) |
| voisins de u | `dict[u, dict[v, arc]]` (listes d'adjacence) | O(deg u) |
| parcours complet (DFS, BFS) | idem | O(\|V\| + \|E\|) |
| tester ou modifier l'arc u→v (scénarios) | idem | O(1) en moyenne |
| arête non orientée | **un seul** objet partagé par `adj[u][v]` et `adj[v][u]` | fermer u-v ferme les deux sens |
| copie pour un scénario | duplication des dictionnaires et des arcs | O(\|V\| + \|E\|) |

**Pourquoi pas une matrice d'adjacence ?** Les réseaux urbains sont **creux** : le jeu généré a 1 000 sites et
environ 10 000 arcs, soit une densité de 1 %. Une matrice prendrait 10⁶ cases et lister les voisins d'un site
coûterait O(|V|), ce qui ferait passer un parcours à O(|V|²). Les listes d'adjacence gardent les complexités du
cours : O(|V| + |E|) pour DFS et BFS, O((|V| + |E|) log |V|) pour Dijkstra avec tas. Floyd-Warshall construit sa
propre matrice |V|², ce qui explique pourquoi il est réservé aux petits graphes.

**Dictionnaire plutôt que liste de couples (v, poids).** Un dictionnaire de dictionnaires garde l'ordre d'insertion
(donc le même ordre que les CSV) : les parcours et les départages à coût égal sont **déterministes**, ce qui rend les
résultats régénérables. Le test et la modification d'un arc se font en O(1), et l'absence de multi-arcs est garantie.
On paie un peu plus de mémoire qu'avec une liste, ce qui est négligeable à ces tailles.

**Plusieurs poids par arc.** Un arc garde un dictionnaire de poids nommés (`temps_normal`, `temps_pointe`). Le même
graphe sert donc aux heures creuses et à la pointe, en changeant seulement le paramètre `weight` des algorithmes.

## 5. Limites (côté données)

- Les données réaliste et générée sont synthétiques. Les temps viennent d'une distance euclidienne et d'une vitesse
  par type de voie : pas de feux, de capacité ni de congestion dynamique.
- Un seul `temps_pointe` par arc : la pointe ne dépend ni de l'heure ni du sens du trafic.
- `travaux` est traité comme une fermeture. En réalité, une route en travaux est souvent seulement ralentie (on
  pourrait la modéliser par `modifier temps_normal=...`).
- Les coûts de fibre sont des ordres de grandeur (k€/km) : pas de génie civil détaillé, pas de mutualisation avec
  des fourreaux existants, sauf sous le pont central.
