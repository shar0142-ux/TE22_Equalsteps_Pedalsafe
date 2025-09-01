import { initMap, getBounds, onMoveEnd, setRoute, setHotspots, setInfrastructure, showHotspots, showInfra } from './map.js';
import { fetchHotspots, fetchInfrastructure, fetchRoute } from './api.js';
import { debounce, isLatLngString } from './utils.js';

const map = initMap();
document.getElementById('year').textContent = new Date().getFullYear();

const els = {
  from: document.getElementById('fromInput'),
  to: document.getElementById('toInput'),
  loc: document.getElementById('locBtn'),
  plan: document.getElementById('planBtn'),
  toggleHot: document.getElementById('toggleHotspots'),
  toggleInfra: document.getElementById('toggleInfra'),
  summary: document.getElementById('summary'),
  error: document.getElementById('error'),
  summaryText: document.querySelector('#summary span'),
  errorText: document.querySelector('#error span'),
};

// write message into the <span> and toggle visibility via `hidden`
function setSummary(text) {
  if (!text) {
    els.summary.hidden = true;
    els.summaryText.textContent = '';
    return;
  }
  els.summaryText.textContent = text;
  els.summary.hidden = false;
}

function setError(msg) {
  if (!msg) {
    els.error.hidden = true;
    els.errorText.textContent = '';
    return;
  }
  els.errorText.textContent = msg;
  els.error.hidden = false;
}

async function refreshContext(){
  try{
    const b = getBounds();
    const [hot, infra] = await Promise.all([
      fetchHotspots(b).catch(()=>[]),
      fetchInfrastructure(b).catch(()=>null),
    ]);
    setHotspots(hot);
    setInfrastructure(infra);
  }catch{}
}

onMoveEnd(debounce(refreshContext, 250));
refreshContext(); // initial

els.toggleHot.addEventListener('change', e=> showHotspots(e.target.checked));
els.toggleInfra.addEventListener('change', e=> showInfra(e.target.checked));

els.loc.addEventListener('click', ()=>{
  if(!navigator.geolocation){ setError('Geolocation not supported by your browser.'); return; }
  navigator.geolocation.getCurrentPosition(
    pos => {
      const lat = pos.coords.latitude.toFixed(5);
      const lng = pos.coords.longitude.toFixed(5);
      els.from.value = `${lat},${lng}`;
      setError('');
    },
    err => setError('Could not get your location.')
  );
});

els.plan.addEventListener('click', async ()=>{
  const fromVal = els.from.value.trim();
  const toVal = els.to.value.trim();
  if (fromVal.length < 2 || toVal.length < 2){ setError('Enter both "From" and "To".'); return; }

  setError(''); setSummary('Finding route...');
  try{
    // Allow raw "lat,lng" or free text; backend can geocode or accept coords.
    const from = isLatLngString(fromVal) ? fromVal : fromVal;
    const to   = isLatLngString(toVal)   ? toVal   : toVal;
    const r = await fetchRoute(from, to);

    setRoute(r?.polyline || []);
    const km = (r?.distance_m ?? 0) / 1000;
    const min = Math.round((r?.duration_s ?? 0) / 60);
    setSummary(r ? `Route: ${km.toFixed(1)} km · ${min} min` : 'No route found.');
    // Refresh overlays again for the current view
    refreshContext();
  }catch(e){
    setRoute([]);
    setSummary('');
    setError('Route planning failed. Try a different pair of locations.');
  }
});


