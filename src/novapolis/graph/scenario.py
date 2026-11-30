"""Application des scénarios (fermetures, modifications) sur une COPIE du graphe de base.

Format : voir data/FORMAT.md (scenarios.csv).

Responsable : Noam
"""

from __future__ import annotations

from .graph import Graph


def list_scenarios(path: str) -> list[str]:
    """Noms des scénarios disponibles dans scenarios.csv ("normal" est toujours disponible)."""
    raise NotImplementedError


def apply_scenario(base: Graph, scenario: str, network: str, path: str) -> tuple[Graph, list[str]]:
    """Renvoie (copie modifiée, liste lisible des modifications appliquées).

    network : "route" ou "fibre". Le graphe `base` n'est pas modifié.
    """
    raise NotImplementedError
