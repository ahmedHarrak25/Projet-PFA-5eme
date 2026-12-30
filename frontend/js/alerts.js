const SEVERITY_MEANING = { info: 'information', warning: 'avertissement', critical: 'critique' };

function severityChip(value) {
  const s = String(value || 'info').toLowerCase();
  const meaning = SEVERITY_MEANING[s] || s;
  return `<span class="severity-chip severity--${esc(s)}" aria-label="Sévérité : ${esc(s)} (${esc(meaning)})" title="Sévérité : ${esc(meaning)}">${esc(s)}</span>`;
}

function statusChip(alert) {
  if (alert.status === 'resolved') return '<span class="status-chip status--resolved" aria-label="Statut : résolue">Résolue</span>';
  return alert.acknowledged_at
    ? '<span class="status-chip status--ack" aria-label="Statut : acquittée">Acquittée</span>'
    : '<span class="status-chip status--active" aria-label="Statut : active">Active</span>';
}

async function loadAlerts() {
  const tbody = document.getElementById('alerts-tbody');
  tbody.innerHTML = loadingRow(8);
  try {
    const status = document.getElementById('status-filter').value;
    const qs = status ? `?status=${encodeURIComponent(status)}` : '';
    const alerts = await apiFetch(`/alerts${qs}`);
    document.getElementById('alerts-count').textContent = `${alerts.length} alerte(s)`;
    tbody.innerHTML = alerts.map(a => `
      <tr>
        <td class="mono">${a.id}</td>
        <td>${statusChip(a)}</td>
        <td>${severityChip(a.severity)}</td>
        <td class="mono">${a.rule_id ?? '-'}</td>
        <td class="mono">#${a.device_id}</td>
        <td class="small">${esc(a.message || '')}</td>
        <td class="small-muted tabular">${fmtDate(a.created_at)}</td>
        <td>
          <div class="btn-group btn-group-sm flex-wrap">
            <button class="btn btn-outline-secondary" data-inspect="${a.id}" aria-label="Voir : alerte ${a.id}">Voir</button>
            <button class="btn btn-outline-primary" data-ack="${a.id}" ${a.acknowledged_at ? 'disabled':''} aria-label="Ack : alerte ${a.id}">Ack</button>
            <button class="btn btn-outline-success" data-resolve="${a.id}" ${a.status==='resolved' ? 'disabled':''} aria-label="Résoudre : alerte ${a.id}">Résoudre</button>
          </div>
        </td>
      </tr>`).join('') || `<tr><td colspan="8">${emptyStateHtml('Aucune alerte', 'Aucun événement ne correspond à ce filtre.')}</td></tr>`;

    tbody.querySelectorAll('[data-inspect]').forEach(btn => btn.addEventListener('click', async () => {
      try {
        const a = await apiFetch(`/alerts/${btn.dataset.inspect}`);
        document.getElementById('alert-detail').textContent = JSON.stringify(a, null, 2);
        announce(`Détail de l'alerte ${btn.dataset.inspect} affiché.`);
      } catch (e) { showAlert('msg', e.message); }
    }));
    tbody.querySelectorAll('[data-ack]').forEach(btn => btn.addEventListener('click', async () => {
      try {
        await apiFetch(`/alerts/${btn.dataset.ack}/acknowledge`, {method:'PATCH'});
        announce(`Alerte ${btn.dataset.ack} acquittée.`);
        loadAlerts();
      } catch (e) { showAlert('msg', e.message); }
    }));
    tbody.querySelectorAll('[data-resolve]').forEach(btn => btn.addEventListener('click', async () => {
      try {
        await apiFetch(`/alerts/${btn.dataset.resolve}/resolve`, {method:'PATCH'});
        announce(`Alerte ${btn.dataset.resolve} résolue.`);
        loadAlerts();
      } catch (e) { showAlert('msg', e.message); }
    }));
  } catch (e) {
    showAlert('msg', e.message);
    tbody.innerHTML = `<tr><td colspan="8">${emptyStateHtml('Chargement impossible', e.message)}</td></tr>`;
  }
}

document.getElementById('refresh-btn').addEventListener('click', loadAlerts);
document.getElementById('status-filter').addEventListener('change', loadAlerts);
loadHealthBadge();
loadAlerts().catch(e => showAlert('msg', e.message));
