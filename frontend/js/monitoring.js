let chart = null;
let devicesCache = [];
let selectedSeries = []; // [{device_id, metric, label, unitHint}]

const COLORS = ['#0d6efd', '#dc3545', '#198754', '#fd7e14', '#6f42c1', '#20c997', '#0dcaf0', '#6610f2'];

function deviceLabel(id) {
  const d = devicesCache.find(x => x.id === id);
  return d ? `#${id} ${d.name}` : `#${id}`;
}

function seriesKey(s) { return `${s.device_id}::${s.metric}`; }

async function loadDevices() {
  devicesCache = await apiFetch('/devices');
  const sel = document.getElementById('deviceSelect');
  const prev = sel.value;
  sel.innerHTML = devicesCache.map(d => `<option value="${d.id}">#${d.id} - ${esc(d.name)} (${esc(d.protocol)})</option>`).join('');
  if (prev && devicesCache.some(d => String(d.id) === prev)) sel.value = prev;
  await loadMetricsForSelectedDevice();
}

async function loadMetricsForSelectedDevice() {
  const deviceId = document.getElementById('deviceSelect').value;
  const metricSel = document.getElementById('metricSelect');
  metricSel.innerHTML = '<option value="">(chargement...)</option>';
  if (!deviceId) { metricSel.innerHTML = '<option value="">-</option>'; return; }
  try {
    const data = await apiFetch(`/devices/${deviceId}/metrics`);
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
    root.innerHTML = '<span class="small-muted">Aucune série. Ajoutez-en une.</span>';
    return;
  }
  root.innerHTML = selectedSeries.map((s, i) => `
    <button type="button" class="btn btn-sm btn-outline-secondary" data-remove-series="${i}" title="Retirer">
      <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${COLORS[i % COLORS.length]};margin-right:6px"></span>
      ${esc(s.label)}
    </button>`).join('');
  root.querySelectorAll('[data-remove-series]').forEach(btn => btn.addEventListener('click', () => {
    selectedSeries.splice(Number(btn.dataset.removeSeries), 1);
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
      document.getElementById('tbody').innerHTML = '<tr><td colspan="3" class="text-center p-3 text-muted">Aucune série.</td></tr>';
      document.getElementById('chart-empty').textContent = 'Ajoutez au moins une série.';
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
      <tr><td>${fmtDate(r.t)}</td><td>${esc(r.label)}</td><td>${esc(r.v)} ${esc(r.unit||'')}</td></tr>`).join('')
      || '<tr><td colspan="3" class="text-center p-3 text-muted">Aucune donnée.</td></tr>';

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

    const scales = { x: { type: 'time', time: { tooltipFormat: 'yyyy-MM-dd HH:mm:ss' } } };
    Object.entries(unitAxes).forEach(([unit, axisId], idx) => {
      scales[axisId] = {
        type: 'linear',
        position: idx % 2 === 0 ? 'left' : 'right',
        title: { display: true, text: unit },
        grid: { drawOnChartArea: idx === 0 },
      };
    });
    if (!Object.keys(unitAxes).length) {
      scales.y = { beginAtZero: false };
    }

    const config = {
      type: ct.type,
      data: { datasets },
      options: {
        responsive: true,
        animation: false,
        parsing: false,
        scales,
        plugins: { legend: { display: true } }
      }
    };
    if (chart) chart.destroy();
    chart = new Chart(document.getElementById('chart'), config);
    const nPoints = series.reduce((a,s)=>a + (s.points||[]).length, 0);
    document.getElementById('chart-empty').textContent = nPoints ? `${series.length} série(s), ${nPoints} point(s).` : 'Aucune donnée pour les séries sélectionnées.';
    document.getElementById('chart-meta').textContent = `(${document.getElementById('chartType').value})`;
  } catch (e) {
    showAlert('msg', e.message);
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
