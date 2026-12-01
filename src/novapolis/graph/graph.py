"""Structure de graphe commune aux deux réseaux.

CONTRAT D'INTERFACE — à figer ensemble au kick-off, puis ne plus changer sans prévenir les 3.
Tous les algorithmes (Mardin, Olivier) n'utilisent QUE ces méthodes.

Représentation : listes d'adjacence (dict) -> parcours en O(|V| + |E|).
- Réseau routier : directed=True, poids possibles "temps_normal" / "temps_pointe".
- Réseau fibre   : directed=False, poids "cost".
Une arête/arc fermé(e) (statut != "ouvert") reste stocké(e) mais n'est pas renvoyé(e) par neighbors().

Choix des structures (à reprendre dans le rapport)
--------------------------------------------------
- ``_nodes : dict[id, dict]`` : attributs de chaque site. Un ``dict`` Python garde l'ordre
  d'insertion, donc ``nodes()`` et ``edges()`` sont **déterministes** (même ordre que les CSV),
  ce qui rend les départages à coût égal reproductibles.
- ``_adj : dict[u, dict[v, _Edge]]`` : liste d'adjacence sous forme de dictionnaire de
  dictionnaires. On obtient :
    * le parcours des voisins de u en O(deg(u)) -> DFS/BFS en O(|V| + |E|) ;
    * le test « l'arc u->v existe-t-il ? » et la modification d'un arc en O(1) en moyenne,
      ce dont ``scenario.py`` a besoin pour fermer un tronçon.
  Une matrice d'adjacence coûterait O(|V|²) en mémoire (10⁶ cases pour 1 000 sites alors que
  le réseau en a ~10⁴) et O(|V|) pour lister les voisins : inadaptée à des réseaux urbains creux.
- Non orienté : l'arête u-v est un **seul** objet ``_Edge`` référencé par ``_adj[u][v]`` et
  ``_adj[v][u]``. Fermer ou repondérer u-v agit donc automatiquement sur les deux sens.
- Un arc fermé n'est pas supprimé : on change son statut. On peut ainsi le rouvrir, le compter,
  et retrouver « les arêtes disponibles du graphe initial » (analyse de panne, Module 4).
- Pas de multi-arcs : au plus un arc u->v (le validateur rejette les doublons).

Responsable : Noam
"""

from __future__ import annotations

from typing import Iterator

#: Le seul statut qui rend un arc / une arête utilisable par les algorithmes.
ACTIVE_STATUS = "ouvert"


class _Edge:
    """Un arc (orienté) ou une arête (non orientée) : statut + poids nommés."""

    __slots__ = ("statut", "weights")

    def __init__(self, statut: str, weights: dict[str, float]) -> None:
        self.statut = statut
        self.weights = weights

    def clone(self) -> "_Edge":
        return _Edge(self.statut, dict(self.weights))


class Graph:
    """Graphe orienté ou non, pondéré par plusieurs poids nommés, avec statut par arc/arête."""

    def __init__(self, directed: bool) -> None:
        self.directed = bool(directed)
        self._nodes: dict[str, dict] = {}
        self._adj: dict[str, dict[str, _Edge]] = {}
        # Rang d'insertion de chaque sommet : sert à émettre chaque arête non orientée une seule fois.
        self._rank: dict[str, int] = {}
        self._n_stored_edges = 0

    # --- construction ---------------------------------------------------
    def add_node(self, node_id: str, **attrs) -> None:
        """Ajoute un site (attrs : nom, type, longitude, latitude).

        Si le site existe déjà, ses attributs sont mis à jour (ses arcs sont conservés). O(1).
        """
        if node_id in self._nodes:
            self._nodes[node_id].update(attrs)
            return
        self._nodes[node_id] = dict(attrs)
        self._adj[node_id] = {}
        self._rank[node_id] = len(self._rank)

    def add_edge(self, u: str, v: str, statut: str = "ouvert", **weights: float) -> None:
        """Ajoute un arc u->v (ou une arête u-v si non orienté). weights : temps_normal, temps_pointe, cost...

        Les deux extrémités doivent déjà exister (``KeyError`` sinon : un arc vers un site
        inexistant est une erreur de données, pas un cas à créer silencieusement).
        Un arc u->v déjà présent lève ``ValueError`` (pas de multi-arcs). O(1).
        """
        for x in (u, v):
            if x not in self._nodes:
                raise KeyError(f"site inexistant : {x!r} (arc {u!r} -> {v!r})")
        if v in self._adj[u]:
            kind = "arc" if self.directed else "arête"
            raise ValueError(f"{kind} déjà présent(e) : {u!r} - {v!r}")
        edge = _Edge(statut, {k: float(w) for k, w in weights.items()})
        self._adj[u][v] = edge
        if not self.directed:
            self._adj[v][u] = edge  # même objet : une modification vaut pour les deux sens
        self._n_stored_edges += 1

    # --- lecture (utilisé par les algorithmes) ---------------------------
    def nodes(self) -> list[str]:
        """Identifiants des sites, dans l'ordre d'insertion. O(|V|)."""
        return list(self._nodes)

    def node_attrs(self, node_id: str) -> dict:
        """Attributs du site (copie : la modifier ne change pas le graphe). ``KeyError`` si absent."""
        return dict(self._nodes[node_id])

    def neighbors(self, u: str, weight: str) -> Iterator[tuple[str, float]]:
        """(voisin, poids) pour chaque arc/arête ACTIF sortant de u.

        Un arc dont le statut n'est pas « ouvert » (ferme, travaux, interdit, panne) est ignoré.
        ``KeyError`` si u n'existe pas ou si un arc actif n'a pas le poids demandé. O(deg(u)).
        """
        for v, edge in self._adj[u].items():
            if edge.statut == ACTIVE_STATUS:
                yield v, self._weight_of(edge, weight, u, v)

    def edges(self, weight: str) -> Iterator[tuple[str, str, float]]:
        """(u, v, poids) des arcs/arêtes actifs. Non orienté : chaque arête une seule fois.

        Ordre déterministe (ordre d'insertion des sites puis des arcs). Non orienté : l'arête
        est émise depuis l'extrémité insérée en premier. O(|V| + |E|).
        """
        for u, adj in self._adj.items():
            for v, edge in adj.items():
                if not self.directed and self._rank[v] < self._rank[u]:
                    continue
                if edge.statut == ACTIVE_STATUS:
                    yield u, v, self._weight_of(edge, weight, u, v)

    def n_nodes(self) -> int:
        """Nombre de sites. O(1)."""
        return len(self._nodes)

    def n_edges(self, include_inactive: bool = False) -> int:
        """Nombre d'arcs (ou d'arêtes) ACTIFS ; tous ceux stockés si ``include_inactive``.

        C'est le |E| des complexités : seuls les arcs actifs sont parcourus. O(|E|) pour le
        compte des actifs, O(1) avec ``include_inactive=True``.
        """
        if include_inactive:
            return self._n_stored_edges
        return sum(1 for _ in self._iter_stored() if _[2].statut == ACTIVE_STATUS)

    # --- lecture complémentaire (affichage, scénarios, tests) -----------
    def has_node(self, node_id: str) -> bool:
        """Vrai si le site existe. O(1)."""
        return node_id in self._nodes

    def has_edge(self, u: str, v: str) -> bool:
        """Vrai si l'arc u->v (ou l'arête u-v) est stocké(e), quel que soit son statut. O(1)."""
        return u in self._adj and v in self._adj[u]

    def get_status(self, u: str, v: str) -> str:
        """Statut de l'arc u->v (``KeyError`` s'il n'existe pas). O(1)."""
        return self._edge(u, v).statut

    def get_weight(self, u: str, v: str, weight: str) -> float:
        """Poids nommé de l'arc u->v, même s'il est fermé (``KeyError`` sinon). O(1)."""
        return self._weight_of(self._edge(u, v), weight, u, v)

    def all_edges(self) -> Iterator[tuple[str, str, str, dict[str, float]]]:
        """(u, v, statut, poids) de TOUS les arcs stockés, actifs ou non (copie des poids).

        Sert à l'affichage, à l'écriture et à retrouver les arêtes du graphe initial. O(|V| + |E|).
        """
        for u, v, edge in self._iter_stored():
            yield u, v, edge.statut, dict(edge.weights)

    # --- modification (utilisé par scenario.py) --------------------------
    def set_status(self, u: str, v: str, statut: str) -> None:
        """Change le statut de l'arc u->v (des deux sens pour une arête). ``KeyError`` si absent. O(1)."""
        self._edge(u, v).statut = statut

    def set_weight(self, u: str, v: str, weight: str, value: float) -> None:
        """Change (ou ajoute) le poids nommé de l'arc u->v. ``KeyError`` si l'arc est absent. O(1)."""
        self._edge(u, v).weights[weight] = float(value)

    def copy(self) -> "Graph":
        """Copie profonde : un scénario ne modifie JAMAIS le graphe de base.

        Les attributs des sites et chaque arc sont dupliqués ; dans un graphe non orienté,
        les deux sens d'une arête partagent encore un même objet dans la copie. O(|V| + |E|).
        """
        g = Graph(self.directed)
        for node_id, attrs in self._nodes.items():
            g.add_node(node_id, **attrs)
        for u, v, edge in self._iter_stored():
            clone = edge.clone()
            g._adj[u][v] = clone
            if not self.directed:
                g._adj[v][u] = clone
        g._n_stored_edges = self._n_stored_edges
        return g

    # --- interne ----------------------------------------------------------
    def _iter_stored(self) -> Iterator[tuple[str, str, _Edge]]:
        for u, adj in self._adj.items():
            for v, edge in adj.items():
                if not self.directed and self._rank[v] < self._rank[u]:
                    continue
                yield u, v, edge

    def _edge(self, u: str, v: str) -> _Edge:
        try:
            return self._adj[u][v]
        except KeyError:
            kind = "arc" if self.directed else "arête"
            raise KeyError(f"{kind} inexistant(e) : {u!r} -> {v!r}") from None

    @staticmethod
    def _weight_of(edge: _Edge, weight: str, u: str, v: str) -> float:
        try:
            return edge.weights[weight]
        except KeyError:
            raise KeyError(
                f"poids {weight!r} absent sur {u!r} -> {v!r} (poids disponibles : {sorted(edge.weights)})"
            ) from None

    def __repr__(self) -> str:
        kind = "orienté" if self.directed else "non orienté"
        return f"Graph({kind}, {self.n_nodes()} sommets, {self.n_edges()} actifs / {self.n_edges(True)} stockés)"
