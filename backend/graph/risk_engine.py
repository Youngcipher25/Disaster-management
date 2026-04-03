"""
Risk-propagation engine.

Uses BFS from each epicentre and applies an exponential-decay risk
score based on the disaster profile.

Disaster profiles
─────────────────
  FIRE        radius=2  decay=0.40
  FLOOD       radius=4  decay=0.20
  EARTHQUAKE  radius=6  decay=0.12
"""

from __future__ import annotations

from collections import deque
from typing import Dict, List, Tuple

import networkx as nx

from graph.map_graph import _haversine

# ──── disaster profiles ──────────────────────────────────────────────────────
DISASTER_PROFILES: Dict[str, Dict[str, float]] = {
    "FIRE":       {"radius_km": 0.6, "decay": 1.0 / 0.6},  # drops to 0 at 0.6km
    "FLOOD":      {"radius_km": 1.2, "decay": 1.0 / 1.2},
    "EARTHQUAKE": {"radius_km": 2.0, "decay": 1.0 / 2.0},
}


def propagate_risk(
    G: nx.Graph,
    epicentres: List[str],
    disaster_type: str,
) -> List[str]:
    profile = DISASTER_PROFILES.get(disaster_type.upper())
    if profile is None:
        return []

    radius_km = profile["radius_km"]
    decay = profile["decay"]
    affected: List[str] = []

    for src in epicentres:
        if src not in G:
            continue
            
        src_lat = G.nodes[src]["lat"]
        src_lon = G.nodes[src]["lon"]

        for nid, data in G.nodes(data=True):
            dist = _haversine(src_lat, src_lon, data["lat"], data["lon"])
            if dist <= radius_km:
                risk = max(0.0, 1.0 - (dist * decay))
                current = data.get("risk_score", 0.0)
                if risk > current:
                    G.nodes[nid]["risk_score"] = round(risk, 4)
                    G.nodes[nid]["zone_type"] = _zone_label(risk)
                    if nid not in affected:
                        affected.append(nid)

    return affected


def reset_risk(G: nx.Graph) -> None:
    """Set every node back to 0 risk / NORMAL zone."""
    for n in G.nodes:
        G.nodes[n]["risk_score"] = 0.0
        G.nodes[n]["zone_type"] = "NORMAL"


# ──── internal ───────────────────────────────────────────────────────────────
def _zone_label(risk: float) -> str:
    if risk >= 0.8:
        return "CRITICAL"
    if risk >= 0.5:
        return "DANGER"
    if risk >= 0.2:
        return "WARNING"
    if risk > 0.0:
        return "CAUTION"
    return "NORMAL"
