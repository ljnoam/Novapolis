"""Validation des CSV : colonnes, types, identifiants uniques, références à des sites existants.
Toute erreur doit produire un message explicite (fichier, ligne, cause).

Principe : on ne s'arrête pas à la première erreur. Le validateur parcourt tous les fichiers et
renvoie un ``ValidationReport`` qui liste toutes les erreurs (bloquantes) et tous les
avertissements (données suspectes mais utilisables), chacun sous la forme
``fichier, ligne N : cause``.

Contrôles (voir data/FORMAT.md) :
- fichiers : ``sites.csv`` et ``routes.csv`` obligatoires ; ``fibre.csv`` et ``demandes.csv``
  facultatifs (absents dans ``tests_negatifs/``), ``scenarios.csv`` validé s'il est trouvé ;
- en-tête : colonnes obligatoires présentes, pas de colonne en double (colonnes en plus
  autorisées : le sujet permet d'enrichir le format) ;
- lignes : bon nombre de champs, champs obligatoires non vides, nombres valides (point
  décimal, pas de ``nan``/``inf``), valeurs d'énumération connues ;
- identifiants de sites et de demandes **uniques** ;
- arcs, arêtes, demandes et lignes de scénario vers un site **inexistant** rejetés ;
- boucles u -> u et arcs / arêtes en double rejetés ;
- temps négatifs refusés, sauf dans un dossier ``tests_negatifs`` ; coûts fibre toujours ≥ 0.

Complexité : O(taille des fichiers) — un passage par fichier, ensembles et dictionnaires pour
les contrôles d'unicité et de référence.

Responsable : Noam
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path

SITE_TYPES = ("caserne", "hopital", "ecole", "telecom", "quartier")
ROUTE_STATUSES = ("ouvert", "ferme", "travaux")
FIBRE_STATUSES = ("ouvert", "interdit", "panne")
SCENARIO_NETWORKS = ("route", "fibre")
SCENARIO_ACTIONS = ("fermer", "ouvrir", "modifier")
SCENARIO_WEIGHTS = {"route": ("temps_normal", "temps_pointe"), "fibre": ("cost",)}
SCENARIO_STATUSES = {"route": ROUTE_STATUSES, "fibre": FIBRE_STATUSES}
MIN_SCENARIOS = ("fermeture_axe", "panne_fibre")

COLUMNS = {
    "sites.csv": ("id", "nom", "type", "longitude", "latitude"),
    "routes.csv": ("u", "v", "temps_normal", "temps_pointe", "statut"),
    "fibre.csv": ("u", "v", "cost", "statut"),
    "demandes.csv": ("id", "origine", "type", "priorite"),
    "scenarios.csv": ("scenario", "reseau", "u", "v", "action", "valeur"),
}
REQUIRED_FILES = ("sites.csv", "routes.csv")
OPTIONAL_FILES = ("fibre.csv", "demandes.csv")
NEGATIVE_DIR_NAME = "tests_negatifs"


# ---------------------------------------------------------------------------
# Rapport
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Issue:
    """Un problème trouvé : fichier, ligne (0 = fichier entier), cause."""

    file: str
    line: int
    message: str
    level: str = "erreur"  # "erreur" (bloquant) ou "avertissement"

    def __str__(self) -> str:
        where = f"{self.file}, ligne {self.line}" if self.line else self.file
        return f"{where} : {self.message}"


@dataclass
class ValidationReport:
    """Résultat de la validation d'un dossier de données."""

    data_dir: str
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)  # nb de lignes lues par fichier
    allow_negative: bool = False
    scenarios_file: str | None = None

    @property
    def ok(self) -> bool:
        return not self.errors

    def error(self, file: str, line: int, message: str) -> None:
        self.errors.append(Issue(file, line, message, "erreur"))

    def warn(self, file: str, line: int, message: str) -> None:
        self.warnings.append(Issue(file, line, message, "avertissement"))

    def summary(self) -> str:
        """Texte multiligne prêt à afficher."""
        lines = [f"Validation de {self.data_dir}"]
        if self.allow_negative:
            lines.append("  (jeu de test ARTIFICIEL : temps négatifs autorisés)")
        for name, n in self.counts.items():
            lines.append(f"  {Path(name).name:<14} {n} ligne(s)")
        if self.scenarios_file:
            lines.append(f"  scénarios      {self.scenarios_file}")
        for issue in self.errors:
            lines.append(f"  ERREUR  {issue}")
        for issue in self.warnings:
            lines.append(f"  ATTENTION  {issue}")
        verdict = "OK" if self.ok else f"REJETÉ ({len(self.errors)} erreur(s))"
        lines.append(f"  -> {verdict}, {len(self.warnings)} avertissement(s)")
        return "\n".join(lines)


class ValidationError(Exception):
    """Levée par le loader quand le rapport contient au moins une erreur."""

    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        super().__init__(report.summary())


# ---------------------------------------------------------------------------
# Lecture bas niveau
# ---------------------------------------------------------------------------
def is_negative_test_dir(path: str | Path) -> bool:
    """Vrai si le dossier est (ou est dans) ``tests_negatifs/`` : seuls endroits où un temps < 0 est permis."""
    return NEGATIVE_DIR_NAME in Path(path).resolve().parts


def read_rows(path: Path, required: tuple[str, ...], report: ValidationReport, label: str) -> list[tuple[int, dict]] | None:
    """Lit un CSV et contrôle l'en-tête et la forme des lignes.

    Renvoie ``[(numéro de ligne, {colonne: valeur nettoyée})]``, ou ``None`` si le fichier est
    inutilisable (absent, illisible, colonnes manquantes). Les lignes vides sont ignorées.
    """
    try:
        f = path.open(encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        report.error(label, 0, "fichier introuvable")
        return None
    except OSError as exc:
        report.error(label, 0, f"fichier illisible ({exc})")
        return None
    rows: list[tuple[int, dict]] = []
    with f:
        try:
            reader = csv.reader(f)
            header = next(reader, None)
            if header is None:
                report.error(label, 1, "fichier vide : la ligne d'en-tête est obligatoire")
                return None
            header = [h.strip() for h in header]
            dup = sorted({h for h in header if header.count(h) > 1})
            if dup:
                report.error(label, 1, f"colonne(s) en double dans l'en-tête : {', '.join(dup)}")
                return None
            missing = [c for c in required if c not in header]
            if missing:
                report.error(
                    label, 1,
                    f"colonne(s) manquante(s) : {', '.join(missing)} (attendu : {','.join(required)} ; lu : {','.join(header)})",
                )
                return None
            for line_no, values in enumerate(reader, start=2):
                if not values or all(not x.strip() for x in values):
                    continue  # ligne vide tolérée
                if len(values) != len(header):
                    report.error(label, line_no, f"{len(values)} champ(s) au lieu de {len(header)} (vérifier les virgules)")
                    continue
                rows.append((line_no, {h: x.strip() for h, x in zip(header, values)}))
        except UnicodeDecodeError:
            report.error(label, 0, "encodage invalide : le fichier doit être en UTF-8")
            return None
        except csv.Error as exc:
            report.error(label, reader.line_num, f"CSV mal formé ({exc})")
            return None
    report.counts[label] = len(rows)
    return rows


def parse_float(raw: str) -> float:
    """Convertit un nombre ; ``ValueError`` avec une cause lisible sinon."""
    if raw == "":
        raise ValueError("valeur vide")
    try:
        x = float(raw)
    except ValueError:
        hint = " (séparateur décimal : le point, pas la virgule)" if "," in raw else ""
        raise ValueError(f"{raw!r} n'est pas un nombre{hint}") from None
    if math.isnan(x) or math.isinf(x):
        raise ValueError(f"{raw!r} n'est pas un nombre fini")
    return x


def _float_field(report, label, line, row, col) -> float | None:
    try:
        return parse_float(row[col])
    except ValueError as exc:
        report.error(label, line, f"colonne {col} : {exc}")
        return None


def _non_empty(report, label, line, row, col) -> bool:
    if row[col] == "":
        report.error(label, line, f"colonne {col} : valeur obligatoire manquante")
        return False
    return True


def _enum(report, label, line, row, col, allowed) -> bool:
    if row[col] not in allowed:
        shown = row[col] if row[col] else "(vide)"
        report.error(label, line, f"colonne {col} : {shown!r} invalide (attendu : {', '.join(allowed)})")
        return False
    return True


# ---------------------------------------------------------------------------
# Contrôles par fichier
# ---------------------------------------------------------------------------
def _check_sites(rows, report, label) -> set[str]:
    ids: dict[str, int] = {}
    for line, row in rows:
        if _non_empty(report, label, line, row, "id"):
            if row["id"] in ids:
                report.error(label, line, f"identifiant {row['id']!r} en double (déjà défini ligne {ids[row['id']]})")
            else:
                ids[row["id"]] = line
        if row["nom"] == "":
            report.warn(label, line, f"site {row['id']!r} sans nom")
        _enum(report, label, line, row, "type", SITE_TYPES)
        lon = _float_field(report, label, line, row, "longitude")
        lat = _float_field(report, label, line, row, "latitude")
        if lon is not None and not -180 <= lon <= 180:
            report.error(label, line, f"colonne longitude : {lon} hors de [-180, 180]")
        if lat is not None and not -90 <= lat <= 90:
            report.error(label, line, f"colonne latitude : {lat} hors de [-90, 90]")
    if not ids:
        report.error(label, 0, "aucun site défini")
    return set(ids)


def _check_endpoints(report, label, line, row, sites, kind) -> bool:
    ok = True
    for col in ("u", "v"):
        if not _non_empty(report, label, line, row, col):
            ok = False
        elif row[col] not in sites:
            report.error(label, line, f"site inexistant {row[col]!r} dans la colonne {col} ({kind} {row['u']} -> {row['v']})")
            ok = False
    if ok and row["u"] == row["v"]:
        report.error(label, line, f"boucle {row['u']} -> {row['v']} interdite")
        ok = False
    return ok


def _check_routes(rows, report, label, sites, allow_negative) -> set[tuple[str, str]]:
    arcs: dict[tuple[str, str], int] = {}
    for line, row in rows:
        endpoints_ok = _check_endpoints(report, label, line, row, sites, "arc")
        times = {}
        for col in ("temps_normal", "temps_pointe"):
            t = _float_field(report, label, line, row, col)
            if t is not None and t < 0 and not allow_negative:
                report.error(label, line, f"colonne {col} : temps négatif {t:g} interdit hors de {NEGATIVE_DIR_NAME}/")
            times[col] = t
        _enum(report, label, line, row, "statut", ROUTE_STATUSES)
        tn, tp = times["temps_normal"], times["temps_pointe"]
        if tn is not None and tp is not None and 0 <= tp < tn:
            report.warn(label, line, f"temps_pointe ({tp:g}) < temps_normal ({tn:g}) sur {row['u']} -> {row['v']}")
        if endpoints_ok:
            key = (row["u"], row["v"])
            if key in arcs:
                report.error(label, line, f"arc {key[0]} -> {key[1]} en double (déjà défini ligne {arcs[key]})")
            else:
                arcs[key] = line
    return set(arcs)


def _check_fibre(rows, report, label, sites) -> set[frozenset]:
    edges: dict[frozenset, int] = {}
    for line, row in rows:
        endpoints_ok = _check_endpoints(report, label, line, row, sites, "arête")
        cost = _float_field(report, label, line, row, "cost")
        if cost is not None and cost < 0:
            report.error(label, line, f"colonne cost : coût négatif {cost:g} interdit")
        _enum(report, label, line, row, "statut", FIBRE_STATUSES)
        if endpoints_ok:
            key = frozenset((row["u"], row["v"]))
            if key in edges:
                report.error(label, line, f"arête {row['u']} - {row['v']} en double (déjà définie ligne {edges[key]}, graphe non orienté)")
            else:
                edges[key] = line
    return set(edges)


def _check_demandes(rows, report, label, sites) -> None:
    ids: dict[str, int] = {}
    for line, row in rows:
        if _non_empty(report, label, line, row, "id"):
            if row["id"] in ids:
                report.error(label, line, f"identifiant {row['id']!r} en double (déjà défini ligne {ids[row['id']]})")
            else:
                ids[row["id"]] = line
        if _non_empty(report, label, line, row, "origine") and row["origine"] not in sites:
            report.error(label, line, f"site inexistant {row['origine']!r} dans la colonne origine (demande {row['id']})")
        _non_empty(report, label, line, row, "type")
        raw = row["priorite"]
        try:
            prio = int(raw)
        except ValueError:
            report.error(label, line, f"colonne priorite : {raw!r} n'est pas un entier")
            continue
        if not 1 <= prio <= 3:
            report.error(label, line, f"colonne priorite : {prio} hors de [1, 3] (1 = maximale)")


def _check_scenarios(rows, report, label, sites, arcs, edges, dataset) -> None:
    names = set()
    for line, row in rows:
        jeu = row.get("jeu", "")
        if dataset is not None and jeu not in ("", "*", dataset):
            continue  # ligne destinée à un autre jeu de données
        name = row["scenario"]
        if not _non_empty(report, label, line, row, "scenario"):
            continue
        if name == "normal":
            report.error(label, line, "le scénario 'normal' est implicite et ne doit contenir aucune ligne")
            continue
        names.add(name)
        net_ok = _enum(report, label, line, row, "reseau", SCENARIO_NETWORKS)
        act_ok = _enum(report, label, line, row, "action", SCENARIO_ACTIONS)
        ends_ok = True
        for col in ("u", "v"):
            if not _non_empty(report, label, line, row, col):
                ends_ok = False
            elif row[col] not in sites:
                report.error(label, line, f"site inexistant {row[col]!r} dans la colonne {col} (scénario {name})")
                ends_ok = False
        if net_ok and ends_ok:
            u, v = row["u"], row["v"]
            if row["reseau"] == "route" and (u, v) not in arcs:
                report.error(label, line, f"arc {u} -> {v} absent de routes.csv (scénario {name})")
            if row["reseau"] == "fibre" and frozenset((u, v)) not in edges:
                report.error(label, line, f"arête {u} - {v} absente de fibre.csv (scénario {name})")
        if not (net_ok and act_ok):
            continue
        net, action, valeur = row["reseau"], row["action"], row["valeur"]
        if action == "ouvrir" and valeur:
            report.error(label, line, f"action ouvrir : valeur doit être vide (lu {valeur!r})")
        elif action in ("fermer", "modifier") and (valeur or action == "modifier"):
            champ, sep, val = valeur.partition("=")
            champ, val = champ.strip(), val.strip()
            if not sep or not champ or not val:
                report.error(label, line, f"colonne valeur : {valeur!r} invalide, format attendu champ=valeur (ex. temps_normal=25)")
            elif action == "fermer":
                closed = SCENARIO_STATUSES[net][1:]
                if champ != "statut" or val not in closed:
                    report.error(label, line, f"action fermer : valeur vide ou statut=<{'|'.join(closed)}> (lu {valeur!r})")
            else:
                allowed = SCENARIO_WEIGHTS[net]
                if champ not in allowed:
                    report.error(label, line, f"action modifier : champ {champ!r} non modifiable sur le réseau {net} (autorisés : {', '.join(allowed)})")
                else:
                    try:
                        x = parse_float(val)
                    except ValueError as exc:
                        report.error(label, line, f"colonne valeur : {exc}")
                    else:
                        if x < 0 and (net == "fibre" or not report.allow_negative):
                            report.error(label, line, f"colonne valeur : {champ} négatif ({x:g}) interdit")
    for required in MIN_SCENARIOS:
        if required not in names and not report.allow_negative:
            report.warn(label, 0, f"scénario minimum {required!r} absent pour ce jeu de données")


# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------
def find_scenarios_file(data_dir: str | Path) -> Path | None:
    """Fichier de scénarios d'un jeu : ``<data>/scenarios.csv``, sinon ``<data>/../scenarios/scenarios.csv``."""
    data_dir = Path(data_dir)
    for candidate in (data_dir / "scenarios.csv", data_dir.parent / "scenarios" / "scenarios.csv"):
        if candidate.is_file():
            return candidate
    return None


def validate_dataset(
    data_dir: str | Path,
    allow_negative: bool | None = None,
    scenarios_path: str | Path | None = None,
    check_scenarios: bool = True,
) -> ValidationReport:
    """Valide tous les CSV d'un dossier et renvoie le rapport (ne lève pas d'exception).

    ``allow_negative`` : ``None`` = automatique (vrai seulement dans ``tests_negatifs/``).
    ``scenarios_path`` : ``None`` = recherche automatique (``find_scenarios_file``).
    """
    data_dir = Path(data_dir)
    if allow_negative is None:
        allow_negative = is_negative_test_dir(data_dir)
    report = ValidationReport(str(data_dir), allow_negative=allow_negative)
    if not data_dir.is_dir():
        report.error(str(data_dir), 0, "dossier de données introuvable")
        return report

    def path_of(name):
        return data_dir / name

    def label(name):
        return str(path_of(name))

    sites: set[str] = set()
    site_rows = read_rows(path_of("sites.csv"), COLUMNS["sites.csv"], report, label("sites.csv"))
    if site_rows is not None:
        sites = _check_sites(site_rows, report, label("sites.csv"))

    arcs: set = set()
    route_rows = read_rows(path_of("routes.csv"), COLUMNS["routes.csv"], report, label("routes.csv"))
    if route_rows is not None:
        arcs = _check_routes(route_rows, report, label("routes.csv"), sites, allow_negative)

    edges: set = set()
    for name in OPTIONAL_FILES:
        if not path_of(name).exists():
            report.warn(label(name), 0, "fichier absent : considéré comme vide")
            continue
        rows = read_rows(path_of(name), COLUMNS[name], report, label(name))
        if rows is None:
            continue
        if name == "fibre.csv":
            edges = _check_fibre(rows, report, label(name), sites)
        else:
            _check_demandes(rows, report, label(name), sites)

    if check_scenarios:
        spath = Path(scenarios_path) if scenarios_path is not None else find_scenarios_file(data_dir)
        if spath is not None:
            report.scenarios_file = str(spath)
            rows = read_rows(spath, COLUMNS["scenarios.csv"], report, str(spath))
            if rows is not None:
                _check_scenarios(rows, report, str(spath), sites, arcs, edges, data_dir.name)
    return report
