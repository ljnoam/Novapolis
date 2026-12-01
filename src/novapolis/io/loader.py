"""Chargement des CSV (sites, routes, fibre, demandes, scenarios) vers des objets Graph.

Utilisation type ::

    from novapolis.io.loader import load_dataset

    ds = load_dataset("data/petit")            # valide puis charge, lève ValidationError sinon
    ds.road                                    # Graph orienté, poids temps_normal / temps_pointe
    ds.fibre                                   # Graph non orienté, poids cost
    ds.demandes                                # [{"id", "origine", "type", "priorite"}, ...]
    road, fibre, changes = ds.scenario("fermeture_axe")   # copies modifiées, base intacte

Les deux graphes contiennent **tous** les sites (même ceux sans arc), avec leurs attributs
(nom, type, longitude, latitude + colonnes supplémentaires éventuelles de sites.csv).
Les arcs fermés / en travaux et les arêtes interdites / en panne sont chargés avec leur statut :
``neighbors()`` et ``edges()`` les ignorent, mais un scénario peut les rouvrir.

Responsable : Noam
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..graph.graph import Graph
from ..graph.scenario import apply_scenario, list_scenarios
from .validator import (
    COLUMNS,
    Issue,
    ValidationError,
    find_scenarios_file,
    is_negative_test_dir,
    read_rows,
    validate_dataset,
    ValidationReport,
)

ROAD_WEIGHTS = ("temps_normal", "temps_pointe")
FIBRE_WEIGHTS = ("cost",)
SITE_FLOAT_COLUMNS = ("longitude", "latitude")


@dataclass
class Dataset:
    """Un jeu de données chargé : sites, deux graphes, demandes et fichier de scénarios."""

    path: Path
    name: str
    sites: dict[str, dict]
    road: Graph
    fibre: Graph
    demandes: list[dict]
    scenarios_path: Path | None = None
    synthetic: bool = False
    negative_test: bool = False
    warnings: list[Issue] = field(default_factory=list)

    def scenarios(self) -> list[str]:
        """Scénarios disponibles pour ce jeu (``normal`` en premier)."""
        return list_scenarios(str(self.scenarios_path) if self.scenarios_path else None, self.name)

    def scenario(self, name: str) -> tuple[Graph, Graph, list[str]]:
        """(route, fibre, modifications) pour un scénario, sur des COPIES : ``self.road`` et ``self.fibre`` restent intacts."""
        path = str(self.scenarios_path) if self.scenarios_path else None
        road, road_changes = apply_scenario(self.road, name, "route", path, self.name)
        fibre, fibre_changes = apply_scenario(self.fibre, name, "fibre", path, self.name)
        return road, fibre, road_changes + fibre_changes

    def sites_of_type(self, *types: str) -> list[str]:
        """Identifiants des sites d'un ou plusieurs types (ex. ``"caserne"``), dans l'ordre du fichier."""
        return [sid for sid, attrs in self.sites.items() if attrs.get("type") in types]


def _rows(path: Path) -> list[dict]:
    """Lignes d'un CSV déjà validé (fichier absent -> liste vide)."""
    if not path.exists():
        return []
    report = ValidationReport(str(path))
    name = path.name
    rows = read_rows(path, COLUMNS.get(name, ()), report, str(path))
    if rows is None:  # ne devrait pas arriver après validation
        raise ValidationError(report)
    return [row for _, row in rows]


def load_dataset(
    data_dir: str | Path,
    validate: bool = True,
    allow_negative: bool | None = None,
    scenarios_path: str | Path | None = None,
) -> Dataset:
    """Valide puis charge un dossier de données.

    Lève ``ValidationError`` (avec le rapport complet) si une erreur est trouvée.
    ``allow_negative`` / ``scenarios_path`` : voir ``validate_dataset``.
    Complexité : O(|V| + |E|).
    """
    data_dir = Path(data_dir)
    warnings: list[Issue] = []
    spath = Path(scenarios_path) if scenarios_path is not None else find_scenarios_file(data_dir)
    if validate:
        report = validate_dataset(data_dir, allow_negative=allow_negative, scenarios_path=spath)
        if not report.ok:
            raise ValidationError(report)
        warnings = report.warnings

    sites: dict[str, dict] = {}
    road, fibre = Graph(directed=True), Graph(directed=False)
    for row in _rows(data_dir / "sites.csv"):
        attrs = dict(row)
        sid = attrs.pop("id")
        for col in SITE_FLOAT_COLUMNS:
            attrs[col] = float(attrs[col])
        sites[sid] = attrs
        road.add_node(sid, **attrs)
        fibre.add_node(sid, **attrs)

    for row in _rows(data_dir / "routes.csv"):
        road.add_edge(row["u"], row["v"], statut=row["statut"], **{w: float(row[w]) for w in ROAD_WEIGHTS})

    for row in _rows(data_dir / "fibre.csv"):
        fibre.add_edge(row["u"], row["v"], statut=row["statut"], **{w: float(row[w]) for w in FIBRE_WEIGHTS})

    demandes = []
    for row in _rows(data_dir / "demandes.csv"):
        d = dict(row)
        d["priorite"] = int(d["priorite"])
        demandes.append(d)

    return Dataset(
        path=data_dir,
        name=data_dir.name,
        sites=sites,
        road=road,
        fibre=fibre,
        demandes=demandes,
        scenarios_path=spath,
        synthetic=(data_dir / "SYNTHETIQUE.md").exists(),
        negative_test=is_negative_test_dir(data_dir) if allow_negative is None else allow_negative,
        warnings=warnings,
    )


def load_road_graph(data_dir: str | Path) -> Graph:
    """Raccourci : le graphe routier (orienté) d'un dossier validé."""
    return load_dataset(data_dir).road


def load_fibre_graph(data_dir: str | Path) -> Graph:
    """Raccourci : le graphe fibre (non orienté) d'un dossier validé."""
    return load_dataset(data_dir).fibre
