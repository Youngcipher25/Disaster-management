import React, { useEffect, useState } from 'react';

export default function StatusBar({ eventMetadata }) {
  const [flash, setFlash] = useState(false);
  const [time, setTime] = useState(new Date().toLocaleTimeString());

  // Live clock
  useEffect(() => {
    const timer = setInterval(() => setTime(new Date().toLocaleTimeString()), 1000);
    return () => clearInterval(timer);
  }, []);

  // Flash on danger events
  useEffect(() => {
    if (eventMetadata?.status === 'DANGER') {
      setFlash(true);
      const t = setTimeout(() => setFlash(false), 1200);
      return () => clearTimeout(t);
    }
  }, [eventMetadata]);

  const badgeClass =
    eventMetadata?.status === 'DANGER'  ? 'danger'  :
    eventMetadata?.status === 'CAUTION' ? 'caution' : 'safe';

  return (
    <footer
      className={`status-bar ${flash ? 'flash' : ''}`}
      role="status"
      aria-live="polite"
      aria-label="System status bar"
    >
      {/* Left: last event */}
      <div className="status-section">
        <span className="status-event">
          <strong>{eventMetadata?.type || 'No Events'}</strong>
          {eventMetadata?.detail && (
            <span style={{ marginLeft: 8, color: 'var(--text-muted)' }}>
              — {eventMetadata.detail}
            </span>
          )}
        </span>
      </div>

      {/* Centre: badge */}
      <div className="status-section">
        <span className={`status-badge ${badgeClass}`}>
          {badgeClass === 'safe' ? '✓' : badgeClass === 'danger' ? '⚠' : '!'}{' '}
          {eventMetadata?.status || 'NORMAL'}
        </span>
      </div>

      {/* Right: clock */}
      <div className="status-section">
        <span className="status-time">🕐 {time}</span>
      </div>
    </footer>
  );
}
