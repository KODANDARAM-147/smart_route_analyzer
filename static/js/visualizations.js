// Visualization Module: Leaflet Map, D3 Force Graph, Chart.js, Matrix Table

let leafletMap = null;
let dashMap = null;
let d3Sim = null;
let chartHubsInstance = null;
let chartDistInstance = null;

// Initialize Leaflet Map (Centered on Andhra Pradesh & Southern Interstate Transit Grid)
function initMap(containerId, center = [14.2500, 79.5000], zoom = 8) {
  const map = L.map(containerId).setView(center, zoom);
  
  L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
    maxZoom: 19
  }).addTo(map);

  return map;
}

// Render Leaflet Stops & Routes with Path Highlighting
function renderMapNetwork(map, stops, routes, highlightPathIds = []) {
  if (!map) return;

  map.eachLayer((layer) => {
    if (layer instanceof L.Marker || layer instanceof L.Polyline || layer instanceof L.CircleMarker) {
      map.removeLayer(layer);
    }
  });

  const stopMap = {};
  stops.forEach(s => { stopMap[s.stop_id] = s; });

  const pathSet = new Set(highlightPathIds);

  // Draw direct routes
  routes.forEach(r => {
    const src = stopMap[r.source_stop_id];
    const tgt = stopMap[r.target_stop_id];
    if (src && tgt) {
      L.polyline([[src.lat, src.lng], [tgt.lat, tgt.lng]], {
        color: 'rgba(255, 255, 255, 0.12)',
        weight: 1.5,
        opacity: 0.5
      }).addTo(map);
    }
  });

  // Draw highlighted shortest path polylines if present
  if (highlightPathIds.length > 1) {
    const latlngs = [];
    highlightPathIds.forEach(id => {
      if (stopMap[id]) {
        latlngs.push([stopMap[id].lat, stopMap[id].lng]);
      }
    });

    L.polyline(latlngs, {
      color: '#06b6d4',
      weight: 6,
      opacity: 0.95,
      lineCap: 'round'
    }).addTo(map);
  }

  // Draw stop markers
  const markersGroup = [];
  stops.forEach(s => {
    const isPathNode = pathSet.has(s.stop_id);
    const color = isPathNode ? '#06b6d4' : (s.name.includes('Madanapalle') || s.name.includes('Tirupati') || s.name.includes('Chennai') ? '#10b981' : '#3b82f6');
    const radius = isPathNode ? 8 : 5;

    const marker = L.circleMarker([s.lat, s.lng], {
      radius: radius,
      fillColor: color,
      color: isPathNode ? '#ffffff' : '#1e293b',
      weight: isPathNode ? 2 : 1,
      fillOpacity: isPathNode ? 1 : 0.85
    }).addTo(map);

    marker.bindPopup(`
      <div style="font-family: Inter, sans-serif; color: #1e293b; padding: 4px;">
        <strong style="color: #0284c7;">${s.stop_id} - ${s.name}</strong><br>
        <span style="font-size: 0.8rem; color: #334155;">Zone: ${s.zone}</span><br>
        <span style="font-size: 0.75rem; color: #64748b;">Coords: ${s.lat}, ${s.lng}</span>
      </div>
    `);

    markersGroup.push(marker);
  });

  if (markersGroup.length > 0 && !highlightPathIds.length) {
    const group = L.featureGroup(markersGroup);
    map.fitBounds(group.getBounds().pad(0.05));
  } else if (highlightPathIds.length > 0) {
    const pathMarkers = markersGroup.filter((m, idx) => pathSet.has(stops[idx].stop_id));
    if (pathMarkers.length > 0) {
      const group = L.featureGroup(pathMarkers);
      map.fitBounds(group.getBounds().pad(0.15));
    }
  }
}

// Render D3 Force-Directed Graph
function renderD3Graph(containerId, stops, routes, highlightPathIds = []) {
  const container = document.getElementById(containerId);
  container.innerHTML = '';
  const width = container.clientWidth || 800;
  const height = container.clientHeight || 600;

  const svg = d3.select(`#${containerId}`)
    .append('svg')
    .attr('width', width)
    .attr('height', height)
    .call(d3.zoom().on('zoom', (event) => {
      g.attr('transform', event.transform);
    }));

  const g = svg.append('g');

  const nodes = stops.map(s => ({ id: s.stop_id, name: s.name, zone: s.zone }));
  const links = routes.map(r => ({ source: r.source_stop_id, target: r.target_stop_id, dist: r.distance_km }));

  const pathSet = new Set(highlightPathIds);

  const simulation = d3.forceSimulation(nodes)
    .force('link', d3.forceLink(links).id(d => d.id).distance(45))
    .force('charge', d3.forceManyBody().strength(-70))
    .force('center', d3.forceCenter(width / 2, height / 2));

  const link = g.append('g')
    .attr('stroke', '#334155')
    .attr('stroke-opacity', 0.5)
    .selectAll('line')
    .data(links)
    .join('line')
    .attr('stroke-width', 1.2);

  const node = g.append('g')
    .selectAll('circle')
    .data(nodes)
    .join('circle')
    .attr('r', d => pathSet.has(d.id) ? 8 : 5)
    .attr('fill', d => pathSet.has(d.id) ? '#06b6d4' : '#3b82f6')
    .attr('stroke', d => pathSet.has(d.id) ? '#ffffff' : '#0f172a')
    .attr('stroke-width', 1.5)
    .call(d3.drag()
      .on('start', dragstarted)
      .on('drag', dragged)
      .on('end', dragended));

  node.append('title').text(d => `${d.id}: ${d.name} (${d.zone})`);

  simulation.on('tick', () => {
    link
      .attr('x1', d => d.source.x)
      .attr('y1', d => d.source.y)
      .attr('x2', d => d.target.x)
      .attr('y2', d => d.target.y);

    node
      .attr('cx', d => d.x)
      .attr('cy', d => d.y);
  });

  function dragstarted(event) {
    if (!event.active) simulation.alphaTarget(0.3).restart();
    event.subject.fx = event.subject.x;
    event.subject.fy = event.subject.y;
  }

  function dragged(event) {
    event.subject.fx = event.x;
    event.subject.fy = event.y;
  }

  function dragended(event) {
    if (!event.active) simulation.alphaTarget(0);
    event.subject.fx = null;
    event.subject.fy = null;
  }
}

// Render Interactive 100x100 Matrix Heatmap Table
function renderMatrixTable(containerId, matrix, stops, filterText = '') {
  const container = document.getElementById(containerId);
  if (!matrix || !matrix.length) {
    container.innerHTML = '<div style="padding: 2rem; text-align: center; color: var(--text-muted);">Matrix empty</div>';
    return;
  }

  const query = filterText ? filterText.toLowerCase().trim() : '';

  let indices = stops.map((_, idx) => idx);

  if (query) {
    indices = [];
    stops.forEach((s, idx) => {
      if (s.stop_id.toLowerCase().includes(query) || s.name.toLowerCase().includes(query) || s.zone.toLowerCase().includes(query)) {
        indices.push(idx);
      }
    });
  }

  const displayLimit = 100;
  const activeIndices = indices.slice(0, displayLimit);

  let html = '<table class="matrix-table"><thead><tr><th class="first-col">SRC \\ TGT</th>';
  activeIndices.forEach(idx => {
    const s = stops[idx];
    html += `<th title="${s.name}">${s.stop_id}</th>`;
  });
  html += '</tr></thead><tbody>';

  activeIndices.forEach(rIdx => {
    const rStop = stops[rIdx];
    html += `<tr><td class="row-header" title="${rStop.name}">${rStop.stop_id}</td>`;
    
    activeIndices.forEach(cIdx => {
      const val = matrix[rIdx][cIdx];
      let cellClass = 'cell-inf';
      let displayVal = '∞';

      if (rIdx === cIdx) {
        cellClass = 'cell-zero';
        displayVal = '0';
      } else if (val !== null && val !== undefined) {
        displayVal = val;
        if (val < 15.0) cellClass = 'cell-short';
        else if (val < 50.0) cellClass = 'cell-med';
        else if (val < 150.0) cellClass = 'cell-long';
        else cellClass = 'cell-vlong';
      }

      html += `<td class="${cellClass}" title="${rStop.name} ➔ ${stops[cIdx].name}: ${displayVal} km">${displayVal}</td>`;
    });
    html += '</tr>';
  });

  html += '</tbody></table>';
  container.innerHTML = html;
}

// Render Chart.js Analytics
function renderAnalyticsCharts(analytics) {
  const hubsCtx = document.getElementById('chartHubs');
  if (hubsCtx && analytics.top_hubs) {
    if (chartHubsInstance) chartHubsInstance.destroy();
    const labels = analytics.top_hubs.map(h => h.stop_id);
    const data = analytics.top_hubs.map(h => h.total_degree);

    chartHubsInstance = new Chart(hubsCtx, {
      type: 'bar',
      data: {
        labels: labels,
        datasets: [{
          label: 'Total Degree (In + Out Connections)',
          data: data,
          backgroundColor: '#3b82f6',
          borderRadius: 6
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: '#9ca3af' } }
        },
        scales: {
          x: { ticks: { color: '#9ca3af' }, grid: { color: 'rgba(255,255,255,0.05)' } },
          y: { ticks: { color: '#9ca3af' }, grid: { color: 'rgba(255,255,255,0.05)' } }
        }
      }
    });
  }

  const distCtx = document.getElementById('chartDist');
  if (distCtx && analytics.reachable_pairs !== undefined) {
    if (chartDistInstance) chartDistInstance.destroy();

    chartDistInstance = new Chart(distCtx, {
      type: 'doughnut',
      data: {
        labels: ['Reachable Node Pairs', 'Unreachable Node Pairs'],
        datasets: [{
          data: [analytics.reachable_pairs, analytics.total_possible_pairs - analytics.reachable_pairs],
          backgroundColor: ['#10b981', '#f43f5e']
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { labels: { color: '#9ca3af' } }
        }
      }
    });
  }
}
