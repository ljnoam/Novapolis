"""Tests de la structure Graph (contrat utilisé par tous les algorithmes)."""

import pytest

from novapolis.graph.graph import Graph


def road():
    g = Graph(directed=True)
    for n in "ABCD":
        g.add_node(n, type="quartier")
    g.add_edge("A", "B", temps_normal=5, temps_pointe=8)
    g.add_edge("B", "A", temps_normal=5, temps_pointe=8)
    g.add_edge("B", "C", statut="ferme", temps_normal=2, temps_pointe=3)
    g.add_edge("A", "C", temps_normal=9, temps_pointe=12)
    return g


def fibre():
    g = Graph(directed=False)
    for n in "ABCD":
        g.add_node(n)
    g.add_edge("A", "B", cost=10)
    g.add_edge("C", "B", cost=4)
    g.add_edge("A", "D", statut="panne", cost=7)
    return g


def test_nodes_in_insertion_order_and_attrs():
    g = road()
    assert g.nodes() == ["A", "B", "C", "D"]
    assert g.n_nodes() == 4
    assert g.node_attrs("A") == {"type": "quartier"}


def test_node_attrs_is_a_copy():
    g = road()
    g.node_attrs("A")["type"] = "caserne"
    assert g.node_attrs("A")["type"] == "quartier"


def test_directed_neighbors_ignore_inactive_arcs():
    g = road()
    assert list(g.neighbors("A", "temps_normal")) == [("B", 5.0), ("C", 9.0)]
    assert list(g.neighbors("B", "temps_normal")) == [("A", 5.0)]  # B->C fermé
    assert list(g.neighbors("C", "temps_normal")) == []  # pas d'arc sortant de C
    assert list(g.neighbors("A", "temps_pointe")) == [("B", 8.0), ("C", 12.0)]


def test_directed_edges_and_counts():
    g = road()
    assert list(g.edges("temps_normal")) == [("A", "B", 5.0), ("A", "C", 9.0), ("B", "A", 5.0)]
    assert g.n_edges() == 3
    assert g.n_edges(include_inactive=True) == 4


def test_undirected_edge_seen_from_both_ends():
    g = fibre()
    assert ("A", 10.0) in g.neighbors("B", "cost")
    assert ("B", 4.0) in g.neighbors("C", "cost")
    assert list(g.neighbors("D", "cost")) == []  # A-D en panne


def test_undirected_edges_listed_once():
    g = fibre()
    assert list(g.edges("cost")) == [("A", "B", 10.0), ("B", "C", 4.0)]
    assert g.n_edges() == 2
    assert g.n_edges(include_inactive=True) == 3
    assert len(list(g.all_edges())) == 3


def test_undirected_status_and_weight_apply_to_both_directions():
    g = fibre()
    g.set_status("B", "A", "panne")
    assert g.get_status("A", "B") == "panne"
    assert list(g.neighbors("A", "cost")) == []
    g.set_weight("C", "B", "cost", 99)
    assert g.get_weight("B", "C", "cost") == 99.0


def test_set_status_reopens_arc():
    g = road()
    g.set_status("B", "C", "ouvert")
    assert ("C", 2.0) in g.neighbors("B", "temps_normal")


def test_errors_are_explicit():
    g = road()
    with pytest.raises(KeyError, match="site inexistant"):
        g.add_edge("A", "Z", temps_normal=1)
    with pytest.raises(ValueError, match="déjà"):
        g.add_edge("A", "B", temps_normal=1)
    with pytest.raises(KeyError, match="inexistant"):
        g.set_status("C", "A", "ferme")
    with pytest.raises(KeyError, match="cost"):
        list(g.neighbors("A", "cost"))
    f = fibre()
    with pytest.raises(ValueError):
        f.add_edge("B", "A", cost=1)  # même arête, sens inverse


def test_has_node_and_has_edge():
    g, f = road(), fibre()
    assert g.has_node("A") and not g.has_node("Z")
    assert g.has_edge("B", "C")  # fermé mais stocké
    assert not g.has_edge("C", "B")  # orienté
    assert f.has_edge("B", "C") and f.has_edge("C", "B")  # non orienté


def test_copy_is_deep():
    g = road()
    c = g.copy()
    c.set_status("A", "B", "ferme")
    c.set_weight("A", "C", "temps_normal", 100)
    c.add_node("E")
    assert g.get_status("A", "B") == "ouvert"
    assert g.get_weight("A", "C", "temps_normal") == 9.0
    assert not g.has_node("E")
    assert list(c.all_edges()) != list(g.all_edges())


def test_copy_preserves_everything():
    for g in (road(), fibre()):
        c = g.copy()
        assert c.directed == g.directed
        assert c.nodes() == g.nodes()
        assert list(c.all_edges()) == list(g.all_edges())
        assert c.n_edges(True) == g.n_edges(True)


def test_copy_of_undirected_still_shares_both_directions():
    c = fibre().copy()
    c.set_status("A", "B", "interdit")
    assert c.get_status("B", "A") == "interdit"


def test_add_node_twice_updates_attrs_keeps_edges():
    g = road()
    g.add_node("A", type="caserne")
    assert g.node_attrs("A")["type"] == "caserne"
    assert g.n_nodes() == 4
    assert g.has_edge("A", "B")
