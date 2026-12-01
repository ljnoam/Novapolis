"""Générateur reproductible de graphes synthétiques (>= 1000 sommets), graine en paramètre.

Deux profils, tous deux **SYNTHÉTIQUES** (un fichier ``SYNTHETIQUE.md`` est écrit à côté des CSV,
et chaque site a le préfixe ``SYN-`` dans son nom pour le profil aléatoire) :

``aleatoire`` (benchmarks, ``data/genere/``)
    n sites tirés uniformément dans un carré. On construit d'abord un **arbre couvrant aléatoire**
    (chaque site i se raccorde au plus proche de quelques sites déjà placés) : ses arêtes donnent
    des routes à double sens et des tronçons de fibre, donc les deux réseaux sont connexes (et le
    routier fortement connexe). On ajoute ensuite des arcs / arêtes tirés au hasard, sans doublon
    ni boucle, jusqu'à atteindre la densité demandée :
      - routes (orienté)   : densité = |A| / (n (n - 1)) ;
      - fibre (non orienté) : densité = |E| / (n (n - 1) / 2).
    L'arbre impose un minimum (2 (n-1) arcs, n-1 arêtes) : si la densité demandée est plus faible,
    la densité effective est notée dans ``SYNTHETIQUE.md``.

``ville`` (jeu réaliste, ``data/realiste/``)
    Une ville en grille (10 x 11 = 110 sites, îlots de 400 m), traversée par une rivière (la Nova)
    franchissable seulement par 3 ponts. Périphérique rapide en bordure, avenues centrales,
    rues dont certaines à sens unique ou en travaux. La fibre suit les rues ; traverser la rivière
    hors d'un pont coûte 4 fois plus cher, sous le pont central (fourreau existant) 0,3 fois.
    Scénarios fournis : ``fermeture_axe`` (avenue centrale et pont central fermés),
    ``panne_fibre`` (tronçon sous le pont central en panne, il est dans tout ACM) et
    ``zone_travaux`` (zone interdite au nord-est).

Les mêmes paramètres et la même graine donnent **exactement** les mêmes fichiers (``random.Random``
local, aucun appel à l'horloge). Complexité : O(n + m) en temps et en mémoire, sauf pour une
densité > 30 % où l'on énumère les paires candidates (O(n²)).

Responsable : Noam
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from .io.writer import write_csv

LON0, LAT0 = 2.0, 47.0  # origine fictive de Novapolis (pas une vraie ville)
KM_PER_DEG_LAT = 111.0
KM_PER_DEG_LON = 111.0 * math.cos(math.radians(LAT0))

SITE_FIELDS = ["id", "nom", "type", "longitude", "latitude"]
ROUTE_FIELDS = ["u", "v", "temps_normal", "temps_pointe", "statut"]
FIBRE_FIELDS = ["u", "v", "cost", "statut"]
DEMANDE_FIELDS = ["id", "origine", "type", "priorite"]
SCENARIO_FIELDS = ["scenario", "reseau", "u", "v", "action", "valeur", "jeu"]
DEMANDE_TYPES = ("incendie", "medical", "accident")


# ---------------------------------------------------------------------------
# Outils communs
# ---------------------------------------------------------------------------
def _lonlat(x_km: float, y_km: float) -> tuple[str, str]:
    return f"{LON0 + x_km / KM_PER_DEG_LON:.6f}", f"{LAT0 + y_km / KM_PER_DEG_LAT:.6f}"


def _dist(p: tuple[float, float], q: tuple[float, float]) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


def _minutes(dist_km: float, speed_kmh: float, factor: float = 1.0) -> float:
    """Temps de parcours en minutes, au moins 0,5 min (intersections, démarrage)."""
    return round(max(0.5, dist_km / speed_kmh * 60.0 * factor), 2)


def _sample_pairs(n: int, m: int, directed: bool, rng: random.Random, exclude: set) -> list[tuple[int, int]]:
    """Tire ``m`` paires distinctes (i, j), i != j, absentes de ``exclude``.

    Non orienté : paires normalisées (min, max). Rejet aléatoire si la densité visée est faible,
    énumération + ``rng.sample`` sinon (évite une boucle de rejet très lente près de 100 %).
    """
    total = n * (n - 1) if directed else n * (n - 1) // 2
    m = max(0, min(m, total - len(exclude)))
    if m == 0:
        return []
    chosen: list[tuple[int, int]] = []
    if m + len(exclude) <= 0.3 * total:
        seen = set(exclude)
        while len(chosen) < m:
            i, j = rng.randrange(n), rng.randrange(n)
            if i == j:
                continue
            key = (i, j) if directed else (min(i, j), max(i, j))
            if key not in seen:
                seen.add(key)
                chosen.append(key)
        return chosen
    if directed:
        candidates = [(i, j) for i in range(n) for j in range(n) if i != j and (i, j) not in exclude]
    else:
        candidates = [(i, j) for i in range(n) for j in range(i + 1, n) if (i, j) not in exclude]
    return rng.sample(candidates, m)


def _assign_types(n: int, rng: random.Random) -> list[str]:
    counts = {
        "caserne": max(1, round(0.03 * n)),
        "hopital": max(1, round(0.02 * n)),
        "telecom": max(1, round(0.01 * n)),
        "ecole": round(0.08 * n),
    }
    types = []
    for t, k in counts.items():
        types += [t] * k
    types = types[:n] + ["quartier"] * max(0, n - len(types))
    rng.shuffle(types)
    return types


def _demandes(site_ids: list[str], types: list[str], k: int, rng: random.Random) -> list[dict]:
    candidates = [s for s, t in zip(site_ids, types) if t in ("quartier", "ecole")] or list(site_ids)
    rows = []
    for i in range(k):
        rows.append({
            "id": f"D{i + 1:03d}",
            "origine": rng.choice(candidates),
            "type": rng.choice(DEMANDE_TYPES),
            "priorite": str(rng.choice((1, 1, 2, 2, 2, 3))),
        })
    return rows


def write_dataset(data: dict, out_dir: str | Path) -> Path:
    """Écrit sites / routes / fibre / demandes / scenarios.csv + SYNTHETIQUE.md dans ``out_dir``."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(data["sites"], out / "sites.csv", SITE_FIELDS)
    write_csv(data["routes"], out / "routes.csv", ROUTE_FIELDS)
    write_csv(data["fibre"], out / "fibre.csv", FIBRE_FIELDS)
    write_csv(data["demandes"], out / "demandes.csv", DEMANDE_FIELDS)
    write_csv(data["scenarios"], out / "scenarios.csv", SCENARIO_FIELDS)
    meta = data["meta"]
    lines = [
        f"# Jeu de données SYNTHÉTIQUE — profil `{meta['profil']}`",
        "",
        "Ces données sont **générées aléatoirement** par `src/novapolis/generator.py`.",
        "Elles ne décrivent aucune ville réelle (coordonnées fictives autour de 2,0° E / 47,0° N).",
        "Aucune source externe, aucune licence tierce.",
        "",
        "## Régénérer",
        "",
        "```bash",
        meta["commande"],
        "```",
        "",
        "## Paramètres et résultat",
        "",
        "| Clé | Valeur |",
        "|---|---|",
    ]
    lines += [f"| {k} | {v} |" for k, v in meta.items() if k not in ("commande", "description")]
    if meta.get("description"):
        lines += ["", "## Modèle", "", meta["description"]]
    (out / "SYNTHETIQUE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------------------
# Profil aléatoire (benchmarks)
# ---------------------------------------------------------------------------
def generate_random(n: int, density: float, seed: int, jeu: str = "genere", fibre_density: float | None = None) -> dict:
    """Jeu synthétique de ``n`` sites : dict avec sites, routes, fibre, demandes, scenarios, meta.

    ``density`` : densité du réseau routier orienté ; ``fibre_density`` : celle de la fibre
    (par défaut la même). Lève ``ValueError`` si n < 2 ou si une densité n'est pas dans [0, 1].
    """
    if n < 2:
        raise ValueError("n doit valoir au moins 2")
    fibre_density = density if fibre_density is None else fibre_density
    for d in (density, fibre_density):
        if not 0 <= d <= 1:
            raise ValueError(f"densité {d} hors de [0, 1]")
    rng = random.Random(seed)
    side = 0.6 * math.sqrt(n)  # ~0,36 km² par site
    pts = [(rng.uniform(0, side), rng.uniform(0, side)) for _ in range(n)]
    ids = [f"S{i:05d}" for i in range(n)]
    types = _assign_types(n, rng)

    sites = []
    for i in range(n):
        lon, lat = _lonlat(*pts[i])
        sites.append({"id": ids[i], "nom": f"SYN-{types[i]}-{i}", "type": types[i], "longitude": lon, "latitude": lat})

    # Arbre couvrant aléatoire « de proximité » : i se raccorde au plus proche de <= 8 sites déjà placés.
    parent = [-1] * n
    tree: list[tuple[int, int]] = []
    for i in range(1, n):
        cands = rng.sample(range(i), min(i, 8))
        j = min(cands, key=lambda c: (_dist(pts[i], pts[c]), c))
        parent[i] = j
        tree.append((j, i))

    routes, arcs = [], set()
    for a, b in tree:
        for u, v in ((a, b), (b, a)):
            arcs.add((u, v))
            tn = _minutes(_dist(pts[u], pts[v]), 30)
            routes.append({"u": ids[u], "v": ids[v], "temps_normal": f"{tn:g}",
                           "temps_pointe": f"{round(tn * rng.uniform(1.1, 1.8), 2):g}", "statut": "ouvert"})
    m_road = round(density * n * (n - 1))
    for u, v in _sample_pairs(n, m_road - len(arcs), True, rng, arcs):
        tn = _minutes(_dist(pts[u], pts[v]), 50)  # liaisons longues : voies rapides
        routes.append({"u": ids[u], "v": ids[v], "temps_normal": f"{tn:g}",
                       "temps_pointe": f"{round(tn * rng.uniform(1.1, 1.8), 2):g}", "statut": "ouvert"})

    fibre, fedges = [], set()
    for a, b in tree:
        fedges.add((min(a, b), max(a, b)))
    m_fibre = round(fibre_density * n * (n - 1) / 2)
    extra_f = _sample_pairs(n, m_fibre - len(fedges), False, rng, fedges)
    for a, b in sorted(fedges) + extra_f:
        cost = round(5 + _dist(pts[a], pts[b]) * rng.uniform(40, 80))  # k€, arrondi -> coûts égaux possibles
        fibre.append({"u": ids[a], "v": ids[b], "cost": str(cost), "statut": "ouvert"})

    # Scénarios : on coupe les arêtes de l'arbre les plus « centrales » (celles qui séparent
    # l'arbre en deux parts les plus équilibrées) : ce sont les axes qui portent le plus de trajets.
    size = [1] * n
    for i in range(n - 1, 0, -1):
        size[parent[i]] += size[i]
    central = sorted(range(1, n), key=lambda i: (-min(size[i], n - size[i]), i))
    scenarios = []
    for i in central[:3]:
        for u, v in ((parent[i], i), (i, parent[i])):
            scenarios.append({"scenario": "fermeture_axe", "reseau": "route", "u": ids[u], "v": ids[v],
                              "action": "fermer", "valeur": "", "jeu": jeu})
    for i in central[:2]:
        scenarios.append({"scenario": "panne_fibre", "reseau": "fibre", "u": ids[parent[i]], "v": ids[i],
                          "action": "fermer", "valeur": "", "jeu": jeu})

    k = max(5, n // 20)
    meta = {
        "profil": "aleatoire",
        "graine": seed,
        "sites": n,
        "densite_demandee_routes": density,
        "densite_effective_routes": round(len(routes) / (n * (n - 1)), 6),
        "arcs_routes": len(routes),
        "densite_demandee_fibre": fibre_density,
        "densite_effective_fibre": round(len(fibre) / (n * (n - 1) / 2), 6),
        "aretes_fibre": len(fibre),
        "demandes": k,
        "commande": f"python -m novapolis generate --n {n} --density {density:g} --seed {seed} --out data/{jeu}",
        "description": (
            "Sites uniformes dans un carré de côté 0,6·√n km ; arbre couvrant de proximité (routes à double "
            "sens à 30 km/h, fibre) puis arcs/arêtes aléatoires (voies rapides à 50 km/h). "
            "temps_pointe = temps_normal × U(1,1 ; 1,8). Coût fibre = 5 + distance × U(40 ; 80) k€, arrondi. "
            "Scénarios : fermeture des 3 axes les plus centraux de l'arbre (2 sens), panne des 2 tronçons "
            "de fibre les plus centraux."
        ),
    }
    return {"sites": sites, "routes": routes, "fibre": fibre, "demandes": _demandes(ids, types, k, rng),
            "scenarios": scenarios, "meta": meta}


# ---------------------------------------------------------------------------
# Profil ville (jeu réaliste)
# ---------------------------------------------------------------------------
QUARTIER_NAMES = (
    "Lilas", "Tilleuls", "Forge", "Moulin", "Halles", "Verrerie", "Prairie", "Canal", "Remparts", "Gare",
    "Carmes", "Saules", "Arsenal", "Bastide", "Clos", "Vignes", "Tanneurs", "Pêcheurs", "Plateau", "Coteaux",
)


def generate_city(seed: int = 2026, rows: int = 10, cols: int = 11, jeu: str = "realiste") -> dict:
    """Ville synthétique en grille ``rows`` x ``cols`` (>= 100 sites par défaut). Voir l'en-tête du module."""
    if rows < 4 or cols < 6:
        raise ValueError("la ville doit faire au moins 4 x 6 îlots")
    rng = random.Random(seed)
    step = 0.4  # km entre deux carrefours
    river = cols * 2 // 3 - 1  # la Nova coule entre les colonnes river et river + 1
    bridges = {1, rows // 2, rows - 2}
    center_row = rows // 2

    def sid(r, c):
        return f"N{r:02d}{c:02d}"

    pos = {(r, c): (c * step + rng.uniform(-0.05, 0.05), r * step + rng.uniform(-0.05, 0.05))
           for r in range(rows) for c in range(cols)}

    # Types : casernes et hôpitaux répartis sur les deux rives, le reste au hasard.
    types = {rc: "quartier" for rc in pos}
    fixed = {
        "caserne": [(1, 1), (rows - 2, 3), (center_row, river - 1), (2, cols - 2), (rows - 2, cols - 1)],
        "hopital": [(center_row - 1, 2), (rows - 3, river), (center_row, cols - 2)],
        "telecom": [(0, 0), (center_row, river), (rows - 1, cols - 1)],
    }
    for t, cells in fixed.items():
        for rc in cells:
            types[rc] = t
    free = [rc for rc in pos if types[rc] == "quartier"]
    for rc in rng.sample(free, 10):
        types[rc] = "ecole"

    sites = []
    counters: dict[str, int] = {}
    labels = {"caserne": "Caserne", "hopital": "Hôpital", "ecole": "École", "telecom": "Centre télécom", "quartier": "Quartier"}
    for (r, c) in sorted(pos):
        t = types[(r, c)]
        counters[t] = counters.get(t, 0) + 1
        bank = "Rive Est" if c > river else "Rive Ouest"
        name = f"{labels[t]} {QUARTIER_NAMES[(r * cols + c) % len(QUARTIER_NAMES)]} {counters[t]} ({bank})"
        lon, lat = _lonlat(*pos[(r, c)])
        sites.append({"id": sid(r, c), "nom": name, "type": t, "longitude": lon, "latitude": lat})

    # Rues : voisins de grille. Pas de rue qui traverse la rivière hors des ponts.
    def kind(a, b):
        (r1, c1), (r2, c2) = a, b
        if (r1 == r2 and r1 in (0, rows - 1)) or (c1 == c2 and c1 in (0, cols - 1)):
            return "periph"
        if (r1 == r2 == center_row) or (c1 == c2 == cols // 2 - 1):
            return "avenue"
        return "rue"

    speed = {"periph": 70, "avenue": 45, "rue": 25}
    peak = {"periph": (1.6, 2.2), "avenue": (1.5, 2.0), "rue": (1.1, 1.4)}
    segments = []
    for r in range(rows):
        for c in range(cols):
            if c + 1 < cols and (c != river or r in bridges):
                segments.append(((r, c), (r, c + 1)))
            if r + 1 < rows:
                segments.append(((r, c), (r + 1, c)))

    routes = []
    streets = [s for s in segments if kind(*s) == "rue" and not (s[0][1] == river and s[1][1] == river + 1)]
    one_way = set(rng.sample(streets, round(0.15 * len(streets))))
    works = set(rng.sample([s for s in streets if s not in one_way], 3))
    for a, b in segments:
        k = kind(a, b)
        d = _dist(pos[a], pos[b])
        directions = [(a, b), (b, a)]
        if (a, b) in one_way:
            directions = [rng.choice(directions)]
        for u, v in directions:
            tn = _minutes(d, speed[k], rng.uniform(0.9, 1.3))
            tp = round(tn * rng.uniform(*peak[k]), 2)
            statut = "travaux" if (a, b) in works else "ouvert"
            routes.append({"u": sid(*u), "v": sid(*v), "temps_normal": f"{tn:g}", "temps_pointe": f"{tp:g}", "statut": statut})

    # Fibre : suit la grille (y compris sous la rivière, 4 fois plus cher hors des ponts) + quelques diagonales.
    fibre = []
    for r in range(rows):
        for c in range(cols):
            for (r2, c2), base in (((r, c + 1), 70), ((r + 1, c), 70), ((r + 1, c + 1), 95)):
                if r2 >= rows or c2 >= cols:
                    continue
                if (r2, c2) == (r + 1, c + 1) and rng.random() > 0.2:
                    continue
                crosses = c <= river < c2
                factor = 4 if crosses and not (r in bridges and r2 == r) else 1
                if crosses and r == r2 == center_row:
                    factor = 0.3  # fourreau existant sous le pont central : traversée la moins chère
                cost = round(_dist(pos[(r, c)], pos[(r2, c2)]) * base * factor * rng.uniform(0.8, 1.2))
                fibre.append({"u": sid(r, c), "v": sid(r2, c2), "cost": str(cost), "statut": "ouvert"})
    # Une emprise non autorisée dans la base : deux tronçons interdits au sud-ouest.
    for row in fibre:
        if (row["u"], row["v"]) in ((sid(rows - 1, 1), sid(rows - 1, 2)), (sid(rows - 2, 1), sid(rows - 1, 1))):
            row["statut"] = "interdit"

    # Scénarios.
    scenarios = []
    for c in range(river - 2, river + 2):  # avenue centrale, pont central compris
        a, b = sid(center_row, c), sid(center_row, c + 1)
        for u, v in ((a, b), (b, a)):
            scenarios.append({"scenario": "fermeture_axe", "reseau": "route", "u": u, "v": v,
                              "action": "fermer", "valeur": "", "jeu": jeu})
    scenarios.append({"scenario": "fermeture_axe", "reseau": "route", "u": sid(1, river), "v": sid(1, river + 1),
                      "action": "modifier", "valeur": "temps_normal=6", "jeu": jeu})  # report de trafic sur le pont nord
    # Panne du tronçon sous le pont central. C'est la traversée de la rivière strictement la moins
    # chère : par la propriété de coupure, il appartient à TOUT arbre couvrant minimal, donc sa
    # panne oblige à un raccordement de secours plus coûteux.
    scenarios.append({"scenario": "panne_fibre", "reseau": "fibre", "u": sid(center_row, river),
                      "v": sid(center_row, river + 1), "action": "fermer", "valeur": "", "jeu": jeu})
    for row in fibre:  # zone de travaux : tout tronçon qui touche le bloc nord-est (2 x 2 îlots)
        cells = {sid(r, c) for r in (rows - 3, rows - 2) for c in (cols - 3, cols - 2)}
        if row["u"] in cells or row["v"] in cells:
            scenarios.append({"scenario": "zone_travaux", "reseau": "fibre", "u": row["u"], "v": row["v"],
                              "action": "fermer", "valeur": "statut=interdit", "jeu": jeu})

    ids = [s["id"] for s in sites]
    demandes = _demandes(ids, [s["type"] for s in sites], 30, rng)
    meta = {
        "profil": "ville",
        "graine": seed,
        "sites": len(sites),
        "grille": f"{rows} x {cols}, îlots de {step * 1000:.0f} m",
        "arcs_routes": len(routes),
        "aretes_fibre": len(fibre),
        "demandes": len(demandes),
        "commande": f"python -m novapolis generate --profil ville --seed {seed} --out data/{jeu}",
        "description": (
            f"Grille de {rows} x {cols} carrefours. La rivière Nova coule entre les colonnes {river} et {river + 1} ; "
            f"les routes ne la franchissent qu'aux ponts des lignes {sorted(bridges)}. Périphérique (bordure, 70 km/h), "
            f"avenues (ligne {center_row} et colonne {cols // 2 - 1}, 45 km/h), rues (25 km/h, 15 % à sens unique, "
            "3 en travaux). temps_normal = distance / vitesse × U(0,9 ; 1,3) ; temps_pointe = temps_normal × "
            "un facteur de congestion par type de voie. Fibre : coût = distance × 70 k€/km × U(0,8 ; 1,2) "
            "(95 k€/km en diagonale, ×4 sous la rivière hors des ponts, ×0,3 sous le pont central grâce à un "
            "fourreau existant) ; deux tronçons interdits au sud-ouest. "
            "Ces choix sont des hypothèses de modélisation, pas des mesures."
        ),
    }
    return {"sites": sites, "routes": routes, "fibre": fibre, "demandes": demandes, "scenarios": scenarios, "meta": meta}


def generate(n: int = 1000, density: float = 0.01, seed: int = 42, out: str | Path = "data/genere",
             profil: str = "aleatoire", fibre_density: float | None = None) -> dict:
    """Génère et écrit un jeu ; renvoie ses métadonnées (utilisé par la CLI et les benchmarks)."""
    jeu = Path(out).name
    if profil == "aleatoire":
        data = generate_random(n, density, seed, jeu=jeu, fibre_density=fibre_density)
    elif profil == "ville":
        data = generate_city(seed=seed, jeu=jeu)
    else:
        raise ValueError(f"profil inconnu {profil!r} (attendu : aleatoire, ville)")
    write_dataset(data, out)
    return data["meta"]
