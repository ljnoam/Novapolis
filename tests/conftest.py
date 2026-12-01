"""Outils partagés par les tests : chemins des jeux fournis et fabrique de jeux CSV temporaires."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

SITES = """id,nom,type,longitude,latitude
A,Caserne A,caserne,2.0,47.0
B,Quartier B,quartier,2.1,47.0
C,Quartier C,quartier,2.2,47.0
"""
ROUTES = """u,v,temps_normal,temps_pointe,statut
A,B,5,7,ouvert
B,C,3,4,ouvert
"""
FIBRE = """u,v,cost,statut
A,B,10,ouvert
B,C,4,ouvert
"""
DEMANDES = """id,origine,type,priorite
D1,C,incendie,1
"""
SCENARIOS = """scenario,reseau,u,v,action,valeur
fermeture_axe,route,A,B,fermer,
panne_fibre,fibre,B,C,fermer,
"""


@pytest.fixture
def make_dataset(tmp_path):
    """Écrit un petit jeu valide dans tmp_path/<nom>, chaque fichier remplaçable (None = absent)."""

    def _make(name="jeu", sites=SITES, routes=ROUTES, fibre=FIBRE, demandes=DEMANDES, scenarios=SCENARIOS):
        d = tmp_path / name
        d.mkdir(parents=True, exist_ok=True)
        for fname, content in (("sites.csv", sites), ("routes.csv", routes), ("fibre.csv", fibre),
                               ("demandes.csv", demandes), ("scenarios.csv", scenarios)):
            if content is not None:
                (d / fname).write_text(content, encoding="utf-8")
        return d

    return _make
