// ==== Config ====
mapboxgl.accessToken = window.PEDALSAFE_MAPBOX_TOKEN || '';

// Initial camera (Melbourne CBD)
const DEFAULT_CENTER = [144.9631, -37.8136];
const DEFAULT_ZOOM   = 12;

// Demo prefill
document.getElementById('from').value = '144.967061,-37.818271'; // Flinders St Station
document.getElementById('to').value   = '144.971736,-37.807616'; // Carlton Gardens

// Data endpoints (replace with your real URLs or local files)
const CRASH_URL = '/data/crash_hotspots.geojson';      // points/polygons
const INFRA_URL = '/data/bike_infrastructure.geojson'; // lines

// Safety parameters
const HOTSPOT_BUFFER_M = 50;   // exposure distance for crashes (meters)
const INFRA_NEAR_M     = 200;  // show infrastructure within N meters of the route

// Cached data
let CRASH_GJ = null;
let INFRA_GJ = null;

// ==== Map init ====
const map = new mapboxgl.Map({
  container: 'map',
  style: 'mapbox://styles/mapbox/outdoors-v12',
  center: DEFAULT_CENTER,
  zoom: DEFAULT_ZOOM,
  cooperativeGestures: true
});
map.addControl(new mapboxgl.NavigationControl(), 'top-right');

map.on('load', () => {
  // Route
  addOrUpdateSource('route', emptyFC());
  addOrUpdateLine('route-line', 'route', 6, 0.9);

  // Start/End
  addOrUpdateSource('points', emptyFC());
  map.addLayer({
    id: 'points-layer',
    type: 'circle',
    source: 'points',
    paint: { 'circle-radius': 6, 'circle-stroke-width': 2, 'circle-stroke-color': '#fff' }
  });

  // Crash hotspots
  addOrUpdateSource('crash', emptyFC());
  map.addLayer({
    id: 'crash-dots',
    type: 'circle',
    source: 'crash',
    paint: { 'circle-radius': 4, 'circle-color': '#ef4444', 'circle-opacity': 0.7 }
  });

  // Bike infrastructure
  addOrUpdateSource('infra', emptyFC());
  addOrUpdateLine('infra-line', 'infra', 3, 0.85);
});

// ==== Helpers ====
function emptyFC() { return { type: 'FeatureCollection', features: [] }; }

function addOrUpdateSource(id, data) {
  if (map.getSource(id)) map.getSource(id).setData(data);
  else map.addSource(id, { type: 'geojson', data });
}

function addOrUpdateLine(id, source, width, opacity) {
  if (map.getLayer(id)) return;
  map.addLayer({
    id, type: 'line', source,
    layout: { 'line-join': 'round', 'line-cap': 'round' },
    paint: { 'line-width': width, 'line-opacity': opacity }
  });
}

function isLngLatString(s) {
  return /^\s*-?\d+(\.\d+)?\s*,\s*-?\d+(\.\d+)?\s*$/.test(s ?? '');
}

async function toLngLat(q) {
  if (isLngLatString(q)) return q.split(',').map(Number);
  const url = new URL(`https://api.mapbox.com/geocoding/v5/mapbox.places/${encodeURIComponent(q)}.json`);
  url.search = new URLSearchParams({
    access_token: mapboxgl.accessToken, limit: '1', language: 'en'
  }).toString();
  const res = await fetch(url.toString(), { cache: 'no-store' });
  if (!res.ok) throw new Error(`Geocoding failed: ${res.status}`);
  const data = await res.json();
  const f = data.features?.[0];
  if (!f) throw new Error(`No geocoding result for "${q}"`);
  return f.center; // [lng,lat]
}

async function loadOnce(url, cacheName) {
  if (window[cacheName]) return window[cacheName];
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error(`Failed to load ${url}: ${res.status}`);
  window[cacheName] = await res.json();
  return window[cacheName];
}

function fitToGeometry(geometry) {
  const coords = geometry.coordinates;
  const bounds = coords.reduce(
    (b, [lng,lat]) => b.extend([lng,lat]),
    new mapboxgl.LngLatBounds(coords[0], coords[0])
  );
  map.fitBounds(bounds, { padding: 60 });
}

function setInfo(msg, ok=true) {
  const el = document.getElementById('info');
  el.textContent = msg;
  el.className = ok ? 'ok' : 'error';
}

// Exposure score: count route vertices within buffered crash polygons
function scoreRouteExposure(route, crashFC) {
  if (!crashFC || !route?.geometry?.coordinates?.length) return 0;
  const buffered = turf.buffer(crashFC, HOTSPOT_BUFFER_M, { units: 'meters' });
  const features = buffered.features?.length ? buffered.features : [buffered];
  const merged = features.length > 1 ? features.reduce((acc, f) => acc ? turf.union(acc, f) : f, null) : features[0];
  let exposure = 0;
  for (const [lng,lat] of route.geometry.coordinates) {
    if (turf.booleanPointInPolygon(turf.point([lng,lat]), merged)) exposure += 1;
  }
  return exposure;
}

// Keep infrastructure features within N meters of the route
function filterInfraNearRoute(route, infraFC, meters=200) {
  if (!infraFC || !infraFC.features?.length) return emptyFC();
  const line = turf.lineString(route.geometry.coordinates);
  const buffered = turf.buffer(line, meters, { units: 'meters' });
  const kept = [];
  for (const f of infraFC.features) {
    try {
      if (turf.booleanDisjoint(f, buffered)) continue;
      kept.push(f);
    } catch { kept.push(f); }
  }
  return { type: 'FeatureCollection', features: kept };
}

// ==== Plan handler ====
document.getElementById('planBtn').addEventListener('click', async () => {
  const btn = document.getElementById('planBtn');
  const from = document.getElementById('from').value.trim();
  const to   = document.getElementById('to').value.trim();
  const profile = 'cycling';
  const showHot = document.getElementById('toggleHotspots').checked;
  const showInf = document.getElementById('toggleInfra').checked;
  const badge   = document.getElementById('safetyBadge');

  btn.disabled = true;
  setInfo('Planning route...', true);

  try {
    if (!mapboxgl.accessToken) throw new Error('Mapbox token is missing.');

    const slnglat = await toLngLat(from);
    const elnglat = await toLngLat(to);

    if (showHot)  CRASH_GJ = await loadOnce(CRASH_URL, 'CRASH_GJ');
    if (showInf)  INFRA_GJ = await loadOnce(INFRA_URL, 'INFRA_GJ');

    // Request alternatives from Directions API
    const coordsStr = [slnglat, elnglat].map(p => p.join(',')).join(';');
    const url = new URL(`https://api.mapbox.com/directions/v5/mapbox/${profile}/${coordsStr}`);
    url.search = new URLSearchParams({
      access_token: mapboxgl.accessToken,
      geometries: 'geojson',
      overview: 'full',
      steps: 'true',
      alternatives: 'true',
      annotations: 'distance,duration'
    }).toString();

    const resp = await fetch(url.toString(), { cache: 'no-store' });
    if (!resp.ok) throw new Error(`Directions failed: ${resp.status}`);
    const json = await resp.json();
    const routes = json.routes || [];
    if (!routes.length) throw new Error('No route returned.');

    // Choose safest route if crash filter is on; else take first (usually shortest)
    let best = routes[0], bestScore = Infinity;
    if (showHot && CRASH_GJ) {
      for (const r of routes) {
        const sc = scoreRouteExposure(r, CRASH_GJ);
        if (sc < bestScore) { best = r; bestScore = sc; }
      }
    } else {
      bestScore = 0;
    }

    // Render route + points
    addOrUpdateSource('route', {
      type: 'FeatureCollection',
      features: [{ type: 'Feature', geometry: best.geometry }]
    });
    addOrUpdateSource('points', {
      type: 'FeatureCollection',
      features: [
        { type:'Feature', geometry:{ type:'Point', coordinates: slnglat }},
        { type:'Feature', geometry:{ type:'Point', coordinates: elnglat }},
      ]
    });
    fitToGeometry(best.geometry);

    // Toggle crash overlay
    if (showHot && CRASH_GJ) {
      addOrUpdateSource('crash', CRASH_GJ);
      map.setLayoutProperty('crash-dots', 'visibility', 'visible');
    } else {
      addOrUpdateSource('crash', emptyFC());
      map.setLayoutProperty('crash-dots', 'visibility', 'none');
    }

    // Show infra near the route
    if (showInf && INFRA_GJ) {
      const near = filterInfraNearRoute(best, INFRA_GJ, INFRA_NEAR_M);
      addOrUpdateSource('infra', near);
      map.setLayoutProperty('infra-line', 'visibility', 'visible');
    } else {
      addOrUpdateSource('infra', emptyFC());
      map.setLayoutProperty('infra-line', 'visibility', 'none');
    }

    // Summary
    const km  = (best.distance / 1000).toFixed(2);
    const min = Math.round(best.duration / 60);
    setInfo(`Route: ${km} km • ${min} min`, true);
    badge.textContent = showHot ? `Exposure: ${bestScore}` : '';
  } catch (err) {
    console.error(err);
    addOrUpdateSource('route', emptyFC());
    addOrUpdateSource('points', emptyFC());
    addOrUpdateSource('crash', emptyFC());
    addOrUpdateSource('infra', emptyFC());
    setInfo(err.message || 'Route planning failed.', false);
    document.getElementById('safetyBadge').textContent = '';
  } finally {
    btn.disabled = false;
  }
});

// Simple visibility toggles (no replanning required)
document.getElementById('toggleHotspots').addEventListener('change', e => {
  const vis = e.target.checked ? 'visible' : 'none';
  map.setLayoutProperty('crash-dots', 'visibility', vis);
});
document.getElementById('toggleInfra').addEventListener('change', e => {
  const vis = e.target.checked ? 'visible' : 'none';
  map.setLayoutProperty('infra-line', 'visibility', vis);
});
