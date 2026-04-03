"""
Shelter management — dynamic + fallback.

1. Tries the Overpass (OpenStreetMap) API to find real nearby shelters,
   hospitals, schools, and community centres.
2. Falls back to 3 synthetic shelters if the query fails or returns
   nothing (e.g. offline demo).

Every shelter is mapped to the nearest grid node so the pathfinder can
route to it.
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional

import requests
import networkx as nx

from graph.map_graph import find_nearest_node
from graph.pathfinder import find_route

log = logging.getLogger(__name__)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
SAFE_RISK_THRESHOLD = 0.3


# ──── Overpass query ─────────────────────────────────────────────────────────
def fetch_osm_shelters(
    center_lat: float,
    center_lon: float,
    radius_m: int = 2000,
) -> List[Dict]:
    """
    Query OpenStreetMap for emergency-relevant POIs near (lat, lon).

    Returns a list of dicts with keys: name, lat, lon, amenity_type.
    Returns [] on any failure (network, timeout, parse).
    """
    query = f"""
    [out:json][timeout:8];
    (
      node["amenity"="shelter"](around:{radius_m},{center_lat},{center_lon});
      node["amenity"="hospital"](around:{radius_m},{center_lat},{center_lon});
      node["amenity"="school"](around:{radius_m},{center_lat},{center_lon});
      node["amenity"="community_centre"](around:{radius_m},{center_lat},{center_lon});
      node["amenity"="fire_station"](around:{radius_m},{center_lat},{center_lon});
      node["building"="stadium"](around:{radius_m},{center_lat},{center_lon});
      way["amenity"="hospital"](around:{radius_m},{center_lat},{center_lon});
      way["amenity"="school"](around:{radius_m},{center_lat},{center_lon});
    );
    out center body 15;
    """
    try:
        resp = requests.get(
            OVERPASS_URL,
            params={"data": query},
            timeout=10,
        )
        resp.raise_for_status()
        elements = resp.json().get("elements", [])
    except Exception as exc:
        log.warning("Overpass query failed: %s — using fallback shelters", exc)
        return []

    shelters = []
    seen_positions = set()
    for el in elements:
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if lat is None or lon is None:
            continue
        # de-dup very close points
        key = (round(lat, 4), round(lon, 4))
        if key in seen_positions:
            continue
        seen_positions.add(key)

        tags = el.get("tags", {})
        name = (
            tags.get("name")
            or tags.get("name:en")
            or f"{tags.get('amenity', tags.get('building', 'Shelter')).replace('_', ' ').title()}"
        )
        amenity = tags.get("amenity") or tags.get("building") or "shelter"
        shelters.append({
            "name": name,
            "lat": lat,
            "lon": lon,
            "amenity_type": amenity,
        })

    return shelters[:12]  # cap for performance


# ──── Fallback shelters ──────────────────────────────────────────────────────
def _fallback_shelters(center_lat: float, center_lon: float) -> List[Dict]:
    """Three synthetic shelters spread around the grid centre."""
    step = 0.002
    return [
        {
            "name": "Community Hall — South",
            "lat": center_lat - 4 * step,
            "lon": center_lon + 5 * step,
            "amenity_type": "community_centre",
        },
        {
            "name": "School Gymnasium — East",
            "lat": center_lat,
            "lon": center_lon + 8 * step,
            "amenity_type": "school",
        },
        {
            "name": "Stadium — North-West",
            "lat": center_lat + 4 * step,
            "lon": center_lon - 4 * step,
            "amenity_type": "stadium",
        },
    ]


# ──── Build shelter list (map to grid nodes) ─────────────────────────────────
def build_shelter_list(
    G: nx.Graph,
    center_lat: float,
    center_lon: float,
) -> List[Dict]:
    """
    Fetch real shelters from OSM.  If none found, use fallback.
    Map each to its nearest grid node.
    """
    raw = fetch_osm_shelters(center_lat, center_lon)
    if not raw:
        raw = _fallback_shelters(center_lat, center_lon)
        source = "fallback"
    else:
        source = "osm"

    shelters = []
    used_nodes = set()
    for i, s in enumerate(raw):
        node_id = find_nearest_node(G, s["lat"], s["lon"])
        if node_id in used_nodes:
            continue  # avoid two shelters on same node
        used_nodes.add(node_id)
        shelters.append({
            "id": f"shelter_{i}",
            "name": s["name"],
            "node_id": node_id,
            "lat": s["lat"],
            "lon": s["lon"],
            "amenity_type": s["amenity_type"],
            "source": source,
            "capacity": 200 + i * 100,  # synthetic capacity
        })

    return shelters


def build_fallback_shelters(
    G: nx.Graph,
    center_lat: float,
    center_lon: float,
) -> List[Dict]:
    """
    Build shelter list using fallback data only (no network call).
    Used for fast startup.
    """
    raw = _fallback_shelters(center_lat, center_lon)
    shelters = []
    used_nodes = set()
    for i, s in enumerate(raw):
        node_id = find_nearest_node(G, s["lat"], s["lon"])
        if node_id in used_nodes:
            continue
        used_nodes.add(node_id)
        shelters.append({
            "id": f"shelter_{i}",
            "name": s["name"],
            "node_id": node_id,
            "lat": s["lat"],
            "lon": s["lon"],
            "amenity_type": s["amenity_type"],
            "source": "fallback",
            "capacity": 200 + i * 100,
        })
    return shelters


# ──── Runtime helpers ────────────────────────────────────────────────────────
def enrich_shelters(G: nx.Graph, shelters: List[Dict]) -> List[Dict]:
    """Add live risk and safety status to each shelter."""
    result = []
    for s in shelters:
        node = s["node_id"]
        risk = G.nodes[node]["risk_score"] if node in G else 1.0
        result.append({
            **s,
            "risk_score": risk,
            "is_safe": risk < SAFE_RISK_THRESHOLD,
        })
    return result


def find_nearest_safe_shelter(
    G: nx.Graph,
    shelters: List[Dict],
    from_node: str,
) -> Optional[Dict]:
    """Find the nearest safe shelter reachable from *from_node*."""
    best: Optional[Dict] = None
    best_len = float("inf")

    for s in shelters:
        node = s["node_id"]
        if node not in G:
            continue
        if G.nodes[node]["risk_score"] >= SAFE_RISK_THRESHOLD:
            continue

        path, route_type = find_route(G, from_node, node)
        if path is None:
            continue

        if len(path) < best_len:
            best_len = len(path)
            best = {
                "shelter": {**s, "risk_score": G.nodes[node]["risk_score"]},
                "path": path,
                "path_coords": [
                    {"lat": G.nodes[n]["lat"], "lon": G.nodes[n]["lon"]}
                    for n in path
                ],
                "route_type": route_type,
                "hops": len(path) - 1,
            }

    return best
