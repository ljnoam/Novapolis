"""Tests de la CLI : codes de sortie et messages des sous-commandes de Noam."""

from conftest import DATA
from novapolis.cli import EXIT_ERROR, EXIT_OK, EXIT_TODO, main


def test_validate_ok(capsys):
    assert main(["validate", "--data", str(DATA / "petit"), str(DATA / "realiste")]) == EXIT_OK
    assert "-> OK" in capsys.readouterr().out


def test_validate_rejects_bad_data(make_dataset, capsys):
    d = make_dataset(routes="u,v,temps_normal,temps_pointe,statut\nA,Z,1,2,ouvert\n")
    assert main(["validate", "--data", str(d)]) == EXIT_ERROR
    out = capsys.readouterr().out
    assert "REJETÉ" in out and "ligne 2" in out and "'Z'" in out


def test_info_reports_base_unchanged(capsys):
    assert main(["info", "--data", str(DATA / "petit"), "--scenario", "fermeture_axe"]) == EXIT_OK
    out = capsys.readouterr().out
    assert "route C1->Q1 : ouvert -> ferme" in out
    assert "graphe de base inchangé : oui" in out


def test_unknown_scenario_is_an_error(capsys):
    assert main(["info", "--data", str(DATA / "petit"), "--scenario", "tempete"]) == EXIT_ERROR
    assert "disponibles" in capsys.readouterr().err


def test_scenarios_write(tmp_path):
    assert main(["scenarios", "--data", str(DATA / "petit"), "--write", "--out", str(tmp_path)]) == EXIT_OK
    assert (tmp_path / "tables" / "scenarios_petit.csv").exists()


def test_generate(tmp_path, capsys):
    out = tmp_path / "g"
    assert main(["generate", "--n", "120", "--density", "0.05", "--seed", "3", "--out", str(out)]) == EXIT_OK
    assert (out / "routes.csv").exists() and "validation                 OK" in capsys.readouterr().out


def test_not_yet_plugged_command_has_clear_message(capsys):
    code = main(["reach", "--data", str(DATA / "petit")])
    if code == EXIT_TODO:  # tant que Mardin n'a pas branché le Module 1
        assert "Mardin" in capsys.readouterr().err
    else:
        assert code == EXIT_OK
