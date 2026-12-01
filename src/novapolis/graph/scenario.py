"""Application des scénarios (fermetures, modifications) sur une COPIE du graphe de base.

Format : voir data/FORMAT.md (scenarios.csv).

Règles :
- ``normal`` est implicite : aucune ligne, le graphe renvoyé est une copie identique ;
- ``fermer`` : l'arc/arête passe au statut ``ferme`` (route) ou ``panne`` (fibre), ou au statut
  donné dans ``valeur`` (``statut=travaux``, ``statut=interdit``...) ;
- ``ouvrir`` : l'arc/arête repasse ``ouvert`` ;
- ``modifier`` : ``valeur`` vaut ``champ=nombre`` (route : ``temps_normal`` / ``temps_pointe`` ;
  fibre : ``cost``) ;
- la colonne optionnelle ``jeu`` restreint une ligne à un jeu de données (nom du dossier,
  ex. ``petit``) ; vide ou ``*`` = tous les jeux ;
- une ligne qui vise un arc inexistant lève ``ValueError`` (fichier, ligne, arc) : un scénario
  qui ne s'applique pas ne doit pas passer inaperçu.

Le graphe ``base`` n'est JAMAIS modifié : tout se fait sur ``base.copy()``.

Responsable : Noam
"""

from __future__ import annotations

import csv
from pathlib import Path

from .graph import Graph

NORMAL = "normal"
NETWORKS = ("route", "fibre")
ACTIONS = ("fermer", "ouvrir", "modifier")
#: Statut par défaut d'une fermeture, selon le réseau.
DEFAULT_CLOSED = {"route": "ferme", "fibre": "panne"}
#: Statuts autorisés (cf. FORMAT.md) et poids modifiables, par réseau.
STATUSES = {"route": ("ouvert", "ferme", "travaux"), "fibre": ("ouvert", "interdit", "panne")}
WEIGHTS = {"route": ("temps_normal", "temps_pointe"), "fibre": ("cost",)}
REQUIRED_COLUMNS = ("scenario", "reseau", "u", "v", "action", "valeur")


def read_actions(path: str | Path, dataset: str | None = None) -> list[dict]:
    """Lignes de scenarios.csv (dicts, avec ``ligne`` = numéro de ligne dans le fichier).

    Si ``dataset`` est donné et que la colonne ``jeu`` existe, ne garde que les lignes de ce
    jeu (ou sans jeu). Ne valide pas le contenu : c'est le rôle de ``io/validator.py``.
    """
    path = Path(path)
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} : colonnes manquantes {missing}")
        rows = []
        for line_no, row in enumerate(reader, start=2):
            row = {k: (val or "").strip() for k, val in row.items() if k is not None}
            jeu = row.get("jeu", "")
            if dataset is not None and jeu not in ("", "*", dataset):
                continue
            row["ligne"] = line_no
            rows.append(row)
    return rows


def list_scenarios(path: str, dataset: str | None = None) -> list[str]:
    """Noms des scénarios disponibles dans scenarios.csv ("normal" est toujours disponible).

    Ordre : ``normal`` puis l'ordre de première apparition dans le fichier.
    """
    names = [NORMAL]
    if path is not None and Path(path).exists():
        for row in read_actions(path, dataset):
            if row["scenario"] and row["scenario"] not in names:
                names.append(row["scenario"])
    return names


def parse_valeur(valeur: str) -> tuple[str, str]:
    """``"champ=valeur"`` -> ``("champ", "valeur")`` ; ``ValueError`` si le format est faux."""
    if "=" not in valeur:
        raise ValueError(f"valeur {valeur!r} : format attendu champ=valeur")
    champ, _, val = valeur.partition("=")
    champ, val = champ.strip(), val.strip()
    if not champ or not val:
        raise ValueError(f"valeur {valeur!r} : format attendu champ=valeur")
    return champ, val


def apply_scenario(
    base: Graph, scenario: str, network: str, path: str | None, dataset: str | None = None
) -> tuple[Graph, list[str]]:
    """Renvoie (copie modifiée, liste lisible des modifications appliquées).

    network : "route" ou "fibre". Le graphe `base` n'est pas modifié.
    Les lignes de l'autre réseau sont ignorées (un scénario peut toucher les deux réseaux).
    ``dataset`` filtre la colonne ``jeu`` (voir ``read_actions``).
    Lève ``ValueError`` si le scénario est inconnu ou si une ligne ne peut pas s'appliquer.
    Complexité : O(|V| + |E|) pour la copie + O(1) par ligne du scénario.
    """
    if network not in NETWORKS:
        raise ValueError(f"réseau inconnu {network!r} (attendu : {', '.join(NETWORKS)})")
    graph = base.copy()
    if scenario == NORMAL:
        return graph, []
    if path is None or not Path(path).exists():
        raise ValueError(f"scénario {scenario!r} demandé mais aucun fichier scenarios.csv trouvé")

    rows = read_actions(path, dataset)
    available = list_scenarios(path, dataset)
    if scenario not in available:
        raise ValueError(f"scénario inconnu {scenario!r} (disponibles : {', '.join(available)})")

    changes: list[str] = []
    for row in rows:
        if row["scenario"] != scenario or row["reseau"] != network:
            continue
        where = f"{path}, ligne {row['ligne']}"
        u, v, action, valeur = row["u"], row["v"], row["action"], row["valeur"]
        arrow = "->" if graph.directed else "-"
        if not graph.has_edge(u, v):
            raise ValueError(f"{where} : {network} {u}{arrow}{v} inexistant(e) dans le jeu de données")
        label = f"{network} {u}{arrow}{v}"

        if action == "fermer":
            new_status = DEFAULT_CLOSED[network]
            if valeur:
                champ, val = parse_valeur(valeur)
                if champ != "statut" or val not in STATUSES[network] or val == "ouvert":
                    raise ValueError(f"{where} : pour fermer, valeur vide ou statut=<{'|'.join(STATUSES[network][1:])}>")
                new_status = val
            old = graph.get_status(u, v)
            graph.set_status(u, v, new_status)
            changes.append(f"{label} : {old} -> {new_status}")
        elif action == "ouvrir":
            old = graph.get_status(u, v)
            graph.set_status(u, v, "ouvert")
            changes.append(f"{label} : {old} -> ouvert")
        elif action == "modifier":
            champ, val = parse_valeur(valeur)
            if champ not in WEIGHTS[network]:
                raise ValueError(f"{where} : champ {champ!r} non modifiable (autorisés : {', '.join(WEIGHTS[network])})")
            try:
                number = float(val)
            except ValueError:
                raise ValueError(f"{where} : {val!r} n'est pas un nombre") from None
            try:
                old_w = graph.get_weight(u, v, champ)
            except KeyError:
                old_w = None
            graph.set_weight(u, v, champ, number)
            changes.append(f"{label} : {champ} {old_w:g} -> {number:g}" if old_w is not None else f"{label} : {champ} = {number:g}")
        else:
            raise ValueError(f"{where} : action inconnue {action!r} (attendu : {', '.join(ACTIONS)})")
    return graph, changes
