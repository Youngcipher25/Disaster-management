import React, { useState } from 'react';
import axios from 'axios';

const API = 'http://localhost:8000';
const NOMINATIM = 'https://nominatim.openstreetmap.org/search';

export default function ControlPanel({
  nodes, shelters, blockedRoads,
  startPoint, destPoint, selectMode, setSelectMode,
  setStartPoint, setDestPoint,
  onRouteFound, onEventTriggered,
  rebuildGrid, autoGrid, unblockAll,
  gridCenter, reroute, routeCoords,
}) {
  const [text, setText] = useState('');
  const [cityQuery, setCityQuery] = useState('');
  const [loading, setLoading] = useState(null);
  const [lastResult, setLastResult] = useState(null);

  const coordLabel = (pt) => pt ? `${pt.lat.toFixed(4)}, ${pt.lon.toFixed(4)}` : 'Not set';

  const withLoading = (key, fn) => async () => {
    setLoading(key);
    try { await fn(); } catch (e) { console.error(e); } finally { setLoading(null); }
  };

  /* ── City search ─────────────────────────────────── */
  const handleCitySearch = async () => {
    if (!cityQuery.trim()) return;
    const res = await axios.get(NOMINATIM, { params: { q: cityQuery, format: 'json', limit: 1 } });
    if (res.data.length === 0) {
      onEventTriggered({ type: 'Not Found', status: 'CAUTION', detail: `Location "${cityQuery}" not found.` });
      return;
    }
    const place = res.data[0];
    const lat = parseFloat(place.lat), lon = parseFloat(place.lon);
    const result = await rebuildGrid(lat, lon);
    setStartPoint(null); setDestPoint(null); onRouteFound([]);
    setLastResult({
      title: '📍 Location Changed',
      rows: [
        ['Place', place.display_name.split(',').slice(0,3).join(', ')],
        ['Shelters', `${result?.shelters_found || 0} found (${result?.shelter_source || '?'})`],
      ],
      color: 'var(--accent-cyan)',
    });
    onEventTriggered({
      type: 'Grid Relocated', status: 'SAFE',
      detail: `Moved to ${place.display_name.split(',')[0]}. ${result?.shelters_found||0} shelters found.`,
    });
  };

  /* ── Detect ──────────────────────────────────────── */
  const handleDetect = async () => {
    const res = await axios.post(`${API}/detect`, { text });
    const d = res.data;
    setLastResult({
      title: 'Detection Result',
      rows: [
        ['Type', d.disaster_type],
        ['Confidence', `${(d.confidence*100).toFixed(0)}%`],
        ['Method', d.method === 'ml' ? 'ML Model (TF-IDF + NB)' : 'Keyword Fallback'],
        ['Affected', `${d.affected_nodes.length} zones`],
      ],
      color: d.disaster_type === 'NONE' ? 'var(--safe)' : 'var(--danger)',
    });
    onEventTriggered({
      type: d.disaster_type === 'NONE' ? 'No Threat' : d.disaster_type,
      status: d.disaster_type === 'NONE' ? 'SAFE' : 'DANGER',
      detail: d.disaster_type === 'NONE'
        ? `AI model found no disaster indicators.`
        : `${d.disaster_type} detected (${(d.confidence*100).toFixed(0)}% confidence, ${d.method.toUpperCase()}). ${d.affected_nodes.length} zones at risk.`,
    });
  };

  /* ── Route ───────────────────────────────────────── */
  const handleRoute = async () => {
    if (!startPoint || !destPoint) return;

    // Auto-grid to cover both points first
    await autoGrid(startPoint.lat, startPoint.lon, destPoint.lat, destPoint.lon);

    try {
      const res = await axios.post(`${API}/route`, {
        start_lat: startPoint.lat, start_lon: startPoint.lon,
        dest_lat: destPoint.lat, dest_lon: destPoint.lon,
      });
      onRouteFound(res.data.path_coords);
      setLastResult({
        title: '🗺️ Route Found',
        rows: [
          ['Hops', `${res.data.path.length - 1} steps`],
          ['Algorithm', res.data.route_type === 'ASTAR' ? 'A* (risk-aware)' : 'Dijkstra (shortest)'],
        ],
        color: 'var(--route)',
      });
      onEventTriggered({
        type: 'Route Computed', status: res.data.route_type === 'ASTAR' ? 'SAFE' : 'CAUTION',
        detail: `${res.data.path.length-1}-hop route via ${res.data.route_type === 'ASTAR' ? 'A*' : 'Dijkstra'}.`,
      });
    } catch {
      onRouteFound([]);
      onEventTriggered({ type: 'Route Failed', status: 'DANGER', detail: 'No path exists between those points.' });
    }
  };

  /* ── Shelter ─────────────────────────────────────── */
  const handleShelter = async () => {
    if (!startPoint) return;
    try {
      const res = await axios.get(`${API}/nearest-shelter`, { params: { lat: startPoint.lat, lon: startPoint.lon } });
      onRouteFound(res.data.path_coords);
      setLastResult({
        title: '🏠 Shelter Located',
        rows: [
          ['Name', res.data.shelter.name],
          ['Distance', `${res.data.hops} hops`],
        ],
        color: 'var(--safe)',
      });
      onEventTriggered({
        type: 'Shelter Found', status: 'SAFE',
        detail: `Nearest safe shelter: ${res.data.shelter.name} (${res.data.hops} hops).`,
      });
    } catch {
      onEventTriggered({ type: 'No Safe Shelter', status: 'DANGER', detail: 'All shelters may be compromised or unreachable.' });
    }
  };

  /* ── Simulate ────────────────────────────────────── */
  const handleSimulate = async (disaster, label) => {
    await axios.post(`${API}/simulate`, { disaster, lat: gridCenter.lat, lon: gridCenter.lon });
    setLastResult({
      title: `${label} Triggered`,
      rows: [['Type', disaster], ['Location', 'Grid centre']],
      color: 'var(--caution)',
    });
    onEventTriggered({ type: disaster, status: 'DANGER', detail: `${label} simulated. Risk propagating.` });
  };

  /* ── Clear blockages ─────────────────────────────── */
  const handleClearBlockages = async () => {
    await unblockAll();
    onEventTriggered({ type: 'Roads Restored', status: 'SAFE', detail: 'All blockages cleared.' });
    // Re-route if we have start/dest
    if (startPoint && destPoint && routeCoords.length > 0) {
      setTimeout(reroute, 300);
    }
  };

  /* ── Reset ───────────────────────────────────────── */
  const handleReset = async () => {
    await axios.delete(`${API}/reset`);
    onRouteFound([]);
    setStartPoint(null); setDestPoint(null);
    setLastResult(null);
    onEventTriggered({ type: 'Full Reset', status: 'SAFE', detail: 'All risks cleared, roads restored, map reset.' });
  };

  return (
    <aside className="panel-container" role="complementary" aria-label="Control panel">

      {/* ═══ City Search ═══ */}
      <div className="panel-section">
        <div className="section-header">
          <span className="section-icon">🌍</span>
          <h3>Choose Location</h3>
          <span className="info-tip" data-tip="Search any city or address. The grid and real shelters will be set up around that area.">?</span>
        </div>
        <p className="section-description">Search for any city. The evacuation grid and nearby shelters will update automatically.</p>
        <label className="input-label">City or address</label>
        <div style={{ display: 'flex', gap: 6 }}>
          <input type="text" placeholder='"Chennai" or "Tokyo Station"' value={cityQuery}
            onChange={e => setCityQuery(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleCitySearch()}
            style={{ flex: 1, marginBottom: 0 }}
          />
          <button className="btn btn-primary" onClick={withLoading('city', handleCitySearch)}
            disabled={!cityQuery.trim() || loading === 'city'}
            style={{ width: 'auto', padding: '0 14px', flexShrink: 0 }}>
            {loading === 'city' ? <span className="spinner"></span> : '🔎'}
          </button>
        </div>
      </div>

      {/* ═══ Report ═══ */}
      <div className="panel-section">
        <div className="section-header">
          <span className="section-icon">📝</span>
          <h3>Report an Incident</h3>
          <span className="info-tip" data-tip="The AI model (TF-IDF + Naive Bayes) analyses your text to classify the disaster type and calculate risk zones.">?</span>
        </div>
        <p className="section-description">Describe what you see. Our trained ML model identifies the disaster type and maps which areas are at risk.</p>
        <label className="input-label">Your report</label>
        <textarea placeholder='e.g. "Massive fire with smoke near the factory"'
          rows={3} value={text} onChange={e => setText(e.target.value)} />
        <button className="btn btn-primary" onClick={withLoading('detect', handleDetect)}
          disabled={!text.trim() || loading === 'detect'}>
          {loading === 'detect' ? <span className="spinner"></span> : '🔍'} Analyse & Detect
        </button>
      </div>

      {/* ═══ Routing ═══ */}
      <div className="panel-section">
        <div className="section-header">
          <span className="section-icon">🗺️</span>
          <h3>Evacuation Route</h3>
          <span className="info-tip" data-tip="Click on the map to set points. The grid auto-resizes to cover both locations. Routes avoid danger zones and blocked roads.">?</span>
        </div>
        <p className="section-description">Set start and destination by clicking on the map. The grid auto-adjusts to cover both points.</p>

        <label className="input-label">Starting point</label>
        <div style={{ display: 'flex', gap: 6, marginBottom: 8 }}>
          <div style={{
            flex: 1, padding: '8px 12px', background: 'var(--bg-input)',
            borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-subtle)',
            fontSize: 13, color: startPoint ? 'var(--safe)' : 'var(--text-muted)',
          }}>
            {startPoint ? `📍 ${coordLabel(startPoint)}` : 'Click "Set" → click map'}
          </div>
          <button className={`btn ${selectMode === 'start' ? 'btn-safe' : 'btn-scenario'}`}
            style={{ width: 'auto', padding: '0 12px', flexShrink: 0 }}
            onClick={() => setSelectMode(selectMode === 'start' ? null : 'start')}>
            {selectMode === 'start' ? '✓' : 'Set'}
          </button>
        </div>

        <label className="input-label">Destination</label>
        <div style={{ display: 'flex', gap: 6, marginBottom: 10 }}>
          <div style={{
            flex: 1, padding: '8px 12px', background: 'var(--bg-input)',
            borderRadius: 'var(--radius-sm)', border: '1px solid var(--border-subtle)',
            fontSize: 13, color: destPoint ? 'var(--danger)' : 'var(--text-muted)',
          }}>
            {destPoint ? `📍 ${coordLabel(destPoint)}` : 'Click "Set" → click map'}
          </div>
          <button className={`btn ${selectMode === 'destination' ? 'btn-danger' : 'btn-scenario'}`}
            style={{ width: 'auto', padding: '0 12px', flexShrink: 0 }}
            onClick={() => setSelectMode(selectMode === 'destination' ? null : 'destination')}>
            {selectMode === 'destination' ? '✓' : 'Set'}
          </button>
        </div>

        <button className="btn btn-primary" onClick={withLoading('route', handleRoute)}
          disabled={!startPoint || !destPoint || loading === 'route'}>
          {loading === 'route' ? <span className="spinner"></span> : '➡️'} Find Safest Route
        </button>
        <button className="btn btn-safe" onClick={withLoading('shelter', handleShelter)}
          disabled={!startPoint || loading === 'shelter'}>
          {loading === 'shelter' ? <span className="spinner"></span> : '🏠'} Find Nearest Shelter
        </button>
      </div>

      {/* ═══ Road Blockages ═══ */}
      <div className="panel-section">
        <div className="section-header">
          <span className="section-icon">🚧</span>
          <h3>Road Blockages</h3>
          <span className="info-tip" data-tip="Simulate roads being blocked by debris, flooding, or collapse. The route will automatically recalculate around blockages.">?</span>
        </div>
        <p className="section-description">
          Block roads to simulate debris, collapsed structures, or flooded passages. Active routes auto-reroute around blockages.
        </p>
        <button
          className={`btn ${selectMode === 'block' ? 'btn-danger' : 'btn-scenario'}`}
          onClick={() => setSelectMode(selectMode === 'block' ? null : 'block')}
        >
          {selectMode === 'block' ? '✓ Done Blocking' : '🚧 Block Roads on Map'}
        </button>
        {blockedRoads.length > 0 && (
          <>
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', margin: '8px 0 4px', textAlign: 'center' }}>
              {blockedRoads.length} road(s) currently blocked
            </div>
            <button className="btn btn-scenario" onClick={withLoading('unblock', handleClearBlockages)}
              disabled={loading === 'unblock'}>
              {loading === 'unblock' ? <span className="spinner"></span> : '🔓'} Clear All Blockages
            </button>
          </>
        )}
      </div>

      {/* ═══ Simulate ═══ */}
      <div className="panel-section">
        <div className="section-header">
          <span className="section-icon">⚡</span>
          <h3>Run a Simulation</h3>
          <span className="info-tip" data-tip="Trigger test disasters to see risk propagation. Combine with road blockages for realistic scenarios.">?</span>
        </div>
        <p className="section-description">Trigger a test disaster and combine it with road blockages for realistic scenarios.</p>
        <button className="btn btn-scenario" onClick={withLoading('fire', () => handleSimulate('FIRE', '🔥 Factory Fire'))} disabled={loading === 'fire'}>
          {loading === 'fire' ? <span className="spinner"></span> : '🔥'} Factory Fire
        </button>
        <button className="btn btn-scenario" onClick={withLoading('flood', () => handleSimulate('FLOOD', '🌊 River Flood'))} disabled={loading === 'flood'}>
          {loading === 'flood' ? <span className="spinner"></span> : '🌊'} River Flood
        </button>
        <button className="btn btn-scenario" onClick={withLoading('quake', () => handleSimulate('EARTHQUAKE', '🏚️ Earthquake'))} disabled={loading === 'quake'}>
          {loading === 'quake' ? <span className="spinner"></span> : '🏚️'} Earthquake
        </button>
      </div>

      {/* ═══ Result Card ═══ */}
      {lastResult && (
        <div className="panel-section fade-in">
          <div className="result-card">
            <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 6, color: lastResult.color }}>
              {lastResult.title}
            </div>
            {lastResult.rows.map(([l, v], i) => (
              <div className="result-row" key={i}>
                <span className="result-label">{l}</span>
                <span className="result-value">{v}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ═══ Reset ═══ */}
      <div className="panel-section" style={{ marginTop: 'auto' }}>
        <div className="alert-banner info">
          💡 <strong>Reset All</strong> clears risks, blockages, routes — everything.
        </div>
        <button className="btn btn-danger" onClick={withLoading('reset', handleReset)} disabled={loading === 'reset'}>
          {loading === 'reset' ? <span className="spinner"></span> : '🔄'} Reset All
        </button>
      </div>
    </aside>
  );
}
