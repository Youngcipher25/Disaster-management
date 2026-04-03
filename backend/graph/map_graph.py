"""
Build a real street network graph using OSMnx.

The graph can be centred on **any** location and can auto-stretch
to cover two points.
"""

from __future__ import annotations

import math
from typing import Tuple

import networkx as nx
import osmnx as ox

# Let's keep a tiny cache so we don't spam OSMnx while debugging
_GRAPH_CACHE = {}


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Approximate distance in km."""
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 6371.0 * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _enrich_osm_graph(mdg: nx.MultiDiGraph) -> nx.Graph:
    """Convert OSMnx graph to standard undirected Graph with our custom data."""
    G = ox.convert.to_undirected(mdg)
    
    # Convert node IDs to strings to keep API types consistent
    mapping = {n: str(n) for n in G.nodes()}
    G = nx.relabel_nodes(G, mapping)
    
    # Store lat, lon, risk for our engine
    for nid, data in G.nodes(data=True):
        # osmnx nodes have 'y' for lat and 'x' for lon
        data["lat"] = data["y"]
        data["lon"] = data["x"]
        data["risk_score"] = 0.0
        data["zone_type"] = "NORMAL"
        
    for u, v, data in G.edges(data=True):
        # Usually length in meters
        dist_m = data.get("length", 10.0)
        if isinstance(dist_m, list):  # sometimes multigraph collapses leave lists
            dist_m = min(dist_m)
        data["weight"] = float(dist_m) / 1000.0  # we use km in A*

    return G


# ──── public API ─────────────────────────────────────────────────────────────
def build_grid_graph(
    center_lat: float = 12.97,
    center_lon: float = 77.59,
    dist: int = 1500,
) -> nx.Graph:
    """
    Build a real street graph around (center_lat, center_lon).
    """
    cache_key = (round(center_lat, 4), round(center_lon, 4), dist)
    if cache_key in _GRAPH_CACHE:
        return _GRAPH_CACHE[cache_key].copy()

    try:
        mdg = ox.graph_from_point((center_lat, center_lon), dist=dist, network_type="drive", simplify=True)
        G = _enrich_osm_graph(mdg)
    except Exception as e:
        print(f"OSMnx point error: {e}")
        # dummy fallback
        G = nx.Graph()
        G.add_node(1, lat=center_lat, lon=center_lon, risk_score=0.0, zone_type="NORMAL")
        
    _GRAPH_CACHE[cache_key] = G.copy()
    return G


def build_grid_for_points(
    lat1: float, lon1: float,
    lat2: float, lon2: float,
    margin: float = 0.2,
) -> nx.Graph:
    """
    Build a graph that covers both points with margin.
    """
    south = min(lat1, lat2)
    north = max(lat1, lat2)
    west = min(lon1, lon2)
    east = max(lon1, lon2)
    
    lat_pad = max((north - south) * margin, 0.005)
    lon_pad = max((east - west) * margin, 0.005)
    
    south -= lat_pad
    north += lat_pad
    west -= lon_pad
    east += lon_pad

    # Cap bounding box to avoid gigantic downloads
    # if span is > ~10km, just fallback to point around center
    if (north - south) > 0.1 or (east - west) > 0.1:
        center_lat = (lat1 + lat2) / 2
        center_lon = (lon1 + lon2) / 2
        return build_grid_graph(center_lat, center_lon, dist=4000)

    try:
        # osmnx 2.x bbox is (left, bottom, right, top)
        mdg = ox.graph_from_bbox(bbox=(west, south, east, north), network_type="drive", simplify=True)
        return _enrich_osm_graph(mdg)
    except Exception as e:
        print(f"OSMnx bbox error: {e}")
        center_lat = (lat1 + lat2) / 2
        center_lon = (lon1 + lon2) / 2
        return build_grid_graph(center_lat, center_lon)


def find_nearest_node(G: nx.Graph, lat: float, lon: float):
    """Return the node ID closest to (lat, lon)."""
    best_id = None
    best_dist = float("inf")
    for nid, data in G.nodes(data=True):
        d = _haversine(lat, lon, data["lat"], data["lon"])
        if d < best_dist:
            best_dist = d
            best_id = nid
    return best_id


def find_nearest_edge(G: nx.Graph, lat: float, lon: float):
    """
    Return the edge (u, v) whose midpoint is closest to (lat, lon).
    Returns (u, v, midpoint_lat, midpoint_lon) or None.
    """
    best = None
    best_dist = float("inf")
    for u, v in G.edges():
        mid_lat = (G.nodes[u]["lat"] + G.nodes[v]["lat"]) / 2
        mid_lon = (G.nodes[u]["lon"] + G.nodes[v]["lon"]) / 2
        d = _haversine(lat, lon, mid_lat, mid_lon)
        if d < best_dist:
            best_dist = d
            best = (u, v, mid_lat, mid_lon)
    return best


def get_node_id(row: int, col: int) -> str:
    return ""


def coords_for(G: nx.Graph, node_id) -> Tuple[float, float]:
    d = G.nodes[node_id]
    return d["lat"], d["lon"]


def grid_bounds(G: nx.Graph) -> dict:
    lats = [d["lat"] for _, d in G.nodes(data=True)]
    lons = [d["lon"] for _, d in G.nodes(data=True)]
    if not lats:
        return {"south": 0, "north": 0, "west": 0, "east": 0, "center_lat": 0, "center_lon": 0}
    return {
        "south": min(lats), "north": max(lats),
        "west": min(lons), "east": max(lons),
        "center_lat": (min(lats) + max(lats)) / 2,
        "center_lon": (min(lons) + max(lons)) / 2,
    }
