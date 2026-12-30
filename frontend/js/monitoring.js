let chart = null;
let devicesCache = [];
let selectedSeries = []; // [{device_id, metric, label, unitHint}]

const COLORS = ['#0e7490', '#c43737', '#126f4c', '#a8520d', '#7048a8', '#0f766e', '#2563a6', '#b83a7a'];

function deviceLabel(id) {
  const d = devicesCache.find(x => x.id === id);
  return d ? `#${id} ${d.name}` : `#${id}`;
}

function seriesKey(s) { return `${s.device_id}::${s.metric}`; }

async function loadDevices() {
  devicesCache = await apiFetch('/auth/devices');
  const sel = document.getElementById('deviceSelect');
  const prev = sel.value;
  sel.innerHTML = devicesCache.map(d => `<option value="${d.id}">#${d.id} - ${esc(d.name)}</option>`).join('');
  if (prev && devicesCache.some(d => String(d.id) === prev)) sel.value = prev;
  await loadMetricsForSelectedDevice();
}

async function loadMetricsForSelectedDevice() {
  const deviceId = document.getElementById('deviceSelect').value;
  const metricSel = document.getElementById('metricSelect');
  metricSel.innerHTML = '<option value="">(chargement...)</option>';
  if (!deviceId) { metricSel.innerHTML = '<option value="">-</option>'; return; }
  try {
    const data = await apiFetch(`/auth/devices/${deviceId}/metrics`);
    const metrics = data.metrics || [];
    if (!metrics.length) {
      metricSel.innerHTML = '<option value="">(aucune métrique connue)</option>';
      return;
    }
    metricSel.innerHTML = metrics.map(m => `<option value="${esc(m.metric)}">${esc(m.metric)}${m.unit ? ` (${esc(m.unit)})` : ''}</option>`).join('');
  } catch (e) {
    metricSel.innerHTML = '<option value="">(erreur)</option>';
  }
}

function renderSeriesChips() {
  const root = document.getElementById('series-chips');
  if (!selectedSeries.length) {
    root.innerHTML = '<span class="small-muted">Aucune série sélectionnée. Choisissez un appareil et une métrique, puis cliquez sur « Ajouter série ».</span>';
    return;
  }
  root.innerHTML = selectedSeries.map((s, i) => `
    <button type="button" class="series-chip" data-remove-series="${i}" aria-label="Retirer la série ${esc(s.label)}">
      <span class="series-dot" style="background:${COLORS[i % COLORS.length]}" aria-hidden="true"></span>
      ${esc(s.label)}
      <span aria-hidden="true">&times;</span>
    </button>`).join('');
  root.querySelectorAll('[data-remove-series]').forEach(btn => btn.addEventListener('click', () => {
    const removed = selectedSeries.splice(Number(btn.dataset.removeSeries), 1)[0];
    announce(`Série retirée : ${removed.label}.`);
    renderSeriesChips();
    loadSeriesData();
  }));
}

function periodFilter() {
  const minutes = Number(document.getElementById('rangeFilter').value);
  if (minutes) return { start: new Date(Date.now() - minutes * 60000).toISOString(), end: null };
  const s = document.getElementById('startFilter').value;
  const e = document.getElementById('endFilter').value;
  return { start: s ? new Date(s).toISOString() : null, end: e ? new Date(e).toISOString() : null };
}

function chartTypeValue() {
  const v = document.getElementById('chartType').value;
  if (v === 'area') return { type: 'line', fill: true };
  if (v === 'scatter') return { type: 'scatter', fill: false };
  return { type: v, fill: false };
}

async function loadSeriesData() {
  try {
    if (!selectedSeries.length) {
      document.getElementById('tbody').innerHTML = `<tr><td colspan="3">${emptyStateHtml('Aucune série', 'Ajoutez une série pour afficher les mesures.')}</td></tr>`;
      document.getElementById('chart-empty').textContent = 'Ajoutez au moins une série.';
      document.getElementById('chart-data-body').innerHTML = '';
      document.getElementById('chart-meta').textContent = '';
      if (chart) { chart.destroy(); chart = null; }
      return;
    }
    const { start, end } = periodFilter();
    if (start && end && new Date(start) > new Date(end)) {
      showAlert('msg', 'La date de début doit être avant la date de fin.');
      return;
    }
    const limit = Number(document.getElementById('limitSelect').value || 100);
    const body = { series: selectedSeries.map(s => ({ device_id: s.device_id, metric: s.metric, label: s.label })), limit_per_series: limit };
    if (start) body.start = start;
    if (end) body.end = end;

    const res = await apiFetch('/measurements/series', { method: 'POST', body: JSON.stringify(body) });
    const series = res.series || [];

    // table: flatten last points
    const rows = [];
    series.forEach(s => {
      (s.points || []).slice(-20).forEach(p => rows.push({ t: p.t, label: s.label, v: p.v, unit: p.unit || s.unit || '' }));
    });
    rows.sort((a,b) => new Date(b.t) - new Date(a.t));
    document.getElementById('tbody').innerHTML = rows.slice(0, 100).map(r => `
      <tr><td class="small-muted tabular">${fmtDate(r.t)}</td><td class="mono">${esc(r.label)}</td><td class="cell-num">${esc(r.v)} <span class="small-muted">${esc(r.unit||'')}</span></td></tr>`).join('')
      || `<tr><td colspan="3">${emptyStateHtml('Aucune donnée', 'Aucune mesure sur la période sélectionnée.')}</td></tr>`;

    // chart
    const ct = chartTypeValue();
    const unitAxes = {};
    let axisCount = 0;
    const datasets = series.map((s, i) => {
      const unit = s.unit || (s.points && s.points.find(p => p.unit)?.unit) || '';
      let yAxisID = 'y';
      if (unit) {
        if (!unitAxes[unit]) {
          const id = axisCount === 0 ? 'y' : `y_${axisCount}`;
          unitAxes[unit] = id;
          axisCount += 1;
        }
        yAxisID = unitAxes[unit];
      }
      const color = COLORS[i % COLORS.length];
      // parsing:false => Chart.js attend des nombres : on convertit la date en millisecondes
      const points = (s.points || []).map(p => ({ x: new Date(p.t).getTime(), y: p.v }));
      return {
        label: s.label + (unit ? ` (${unit})` : ''),
        data: points,
        borderColor: color,
        backgroundColor: ct.fill ? color + '33' : color,
        fill: ct.fill,
        tension: 0.2,
        showLine: ct.type !== 'scatter',
        pointRadius: ct.type === 'scatter' ? 3 : 2,
        yAxisID,
      };
    });

    const scales = {
      x: {
        type: 'time',
        time: { tooltipFormat: 'yyyy-MM-dd HH:mm:ss' },
        grid: { color: '#edf1f4' },
        ticks: { color: '#526572', font: { family: 'IBM Plex Mono', size: 10 } }
      }
    };
    Object.entries(unitAxes).forEach(([unit, axisId], idx) => {
      scales[axisId] = {
        type: 'linear',
        position: idx % 2 === 0 ? 'left' : 'right',
        title: { display: true, text: unit, color: '#526572', font: { family: 'Inter', size: 11 } },
        grid: { drawOnChartArea: idx === 0, color: '#edf1f4' },
        ticks: { color: '#526572', font: { family: 'IBM Plex Mono', size: 10 } }
      };
    });
    if (!Object.keys(unitAxes).length) {
      scales.y = { beginAtZero: false, grid: { color: '#edf1f4' }, ticks: { color: '#526572', font: { family: 'IBM Plex Mono', size: 10 } } };
    }

    const config = {
      type: ct.type,
      data: { datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        parsing: false,
        interaction: { mode: 'nearest', intersect: false },
        scales,
        plugins: {
          legend: {
            display: true,
            position: 'bottom',
            labels: { usePointStyle: true, boxWidth: 8, color: '#4b5e6c', font: { family: 'Inter', size: 11 } }
          }
        }
      }
    };
    if (chart) chart.destroy();
    chart = new Chart(document.getElementById('chart'), config);
    const nPoints = series.reduce((a,s)=>a + (s.points||[]).length, 0);
    const summary = series.map(s => {
      const vals = (s.points || []).map(p => p.v).filter(v => Number.isFinite(Number(v)));
      const range = vals.length ? `, min ${Math.min(...vals)}, max ${Math.max(...vals)}` : '';
      return `${s.label}${s.unit ? ` (${s.unit})` : ''} : ${vals.length} point(s)${range}`;
    }).join(' · ');
    document.getElementById('chart-empty').textContent = nPoints
      ? `${series.length} série(s), ${nPoints} point(s). ${summary}.`
      : 'Aucune donnée pour les séries sélectionnées.';
    document.getElementById('chart-data-body').innerHTML = rows.slice(0, 100).map(r =>
      `<tr><td>${fmtDate(r.t)}</td><td>${esc(r.label)}</td><td>${esc(r.v)}</td><td>${esc(r.unit || '')}</td></tr>`
    ).join('') || '<tr><td colspan="4">Aucune donnée sur la période sélectionnée.</td></tr>';
    document.getElementById('chart-meta').textContent = `(${document.getElementById('chartType').value})`;
  } catch (e) {
    showAlert('msg', e.message);
    document.getElementById('chart-empty').textContent = 'Erreur de chargement des séries.';
    document.getElementById('chart-data-body').innerHTML = '';
    document.getElementById('tbody').innerHTML = `<tr><td colspan="3">${emptyStateHtml('Données indisponibles', e.message)}</td></tr>`;
  }
}

function addCurrentSeries() {
  const deviceId = Number(document.getElementById('deviceSelect').value);
  const metric = (document.getElementById('metricManual').value || '').trim() || document.getElementById('metricSelect').value;
  if (!deviceId || !metric) { showAlert('msg', 'Choisir un appareil et une métrique.'); return; }
  const label = `${deviceLabel(deviceId)} / ${metric}`;
  const s = { device_id: deviceId, metric, label };
  if (selectedSeries.some(x => seriesKey(x) === seriesKey(s))) {
    showAlert('msg', 'Série déjà sélectionnée.');
    return;
  }
  selectedSeries.push(s);
  announce(`Série ajoutée : ${label}.`);
  renderSeriesChips();
  loadSeriesData();
}

document.getElementById('add-series-btn').addEventListener('click', addCurrentSeries);
document.getElementById('deviceSelect').addEventListener('change', loadMetricsForSelectedDevice);
document.getElementById('refresh-btn').addEventListener('click', async () => { await loadDevices(); await loadSeriesData(); loadHealthBadge(); });
document.getElementById('chartType').addEventListener('change', loadSeriesData);
document.getElementById('apply-btn')?.addEventListener('click', loadSeriesData);
document.getElementById('reset-btn').addEventListener('click', () => {
  ['startFilter','endFilter'].forEach(id => document.getElementById(id).value = '');
  document.getElementById('rangeFilter').value = '';
  loadSeriesData();
});
document.getElementById('clear-series-btn').addEventListener('click', () => { selectedSeries = []; renderSeriesChips(); loadSeriesData(); });
document.getElementById('rangeFilter').addEventListener('change', () => { document.getElementById('startFilter').value=''; document.getElementById('endFilter').value=''; });
['startFilter','endFilter'].forEach(id => document.getElementById(id).addEventListener('change', () => { document.getElementById('rangeFilter').value=''; }));

(async () => {
  loadHealthBadge();
  await loadDevices();
  // default: preselect first device+metric as convenience
  const dev = devicesCache[0];
  if (dev) {
    document.getElementById('deviceSelect').value = String(dev.id);
    await loadMetricsForSelectedDevice();
    const metric = document.getElementById('metricSelect').value;
    if (metric) {
      selectedSeries.push({ device_id: dev.id, metric, label: `${deviceLabel(dev.id)} / ${metric}` });
    }
  }
  renderSeriesChips();
  await loadSeriesData();
})();

setupAutoRefresh(() => { loadSeriesData(); loadHealthBadge(); });
