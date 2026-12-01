"""Interface en ligne de commande : choix du jeu de données, du scénario et de l opération.

    python -m novapolis <opération> --data <dossier> [--scenario <nom>] [options]

Opérations (sous-commandes) :
    validate    valide un ou plusieurs dossiers de données              (Noam)
    info        résumé d'un jeu et effet d'un scénario                 (Noam)
    scenarios   liste les scénarios d'un jeu et leurs modifications    (Noam)
    generate    génère un jeu synthétique reproductible                (Noam)
    reach       Module 1 : accessibilité depuis les casernes           (Mardin)
    routes      Module 2 : itinéraires des demandes avant/après        (Mardin)
    negcycle    Module 3 : circuits absorbants                         (Mardin)
    mst         Module 4 : Kruskal / Prim, panne d'un tronçon          (Olivier)
    resilience  Module 5 : indicateurs sur les 3 scénarios             (Olivier)
    bench       benchmarks                                             (Olivier)
    run-all     régénère tout results/ pour le rapport                 (Noam, appelle les autres)

Brancher une opération : chacun remplit le corps de SA fonction ``cmd_<opération>`` plus bas
(marquée « À BRANCHER »). Les options sont déjà déclarées dans ``build_parser``. Règle d'équipe :
les algorithmes renvoient des données, l'affichage se fait ici et l'écriture via ``io/writer.py``.
Une opération pas encore branchée lève ``NotImplementedError`` : la CLI affiche un message clair
(code de sortie 3) et ``run-all`` la marque « en attente » sans échouer.

Codes de sortie : 0 succès, 1 données invalides ou erreur d'exécution, 2 mauvais usage, 3 pas encore implémenté.

Responsable : Noam (chacun ajoute la sous-commande de ses opérations)
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

from .generator import generate
from .graph.scenario import NORMAL
from .io.loader import Dataset, load_dataset
from .io.validator import ValidationError, validate_dataset
from .io.writer import format_table, write_csv, write_json

EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_TODO = 0, 1, 2, 3
ROAD_WEIGHT_CHOICES = ("temps_normal", "temps_pointe")


# ---------------------------------------------------------------------------
# Outils partagés par toutes les sous-commandes
# ---------------------------------------------------------------------------
def load(args) -> Dataset:
    """Charge ``--data`` (validation comprise) avec ``--scenarios`` éventuel."""
    return load_dataset(args.data, scenarios_path=getattr(args, "scenarios", None))


def tables_dir(args) -> Path:
    return Path(args.out) / "tables"


def figures_dir(args) -> Path:
    return Path(args.out) / "figures"


def todo(what: str, who: str) -> None:
    """À appeler dans une sous-commande pas encore branchée."""
    raise NotImplementedError(f"{what} : pas encore branché dans cli.py (responsable : {who})")


def _edge_snapshot(graph) -> list:
    return list(graph.all_edges())


# ---------------------------------------------------------------------------
# Sous-commandes de Noam
# ---------------------------------------------------------------------------
def cmd_validate(args) -> int:
    status = EXIT_OK
    for data in args.data:
        allow = True if args.allow_negative else None
        report = validate_dataset(data, allow_negative=allow, scenarios_path=args.scenarios)
        print(report.summary())
        if not report.ok:
            status = EXIT_ERROR
    return status


def dataset_summary(ds: Dataset) -> dict:
    """Une ligne de résumé par jeu de données (pour l'affichage et results/tables)."""
    types = Counter(a["type"] for a in ds.sites.values())
    road_status = Counter(s for _, _, s, _ in ds.road.all_edges())
    fibre_status = Counter(s for _, _, s, _ in ds.fibre.all_edges())
    n = ds.road.n_nodes()
    return {
        "jeu": ds.name,
        "nature": "synthétique" if ds.synthetic else ("artificiel" if ds.negative_test else "fait main"),
        "sites": n,
        **{t: types.get(t, 0) for t in ("caserne", "hopital", "ecole", "telecom", "quartier")},
        "arcs_routes": ds.road.n_edges(include_inactive=True),
        "arcs_actifs": ds.road.n_edges(),
        "arcs_fermes": road_status.get("ferme", 0),
        "arcs_travaux": road_status.get("travaux", 0),
        "densite_routes": round(ds.road.n_edges() / (n * (n - 1)), 6) if n > 1 else 0.0,
        "aretes_fibre": ds.fibre.n_edges(include_inactive=True),
        "aretes_actives": ds.fibre.n_edges(),
        "aretes_interdites": fibre_status.get("interdit", 0),
        "aretes_panne": fibre_status.get("panne", 0),
        "demandes": len(ds.demandes),
        "scenarios": " ".join(ds.scenarios()),
    }


def cmd_info(args) -> int:
    ds = load(args)
    summary = dataset_summary(ds)
    width = max(len(k) for k in summary)
    for k, v in summary.items():
        print(f"{k:<{width}}  {v}")
    for w in ds.warnings:
        print(f"ATTENTION  {w}")
    before_road, before_fibre = _edge_snapshot(ds.road), _edge_snapshot(ds.fibre)
    road, fibre, changes = ds.scenario(args.scenario)
    print(f"\nScénario {args.scenario!r} : {len(changes)} modification(s)")
    for c in changes:
        print(f"  - {c}")
    print(f"  routes actives : {ds.road.n_edges()} -> {road.n_edges()} ; fibre active : {ds.fibre.n_edges()} -> {fibre.n_edges()}")
    intact = before_road == _edge_snapshot(ds.road) and before_fibre == _edge_snapshot(ds.fibre)
    print(f"  graphe de base inchangé : {'oui' if intact else 'NON'}")
    return EXIT_OK if intact else EXIT_ERROR


def scenario_rows(ds: Dataset) -> list[dict]:
    rows = []
    for name in ds.scenarios():
        road, fibre, changes = ds.scenario(name)
        rows.append({
            "jeu": ds.name,
            "scenario": name,
            "modifications": len(changes),
            "arcs_actifs": road.n_edges(),
            "aretes_actives": fibre.n_edges(),
            "detail": " | ".join(changes),
        })
    return rows


def cmd_scenarios(args) -> int:
    ds = load(args)
    rows = scenario_rows(ds)
    print(format_table(rows))
    if args.write:
        path = write_csv(rows, tables_dir(args) / f"scenarios_{ds.name}.csv")
        print(f"\nÉcrit : {path}")
    return EXIT_OK


def cmd_generate(args) -> int:
    meta = generate(n=args.n, density=args.density, seed=args.seed, out=args.out_dir,
                    profil=args.profil, fibre_density=args.fibre_density)
    print(f"Jeu SYNTHÉTIQUE écrit dans {args.out_dir} (profil {meta['profil']}, graine {meta['graine']})")
    for k in ("sites", "arcs_routes", "aretes_fibre", "demandes", "densite_effective_routes", "densite_effective_fibre"):
        if k in meta:
            print(f"  {k:<26} {meta[k]}")
    report = validate_dataset(args.out_dir)
    print(f"  validation                 {'OK' if report.ok else 'ÉCHEC'}")
    if not report.ok:
        print(report.summary())
    return EXIT_OK if report.ok else EXIT_ERROR


# ---------------------------------------------------------------------------
# Sous-commandes de Mardin — À BRANCHER
# ---------------------------------------------------------------------------
def cmd_reach(args) -> int:
    """Module 1. Disponible : ds = load(args) ; road, fibre, changes = ds.scenario(args.scenario) ;
    sources = args.sources or ds.sites_of_type("caserne") ; args.weight."""
    todo("reach (Module 1 : DFS/BFS, accessibilité, composantes, cycles, sites isolés)", "Mardin")


def cmd_routes(args) -> int:
    """Module 2. Disponible : ds.demandes, ds.scenario(args.scenario) (avant = ds.road), args.algo, args.weight."""
    todo("routes (Module 2 : itinéraires avant/après perturbation)", "Mardin")


def cmd_negcycle(args) -> int:
    """Module 3. ``--data`` peut être data/tests_negatifs ou un de ses sous-dossiers (temps négatifs acceptés)."""
    todo("negcycle (Module 3 : circuits absorbants)", "Mardin")


# ---------------------------------------------------------------------------
# Sous-commandes d'Olivier — À BRANCHER
# ---------------------------------------------------------------------------
def cmd_mst(args) -> int:
    """Module 4. Disponible : _, fibre, changes = ds.scenario(args.scenario) ; base = ds.fibre ; args.algo."""
    todo("mst (Module 4 : Kruskal / Prim, forêt couvrante, panne)", "Olivier")


def cmd_resilience(args) -> int:
    """Module 5. Disponible : ds.scenarios() et ds.scenario(nom) pour chaque scénario."""
    todo("resilience (Module 5 : indicateurs par scénario)", "Olivier")


def cmd_bench(args) -> int:
    """Benchmarks. Le générateur est ``novapolis.generator.generate_random(n, density, seed)`` (sans écriture disque)."""
    todo("bench (benchmarks et graphiques)", "Olivier")


# ---------------------------------------------------------------------------
# run-all
# ---------------------------------------------------------------------------
def _sub(args, **overrides) -> argparse.Namespace:
    ns = argparse.Namespace(**vars(args))
    for k, v in overrides.items():
        setattr(ns, k, v)
    return ns


def cmd_run_all(args) -> int:
    root = Path(args.data_root)
    out = Path(args.out)
    steps: list[tuple[str, str]] = []  # (étape, statut)

    def run(label, func, ns):
        print(f"\n=== {label} ===")
        try:
            code = func(ns)
        except NotImplementedError as exc:
            print(f"[en attente] {exc}")
            steps.append((label, "en attente"))
            return None
        except (ValidationError, ValueError, KeyError, OSError) as exc:
            print(f"[ÉCHEC] {exc}")
            steps.append((label, "échec"))
            return EXIT_ERROR
        steps.append((label, "ok" if code == EXIT_OK else "échec"))
        return code

    # 1. Jeu généré (reproductible, non versionné).
    genere = root / "genere"
    run("generate", cmd_generate, _sub(args, n=args.n, density=args.density, seed=args.seed, out_dir=str(genere),
                                       profil="aleatoire", fibre_density=None))

    # 2. Validation de tous les jeux.
    datasets = [d for d in (root / "petit", root / "realiste", genere) if (d / "sites.csv").exists()]
    negatives = sorted({p.parent for p in (root / "tests_negatifs").rglob("sites.csv")}) if (root / "tests_negatifs").exists() else []
    run("validate", cmd_validate, _sub(args, data=[str(d) for d in datasets + negatives], allow_negative=False, scenarios=None))

    # 3. Résumé des jeux et des scénarios (tables du rapport).
    summaries, scen = [], []
    for d in datasets:
        try:
            ds = load_dataset(d)
        except ValidationError as exc:
            print(exc)
            continue
        summaries.append(dataset_summary(ds))
        scen += scenario_rows(ds)
    if summaries:
        print(f"\nÉcrit : {write_csv(summaries, out / 'tables' / 'jeux_de_donnees.csv')}")
        print(f"Écrit : {write_csv(scen, out / 'tables' / 'scenarios.csv')}")
        steps.append(("tables jeux + scénarios", "ok"))

    # 4. Opérations des modules (chacune s'exécute si elle est branchée).
    realiste = str(root / "realiste")
    for scenario in (NORMAL, "fermeture_axe"):
        run(f"reach {scenario}", cmd_reach, _sub(args, data=realiste, scenario=scenario, sources=None, weight="temps_normal"))
    for algo in ("dijkstra", "bellman-ford", "floyd-warshall"):
        run(f"routes fermeture_axe {algo}", cmd_routes, _sub(args, data=realiste, scenario="fermeture_axe", algo=algo,
                                                             weight="temps_normal"))
    for neg in negatives or [root / "tests_negatifs"]:
        run(f"negcycle {neg.name}", cmd_negcycle, _sub(args, data=str(neg), source=None, weight="temps_normal",
                                                       algo="bellman-ford", scenario=NORMAL))
    for algo in ("kruskal", "prim"):
        run(f"mst panne_fibre {algo}", cmd_mst, _sub(args, data=realiste, scenario="panne_fibre", algo=algo, cut=None))
    run("resilience", cmd_resilience, _sub(args, data=realiste, scenario=NORMAL, weight="temps_normal"))
    if not args.skip_bench:
        run("bench", cmd_bench, _sub(args, seed=args.seed, repeats=args.repeats, sizes=None, densities=None))

    print("\n=== Bilan run-all ===")
    for label, status in steps:
        print(f"  {status:<11} {label}")
    write_json({"etapes": [{"etape": l, "statut": s} for l, s in steps]}, out / "run_all.json")
    return EXIT_ERROR if any(s == "échec" for _, s in steps) else EXIT_OK


# ---------------------------------------------------------------------------
# Parseur
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m novapolis", description="Novapolis Résilience — réseau routier et fibre.")
    sub = parser.add_subparsers(dest="command", required=True, metavar="<opération>")

    def common(p, scenario=True):
        p.add_argument("--data", required=True, help="dossier du jeu de données (ex. data/petit)")
        if scenario:
            p.add_argument("--scenario", default=NORMAL, help="scénario à appliquer (défaut : normal)")
        p.add_argument("--scenarios", default=None, help="fichier scenarios.csv (défaut : <data>/scenarios.csv puis data/scenarios/scenarios.csv)")
        p.add_argument("--out", default="results", help="dossier des résultats (défaut : results)")

    p = sub.add_parser("validate", help="valide un ou plusieurs dossiers de données")
    p.add_argument("--data", required=True, nargs="+", help="dossier(s) à valider")
    p.add_argument("--allow-negative", action="store_true", help="accepte les temps négatifs (automatique dans tests_negatifs/)")
    p.add_argument("--scenarios", default=None, help="fichier scenarios.csv à valider avec le jeu")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("info", help="résumé d'un jeu de données et effet d'un scénario")
    common(p)
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("scenarios", help="liste les scénarios et leurs modifications")
    common(p, scenario=False)
    p.add_argument("--write", action="store_true", help="écrit aussi results/tables/scenarios_<jeu>.csv")
    p.set_defaults(func=cmd_scenarios)

    p = sub.add_parser("generate", help="génère un jeu SYNTHÉTIQUE reproductible")
    p.add_argument("--n", type=int, default=1000, help="nombre de sites (profil aleatoire, défaut 1000)")
    p.add_argument("--density", type=float, default=0.01, help="densité du réseau routier orienté |A|/(n(n-1)) (défaut 0.01)")
    p.add_argument("--fibre-density", type=float, default=None, help="densité de la fibre |E|/(n(n-1)/2) (défaut : = --density)")
    p.add_argument("--seed", type=int, default=42, help="graine aléatoire (défaut 42)")
    p.add_argument("--profil", choices=("aleatoire", "ville"), default="aleatoire", help="aleatoire (benchmarks) ou ville (jeu réaliste)")
    p.add_argument("--out", dest="out_dir", default="data/genere", help="dossier de sortie (défaut data/genere)")
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("reach", help="Module 1 : accessibilité depuis les casernes (Mardin)")
    common(p)
    p.add_argument("--sources", nargs="+", default=None, help="sites de départ (défaut : toutes les casernes)")
    p.add_argument("--weight", choices=ROAD_WEIGHT_CHOICES, default="temps_normal")
    p.set_defaults(func=cmd_reach)

    p = sub.add_parser("routes", help="Module 2 : itinéraires des demandes avant/après (Mardin)")
    common(p)
    p.add_argument("--algo", choices=("dijkstra", "bellman-ford", "floyd-warshall"), default="dijkstra")
    p.add_argument("--weight", choices=ROAD_WEIGHT_CHOICES, default="temps_normal")
    p.set_defaults(func=cmd_routes)

    p = sub.add_parser("negcycle", help="Module 3 : circuits absorbants (Mardin)")
    common(p)
    p.add_argument("--source", default=None, help="site source (défaut : le premier de sites.csv)")
    p.add_argument("--algo", choices=("bellman-ford", "floyd-warshall"), default="bellman-ford")
    p.add_argument("--weight", choices=ROAD_WEIGHT_CHOICES, default="temps_normal")
    p.set_defaults(func=cmd_negcycle)

    p = sub.add_parser("mst", help="Module 4 : arbre couvrant minimal de la fibre (Olivier)")
    common(p)
    p.add_argument("--algo", choices=("kruskal", "prim"), default="kruskal")
    p.add_argument("--cut", nargs=2, metavar=("U", "V"), default=None, help="tronçon de l'arbre à retirer (analyse de panne)")
    p.set_defaults(func=cmd_mst)

    p = sub.add_parser("resilience", help="Module 5 : indicateurs sur tous les scénarios (Olivier)")
    common(p)
    p.add_argument("--weight", choices=ROAD_WEIGHT_CHOICES, default="temps_normal")
    p.set_defaults(func=cmd_resilience)

    p = sub.add_parser("bench", help="benchmarks des algorithmes (Olivier)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--sizes", type=int, nargs="+", default=None)
    p.add_argument("--densities", type=float, nargs="+", default=None)
    p.add_argument("--out", default="results")
    p.set_defaults(func=cmd_bench)

    p = sub.add_parser("run-all", help="régénère tout results/ (tables + figures)")
    p.add_argument("--data-root", default="data", help="dossier racine des données (défaut data)")
    p.add_argument("--out", default="results")
    p.add_argument("--n", type=int, default=1000, help="taille du jeu généré (défaut 1000)")
    p.add_argument("--density", type=float, default=0.01, help="densité du jeu généré (défaut 0.01)")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--skip-bench", action="store_true", help="saute les benchmarks (plus rapide)")
    p.set_defaults(func=cmd_run_all)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValidationError as exc:
        print(exc, file=sys.stderr)
        return EXIT_ERROR
    except NotImplementedError as exc:
        print(f"Pas encore implémenté — {exc}", file=sys.stderr)
        return EXIT_TODO
    except (ValueError, KeyError, FileNotFoundError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return EXIT_ERROR
