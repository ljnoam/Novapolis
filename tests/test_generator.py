"""Tests du générateur : taille, densité, reproductibilité, validité, marquage synthétique."""

import pytest

from novapolis.generator import generate, generate_city, generate_random
from novapolis.io.loader import load_dataset
from novapolis.io.validator import validate_dataset


def test_same_seed_same_data():
    assert generate_random(200, 0.05, seed=7) == generate_random(200, 0.05, seed=7)


def test_different_seed_different_data():
    assert generate_random(200, 0.05, seed=7)["routes"] != generate_random(200, 0.05, seed=8)["routes"]


@pytest.mark.parametrize("n, density", [(300, 0.02), (100, 0.5), (50, 1.0)])
def test_requested_density_is_reached(n, density):
    data = generate_random(n, density, seed=1)
    assert len(data["sites"]) == n
    assert len(data["routes"]) == round(density * n * (n - 1))
    assert len(data["fibre"]) == round(density * n * (n - 1) / 2)


def test_density_below_tree_minimum_keeps_tree():
    data = generate_random(100, 0.0, seed=1)
    assert len(data["routes"]) == 2 * 99 and len(data["fibre"]) == 99
    assert data["meta"]["densite_effective_routes"] > 0


def test_no_loops_no_duplicates():
    data = generate_random(150, 0.1, seed=3)
    arcs = [(r["u"], r["v"]) for r in data["routes"]]
    assert len(arcs) == len(set(arcs)) and all(u != v for u, v in arcs)
    edges = [frozenset((r["u"], r["v"])) for r in data["fibre"]]
    assert len(edges) == len(set(edges)) and all(len(e) == 2 for e in edges)


def test_bad_parameters():
    with pytest.raises(ValueError):
        generate_random(1, 0.1, seed=0)
    with pytest.raises(ValueError):
        generate_random(10, 1.5, seed=0)


def test_generated_1000_is_valid_synthetic_and_loadable(tmp_path):
    out = tmp_path / "genere"
    meta = generate(n=1000, density=0.01, seed=42, out=out)
    assert meta["sites"] == 1000 and meta["graine"] == 42
    assert "SYNTHÉTIQUE" in (out / "SYNTHETIQUE.md").read_text(encoding="utf-8")
    assert validate_dataset(out).ok
    ds = load_dataset(out)
    assert ds.synthetic and ds.road.n_nodes() == 1000
    assert all(a["nom"].startswith("SYN-") for a in ds.sites.values())
    assert {"fermeture_axe", "panne_fibre"} <= set(ds.scenarios())
    for scenario in ds.scenarios():
        ds.scenario(scenario)  # toutes les lignes s'appliquent


def test_generation_writes_identical_files(tmp_path):
    a, b = tmp_path / "a" / "genere", tmp_path / "b" / "genere"
    generate(n=300, density=0.02, seed=5, out=a)
    generate(n=300, density=0.02, seed=5, out=b)
    for name in ("sites.csv", "routes.csv", "fibre.csv", "demandes.csv", "scenarios.csv", "SYNTHETIQUE.md"):
        assert (a / name).read_bytes() == (b / name).read_bytes()


def test_city_profile_matches_shipped_realiste(tmp_path):
    """data/realiste est exactement ce que produit la commande documentée."""
    from conftest import DATA

    out = tmp_path / "realiste"
    generate(profil="ville", seed=2026, out=out)
    for name in ("sites.csv", "routes.csv", "fibre.csv", "demandes.csv", "scenarios.csv", "SYNTHETIQUE.md"):
        assert (out / name).read_bytes() == (DATA / "realiste" / name).read_bytes(), name


def test_city_has_at_least_100_sites_and_all_types():
    data = generate_city()
    assert len(data["sites"]) >= 100
    assert {s["type"] for s in data["sites"]} == {"caserne", "hopital", "ecole", "telecom", "quartier"}
