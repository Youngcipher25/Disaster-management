import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API = 'http://localhost:8000';

export function useMapState() {
  const [nodes, setNodes] = useState([]);
  const [shelters, setShelters] = useState([]);
  const [blockedRoads, setBlockedRoads] = useState([]);
  const [gridCenter, setGridCenter] = useState({ lat: 12.97, lon: 77.59 });

  const fetchState = useCallback(async () => {
    try {
      const [resNodes, resShelters, resBlocked] = await Promise.all([
        axios.get(`${API}/map-state`),
        axios.get(`${API}/shelters`),
        axios.get(`${API}/blocked-roads`),
      ]);
      setNodes(resNodes.data);
      setShelters(resShelters.data);
      setBlockedRoads(resBlocked.data);
    } catch (e) {
      console.error('Failed to fetch map state', e);
    }
  }, []);

  const rebuildGrid = useCallback(async (lat, lon) => {
    try {
      const res = await axios.post(`${API}/rebuild-grid`, { lat, lon });
      setGridCenter({ lat, lon });
      await fetchState();
      return res.data;
    } catch (e) {
      console.error('Failed to rebuild grid', e);
      return null;
    }
  }, [fetchState]);

  const autoGrid = useCallback(async (sLat, sLon, dLat, dLon) => {
    try {
      const res = await axios.post(`${API}/auto-grid`, {
        start_lat: sLat, start_lon: sLon,
        dest_lat: dLat, dest_lon: dLon,
      });
      setGridCenter({
        lat: (sLat + dLat) / 2,
        lon: (sLon + dLon) / 2,
      });
      await fetchState();
      return res.data;
    } catch (e) {
      console.error('Failed to auto-grid', e);
      return null;
    }
  }, [fetchState]);

  const blockRoad = useCallback(async (lat, lon) => {
    try {
      const res = await axios.post(`${API}/block-road`, { lat, lon });
      await fetchState();
      return res.data;
    } catch (e) {
      console.error('Failed to block road', e);
      return null;
    }
  }, [fetchState]);

  const unblockAll = useCallback(async () => {
    try {
      await axios.delete(`${API}/unblock-all`);
      await fetchState();
    } catch (e) {
      console.error('Failed to unblock roads', e);
    }
  }, [fetchState]);

  useEffect(() => {
    fetchState();
    const interval = setInterval(fetchState, 3000);
    return () => clearInterval(interval);
  }, [fetchState]);

  return {
    nodes, shelters, blockedRoads, gridCenter,
    refreshState: fetchState, rebuildGrid, autoGrid,
    blockRoad, unblockAll,
  };
}
