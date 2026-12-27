async function loadRules() {
  const rules = await apiFetch('/alert-rules');
  const tbody = document.getElementById('rules-tbody');
  tbody.innerHTML = rules.map(r => {
    const conds = (r.conditions || []).map(c => `${c.device_id}:${esc(c.metric)} ${esc(c.operator)} ${c.threshold}`).join('<br>');
    return `<tr>
      <td>${r.id}</td>
      <td>${esc(r.condition_mode || 'all')}</td>
      <td>${esc(r.severity)}</td>
      <td>${r.is_active ? 'oui' : 'non'}</td>
      <td class="small">${conds || '-'}</td>
      <td class="d-flex gap-1 flex-wrap">
        <button class="btn btn-sm btn-outline-primary" data-edit="${r.id}">Edit</button>
        <button class="btn btn-sm btn-outline-warning" data-toggle="${r.id}" data-active="${r.is_active ? '1':'0'}">${r.is_active ? 'Désactiver':'Activer'}</button>
        <button class="btn btn-sm btn-outline-danger" data-del="${r.id}">Suppr</button>
      </td>
    </tr>`;
  }).join('') || '<tr><td colspan="6" class="text-muted">Aucune règle.</td></tr>';

  tbody.querySelectorAll('[data-edit]').forEach(btn => btn.addEventListener('click', () => {
    const r = rules.find(x => x.id === Number(btn.dataset.edit));
    if (!r) return;
    document.getElementById('rule_id').value = r.id;
    document.getElementById('condition_mode').value = r.condition_mode || 'all';
    document.getElementById('severity').value = r.severity || 'warning';
    document.getElementById('max_age_seconds').value = r.max_age_seconds || '';
    document.getElementById('is_active').value = String(!!r.is_active);
    document.getElementById('conditions_text').value = (r.conditions || []).map(c => `${c.device_id},${c.metric},${c.operator},${c.threshold}`).join('\n');
  }));
  tbody.querySelectorAll('[data-toggle]').forEach(btn => btn.addEventListener('click', async () => {
    const id = btn.dataset.toggle; const active = btn.dataset.active === '1';
    await apiFetch(`/alert-rules/${id}`, {method:'PUT', body: JSON.stringify({is_active: !active})});
    loadRules();
  }));
  tbody.querySelectorAll('[data-del]').forEach(btn => btn.addEventListener('click', async () => {
    if (!confirm('Supprimer cette règle ?')) return;
    await apiFetch(`/alert-rules/${btn.dataset.del}`, {method:'DELETE'});
    loadRules();
  }));
}

function parseConditions(text) {
  return text.split('\n').map(l => l.trim()).filter(Boolean).map(line => {
    const [device_id, metric, operator, threshold] = line.split(',').map(x => x.trim());
    return { device_id: Number(device_id), metric, operator, threshold: Number(threshold) };
  });
}

document.getElementById('rule-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    const id = document.getElementById('rule_id').value;
    const body = {
      condition_mode: document.getElementById('condition_mode').value,
      severity: document.getElementById('severity').value,
      max_age_seconds: document.getElementById('max_age_seconds').value ? Number(document.getElementById('max_age_seconds').value) : null,
      is_active: document.getElementById('is_active').value === 'true',
      conditions: parseConditions(document.getElementById('conditions_text').value),
    };
    if (!body.conditions.length) return showAlert('msg', 'Au moins une condition requise.');
    if (id) await apiFetch(`/alert-rules/${id}`, {method:'PUT', body: JSON.stringify(body)});
    else await apiFetch('/alert-rules', {method:'POST', body: JSON.stringify(body)});
    showAlert('msg', 'Règle enregistrée.', 'success');
    document.getElementById('rule-form').reset();
    document.getElementById('rule_id').value = '';
    loadRules();
  } catch (err) { showAlert('msg', err.message); }
});

document.getElementById('reset-btn').addEventListener('click', () => { document.getElementById('rule-form').reset(); document.getElementById('rule_id').value=''; });
document.getElementById('refresh-btn').addEventListener('click', loadRules);
loadHealthBadge();
loadRules().catch(e => showAlert('msg', e.message));
