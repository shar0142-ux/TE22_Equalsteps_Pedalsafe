// Leaflet helpers: create one map and hold three layers we can toggle/update.
let map, routeLayer, hotspotLayer, infraLayer;

export function initMap() {
  map = L.map('map', { zoomControl: true }).setView([-37.8136, 144.9631], 12);

  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    attribution: '&copy; OpenStreetMap'
  }).addTo(map);

  routeLayer = L.polyline([], { weight: 6 }).addTo(map);
  hotspotLayer = L.layerGroup().addTo(map);
  infraLayer = L.geoJSON(null).addTo(map);

  return map;
}

export function getBounds(){ return map.getBounds(); }

export function onMoveEnd(handler){
  map.on('moveend', handler);
  map.on('zoomend', handler);
}

export function setRoute(coords){
  routeLayer.setLatLngs(coords || []);
  if (coords && coords.length) map.fitBounds(routeLayer.getBounds(), { padding:[30,30] });
}

export function setHotspots(points){
  hotspotLayer.clearLayers();
  (points || []).forEach(p=>{
    const r = Math.min(14, (p.count ?? 3) + 4);
    const c = p.severity >= 4 ? '#ef4444' : p.severity >= 2 ? '#f59e0b' : '#10b981';
    L.circleMarker([p.lat, p.lng], { radius:r, color:c, weight:2, fillOpacity:0.5 })
      .bindTooltip(`Incidents: ${p.count ?? 'n/a'} · Severity: ${p.severity ?? 'n/a'}`)
      .addTo(hotspotLayer);
  });
}

export function setInfrastructure(geojson){
  infraLayer.clearLayers();
  if (geojson) infraLayer.addData(geojson);
}

export function showHotspots(visible){ visible ? map.addLayer(hotspotLayer) : map.removeLayer(hotspotLayer); }
export function showInfra(visible){ visible ? map.addLayer(infraLayer) : map.removeLayer(infraLayer); }
