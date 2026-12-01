"""Tests du validateur : chaque erreur doit être détectée avec fichier, ligne et cause."""

import pytest

from conftest import DATA, ROUTES, SITES
from novapolis.io.validator import validate_dataset


def errors_of(report):
    return [str(e) for e in report.errors]


def assert_one_error(report, *fragments, line=None):
    msgs = errors_of(report)
    matching = [m for m in msgs if all(f in m for f in fragments)]
    assert matching, f"aucune erreur contenant {fragments} dans {msgs}"
    if line is not None:
        assert any(f"ligne {line} " in m for m in matching), matching


@pytest.mark.parametrize("name", ["petit", "realiste"])
def test_shipped_datasets_are_valid(name):
    report = validate_dataset(DATA / name)
    assert report.ok, report.summary()


def test_minimal_dataset_is_valid(make_dataset):
    report = validate_dataset(make_dataset())
    assert report.ok, report.summary()
    assert report.warnings == []


def test_missing_required_file(make_dataset):
    report = validate_dataset(make_dataset(routes=None))
    assert_one_error(report, "routes.csv", "fichier introuvable")


def test_optional_files_absent_only_warn(make_dataset):
    report = validate_dataset(make_dataset(fibre=None, demandes=None, scenarios=None))
    assert report.ok
    assert len(report.warnings) == 2


def test_missing_dir():
    report = validate_dataset("pas/un/dossier")
    assert not report.ok


def test_missing_column(make_dataset):
    report = validate_dataset(make_dataset(routes="u,v,temps_normal,statut\nA,B,5,ouvert\n"))
    assert_one_error(report, "routes.csv", "ligne 1", "temps_pointe")


def test_extra_column_allowed(make_dataset):
    routes = "u,v,temps_normal,temps_pointe,statut,type_voie,capacite\nA,B,5,7,ouvert,avenue,1200\n"
    assert validate_dataset(make_dataset(routes=routes)).ok


def test_wrong_field_count(make_dataset):
    report = validate_dataset(make_dataset(routes=ROUTES + "A,C,1,2\n"))
    assert_one_error(report, "routes.csv", "champ(s)", line=4)


def test_duplicate_site_id(make_dataset):
    report = validate_dataset(make_dataset(sites=SITES + "B,Doublon,quartier,2.0,47.0\n"))
    assert_one_error(report, "sites.csv", "'B' en double", "ligne 3", line=5)


def test_unknown_site_in_route(make_dataset):
    report = validate_dataset(make_dataset(routes=ROUTES + "C,Z,1,2,ouvert\n"))
    assert_one_error(report, "routes.csv", "site inexistant 'Z'", "colonne v", line=4)


def test_unknown_site_in_fibre_and_demande(make_dataset):
    report = validate_dataset(make_dataset(
        fibre="u,v,cost,statut\nX,A,3,ouvert\n",
        demandes="id,origine,type,priorite\nD1,Y,incendie,1\n",
    ))
    assert_one_error(report, "fibre.csv", "site inexistant 'X'", line=2)
    assert_one_error(report, "demandes.csv", "site inexistant 'Y'", line=2)


def test_negative_time_rejected_outside_tests_negatifs(make_dataset):
    report = validate_dataset(make_dataset(routes=ROUTES + "C,A,-4,2,ouvert\n"))
    assert_one_error(report, "temps négatif", "tests_negatifs", line=4)


def test_negative_time_accepted_in_tests_negatifs(make_dataset):
    d = make_dataset(name="tests_negatifs/circuit", routes=ROUTES + "C,A,-9,-9,ouvert\n", fibre=None, demandes=None, scenarios=None)
    report = validate_dataset(d)
    assert report.ok, report.summary()
    assert report.allow_negative


def test_negative_fibre_cost_always_rejected(make_dataset):
    d = make_dataset(name="tests_negatifs/x", fibre="u,v,cost,statut\nA,B,-1,ouvert\n", scenarios=None)
    assert_one_error(validate_dataset(d), "fibre.csv", "coût négatif")


@pytest.mark.parametrize("value, cause", [("abc", "n'est pas un nombre"), ("3,5", "séparateur décimal"),
                                          ("nan", "fini"), ("", "valeur vide")])
def test_bad_numbers(make_dataset, value, cause):
    routes = f'u,v,temps_normal,temps_pointe,statut\nA,B,"{value}",7,ouvert\n'
    assert_one_error(validate_dataset(make_dataset(routes=routes)), "temps_normal", cause, line=2)


def test_bad_enums(make_dataset):
    report = validate_dataset(make_dataset(
        sites=SITES + "E,École,lycee,2.0,47.0\n",
        routes=ROUTES + "C,A,1,2,bouche\n",
        fibre="u,v,cost,statut\nA,B,1,cassee\n",
    ))
    assert_one_error(report, "sites.csv", "'lycee' invalide")
    assert_one_error(report, "routes.csv", "'bouche' invalide")
    assert_one_error(report, "fibre.csv", "'cassee' invalide")


def test_coordinates_out_of_range(make_dataset):
    report = validate_dataset(make_dataset(sites=SITES + "E,Loin,quartier,200,47\n"))
    assert_one_error(report, "longitude", "hors de")


def test_self_loop_and_duplicate_arc(make_dataset):
    report = validate_dataset(make_dataset(routes=ROUTES + "A,A,1,1,ouvert\nA,B,6,8,ouvert\n"))
    assert_one_error(report, "boucle", line=4)
    assert_one_error(report, "arc A -> B en double", line=5)


def test_reverse_fibre_edge_is_a_duplicate(make_dataset):
    report = validate_dataset(make_dataset(fibre="u,v,cost,statut\nA,B,1,ouvert\nB,A,2,ouvert\n"))
    assert_one_error(report, "arête B - A en double", line=3)


def test_reverse_route_is_not_a_duplicate(make_dataset):
    assert validate_dataset(make_dataset(routes=ROUTES + "B,A,5,7,ouvert\n")).ok


def test_bad_priority_and_duplicate_demande(make_dataset):
    report = validate_dataset(make_dataset(demandes="id,origine,type,priorite\nD1,C,incendie,4\nD1,B,medical,x\n"))
    assert_one_error(report, "priorite", "hors de [1, 3]", line=2)
    assert_one_error(report, "'D1' en double", line=3)
    assert_one_error(report, "priorite", "pas un entier", line=3)


def test_peak_lower_than_normal_is_a_warning(make_dataset):
    report = validate_dataset(make_dataset(routes=ROUTES + "C,A,10,5,ouvert\n"))
    assert report.ok
    assert any("temps_pointe" in str(w) for w in report.warnings)


def test_all_errors_reported_not_only_first(make_dataset):
    report = validate_dataset(make_dataset(routes=ROUTES + "C,Z,1,2,ouvert\nA,C,-1,2,ouvert\nB,A,1,2,bof\n"))
    assert len(report.errors) == 3


def test_empty_file(make_dataset):
    assert_one_error(validate_dataset(make_dataset(sites="")), "sites.csv", "vide")


def test_bom_is_accepted(make_dataset):
    d = make_dataset()
    (d / "sites.csv").write_text("﻿" + SITES, encoding="utf-8")
    assert validate_dataset(d).ok


def test_not_utf8(make_dataset):
    d = make_dataset()
    (d / "sites.csv").write_bytes(SITES.replace("Caserne", "Ca\xe9serne").encode("latin-1"))
    assert_one_error(validate_dataset(d), "UTF-8")


# --- scenarios.csv -------------------------------------------------------
def test_scenario_on_unknown_arc(make_dataset):
    scen = "scenario,reseau,u,v,action,valeur\nfermeture_axe,route,B,A,fermer,\npanne_fibre,fibre,A,C,fermer,\n"
    report = validate_dataset(make_dataset(scenarios=scen))
    assert_one_error(report, "scenarios.csv", "arc B -> A absent", line=2)
    assert_one_error(report, "scenarios.csv", "arête A - C absente", line=3)


def test_scenario_bad_values(make_dataset):
    scen = ("scenario,reseau,u,v,action,valeur\n"
            "fermeture_axe,route,A,B,modifier,temps_normal\n"
            "fermeture_axe,route,A,B,modifier,cost=4\n"
            "fermeture_axe,route,A,B,detruire,\n"
            "panne_fibre,fibre,A,B,modifier,cost=-3\n"
            "normal,route,A,B,fermer,\n"
            "panne_fibre,fibre,A,B,fermer,statut=ouvert\n")
    report = validate_dataset(make_dataset(scenarios=scen))
    assert_one_error(report, "champ=valeur", line=2)
    assert_one_error(report, "non modifiable", line=3)
    assert_one_error(report, "'detruire' invalide", line=4)
    assert_one_error(report, "négatif", line=5)
    assert_one_error(report, "implicite", line=6)
    assert_one_error(report, "statut=", line=7)


def test_scenario_rows_of_other_dataset_are_skipped(make_dataset):
    scen = ("scenario,reseau,u,v,action,valeur,jeu\n"
            "fermeture_axe,route,X1,X2,fermer,,autre\n"
            "fermeture_axe,route,A,B,fermer,,jeu\n"
            "panne_fibre,fibre,B,C,fermer,,*\n")
    assert validate_dataset(make_dataset(scenarios=scen)).ok


def test_missing_minimum_scenarios_warns(make_dataset):
    report = validate_dataset(make_dataset(scenarios="scenario,reseau,u,v,action,valeur\n"))
    assert report.ok
    assert {"fermeture_axe", "panne_fibre"} <= {w.message.split("'")[1] for w in report.warnings}
