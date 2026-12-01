"""Tests du chargement des CSV vers les deux graphes."""

import math

import pytest

from conftest import DATA
from novapolis.io.loader import load_dataset
from novapolis.io.validator import ValidationError
from novapolis.io.writer import format_value, write_csv, write_json


def test_load_petit():
    ds = load_dataset(DATA / "petit")
    assert ds.name == "petit"
    assert ds.road.directed and not ds.fibre.directed
    assert ds.road.n_nodes() == ds.fibre.n_nodes() == 9
    assert ds.road.n_edges(include_inactive=True) == 16 and ds.road.n_edges() == 15
    assert ds.fibre.n_edges(include_inactive=True) == 11 and ds.fibre.n_edges() == 10
    assert len(ds.demandes) == 5 and ds.demandes[0] == {"id": "D1", "origine": "Q2", "type": "incendie", "priorite": 1}
    assert ds.sites["H1"]["type"] == "hopital"
    assert ds.road.node_attrs("C1")["longitude"] == pytest.approx(2.01)
    assert ds.sites_of_type("caserne") == ["C1", "C2"]
    assert not ds.synthetic


def test_petit_has_isolated_site_and_directed_cycle():
    ds = load_dataset(DATA / "petit")
    # Q4 : aucun arc entrant ni sortant, aucune arête de fibre.
    assert list(ds.road.neighbors("Q4", "temps_normal")) == []
    assert all("Q4" not in (u, v) for u, v, _ in ds.road.edges("temps_normal"))
    assert list(ds.fibre.neighbors("Q4", "cost")) == []
    # Cycle orienté à sens unique Q1 -> Q2 -> Q3 -> Q1.
    arcs = {(u, v) for u, v, _ in ds.road.edges("temps_normal")}
    assert {("Q1", "Q2"), ("Q2", "Q3"), ("Q3", "Q1")} <= arcs
    assert ("Q2", "Q1") not in arcs


def test_load_realiste_and_marked_synthetic():
    ds = load_dataset(DATA / "realiste")
    assert ds.road.n_nodes() >= 100
    assert ds.synthetic
    assert {"fermeture_axe", "panne_fibre"} <= set(ds.scenarios())


def test_extra_columns_kept_on_sites(make_dataset):
    sites = "id,nom,type,longitude,latitude,arrondissement\nA,A,caserne,2,47,1er\nB,B,quartier,2,47,2e\nC,C,quartier,2,47,2e\n"
    ds = load_dataset(make_dataset(sites=sites))
    assert ds.sites["A"]["arrondissement"] == "1er"


def test_invalid_dataset_raises_with_full_report(make_dataset):
    d = make_dataset(routes="u,v,temps_normal,temps_pointe,statut\nA,Z,1,2,ouvert\nA,B,-1,2,ouvert\n")
    with pytest.raises(ValidationError) as exc:
        load_dataset(d)
    assert len(exc.value.report.errors) == 2
    assert "site inexistant 'Z'" in str(exc.value)


def test_optional_files_missing(make_dataset):
    ds = load_dataset(make_dataset(fibre=None, demandes=None, scenarios=None))
    assert ds.fibre.n_edges() == 0 and ds.demandes == []


# --- writer ---------------------------------------------------------------
def test_format_value():
    assert format_value(math.inf) == "inf"
    assert format_value(-math.inf) == "-inf"
    assert format_value(["C1", "Q1", "Q2"]) == "C1>Q1>Q2"
    assert format_value(True) == "oui"
    assert format_value(None) == ""
    assert format_value(2.5) == "2.5"


def test_write_csv_and_json(tmp_path):
    rows = [{"demande": "D1", "cout": 5.0, "chemin": ["A", "B"]}, {"demande": "D2", "cout": math.inf, "chemin": []}]
    p = write_csv(rows, tmp_path / "sous" / "t.csv")
    assert p.read_text(encoding="utf-8").splitlines() == ["demande,cout,chemin", "D1,5,A>B", "D2,inf,"]
    j = write_json({"d": -math.inf, "s": {"b", "a"}}, tmp_path / "t.json")
    assert '"d": "-inf"' in j.read_text(encoding="utf-8")
    assert '"a",' in j.read_text(encoding="utf-8")
