import React, { useState, useCallback, useRef } from 'react';
import MapView from './components/MapView';
import ControlPanel from './components/ControlPanel';
import StatusBar from './components/StatusBar';
import { useMapState } from './useMapState';
import axios from 'axios';
import './index.css';

const API = 'http://localhost:8000';

function App() {
  const {
    nodes, shelters, blockedRoads, gridCenter,
    refreshState, rebuildGrid, autoGrid, blockRoad, unblockAll,
  } = useMapState();

  const [routeCoords, setRouteCoords] = useState([]);
  const [lastEvent, setLastEvent] = useState({
    type: 'System Online', status: 'SAFE',
    detail: 'All systems nominal. No active threats detected.',
  });

  // ── Selection state ────────────────────────────────
  // modes: null | 'start' | 'destination' | 'block'
  const [selectMode, setSelectMode] = useState(null);
  const [startPoint, setStartPoint] = useState(null);
  const [destPoint, setDestPoint] = useState(null);

  // Keep refs for rerouting
  const startRef = useRef(null);
  const destRef = useRef(null);

  // ── Stats ──────────────────────────────────────────
  const criticalCount = nodes.filter(n => n.risk >= 0.8).length;
  const warningCount = nodes.filter(n => n.risk >= 0.3 && n.risk < 0.8).length;
  const safeCount = nodes.filter(n => n.risk < 0.3).length;

  // ── Event handler ──────────────────────────────────
  const handleEventTriggered = useCallback((evt) => {
    setLastEvent({ ...evt, timestamp: new Date() });
    refreshState();
  }, [refreshState]);

  // ── Route found handler ────────────────────────────
  const handleRouteFound = useCallback((coords) => {
    setRouteCoords(coords);
  }, []);

  // ── Auto-reroute (used after blockage) ─────────────
  const reroute = useCallback(async () => {
    const s = startRef.current;
    const d = destRef.current;
    if (!s || !d) return;

    try {
      const res = await axios.post(`${API}/route`, {
        start_lat: s.lat, start_lon: s.lon,
        dest_lat: d.lat, dest_lon: d.lon,
      });
      setRouteCoords(res.data.path_coords);
      handleEventTriggered({
        type: 'Rerouted',
        status: res.data.route_type === 'ASTAR' ? 'SAFE' : 'CAUTION',
        detail: `Route recalculated around blockage — ${res.data.path.length - 1} hops via ${res.data.route_type === 'ASTAR' ? 'A*' : 'Dijkstra'}.`,
      });
    } catch {
      setRouteCoords([]);
      handleEventTriggered({
        type: 'No Route',
        status: 'DANGER',
        detail: 'Road blocked — no alternative route available! Try clearing blockages.',
      });
    }
  }, [handleEventTriggered]);

  // ── Map click handler ──────────────────────────────
  const handleMapClick = useCallback(async (latlng) => {
    if (selectMode === 'start') {
      const pt = { lat: latlng.lat, lon: latlng.lng };
      setStartPoint(pt);
      startRef.current = pt;
      setSelectMode(null);
    } else if (selectMode === 'destination') {
      const pt = { lat: latlng.lat, lon: latlng.lng };
      setDestPoint(pt);
      destRef.current = pt;
      setSelectMode(null);
    } else if (selectMode === 'block') {
      const res = await blockRoad(latlng.lat, latlng.lng);
      if (res) {
        handleEventTriggered({
          type: 'Road Blocked',
          status: 'CAUTION',
          detail: `Road ${res.edge} blocked. ${res.total_blocked} total blockage(s).`,
        });
        // Auto-reroute if there's an active route
        if (startRef.current && destRef.current && routeCoords.length > 0) {
          setTimeout(reroute, 300);
        }
      }
      // Stay in block mode so user can place multiple blockages
    }
  }, [selectMode, blockRoad, handleEventTriggered, reroute, routeCoords]);

  // ── Update refs when points change ─────────────────
  const setStart = useCallback((pt) => {
    setStartPoint(pt);
    startRef.current = pt;
  }, []);

  const setDest = useCallback((pt) => {
    setDestPoint(pt);
    destRef.current = pt;
  }, []);

  return (
    <div className="app-wrapper">
      {/* ── Header ──────────────────────────────────── */}
      <header className="app-header" role="banner">
        <div className="logo-group">
          <div className="logo-icon" aria-hidden="true">🛡</div>
          <h1>EvacGuard</h1>
          <span className="header-tag">Disaster Response</span>
        </div>
        <div className="header-stats" aria-label="Grid status summary">
          <div className="header-stat">
            <span className="dot green"></span><span>{safeCount} Safe</span>
          </div>
          <div className="header-stat">
            <span className="dot yellow"></span><span>{warningCount} Warning</span>
          </div>
          <div className="header-stat">
            <span className="dot red"></span><span>{criticalCount} Critical</span>
          </div>
          {blockedRoads.length > 0 && (
            <div className="header-stat">
              <span className="dot red"></span>
              <span>{blockedRoads.length} Blocked</span>
            </div>
          )}
        </div>
      </header>

      {/* ── Main Content ────────────────────────────── */}
      <main className="main-content">
        <MapView
          nodes={nodes}
          shelters={shelters}
          blockedRoads={blockedRoads}
          routeCoords={routeCoords}
          selectMode={selectMode}
          startPoint={startPoint}
          destPoint={destPoint}
          onMapClick={handleMapClick}
          gridCenter={gridCenter}
        />
        <ControlPanel
          nodes={nodes}
          shelters={shelters}
          blockedRoads={blockedRoads}
          startPoint={startPoint}
          destPoint={destPoint}
          selectMode={selectMode}
          setSelectMode={setSelectMode}
          setStartPoint={setStart}
          setDestPoint={setDest}
          onRouteFound={handleRouteFound}
          onEventTriggered={handleEventTriggered}
          rebuildGrid={rebuildGrid}
          autoGrid={autoGrid}
          unblockAll={unblockAll}
          gridCenter={gridCenter}
          reroute={reroute}
          routeCoords={routeCoords}
        />
      </main>

      <StatusBar eventMetadata={lastEvent} />
    </div>
  );
}

export default App;
