const API = 'https://safe-step-gwl4.onrender.com';
let token = localStorage.getItem('ss_token') || '',
  me = null,
  lat = null,
  lon = null,
  map = null,
  marker = null,
  routeLayer = null,
  authMode = 'login';

const $ = (id) => document.getElementById(id);
const headers = () => ({
  'Content-Type': 'application/json',
  Authorization: 'Bearer ' + token,
});

async function api(path, opts = {}) {
  const r = await fetch(`${API}/api${path}`, {
    ...opts,
    headers: { ...headers(), ...(opts.headers || {}) },
  });
  const d = await r.json().catch(() => ({ detail: 'Server error' }));
  if (!r.ok) throw Error(d.detail || 'Request failed');
  return d;
}

function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[c]));
}

function showApp() {
  $('auth').classList.add('hidden');
  $('app').classList.remove('hidden');
  $('userbar').innerHTML = `${esc(me.name)} <button id="logout">Logout</button>`;
  $('logout').onclick = logout;
  initMap();
  getLocation();
  loadContacts();
  loadReports();
  loadSOS();
}

function logout() {
  token = '';
  me = null;
  localStorage.removeItem('ss_token');
  $('app').classList.add('hidden');
  $('auth').classList.remove('hidden');
  $('userbar').innerHTML = '';
}

async function boot() {
  if (token) {
    try {
      me = await api('/me');
      showApp();
    } catch {
      logout();
    }
  }
}

document.querySelectorAll('[data-auth]').forEach((b) => {
  b.onclick = () => {
    authMode = b.dataset.auth;
    document.querySelectorAll('[data-auth]').forEach((x) => x.classList.toggle('active', x === b));
    $('namewrap').classList.toggle('hidden', authMode === 'login');
    $('phonewrap').classList.toggle('hidden', authMode === 'login');
    $('authsubmit').textContent = authMode === 'login' ? 'Login' : 'Create account';
    $('autherror').textContent = '';
  };
});

$('authform').onsubmit = async (e) => {
  e.preventDefault();
  $('autherror').textContent = '';
  try {
    const body = { email: $('email').value, password: $('password').value };
    if (authMode === 'register') {
      Object.assign(body, { name: $('name').value, phone: $('phone').value });
    }
    const r = await fetch(`${API}/api/${authMode}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const j = await r.json().catch(() => ({ detail: 'Server error' }));
    if (!r.ok) throw Error(j.detail || 'Request failed');

    token = j.token;
    me = j.user;
    localStorage.setItem('ss_token', token);
    showApp();
  } catch (err) {
    $('autherror').textContent = err.message;
  }
};

document.querySelectorAll('[data-page]').forEach((b) => {
  b.onclick = () => {
    document.querySelectorAll('[data-page]').forEach((x) => x.classList.toggle('active', x === b));
    document.querySelectorAll('.page').forEach((x) => x.classList.toggle('hidden', x.id !== b.dataset.page));
    if (b.dataset.page === 'feedback') loadReports();
    if (b.dataset.page === 'alerts') loadSOS();
    if (b.dataset.page === 'contacts') loadContacts();
  };
});

function initMap() {
  if (map) return;
  map = L.map('map').setView([20.5937, 78.9629], 5);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '© OpenStreetMap',
  }).addTo(map);
  setTimeout(() => map.invalidateSize(), 200);
}

function setPos(a, b) {
  lat = a;
  lon = b;
  if (!map) initMap();
  map.setView([a, b], 15);
  if (marker) marker.remove();
  marker = L.marker([a, b]).addTo(map).bindPopup('Your current location').openPopup();
  $('locationstatus').textContent = `Location: ${a.toFixed(5)}, ${b.toFixed(5)}`;
  getScore();
}

function getLocation() {
  if (!navigator.geolocation) {
    $('locationstatus').textContent = 'GPS not supported by this browser.';
    return;
  }
  navigator.geolocation.getCurrentPosition(
    (p) => setPos(p.coords.latitude, p.coords.longitude),
    () => {
      $('locationstatus').textContent = 'Location unavailable. Allow location permission and try again.';
    },
    { enableHighAccuracy: true, timeout: 12000 }
  );
}

$('locbtn').onclick = getLocation;

async function getScore() {
  if (lat == null) return;
  try {
    const d = await api(`/score?lat=${lat}&lon=${lon}`);
    $('score').innerHTML = `<div class="score ${d.score >= 70 ? 'good' : d.score < 45 ? 'danger' : ''}">${d.score}/100</div><span class="tag">${esc(d.confidence)} confidence</span><p class="small muted">${esc(d.message)} Reports considered: ${d.reports_considered}.</p>`;
  } catch (e) {
    $('score').textContent = e.message;
  }
}

$('routebtn').onclick = async () => {
  if (lat == null) {
    getLocation();
    $('routeinfo').textContent = 'Getting your location…';
    return;
  }
  const dest = $('destination').value.trim();
  if (!dest) return alert('Enter a destination');
  $('routeinfo').textContent = 'Finding destination…';
  try {
    const g = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(dest)}&limit=1`).then((r) => r.json());
    if (!g.length) throw Error('Destination not found');
    const end = g[0];
    const d = await fetch(`https://router.project-osrm.org/route/v1/foot/${lon},${lat};${end.lon},${end.lat}?overview=full&geometries=geojson&alternatives=true`).then((r) => r.json());
    if (!d.routes?.length) throw Error('No route found');
    if (routeLayer) routeLayer.remove();
    routeLayer = L.layerGroup().addTo(map);
    $('routes').innerHTML = d.routes
      .map((r, i) => {
        const safety = Math.max(40, Math.min(90, Math.round(78 - i * 7)));
        const coords = r.geometry.coordinates.map((p) => [p[1], p[0]]);
        L.polyline(coords, { color: i === 0 ? '#13866d' : '#d08b35', weight: 5 }).addTo(routeLayer);
        return `<div class="route"><b>Route ${i + 1}</b> · Indicative score ${safety}/100<br><span class="small">${(r.distance / 1000).toFixed(2)} km · ${Math.round(r.duration / 60)} min</span></div>`;
      })
      .join('');
    map.fitBounds(routeLayer.getBounds(), { padding: [20, 20] });
    $('routeinfo').textContent = 'Routes are based on OpenStreetMap routing. Scores shown here are provisional and do not reflect verified street-level safety.';
  } catch (e) {
    $('routeinfo').textContent = e.message;
  }
};

$('contactform').onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api('/contacts', {
      method: 'POST',
      body: JSON.stringify({ name: $('cname').value, phone: $('cphone').value, category: $('ccat').value }),
    });
    $('contactform').reset();
    loadContacts();
  } catch (err) {
    alert(err.message);
  }
};

async function loadContacts() {
  try {
    const a = await api('/contacts');
    $('contactlist').innerHTML = a.length
      ? a.map((c) => `<div class="item"><span><b>${esc(c.name)}</b><br><span class="small">${esc(c.phone)} · ${esc(c.category)}</span></span><button onclick="delContact(${c.id})">Remove</button></div>`).join('')
      : '<p class="muted">No contacts added yet.</p>';
  } catch {}
}

window.delContact = async (id) => {
  if (confirm('Remove this contact?')) {
    await api('/contacts/' + id, { method: 'DELETE' });
    loadContacts();
  }
};

$('reportform').onsubmit = async (e) => {
  e.preventDefault();
  if (lat == null) {
    alert('Please enable location first.');
    return;
  }
  try {
    const d = await api('/reports', {
      method: 'POST',
      body: JSON.stringify({
        category: $('rcat').value,
        description: $('rdesc').value,
        place: $('rplace').value,
        latitude: lat,
        longitude: lon,
      }),
    });
    $('reportresult').textContent = `AI analysis: ${d.sentiment} sentiment · severity ${d.severity}/5. Report status: ${d.status}.`;
    $('rdesc').value = '';
    loadReports();
    getScore();
  } catch (err) {
    $('reportresult').textContent = err.message;
  }
};

async function loadReports() {
  try {
    const a = await api('/reports');
    $('reportlist').innerHTML = a.length
      ? a
          .slice(0, 30)
          .map((r) => `<div class="item"><span><b>${esc(r.category)}</b> <span class="tag">${esc(r.sentiment)}</span><br>${esc(r.description)}<br><span class="small muted">${esc(r.place)} · ${esc(r.status)} · ${new Date(r.created_at).toLocaleString()}</span></span></div>`)
          .join('')
      : '<p class="muted">No reports yet.</p>';
  } catch {}
}

$('sosbtn').onclick = async () => {
  if (!confirm('Send an SOS alert request and share your current location with your saved emergency contacts?')) return;
  if (lat == null) {
    getLocation();
    alert('Location is not available yet. Allow GPS and press SOS again.');
    return;
  }
  try {
    const d = await api('/sos', { method: 'POST', body: JSON.stringify({ latitude: lat, longitude: lon }) });
    const sms = `EMERGENCY: ${me.name} may need help. Location: ${d.location_url}. Please contact them immediately.`;
    const links = d.contacts
      .map((c) => `<p>${esc(c.name)} (${esc(c.category)}): <a href="sms:${encodeURIComponent(c.phone)}?body=${encodeURIComponent(sms)}">Open SMS to ${esc(c.name)}</a></p>`)
      .join('');
    const win = window.open('', '_blank');
    if (win) {
      win.document.write(`<title>SAFE STEP SOS</title><h2>SOS request created</h2><p>SAFE STEP saved alert #${d.id}. SMS is not automatically sent in this demo.</p><p><a href="tel:112">Call India's emergency number 112</a></p><p><a href="${d.location_url}" target="_blank">Open your location</a></p>${links}`);
    }
    alert('SOS record created. Call 112 if you are in immediate danger. SMS links need you to confirm sending.');
    loadSOS();
  } catch (e) {
    alert('SOS could not be saved: ' + e.message);
  }
};

async function loadSOS() {
  try {
    const a = await api('/sos');
    $('soslist').innerHTML = a.length
      ? a.map((x) => `<div class="item"><span><b>Alert #${x.id}</b> · ${esc(x.status)}<br><span class="small">${new Date(x.created_at).toLocaleString()} · ${x.latitude.toFixed(4)}, ${x.longitude.toFixed(4)}</span></span><a target="_blank" href="https://maps.google.com/?q=${x.latitude},${x.longitude}">View location</a></div>`).join('')
      : '<p class="muted">No SOS alerts recorded.</p>';
  } catch {}
}

boot();