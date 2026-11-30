"""Structure de graphe commune aux deux réseaux.

CONTRAT D'INTERFACE — à figer ensemble au kick-off, puis ne plus changer sans prévenir les 3.
Tous les algorithmes (Mardin, Olivier) n'utilisent QUE ces méthodes.

Représentation : listes d'adjacence (dict) -> parcours en O(|V| + |E|).
- Réseau routier : directed=True, poids possibles "temps_normal" / "temps_pointe".
- Réseau fibre   : directed=False, poids "cost".
Une arête/arc fermé(e) (statut != "ouvert") reste stocké(e) mais n'est pas renvoyé(e) par neighbors().

Responsable : Noam
"""

from __future__ import annotations

from typing import Iterator


class Graph:
    def __init__(self, directed: bool) -> None:
        raise NotImplementedError

    # --- construction ---------------------------------------------------
    def add_node(self, node_id: str, **attrs) -> None:
        """Ajoute un site (attrs : nom, type, longitude, latitude)."""
        raise NotImplementedError

    def add_edge(self, u: str, v: str, statut: str = "ouvert", **weights: float) -> None:
        """Ajoute un arc u->v (ou une arête u-v si non orienté). weights : temps_normal, temps_pointe, cost..."""
        raise NotImplementedError

    # --- lecture (utilisé par les algorithmes) ---------------------------
    def nodes(self) -> list[str]:
        raise NotImplementedError

    def node_attrs(self, node_id: str) -> dict:
        raise NotImplementedError

    def neighbors(self, u: str, weight: str) -> Iterator[tuple[str, float]]:
        """(voisin, poids) pour chaque arc/arête ACTIF sortant de u."""
        raise NotImplementedError

    def edges(self, weight: str) -> Iterator[tuple[str, str, float]]:
        """(u, v, poids) des arcs/arêtes actifs. Non orienté : chaque arête une seule fois."""
        raise NotImplementedError

    def n_nodes(self) -> int:
        raise NotImplementedError

    def n_edges(self) -> int:
        raise NotImplementedError

    # --- modification (utilisé par scenario.py) --------------------------
    def set_status(self, u: str, v: str, statut: str) -> None:
        raise NotImplementedError

    def set_weight(self, u: str, v: str, weight: str, value: float) -> None:
        raise NotImplementedError

    def copy(self) -> "Graph":
        """Copie profonde : un scénario ne modifie JAMAIS le graphe de base."""
        raise NotImplementedError
