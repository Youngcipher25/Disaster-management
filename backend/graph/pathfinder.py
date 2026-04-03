"""
Pathfinding on the evacuation grid.

Primary:  A* with cost = edge_weight + 5.0 * dest_risk_score
Fallback: Dijkstra (ignoring risk) if A* finds no safe path.
"""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

import networkx as nx


# ──── cost helpers ───────────────────────────────────────────────────────────
RISK_WEIGHT = 5.0


def _risk_cost(G: nx.Graph, u: str, v: str, edge_data: dict) -> float:
    """A* / Dijkstra weight function: distance + risk penalty on *v*."""
    return edge_data.get("weight", 1.0) + RISK_WEIGHT * G.nodes[v]["risk_score"]


def _heuristic(G: nx.Graph, u: str, v: str) -> float:
    """Haversine-style lower bound between u and v (admissible)."""
    lat1, lon1 = G.nodes[u]["lat"], G.nodes[u]["lon"]
    lat2, lon2 = G.nodes[v]["lat"], G.nodes[v]["lon"]
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 6371.0 * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ──── public API ─────────────────────────────────────────────────────────────
def find_route(
    G: nx.Graph,
    start: str,
    destination: str,
) -> Tuple[Optional[List[str]], str]:
    """
    Find a path from *start* to *destination*.

    Returns
    -------
    (path, route_type)
        path is a list of node IDs or None if completely unreachable.
        route_type is "ASTAR" or "DIJKSTRA_FALLBACK".
    """
    if start not in G or destination not in G:
        return None, "INVALID_NODES"

    # --- attempt A* (risk-aware) ---
    try:
        path = nx.astar_path(
            G,
            start,
            destination,
            heuristic=lambda u, v: _heuristic(G, u, v),
            weight=lambda u, v, d: _risk_cost(G, u, v, d),
        )
        return path, "ASTAR"
    except nx.NetworkXNoPath:
        pass

    # --- fallback: plain Dijkstra ---
    try:
        path = nx.dijkstra_path(G, start, destination, weight="weight")
        return path, "DIJKSTRA_FALLBACK"
    except nx.NetworkXNoPath:
        return None, "NO_PATH"
