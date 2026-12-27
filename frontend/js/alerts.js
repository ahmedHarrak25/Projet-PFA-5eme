async function loadAlerts() {
  const status = document.getElementById('status-filter').value;
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  const alerts = await apiFetch(`/alerts${qs}`);
  const tbody = document.getElementById('alerts-tbody');
  tbody.innerHTML = alerts.map(a => `
    <tr>
      <td>${a.id}</td>
      <td>${esc(a.status)}</td>
      <td>${esc(a.severity)}</td>
      <td>${a.rule_id ?? '-'}</td>
      <td>${a.device_id}</td>
      <td class="small">${esc(a.message || '')}</td>
      <td>${fmtDate(a.created_at)}</td>
      <td class="d-flex gap-1 flex-wrap">
        <button class="btn btn-sm btn-outline-secondary" data-inspect="${a.id}">Voir</button>
        <button class="btn btn-sm btn-outline-primary" data-ack="${a.id}" ${a.acknowledged_at ? 'disabled':''}>Ack</button>
        <button class="btn btn-sm btn-outline-success" data-resolve="${a.id}" ${a.status==='resolved' ? 'disabled':''}>Résoudre</button>
      </td>
    </tr>`).join('') || '<tr><td colspan="8" class="text-muted">Aucune alerte.</td></tr>';

  tbody.querySelectorAll('[data-inspect]').forEach(btn => btn.addEventListener('click', async () => {
    const a = await apiFetch(`/alerts/${btn.dataset.inspect}`);
    document.getElementById('alert-detail').textContent = JSON.stringify(a, null, 2);
  }));
  tbody.querySelectorAll('[data-ack]').forEach(btn => btn.addEventListener('click', async () => {
    await apiFetch(`/alerts/${btn.dataset.ack}/acknowledge`, {method:'PATCH'});
    loadAlerts();
  }));
  tbody.querySelectorAll('[data-resolve]').forEach(btn => btn.addEventListener('click', async () => {
    await apiFetch(`/alerts/${btn.dataset.resolve}/resolve`, {method:'PATCH'});
    loadAlerts();
  }));
}

document.getElementById('refresh-btn').addEventListener('click', loadAlerts);
document.getElementById('status-filter').addEventListener('change', loadAlerts);
loadHealthBadge();
loadAlerts().catch(e => showAlert('msg', e.message));
