"""
Disaster Evacuation System — FastAPI backend v3.

Features:
  - Dynamic grid placement for any city / two-point coverage
  - Road blockage simulation with auto-rerouting support
  - Trained ML classifier (TF-IDF + Naive Bayes)
  - Real shelters from OpenStreetMap
"""

from __future__ import annotations

from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from graph.map_graph import (
    build_grid_graph, build_grid_for_points, find_nearest_node,
    find_nearest_edge, grid_bounds,
)
from graph.risk_engine import propagate_risk, reset_risk
from graph.pathfinder import find_route
from models.detector import classify
from shelters import (
    build_shelter_list, build_fallback_shelters,
    enrich_shelters, find_nearest_safe_shelter,
)

# ──── app ────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="EvacGuard — Disaster Evacuation System",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──── In-memory state ────────────────────────────────────────────────────────
G = build_grid_graph()
current_shelters = build_fallback_shelters(G, 12.97, 77.59)
current_center = {"lat": 12.97, "lon": 77.59}
blocked_edges: list = []  # [{u, v, weight, mid_lat, mid_lon}, ...]


# ──── Pydantic models ────────────────────────────────────────────────────────
class DetectRequest(BaseModel):
    text: str = Field(..., min_length=1)

class DetectResponse(BaseModel):
    disaster_type: str
    confidence: float
    affected_nodes: List[str]
    method: str = "ml"

class RouteRequest(BaseModel):
    start: Optional[str] = None
    destination: Optional[str] = None
    start_lat: Optional[float] = None
    start_lon: Optional[float] = None
    dest_lat: Optional[float] = None
    dest_lon: Optional[float] = None

class RouteResponse(BaseModel):
    path: Optional[List[str]]
    path_coords: Optional[List[dict]]
    route_type: str
    start_node: str
    dest_node: str

class SimulateRequest(BaseModel):
    disaster: str
    location: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None

class RebuildRequest(BaseModel):
    lat: float
    lon: float

class AutoGridRequest(BaseModel):
    start_lat: float
    start_lon: float
    dest_lat: float
    dest_lon: float

class BlockRoadRequest(BaseModel):
    lat: float
    lon: float

class NodeState(BaseModel):
    id: str
    lat: float
    lon: float
    risk: float
    zone_type: str


# ──── endpoints ──────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {
        "status": "ok",
        "nodes": len(G.nodes),
        "edges": len(G.edges),
        "center": current_center,
        "shelters": len(current_shelters),
        "blocked_roads": len(blocked_edges),
    }


# ═══════════════════ Grid Management ═════════════════════════════════════════

@app.post("/rebuild-grid")
def rebuild_grid(body: RebuildRequest):
    """Rebuild grid at a new city centre. Fetches real shelters."""
    global G, current_shelters, current_center, blocked_edges

    G = build_grid_graph(center_lat=body.lat, center_lon=body.lon)
    current_center = {"lat": body.lat, "lon": body.lon}
    current_shelters = build_shelter_list(G, body.lat, body.lon)
    blocked_edges = []

    bounds = grid_bounds(G)
    return {
        "status": "rebuilt",
        "center": current_center,
        "bounds": bounds,
        "shelters_found": len(current_shelters),
        "shelter_source": current_shelters[0]["source"] if current_shelters else "none",
    }


@app.post("/auto-grid")
def auto_grid(body: AutoGridRequest):
    """Rebuild grid to cover both start and destination points."""
    global G, current_shelters, current_center, blocked_edges

    G = build_grid_for_points(
        body.start_lat, body.start_lon,
        body.dest_lat, body.dest_lon,
    )
    center_lat = (body.start_lat + body.dest_lat) / 2
    center_lon = (body.start_lon + body.dest_lon) / 2
    current_center = {"lat": center_lat, "lon": center_lon}
    current_shelters = build_shelter_list(G, center_lat, center_lon)
    blocked_edges = []

    bounds = grid_bounds(G)
    return {
        "status": "auto-grid",
        "center": current_center,
        "bounds": bounds,
        "shelters_found": len(current_shelters),
    }


# ═══════════════════ Road Blockages ══════════════════════════════════════════

@app.post("/block-road")
def block_road(body: BlockRoadRequest):
    """Block the nearest road (edge) to the given coordinates."""
    result = find_nearest_edge(G, body.lat, body.lon)
    if result is None:
        raise HTTPException(400, "No edge found near those coordinates")

    u, v, mid_lat, mid_lon = result

    # Check if already blocked
    for b in blocked_edges:
        if (b["u"] == u and b["v"] == v) or (b["u"] == v and b["v"] == u):
            raise HTTPException(409, f"Road {u}↔{v} already blocked")

    # Store edge data before removal
    edge_data = G.edges[u, v].copy()
    G.remove_edge(u, v)

    blocked_edges.append({
        "u": u, "v": v,
        "weight": edge_data.get("weight", 1.0),
        "mid_lat": mid_lat,
        "mid_lon": mid_lon,
        "from_lat": G.nodes[u]["lat"],
        "from_lon": G.nodes[u]["lon"],
        "to_lat": G.nodes[v]["lat"],
        "to_lon": G.nodes[v]["lon"],
    })

    return {
        "blocked": True,
        "edge": f"{u}↔{v}",
        "location": {"lat": mid_lat, "lon": mid_lon},
        "total_blocked": len(blocked_edges),
    }


@app.delete("/unblock-all")
def unblock_all():
    """Restore all blocked roads."""
    global blocked_edges
    restored = 0
    for b in blocked_edges:
        if b["u"] in G and b["v"] in G and not G.has_edge(b["u"], b["v"]):
            G.add_edge(b["u"], b["v"], weight=b["weight"])
            restored += 1
    blocked_edges = []
    return {"restored": restored, "total_blocked": 0}


@app.get("/blocked-roads")
def get_blocked_roads():
    """Return all currently blocked roads."""
    return blocked_edges


# ═══════════════════ Core Endpoints ══════════════════════════════════════════

@app.get("/nearest-node")
def nearest_node(lat: float = Query(...), lon: float = Query(...)):
    nid = find_nearest_node(G, lat, lon)
    data = G.nodes[nid]
    return {
        "node_id": str(nid),
        "lat": data["lat"], "lon": data["lon"],
        "risk": data["risk_score"], "zone_type": data["zone_type"],
    }


@app.post("/detect", response_model=DetectResponse)
def detect(body: DetectRequest):
    result = classify(body.text)
    dtype = result["type"]

    if dtype == "NONE":
        return DetectResponse(
            disaster_type="NONE",
            confidence=result["confidence"],
            affected_nodes=[],
            method=result.get("method", "keyword"),
        )

    center_node = find_nearest_node(G, current_center["lat"], current_center["lon"])
    affected = propagate_risk(G, [center_node], dtype)

    return DetectResponse(
        disaster_type=dtype,
        confidence=result["confidence"],
        affected_nodes=[str(a) for a in affected],
        method=result.get("method", "keyword"),
    )


@app.get("/map-state", response_model=List[NodeState])
def map_state():
    return [
        NodeState(
            id=str(nid), lat=d["lat"], lon=d["lon"],
            risk=d["risk_score"], zone_type=d["zone_type"],
        )
        for nid, d in G.nodes(data=True)
    ]


@app.post("/route", response_model=RouteResponse)
def route(body: RouteRequest):
    if body.start:
        start = body.start
    elif body.start_lat is not None and body.start_lon is not None:
        start = find_nearest_node(G, body.start_lat, body.start_lon)
    else:
        raise HTTPException(400, "Provide start")

    if body.destination:
        dest = body.destination
    elif body.dest_lat is not None and body.dest_lon is not None:
        dest = find_nearest_node(G, body.dest_lat, body.dest_lon)
    else:
        raise HTTPException(400, "Provide destination")

    if start not in G or dest not in G:
        raise HTTPException(400, f"Invalid nodes: {start}, {dest}")

    path, route_type = find_route(G, start, dest)
    if path is None:
        raise HTTPException(404, f"No path found ({route_type}). Try clearing blockages.")

    path_coords = [
        {"lat": G.nodes[n]["lat"], "lon": G.nodes[n]["lon"]}
        for n in path
    ]
    return RouteResponse(
        path=[str(n) for n in path], path_coords=path_coords,
        route_type=route_type, start_node=str(start), dest_node=str(dest),
    )


@app.get("/nearest-shelter")
def nearest_shelter(
    from_node: Optional[str] = Query(None, alias="from"),
    lat: Optional[float] = Query(None),
    lon: Optional[float] = Query(None),
):
    if from_node and from_node in G:
        node = from_node
    elif lat is not None and lon is not None:
        node = find_nearest_node(G, lat, lon)
    else:
        raise HTTPException(400, "Provide 'from' or lat+lon")

    result = find_nearest_safe_shelter(G, current_shelters, node)
    if result is None:
        raise HTTPException(404, "No safe shelter reachable")
    return result


@app.post("/simulate")
def simulate(body: SimulateRequest):
    if body.location and body.location in G:
        epicentre = body.location
    elif body.lat is not None and body.lon is not None:
        epicentre = find_nearest_node(G, body.lat, body.lon)
    else:
        epicentre = find_nearest_node(G, current_center["lat"], current_center["lon"])

    dtype = body.disaster.upper()
    affected = propagate_risk(G, [epicentre], dtype)
    if not affected:
        raise HTTPException(400, f"Unknown disaster type: {body.disaster}")

    return {
        "disaster_type": dtype,
        "epicentre": str(epicentre),
        "affected_count": len(affected),
        "affected_nodes": [str(a) for a in affected],
    }


@app.delete("/reset")
def reset():
    """Clear risks AND restore all blocked roads."""
    global blocked_edges
    reset_risk(G)
    # Restore blocked edges
    for b in blocked_edges:
        if b["u"] in G and b["v"] in G and not G.has_edge(b["u"], b["v"]):
            G.add_edge(b["u"], b["v"], weight=b["weight"])
    blocked_edges = []
    return {"status": "reset", "message": "All risks cleared, all roads restored"}


@app.get("/shelters")
def shelters():
    return enrich_shelters(G, current_shelters)


@app.get("/grid-info")
def grid_info():
    bounds = grid_bounds(G)
    return {
        "center": current_center,
        "bounds": bounds,
        "nodes": len(G.nodes),
        "edges": len(G.edges),
        "blocked_roads": len(blocked_edges),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
