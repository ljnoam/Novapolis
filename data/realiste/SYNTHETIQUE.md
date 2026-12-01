# Jeu de données SYNTHÉTIQUE — profil `ville`

Ces données sont **générées aléatoirement** par `src/novapolis/generator.py`.
Elles ne décrivent aucune ville réelle (coordonnées fictives autour de 2,0° E / 47,0° N).
Aucune source externe, aucune licence tierce.

## Régénérer

```bash
python -m novapolis generate --profil ville --seed 2026 --out data/realiste
```

## Paramètres et résultat

| Clé | Valeur |
|---|---|
| profil | ville |
| graine | 2026 |
| sites | 110 |
| grille | 10 x 11, îlots de 400 m |
| arcs_routes | 364 |
| aretes_fibre | 222 |
| demandes | 30 |

## Modèle

Grille de 10 x 11 carrefours. La rivière Nova coule entre les colonnes 6 et 7 ; les routes ne la franchissent qu'aux ponts des lignes [1, 5, 8]. Périphérique (bordure, 70 km/h), avenues (ligne 5 et colonne 4, 45 km/h), rues (25 km/h, 15 % à sens unique, 3 en travaux). temps_normal = distance / vitesse × U(0,9 ; 1,3) ; temps_pointe = temps_normal × un facteur de congestion par type de voie. Fibre : coût = distance × 70 k€/km × U(0,8 ; 1,2) (95 k€/km en diagonale, ×4 sous la rivière hors des ponts, ×0,3 sous le pont central grâce à un fourreau existant) ; deux tronçons interdits au sud-ouest. Ces choix sont des hypothèses de modélisation, pas des mesures.
