// App Controller Script for Smart Bus Stop Connectivity Analyzer

let state = {
  stops: [],
  routes: [],
  matrix: [],
  analytics: null,
  execTimeMs: 0,
  timestamp: '',
  user: { logged_in: false, username: '', full_name: '', role: 'guest' },
  lastQueryResult: null,
  intermediates: []
};

document.addEventListener('DOMContentLoaded', () => {
  checkAuthStatus();
  initUI();
});

async function checkAuthStatus() {
  try {
    const res = await fetch('/api/me');
    const data = await res.json();
    state.user = data;
    updateAuthUI();
    if (state.user.logged_in) {
      loadNetworkData();
    }
  } catch (err) {
    console.error('Auth check failed:', err);
    updateAuthUI();
  }
}

function updateAuthUI() {
  const badgeText = document.getElementById('userBadgeText');
  const adminOnlyEls = document.querySelectorAll('.admin-only');
  const mainAppContent = document.getElementById('mainAppContent');
  const mainNavTabs = document.getElementById('mainNavTabs');
  const btnExportCSV = document.getElementById('btnExportCSV');
  const modalAuth = document.getElementById('modalAuth');

  if (state.user.logged_in) {
    const displayName = state.user.full_name || state.user.username;
    badgeText.innerHTML = `<i class="fa-solid fa-user"></i> ${displayName} (${state.user.role}) • Logout`;
    modalAuth.classList.remove('active');
    mainAppContent.style.display = 'block';
    mainNavTabs.style.display = 'flex';
    btnExportCSV.style.display = 'inline-flex';

    if (state.user.role === 'admin') {
      adminOnlyEls.forEach(el => el.style.display = 'inline-flex');
    } else {
      adminOnlyEls.forEach(el => el.style.display = 'none');
    }

    setTimeout(() => {
      if (leafletMap) leafletMap.invalidateSize();
      if (dashMap) dashMap.invalidateSize();
    }, 300);

  } else {
    badgeText.innerHTML = `<i class="fa-solid fa-user-lock"></i> System Locked`;
    modalAuth.classList.add('active');
    mainAppContent.style.display = 'none';
    mainNavTabs.style.display = 'none';
    btnExportCSV.style.display = 'none';
    adminOnlyEls.forEach(el => el.style.display = 'none');
  }
}

function initUI() {
  // Navigation Tabs
  document.querySelectorAll('.nav-btn[data-tab]').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const targetTab = e.currentTarget.getAttribute('data-tab');
      switchTab(targetTab);
    });
  });

  // Auth Toggle Tabs: Sign In vs Create Profile
  const tabBtnLogin = document.getElementById('tabBtnLogin');
  const tabBtnRegister = document.getElementById('tabBtnRegister');
  const formAuth = document.getElementById('formAuth');
  const formRegister = document.getElementById('formRegister');

  tabBtnLogin?.addEventListener('click', () => {
    tabBtnLogin.classList.add('active');
    tabBtnRegister.classList.remove('active');
    formAuth.style.display = 'block';
    formRegister.style.display = 'none';
  });

  tabBtnRegister?.addEventListener('click', () => {
    tabBtnRegister.classList.add('active');
    tabBtnLogin.classList.remove('active');
    formAuth.style.display = 'none';
    formRegister.style.display = 'block';
  });

  // User Badge Logout Click
  document.getElementById('userBadge')?.addEventListener('click', () => {
    if (state.user.logged_in) {
      if (confirm(`Logged in as ${state.user.username}. Do you want to log out and lock the system?`)) {
        fetch('/api/logout', { method: 'POST' }).then(() => {
          state.user = { logged_in: false, username: '', full_name: '', role: 'guest' };
          updateAuthUI();
        });
      }
    } else {
      openModal('modalAuth');
    }
  });

  // Sign In Form Submit
  formAuth?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const u = document.getElementById('authUsername').value.trim();
    const p = document.getElementById('authPassword').value.trim();

    try {
      const res = await fetch('/api/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: u, password: p })
      });
      const data = await res.json();

      if (res.ok) {
        state.user = { logged_in: true, username: data.user.username, full_name: data.user.full_name, role: data.user.role };
        updateAuthUI();
        loadNetworkData();
      } else {
        alert('Authentication Failed: ' + data.error);
      }
    } catch (err) {
      alert('Authentication Error: ' + err.message);
    }
  });

  // Register Form Submit
  formRegister?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = document.getElementById('regFullName').value.trim();
    const u = document.getElementById('regUsername').value.trim();
    const p = document.getElementById('regPassword').value.trim();

    try {
      const res = await fetch('/api/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: u, password: p, full_name: name })
      });
      const data = await res.json();

      if (res.ok) {
        state.user = { logged_in: true, username: data.user.username, full_name: data.user.full_name, role: data.user.role };
        alert(`Welcome, ${data.user.full_name}! Your profile has been created.`);
        updateAuthUI();
        loadNetworkData();
      } else {
        alert('Registration Failed: ' + data.error);
      }
    } catch (err) {
      alert('Registration Error: ' + err.message);
    }
  });

  document.getElementById('btnShowMap')?.addEventListener('click', () => {
    document.getElementById('leafletMap').style.display = 'block';
    document.getElementById('d3Graph').style.display = 'none';
    document.getElementById('btnShowMap').classList.add('active');
    document.getElementById('btnShowD3').classList.remove('active');
  });

  document.getElementById('btnShowD3')?.addEventListener('click', () => {
    document.getElementById('leafletMap').style.display = 'none';
    document.getElementById('d3Graph').style.display = 'block';
    document.getElementById('btnShowD3').classList.add('active');
    document.getElementById('btnShowMap').classList.remove('active');
    renderD3Graph('d3Graph', state.stops, state.routes);
  });

  document.getElementById('btnSeed')?.addEventListener('click', async () => {
    if (confirm('Re-seed database with 100 Andhra Pradesh real bus stops and NH140 Pileru highway routes?')) {
      try {
        const res = await fetch('/api/seed', { method: 'POST' });
        const json = await res.json();
        alert(json.message);
        loadNetworkData();
      } catch (err) {
        alert('Seeding failed: ' + err.message);
      }
    }
  });

  document.getElementById('quickSearchForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const src = document.getElementById('quickSource').value;
    const dst = document.getElementById('quickDest').value;
    const mode = document.getElementById('quickMode').value;
    await executeRouteFinder(src, dst, [], mode, 'quickResultBox');
  });

  document.getElementById('finderForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const src = document.getElementById('finderSource').value;
    const dst = document.getElementById('finderDest').value;
    const mode = document.getElementById('finderTimeMode').value;
    await executeRouteFinder(src, dst, state.intermediates, mode, 'finderResultBox');
  });

  document.getElementById('btnAddIntermediate')?.addEventListener('click', () => {
    addWaypointSelect();
  });

  document.getElementById('matrixSearch')?.addEventListener('input', (e) => {
    renderMatrixTable('matrixContainer', state.matrix, state.stops, e.target.value);
  });

  document.getElementById('btnExportMatrixCSV')?.addEventListener('click', () => {
    window.location.href = '/api/export/csv';
  });

  document.getElementById('btnExportCSV')?.addEventListener('click', () => {
    window.location.href = '/api/export/csv';
  });

  document.getElementById('whatifForm')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const disableStop = document.getElementById('whatifDisableStop').value;
    const addSrc = document.getElementById('whatifAddSrc').value;
    const addTgt = document.getElementById('whatifAddTgt').value;
    const addDist = parseFloat(document.getElementById('whatifAddDist').value || 15.0);

    const payload = {
      disabled_stops: disableStop ? [disableStop] : [],
      added_routes: (addSrc && addTgt) ? [{ source_stop_id: addSrc, target_stop_id: addTgt, distance_km: addDist }] : []
    };

    try {
      const res = await fetch('/api/what-if', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      renderWhatifResults(data);
    } catch (err) {
      alert('What-If simulation failed: ' + err.message);
    }
  });

  document.getElementById('btnAddStopModal')?.addEventListener('click', () => openModal('modalAddStop'));
  document.getElementById('btnAddRouteModal')?.addEventListener('click', () => openModal('modalAddRoute'));
  document.getElementById('btnImportModal')?.addEventListener('click', () => openModal('modalImport'));

  document.querySelectorAll('.close-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const modal = e.target.closest('.modal-backdrop');
      if (modal && modal.id !== 'modalAuth') modal.classList.remove('active');
    });
  });

  document.getElementById('formAddStop')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      stop_id: document.getElementById('newStopId').value,
      name: document.getElementById('newStopName').value,
      lat: document.getElementById('newStopLat').value,
      lng: document.getElementById('newStopLng').value,
      zone: document.getElementById('newStopZone').value
    };
    const res = await fetch('/api/stops', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      closeModal('modalAddStop');
      loadNetworkData();
    } else {
      const err = await res.json();
      alert(err.error);
    }
  });

  document.getElementById('formAddRoute')?.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
      source_stop_id: document.getElementById('newRouteSrc').value,
      target_stop_id: document.getElementById('newRouteTgt').value,
      distance_km: document.getElementById('newRouteDist').value
    };
    const res = await fetch('/api/routes', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (res.ok) {
      closeModal('modalAddRoute');
      loadNetworkData();
    } else {
      const err = await res.json();
      alert(err.error);
    }
  });
}

function switchTab(tabId) {
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));

  const btn = document.querySelector(`.nav-btn[data-tab="${tabId}"]`);
  const content = document.getElementById(tabId);
  if (btn && content) {
    btn.classList.add('active');
    content.classList.add('active');
  }

  if (tabId === 'network' && leafletMap) {
    setTimeout(() => leafletMap.invalidateSize(), 200);
  }
}

async function loadNetworkData() {
  try {
    const res = await fetch('/api/matrix');
    const data = await res.json();

    state.stops = data.stops || [];
    state.matrix = data.matrix || [];
    state.execTimeMs = data.exec_time_ms || 0;
    state.timestamp = data.timestamp || new Date().toLocaleString();
    state.analytics = data.analytics || {};

    const routesRes = await fetch('/api/routes');
    state.routes = await routesRes.json();

    updateDashboardMetrics();
    populateSelectDropdowns();
    renderAllViews();
  } catch (err) {
    console.error('Failed to load network data:', err);
  }
}

function updateDashboardMetrics() {
  const a = state.analytics || {};
  
  document.getElementById('statusTimestamp').innerText = state.timestamp;
  document.getElementById('metricStops').innerText = a.total_stops || state.stops.length;
  
  const zones = new Set(state.stops.map(s => s.zone));
  document.getElementById('metricZones').innerText = `${zones.size} Regions`;

  document.getElementById('metricRoutes').innerText = a.total_routes || state.routes.length;
  document.getElementById('metricConnectivity').innerText = `${a.connectivity_pct || 0}%`;
  document.getElementById('metricReachable').innerText = `${a.reachable_pairs || 0} / ${a.total_possible_pairs || 0} pairs`;

  document.getElementById('metricDiameter').innerText = `${a.network_diameter || 0} km`;
  document.getElementById('metricAvgDist').innerText = `Avg: ${a.avg_shortest_dist || 0} km`;
  document.getElementById('metricExecTime').innerText = `${state.execTimeMs} ms`;

  const top5Container = document.getElementById('top5HubsList');
  if (top5Container && a.top_5_hubs) {
    top5Container.innerHTML = a.top_5_hubs.map((h, idx) => `
      <div style="background: rgba(255,255,255,0.03); padding: 0.6rem 0.8rem; border-radius: 6px; display: flex; justify-content: space-between; align-items: center;">
        <div>
          <strong style="color: var(--accent-cyan);">${idx + 1}. ${h.name}</strong>
          <span style="font-size: 0.78rem; color: var(--text-muted); display: block;">${h.stop_id} • ${h.zone}</span>
        </div>
        <span class="badge badge-info" style="font-size: 0.85rem;">${h.total_degree} connections</span>
      </div>
    `).join('');
  }
}

function populateSelectDropdowns() {
  const optionsHtml = state.stops.map(s => `<option value="${s.stop_id}">${s.stop_id} - ${s.name} (${s.zone})</option>`).join('');

  const selects = ['quickSource', 'quickDest', 'finderSource', 'finderDest', 'whatifDisableStop', 'whatifAddSrc', 'whatifAddTgt', 'newRouteSrc', 'newRouteTgt'];
  selects.forEach(id => {
    const el = document.getElementById(id);
    if (el) {
      const firstOpt = el.firstElementChild ? el.firstElementChild.outerHTML : '<option value="">Select Stop...</option>';
      el.innerHTML = firstOpt + optionsHtml;
    }
  });

  const madanapalle = state.stops.find(s => s.stop_id === 'BS001' || s.name.includes('Madanapalle'));
  const tirupati = state.stops.find(s => s.stop_id === 'BS007' || s.name.includes('Tirupati'));
  const chennai = state.stops.find(s => s.stop_id === 'BS016' || s.name.includes('Chennai'));

  if (madanapalle && tirupati) {
    document.getElementById('quickSource').value = madanapalle.stop_id;
    document.getElementById('quickDest').value = tirupati.stop_id;
  }
  if (madanapalle && chennai) {
    document.getElementById('finderSource').value = madanapalle.stop_id;
    document.getElementById('finderDest').value = chennai.stop_id;
  }
}

function renderAllViews() {
  if (!dashMap) {
    dashMap = initMap('dashMap');
  }
  renderMapNetwork(dashMap, state.stops, state.routes);

  if (!leafletMap) {
    leafletMap = initMap('leafletMap');
  }
  renderMapNetwork(leafletMap, state.stops, state.routes);

  renderMatrixTable('matrixContainer', state.matrix, state.stops);
  renderAnalyticsCharts(state.analytics);
  renderAnalyticsTables();
  renderCrudTables();
}

async function executeRouteFinder(src, dst, intermediates, mode, resultBoxId) {
  try {
    const res = await fetch('/api/route-finder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        source: src,
        destination: dst,
        intermediates: intermediates,
        time_mode: mode
      })
    });
    const data = await res.json();
    state.lastQueryResult = data;
    renderPathResults(data, resultBoxId);

    if (data.reachable && data.path.length > 0) {
      const pathIds = data.path.map(s => s.stop_id);
      renderMapNetwork(leafletMap, state.stops, state.routes, pathIds);
      renderMapNetwork(dashMap, state.stops, state.routes, pathIds);
    }
  } catch (err) {
    alert('Route lookup failed: ' + err.message);
  }
}

function renderPathResults(data, resultBoxId) {
  const container = document.getElementById(resultBoxId);
  container.style.display = 'block';

  if (!data.reachable) {
    container.innerHTML = `
      <div style="color: var(--accent-rose); font-weight: 600; padding: 0.5rem; background: rgba(244, 63, 94, 0.1); border-radius: 6px;">
        <i class="fa-solid fa-triangle-exclamation"></i> ⚠️ No Route Found: Destination is unreachable
      </div>
    `;
    return;
  }

  const pathNames = data.path.map(s => s.name).join(' ➔ ');
  const pathIds = data.path.map(s => s.stop_id).join(' → ');
  
  const physDist = data.physical_distance_km || data.total_cost;
  const timeLabel = data.time_mode === 'distance' ? 'Estimated Travel Time' : (data.time_mode === 'off_peak' ? 'Off-Peak Travel Time' : 'Peak Traffic Travel Time');
  const travelTimeVal = data.estimated_time_min || Math.round(physDist * 1.6);

  container.innerHTML = `
    <div style="background: rgba(16, 185, 129, 0.08); border: 1px solid rgba(16, 185, 129, 0.3); padding: 1.25rem; border-radius: 12px;">
      <h3 style="font-size: 1.2rem; color: var(--accent-emerald); font-weight: 700; margin-bottom: 0.5rem;">
        OPTIMAL ROUTE FOUND! 🎉
      </h3>
      <div style="font-size: 1.05rem; font-weight: 700; color: #ffffff; letter-spacing: 0.01em; margin-bottom: 0.35rem;">
        ${pathNames}
      </div>
      <div style="font-size: 0.85rem; color: var(--accent-cyan); margin-bottom: 0.75rem;">
        Stop IDs Sequence: <code>${pathIds}</code>
      </div>
      <div style="font-size: 0.95rem; color: var(--text-muted); margin-bottom: 1rem;">
        📍 Physical Road Distance: <strong style="color: #ffffff;">${physDist} km</strong> | 
        🚩 Hops: <strong style="color: #ffffff;">${data.hop_count}</strong> | 
        ⏱️ ${timeLabel}: <strong style="color: var(--accent-emerald);">${travelTimeVal} min</strong>
      </div>

      <!-- Algorithmic Decision Rationale Box -->
      <div style="margin-bottom: 1rem; background: rgba(59, 130, 246, 0.1); border: 1px solid rgba(59, 130, 246, 0.3); padding: 0.85rem; border-radius: 8px; font-size: 0.85rem; color: #93c5fd;">
        <strong style="color: var(--accent-cyan); display: flex; align-items: center; gap: 0.4rem; margin-bottom: 0.35rem; font-size: 0.9rem;">
          <i class="fa-solid fa-brain"></i> 🧠 WHY FLOYD-WARSHALL CHOSE THIS ROUTE:
        </strong>
        ${data.algorithm_rationale || 'Floyd-Warshall evaluated all global node pair combinations O(V³) and selected this minimum cost path.'}
      </div>

      <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
        <button class="btn btn-secondary btn-sm" id="btnCopyRoute">
          <i class="fa-solid fa-copy"></i> 📋 Copy Route
        </button>
        <button class="btn btn-primary btn-sm" id="btnViewOnMap">
          <i class="fa-solid fa-map-location-dot"></i> 🗺️ View on Map
        </button>
        <button class="btn btn-secondary btn-sm" id="btnExportRoute">
          <i class="fa-solid fa-download"></i> 📥 Export
        </button>
      </div>
    </div>
  `;

  document.getElementById('btnCopyRoute')?.addEventListener('click', () => {
    navigator.clipboard.writeText(`${pathNames} (${pathIds}) - Distance: ${physDist} km, Time: ${travelTimeVal} min`);
    alert('Route path copied to clipboard! 📋');
  });

  document.getElementById('btnViewOnMap')?.addEventListener('click', () => {
    switchTab('network');
  });

  document.getElementById('btnExportRoute')?.addEventListener('click', () => {
    const textData = `ANDHRA PRADESH RTC BUS ROUTE REPORT\nPath: ${pathNames}\nStop IDs: ${pathIds}\nPhysical Road Distance: ${physDist} km\nStops Count: ${data.hop_count}\n${timeLabel}: ${travelTimeVal} min\nAlgorithm Rationale: ${data.algorithm_rationale}\nTimestamp: ${new Date().toLocaleString()}`;
    const blob = new Blob([textData], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ap_route_${data.path[0].stop_id}_to_${data.path[data.path.length-1].stop_id}.txt`;
    a.click();
  });
}

function addWaypointSelect() {
  const container = document.getElementById('intermediateContainer');
  const index = state.intermediates.length;
  const selectId = `inter_${index}`;

  const optionsHtml = state.stops.map(s => `<option value="${s.stop_id}">${s.stop_id} - ${s.name}</option>`).join('');

  const div = document.createElement('div');
  div.className = 'inter-row';
  div.innerHTML = `
    <select class="form-control" id="${selectId}">
      <option value="">Select Waypoint Stop...</option>
      ${optionsHtml}
    </select>
    <button type="button" class="btn btn-danger" style="padding: 0.4rem 0.6rem;">&times;</button>
  `;

  div.querySelector('button').addEventListener('click', () => {
    div.remove();
    updateWaypointsState();
  });

  div.querySelector('select').addEventListener('change', () => {
    updateWaypointsState();
  });

  container.appendChild(div);
}

function updateWaypointsState() {
  const container = document.getElementById('intermediateContainer');
  const selects = container.querySelectorAll('select');
  state.intermediates = Array.from(selects).map(s => s.value).filter(Boolean);
}

function renderAnalyticsTables() {
  const a = state.analytics || {};

  const hubsBody = document.getElementById('tableHubsBody');
  if (hubsBody && a.top_hubs) {
    hubsBody.innerHTML = a.top_hubs.map(h => `
      <tr>
        <td><strong>${h.stop_id}</strong></td>
        <td>${h.name}</td>
        <td><span class="badge badge-info">${h.zone}</span></td>
        <td>${h.in_degree}</td>
        <td>${h.out_degree}</td>
        <td><strong style="color: var(--accent-cyan);">${h.total_degree}</strong></td>
      </tr>
    `).join('');
  }

  const shortContainer = document.getElementById('listShortestPaths');
  if (shortContainer && a.top_10_shortest) {
    shortContainer.innerHTML = a.top_10_shortest.slice(0, 3).map(p => `
      <div style="background: rgba(255,255,255,0.03); padding: 0.4rem 0.6rem; border-radius: 4px;">
        <strong>${p.source}</strong> ➔ <strong>${p.target}</strong>: <span style="color: var(--accent-emerald); font-weight: bold;">${p.distance} km</span>
      </div>
    `).join('');
  }

  const longContainer = document.getElementById('listLongestPaths');
  if (longContainer && a.top_10_longest) {
    longContainer.innerHTML = a.top_10_longest.slice(0, 3).map(p => `
      <div style="background: rgba(255,255,255,0.03); padding: 0.4rem 0.6rem; border-radius: 4px;">
        <strong>${p.source}</strong> ➔ <strong>${p.target}</strong>: <span style="color: var(--accent-rose); font-weight: bold;">${p.distance} km</span>
      </div>
    `).join('');
  }
}

function renderWhatifResults(data) {
  const box = document.getElementById('whatifResultBox');
  box.style.display = 'block';

  const d = data.deltas;
  const b = data.baseline;
  const s = data.simulated;

  box.innerHTML = `
    <h3 style="font-size: 1.1rem; margin-bottom: 1rem; color: var(--accent-cyan);">
      <i class="fa-solid fa-square-poll-vertical"></i> What-If Simulation Comparison
    </h3>
    <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem;">
      <div style="background: rgba(0,0,0,0.3); padding: 0.75rem; border-radius: 6px;">
        <span class="text-muted" style="font-size: 0.8rem;">Connectivity %</span>
        <div style="font-size: 1.2rem; font-weight: bold;">${b.connectivity_pct}% ➔ ${s.connectivity_pct}%</div>
        <div style="color: ${d.connectivity_pct >= 0 ? 'var(--accent-emerald)' : 'var(--accent-rose)'}; font-size: 0.85rem;">
          ${d.connectivity_pct >= 0 ? '+' : ''}${d.connectivity_pct}%
        </div>
      </div>
      <div style="background: rgba(0,0,0,0.3); padding: 0.75rem; border-radius: 6px;">
        <span class="text-muted" style="font-size: 0.8rem;">Network Diameter</span>
        <div style="font-size: 1.2rem; font-weight: bold;">${b.network_diameter} km ➔ ${s.network_diameter} km</div>
        <div style="color: ${d.network_diameter <= 0 ? 'var(--accent-emerald)' : 'var(--accent-rose)'}; font-size: 0.85rem;">
          ${d.network_diameter >= 0 ? '+' : ''}${d.network_diameter} km
        </div>
      </div>
      <div style="background: rgba(0,0,0,0.3); padding: 0.75rem; border-radius: 6px;">
        <span class="text-muted" style="font-size: 0.8rem;">Reachable Node Pairs</span>
        <div style="font-size: 1.2rem; font-weight: bold;">${b.reachable_pairs} ➔ ${s.reachable_pairs}</div>
        <div style="color: ${d.reachable_pairs >= 0 ? 'var(--accent-emerald)' : 'var(--accent-rose)'}; font-size: 0.85rem;">
          ${d.reachable_pairs >= 0 ? '+' : ''}${d.reachable_pairs} pairs
        </div>
      </div>
    </div>
  `;
}

function renderCrudTables() {
  const stopsBody = document.getElementById('tableStopsBody');
  if (stopsBody) {
    stopsBody.innerHTML = state.stops.map(s => `
      <tr>
        <td><strong>${s.stop_id}</strong></td>
        <td>${s.name}</td>
        <td>${s.lat}, ${s.lng}</td>
        <td><span class="badge badge-info">${s.zone}</span></td>
        <td>
          <button class="btn btn-danger btn-sm" onclick="deleteStop('${s.stop_id}')">
            <i class="fa-solid fa-trash"></i>
          </button>
        </td>
      </tr>
    `).join('');
  }

  const routesBody = document.getElementById('tableRoutesBody');
  if (routesBody) {
    routesBody.innerHTML = state.routes.map(r => `
      <tr>
        <td><strong>${r.source_stop_id}</strong></td>
        <td><strong>${r.target_stop_id}</strong></td>
        <td>${r.distance_km}</td>
        <td>${r.travel_time_min}</td>
        <td>${r.peak_travel_time_min}</td>
        <td>
          <button class="btn btn-danger btn-sm" onclick="deleteRoute(${r.id})">
            <i class="fa-solid fa-trash"></i>
          </button>
        </td>
      </tr>
    `).join('');
  }
}

async function deleteStop(stopId) {
  if (confirm(`Delete stop ${stopId} and all associated routes?`)) {
    const res = await fetch(`/api/stops/${stopId}`, { method: 'DELETE' });
    if (res.ok) loadNetworkData();
  }
}

async function deleteRoute(routeId) {
  if (confirm(`Delete route #${routeId}?`)) {
    const res = await fetch(`/api/routes/${routeId}`, { method: 'DELETE' });
    if (res.ok) loadNetworkData();
  }
}

function openModal(id) {
  document.getElementById(id)?.classList.add('active');
}

function closeModal(id) {
  document.getElementById(id)?.classList.remove('active');
}
