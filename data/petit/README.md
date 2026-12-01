# Petit jeu : `data/petit/` (fait main)

9 sites, vérifiables à la main. Temps en minutes, coûts en k€. Scénarios dans
`data/scenarios/scenarios.csv` (colonne `jeu = petit`).

## Sites

| id | nom | type |
|---|---|---|
| C1 | Caserne Nord | caserne |
| C2 | Caserne Sud | caserne |
| H1 | Hôpital Central | hopital |
| E1 | École Jaurès | ecole |
| T1 | Centre Télécom | telecom |
| Q1 | Quartier Gare | quartier |
| Q2 | Quartier Port | quartier |
| Q3 | Quartier Colline | quartier |
| Q4 | Quartier Isolé | quartier, **aucune route et aucune fibre** |

## Réseau routier (orienté, `temps_normal`)

```
        4            2
  C1 <=====> H1 <=====> E1
  ^|          \          |
 3||           \6        |4
  |v            v        v
  Q1 ---------2-------> Q2           <=> : double sens (une ligne par sens dans routes.csv)
  ^                      |           --> : sens unique
  |4                     |3
  +-------- Q3 <---------+
           ^||
          5||
           |v       2
           C2 <=====> T1     T1 -> Q3 (1 min) existe mais est FERMÉ
```

- Ce qu'il y a à tester : **Q4 isolé** (non atteignable, composante seule) ; **cycle orienté à sens unique**
  Q1 → Q2 → Q3 → Q1 ; un arc **fermé** (T1 → Q3) qui ne doit jamais être emprunté.
- Le graphe des 8 autres sites est fortement connexe. Q4 forme sa propre composante.

## Réseau fibre (non orienté, `cost` en k€)

| Arête | Coût | Statut |
|---|---|---|
| C1-H1 | 8 | ouvert |
| C1-Q1 | 8 | ouvert |
| H1-E1 | 6 | ouvert |
| H1-Q2 | 8 | ouvert |
| Q1-Q2 | 8 | ouvert |
| Q2-Q3 | 7 | ouvert |
| Q3-C2 | 9 | ouvert |
| C2-T1 | 5 | ouvert |
| T1-H1 | 12 | ouvert |
| E1-Q2 | 4 | **interdit** (ne doit pas être utilisé) |
| Q3-T1 | 11 | ouvert |

**Coûts égaux** : le cycle C1-Q1-Q2-H1 a quatre arêtes de coût 8. L'arbre en garde trois, ce qui donne
**4 arbres couvrants minimaux** de même coût. Kruskal et Prim peuvent en choisir deux différents.

## Résultats attendus

> Valeurs recoupées avec networkx (dans un script hors de `src/`). **À refaire à la main au kick-off**,
> puis à utiliser comme référence dans les tests de chacun.

### Scénario `normal`

| Depuis | C1 | C2 | E1 | H1 | Q1 | Q2 | Q3 | T1 | Q4 |
|---|---|---|---|---|---|---|---|---|---|
| distance depuis C1 (min) | 0 | 13 | 6 | 4 | 3 | 5 | 8 | 15 | inf |
| nombre d'arcs depuis C1 (BFS) | 0 | 4 | 2 | 1 | 1 | 2 | 3 | 5 | inf |
| distance depuis C2 (min) | 12 | 0 | 18 | 16 | 9 | 11 | 5 | 2 | inf |
| nombre d'arcs depuis C2 (BFS) | 3 | 0 | 5 | 4 | 2 | 3 | 1 | 1 | inf |

Demandes, avec la caserne la plus proche :

| Demande | Site | Caserne | Durée | Chemin |
|---|---|---|---|---|
| D1 | Q2 | C1 | 5 | C1 > Q1 > Q2 |
| D2 | Q1 | C1 | 3 | C1 > Q1 |
| D3 | Q3 | C2 | 5 | C2 > Q3 |
| D4 | E1 | C1 | 6 | C1 > H1 > E1 |
| D5 | Q4 | aucune | inf | inaccessible |

Fibre : 2 composantes ({8 sites}, {Q4}). Forêt couvrante minimale de **51 k€** (7 arêtes), par exemple
C2-T1 5, H1-E1 6, Q2-Q3 7, C1-Q1 8, Q1-Q2 8, H1-Q2 8, Q3-C2 9.

### Scénario `fermeture_axe` (C1 ↔ Q1 fermé dans les deux sens, H1 → Q2 passe à 9 min)

| Demande | Caserne | Avant | Après | Retard | Chemin après |
|---|---|---|---|---|---|
| D1 | C1 | 5 | 10 | +5 (+100 %) | C1 > H1 > E1 > Q2 |
| D2 | C1 → C2 | 3 | 9 | +6 (+200 %) | C2 > Q3 > Q1 |
| D3 | C2 | 5 | 5 | 0 | C2 > Q3 |
| D4 | C1 | 6 | 6 | 0 | C1 > H1 > E1 |
| D5 | aucune | inf | inf | inaccessible | |

La forte connexité est perdue : composantes fortement connexes {C2, Q1, Q2, Q3, T1}, {C1, E1, H1}, {Q4}.
Depuis C2, on n'atteint plus C1, H1 ni E1.

### Scénario `panne_fibre` (Q2-Q3 en panne)

Q2-Q3 (7) appartient à tout arbre minimal. Quand on le retire, l'arbre se coupe en {C1, Q1, Q2, H1, E1}
et {Q3, C2, T1}. Les arêtes qui reconnectent les deux parties sont T1-H1 (12) et E1-Q2 (4, mais interdite).
Le raccordement le moins cher est donc **T1-H1 à 12 k€**. Nouveau coût : 51 − 7 + 12 = **56 k€**, soit une
réparation à **+5 k€**.
