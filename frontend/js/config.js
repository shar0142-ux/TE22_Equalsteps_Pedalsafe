// Simple, env-driven API base. In prod, set window.PEDALSAFE_API_BASE_URL in index.html (or Nginx env sub).
const defaultBase = location.hostname === 'localhost'
  ? 'http://localhost:8000/api/v1'
  : '/api/v1';

export const API_BASE_URL = window.PEDALSAFE_API_BASE_URL || defaultBase;

// Endpoint shapes the backend team can implement.
// - GET  /hotspots?south&west&north&east      -> [{lat,lng,count,severity}, ...]
// - GET  /infrastructure?south&west&north&east -> GeoJSON FeatureCollection
// - GET  /route?from=<text|lat,lng>&to=<text|lat,lng>&mode=bike_priority
