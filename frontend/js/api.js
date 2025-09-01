import { API_BASE_URL } from './config.js';

async function getJSON(url) {
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error(`Request failed: ${res.status}`);
  return res.json();
}

export async function fetchHotspots(bounds){
  const qs = new URLSearchParams({
    south: bounds.getSouth().toString(),
    west: bounds.getWest().toString(),
    north: bounds.getNorth().toString(),
    east: bounds.getEast().toString(),
  });
  return getJSON(`${API_BASE_URL}/hotspots?${qs}`);
}

export async function fetchInfrastructure(bounds){
  const qs = new URLSearchParams({
    south: bounds.getSouth().toString(),
    west: bounds.getWest().toString(),
    north: bounds.getNorth().toString(),
    east: bounds.getEast().toString(),
  });
  return getJSON(`${API_BASE_URL}/infrastructure?${qs}`);
}

export async function fetchRoute(from, to){
  const qs = new URLSearchParams({ from, to, mode: 'bike_priority' });
  return getJSON(`${API_BASE_URL}/route?${qs}`);
}
