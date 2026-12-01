"""Tests de l'application des scénarios : toujours sur une copie, la référence reste inchangée."""

import pytest

from conftest import DATA
from novapolis.graph.scenario import apply_scenario, list_scenarios
from novapolis.io.loader import load_dataset


def snapshot(graph):
    return list(graph.all_edges()), [graph.node_attrs(n) for n in graph.nodes()]


@pytest.mark.parametrize("name", ["petit", "realiste"])
def test_base_graph_unchanged_after_every_scenario(name):
    ds = load_dataset(DATA / name)
    before_road, before_fibre = snapshot(ds.road), snapshot(ds.fibre)
    for scenario in ds.scenarios():
        road, fibre, _ = ds.scenario(scenario)
        assert road is not ds.road and fibre is not ds.fibre
    assert snapshot(ds.road) == before_road
    assert snapshot(ds.fibre) == before_fibre


def test_csv_files_unchanged_by_scenarios():
    files = sorted((DATA / "petit").glob("*.csv")) + [DATA / "scenarios" / "scenarios.csv"]
    before = [f.read_bytes() for f in files]
    ds = load_dataset(DATA / "petit")
    for scenario in ds.scenarios():
        ds.scenario(scenario)
    assert [f.read_bytes() for f in files] == before


def test_normal_is_an_identical_copy():
    ds = load_dataset(DATA / "petit")
    road, fibre, changes = ds.scenario("normal")
    assert changes == []
    assert snapshot(road) == snapshot(ds.road)
    assert snapshot(fibre) == snapshot(ds.fibre)


def test_list_scenarios_petit():
    ds = load_dataset(DATA / "petit")
    assert ds.scenarios() == ["normal", "fermeture_axe", "panne_fibre"]
    assert list_scenarios(None) == ["normal"]


def test_fermeture_axe_petit():
    ds = load_dataset(DATA / "petit")
    road, fibre, changes = ds.scenario("fermeture_axe")
    assert road.get_status("C1", "Q1") == "ferme"
    assert road.get_status("Q1", "C1") == "ferme"
    assert ("Q1", 3.0) not in road.neighbors("C1", "temps_normal")
    assert road.get_weight("H1", "Q2", "temps_normal") == 9.0
    assert road.n_edges() == ds.road.n_edges() - 2
    assert fibre.n_edges() == ds.fibre.n_edges()  # le scénario ne touche pas la fibre
    assert changes == ["route C1->Q1 : ouvert -> ferme", "route Q1->C1 : ouvert -> ferme",
                       "route H1->Q2 : temps_normal 6 -> 9"]


def test_panne_fibre_petit():
    ds = load_dataset(DATA / "petit")
    road, fibre, changes = ds.scenario("panne_fibre")
    assert fibre.get_status("Q3", "Q2") == "panne"  # non orienté : les deux sens
    assert changes == ["fibre Q2-Q3 : ouvert -> panne"]
    assert road.n_edges() == ds.road.n_edges()


def test_open_and_custom_status(make_dataset):
    routes = "u,v,temps_normal,temps_pointe,statut\nA,B,5,7,ferme\nB,C,3,4,ouvert\n"
    scen = ("scenario,reseau,u,v,action,valeur\n"
            "reouverture,route,A,B,ouvrir,\n"
            "reouverture,route,B,C,fermer,statut=travaux\n"
            "reouverture,fibre,A,B,fermer,statut=interdit\n")
    ds = load_dataset(make_dataset(routes=routes, scenarios=scen))
    road, fibre, changes = ds.scenario("reouverture")
    assert road.get_status("A", "B") == "ouvert"
    assert road.get_status("B", "C") == "travaux"
    assert fibre.get_status("A", "B") == "interdit"
    assert ds.road.get_status("A", "B") == "ferme"  # base intacte
    assert len(changes) == 3


def test_modify_peak_time_and_cost(make_dataset):
    scen = ("scenario,reseau,u,v,action,valeur\n"
            "pointe,route,A,B,modifier,temps_pointe=30\n"
            "pointe,fibre,B,C,modifier,cost=12.5\n")
    ds = load_dataset(make_dataset(scenarios=scen))
    road, fibre, _ = ds.scenario("pointe")
    assert road.get_weight("A", "B", "temps_pointe") == 30.0
    assert fibre.get_weight("C", "B", "cost") == 12.5
    assert ds.road.get_weight("A", "B", "temps_pointe") == 7.0


def test_unknown_scenario_lists_available():
    ds = load_dataset(DATA / "petit")
    with pytest.raises(ValueError, match="disponibles : normal, fermeture_axe, panne_fibre"):
        ds.scenario("tempete")


def test_scenario_on_missing_arc_raises(make_dataset, tmp_path):
    ds = load_dataset(make_dataset())
    bad = tmp_path / "bad.csv"
    bad.write_text("scenario,reseau,u,v,action,valeur\nx,route,C,A,fermer,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="ligne 2.*C->A inexistant"):
        apply_scenario(ds.road, "x", "route", str(bad))


def test_unknown_network_raises():
    ds = load_dataset(DATA / "petit")
    with pytest.raises(ValueError, match="réseau inconnu"):
        apply_scenario(ds.road, "normal", "eau", None)


def test_jeu_column_filters_rows():
    petit = load_dataset(DATA / "petit")  # utilise data/scenarios/scenarios.csv, colonne jeu = petit
    assert petit.scenarios_path.name == "scenarios.csv"
    _, _, changes = petit.scenario("fermeture_axe")
    assert all("N0" not in c for c in changes)
