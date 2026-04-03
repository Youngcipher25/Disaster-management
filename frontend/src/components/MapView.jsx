import React, { useEffect, useState, useRef } from 'react';
import {
  MapContainer, TileLayer, CircleMarker, Polyline, Marker, Popup, Circle,
  useMapEvents, useMap,
} from 'react-leaflet';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

/* ── Fix default Leaflet icons ─────────────────────────── */
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl:       'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl:     'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

/* ── Icon builder ──────────────────────────────────────── */
const mkIcon = (emoji, bg, glow) =>
  L.divIcon({
    className: '',
    html: `<div style="width:28px;height:28px;border-radius:50%;background:${bg};
      border:2.5px solid #fff;box-shadow:0 0 10px ${glow};display:flex;
      align-items:center;justify-content:center;font-size:14px;">${emoji}</div>`,
    iconSize: [28, 28], iconAnchor: [14, 14],
  });

const shelterSafe   = mkIcon('🏠', '#2ed573', 'rgba(46,213,115,0.5)');
const shelterUnsafe = mkIcon('⚠️', '#666', 'rgba(0,0,0,0.3)');
const startIcon     = mkIcon('🟢', '#2ed573', 'rgba(46,213,115,0.6)');
const destIcon      = mkIcon('🔴', '#ff4757', 'rgba(255,71,87,0.6)');
const blockIcon     = L.divIcon({
  className: '',
  html: `<div style="width:22px;height:22px;border-radius:4px;background:rgba(255,71,87,0.85);
    border:2px solid #fff;display:flex;align-items:center;justify-content:center;
    font-size:13px;font-weight:bold;color:#fff;box-shadow:0 0 8px rgba(255,71,87,0.5);">✕</div>`,
  iconSize: [22, 22], iconAnchor: [11, 11],
});

/* ── Colour helpers ────────────────────────────────────── */
const riskColor = (r) =>
  r >= 0.8 ? '#ff4757' : r >= 0.5 ? '#ffa502' : r >= 0.3 ? '#ffcc44' : r > 0 ? '#6c7a94' : '#3a3f55';
const riskLabel = (r) =>
  r >= 0.8 ? 'Critical' : r >= 0.5 ? 'Danger' : r >= 0.3 ? 'Warning' : r > 0 ? 'Caution' : 'Normal';

/* ── Inner: click handler ──────────────────────────────── */
function ClickHandler({ selectMode, onMapClick }) {
  useMapEvents({
    click(e) { if (selectMode) onMapClick(e.latlng); },
  });
  return null;
}

/* ── Inner: fly-to ─────────────────────────────────────── */
function FlyToCenter({ center }) {
  const map = useMap();
  const prev = useRef(center);
  useEffect(() => {
    if (center.lat !== prev.current.lat || center.lon !== prev.current.lon) {
      map.flyTo([center.lat, center.lon], 15, { duration: 1.5 });
      prev.current = center;
    }
  }, [center, map]);
  return null;
}

/* ── MapView ───────────────────────────────────────────── */
export default function MapView({
  nodes, shelters, blockedRoads = [], routeCoords,
  selectMode, startPoint, destPoint, onMapClick,
  gridCenter,
}) {
  const [animatedPath, setAnimatedPath] = useState([]);

  /* Animate route progressively */
  useEffect(() => {
    if (!routeCoords || routeCoords.length === 0) {
      setAnimatedPath([]);
      return;
    }
    setAnimatedPath([]);
    let i = 1;
    const iv = setInterval(() => {
      setAnimatedPath(routeCoords.slice(0, i));
      i++;
      if (i > routeCoords.length) clearInterval(iv);
    }, 50);
    return () => clearInterval(iv);
  }, [routeCoords]);

  /* Mode-dependent banner text */
  const bannerText = selectMode === 'start'
    ? '👆 Click on the map to set your starting point'
    : selectMode === 'destination'
    ? '👆 Click on the map to set your destination'
    : selectMode === 'block'
    ? '🚧 Click on a road to place a blockage (click multiple times, then press Done)'
    : null;

  return (
    <div
      className="map-container"
      role="region"
      aria-label="Evacuation map"
      style={{ cursor: selectMode ? 'crosshair' : 'default' }}
    >
      {bannerText && (
        <div style={{
          position: 'absolute', top: 12, left: '50%', transform: 'translateX(-50%)',
          zIndex: 900,
          background: selectMode === 'block' ? 'rgba(255,71,87,0.9)' : 'rgba(59,130,246,0.9)',
          color: '#fff', padding: '8px 20px', borderRadius: 8,
          fontWeight: 600, fontSize: 13, backdropFilter: 'blur(8px)',
          boxShadow: '0 4px 20px rgba(0,0,0,0.4)',
        }}>
          {bannerText}
        </div>
      )}

      <MapContainer
        center={[gridCenter.lat, gridCenter.lon]}
        zoom={15}
        style={{ height: '100%', width: '100%' }}
      >
        <TileLayer
          url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
          attribution='&copy; OSM &copy; CARTO'
        />
        <ClickHandler selectMode={selectMode} onMapClick={onMapClick} />
        <FlyToCenter center={gridCenter} />

        {/* Risk Zones */}
        {nodes.map((n) => {
          if (n.risk === 0) return null; // Ditch the grid - don't show safe nodes

          const color = riskColor(n.risk);
          const crit = n.risk >= 0.8;
          const idx = parseInt(n.id.split('_')[1]);
          return (
            <Circle
              key={n.id}
              center={[n.lat, n.lon]}
              radius={280} // 280 meters to create continuous blobs
              pathOptions={{
                fillColor: color,
                color: 'transparent', // Smooth blending without borders
                fillOpacity: n.risk * 0.7,
              }}
              className={crit ? 'pulse-circle' : ''}
            >
              <Popup>
                <div className="popup-title">📍 Risk Zone</div>
                <div className="popup-row">
                  <span className="popup-label">Coords</span>
                  <span className="popup-value">{n.lat.toFixed(4)}, {n.lon.toFixed(4)}</span>
                </div>
                <div className="popup-row">
                  <span className="popup-label">Risk</span>
                  <span className="popup-value" style={{ color }}>{riskLabel(n.risk)} ({(n.risk*100).toFixed(0)}%)</span>
                </div>
              </Popup>
            </Circle>
          );
        })}

        {/* Animated route */}
        {animatedPath.length > 1 && (
          <Polyline
            positions={animatedPath.map(p => [p.lat, p.lon])}
            pathOptions={{ color: '#3b82f6', weight: 4, dashArray: '8, 12', opacity: 0.9, lineCap: 'round' }}
          />
        )}

        {/* Blocked roads */}
        {blockedRoads.map((b, i) => (
          <React.Fragment key={`block-${i}`}>
            <Marker position={[b.mid_lat, b.mid_lon]} icon={blockIcon}>
              <Popup>
                <div className="popup-title">🚧 Road Blocked</div>
                <div className="popup-row">
                  <span className="popup-label">Segment</span>
                  <span className="popup-value">{b.u} ↔ {b.v}</span>
                </div>
              </Popup>
            </Marker>
            <Polyline
              positions={[[b.from_lat, b.from_lon], [b.to_lat, b.to_lon]]}
              pathOptions={{ color: '#ff4757', weight: 3, dashArray: '4, 8', opacity: 0.7 }}
            />
          </React.Fragment>
        ))}

        {/* Shelters */}
        {shelters.map((s) => (
          <Marker key={s.id} position={[s.lat, s.lon]} icon={s.is_safe ? shelterSafe : shelterUnsafe}>
            <Popup>
              <div className="popup-title">🏠 {s.name}</div>
              <div className="popup-row">
                <span className="popup-label">Type</span>
                <span className="popup-value">{(s.amenity_type||'shelter').replace('_',' ')}</span>
              </div>
              <div className="popup-row">
                <span className="popup-label">Status</span>
                <span className="popup-value" style={{ color: s.is_safe ? '#2ed573' : '#ff4757' }}>
                  {s.is_safe ? '✓ Safe' : '✗ Compromised'}
                </span>
              </div>
              <div className="popup-row">
                <span className="popup-label">Source</span>
                <span className="popup-value">{s.source === 'osm' ? 'OpenStreetMap' : 'Simulated'}</span>
              </div>
            </Popup>
          </Marker>
        ))}

        {/* Start / Destination markers */}
        {startPoint && (
          <Marker position={[startPoint.lat, startPoint.lon]} icon={startIcon}>
            <Popup><div className="popup-title">🟢 Start</div></Popup>
          </Marker>
        )}
        {destPoint && (
          <Marker position={[destPoint.lat, destPoint.lon]} icon={destIcon}>
            <Popup><div className="popup-title">🔴 Destination</div></Popup>
          </Marker>
        )}
      </MapContainer>

      {/* Legend */}
      <div className="map-legend" role="complementary" aria-label="Map legend">
        <h4>Legend</h4>
        <div className="legend-item"><span className="legend-dot critical"></span> Critical risk (≥ 80%)</div>
        <div className="legend-item"><span className="legend-dot warning"></span> Warning (30–80%)</div>
        <div className="legend-item"><span className="legend-dot normal"></span> Normal (safe)</div>
        <div className="legend-item"><span className="legend-dot shelter"></span> Evacuation shelter</div>
        <div className="legend-item"><span className="legend-dot route"></span> Evacuation route</div>
        {blockedRoads.length > 0 && (
          <div className="legend-item" style={{ color: '#ff4757' }}>
            <span style={{ fontSize: 12, fontWeight: 'bold' }}>✕</span> Blocked road
          </div>
        )}
      </div>
    </div>
  );
}
