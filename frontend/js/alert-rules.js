const SEVERITY_MEANING = { info: 'information', warning: 'avertissement', critical: 'critique' };

function severityChip(value) {
  const s = String(value || 'info').toLowerCase();
  const meaning = SEVERITY_MEANING[s] || s;
  return `<span class="severity-chip severity--${esc(s)}" aria-label="Sévérité : ${esc(s)} (${esc(meaning)})" title="Sévérité : ${esc(meaning)}">${esc(s)}</span>`;
}

async function loadRules() {
  const tbody = document.getElementById('rules-tbody');
  tbody.innerHTML = loadingRow(6);
  try {
    const rules = await apiFetch('/alert-rules');
    document.getElementById('rules-count').textContent = `${rules.length} règle(s)`;
    tbody.innerHTML = rules.map(r => {
      const conds = (r.conditions || []).map(c =>
        `<div class="mono small">#${c.device_id} · ${esc(c.metric)} <strong>${esc(c.operator)}</strong> ${c.threshold}</div>`
      ).join('') || '<span class="small-muted">-</span>';
      return `<tr>
        <td class="mono">${r.id}</td>
        <td><span class="badge format-badge">${esc(r.condition_mode || 'all')}</span></td>
        <td>${severityChip(r.severity)}</td>
        <td><span class="status-chip ${r.is_active ? 'status--active-ok' : 'status--inactive'}">${r.is_active ? 'Actif' : 'Inactif'}</span></td>
        <td>${conds}${r.max_age_seconds ? `<div class="cell-sub">fraîcheur ≤ ${r.max_age_seconds} s</div>` : ''}</td>
        <td>
          <div class="btn-group btn-group-sm flex-wrap">
            <button class="btn btn-outline-primary" data-edit="${r.id}" aria-label="Edit : règle ${r.id}">Edit</button>
            <button class="btn btn-outline-warning" data-toggle="${r.id}" data-active="${r.is_active ? '1':'0'}" aria-label="${r.is_active ? 'Désactiver' : 'Activer'} : règle ${r.id}">${r.is_active ? 'Désactiver':'Activer'}</button>
            <button class="btn btn-outline-danger" data-del="${r.id}" aria-label="Suppr : règle ${r.id}">Suppr</button>
          </div>
        </td>
      </tr>`;
    }).join('') || `<tr><td colspan="6">${emptyStateHtml('Aucune règle', 'Créez une règle pour surveiller une métrique.')}</td></tr>`;

    tbody.querySelectorAll('[data-edit]').forEach(btn => btn.addEventListener('click', () => {
      const r = rules.find(x => x.id === Number(btn.dataset.edit));
      if (!r) return;
      document.getElementById('rule_id').value = r.id;
      document.getElementById('condition_mode').value = r.condition_mode || 'all';
      document.getElementById('severity').value = r.severity || 'warning';
      document.getElementById('max_age_seconds').value = r.max_age_seconds || '';
      document.getElementById('is_active').value = String(!!r.is_active);
      document.getElementById('conditions_text').value = (r.conditions || []).map(c => `${c.device_id},${c.metric},${c.operator},${c.threshold}`).join('\n');
      window.scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
      document.getElementById('conditions_text').focus();
    }));
    tbody.querySelectorAll('[data-toggle]').forEach(btn => btn.addEventListener('click', async () => {
      const id = btn.dataset.toggle; const active = btn.dataset.active === '1';
      try {
        await apiFetch(`/alert-rules/${id}`, {method:'PUT', body: JSON.stringify({is_active: !active})});
        announce(active ? `Règle ${id} désactivée.` : `Règle ${id} activée.`);
        loadRules();
      } catch (e) { showAlert('msg', e.message); }
    }));
    tbody.querySelectorAll('[data-del]').forEach(btn => btn.addEventListener('click', async () => {
      if (!confirm('Supprimer cette règle ?')) return;
      try {
        await apiFetch(`/alert-rules/${btn.dataset.del}`, {method:'DELETE'});
        announce(`Règle ${btn.dataset.del} supprimée.`);
        loadRules();
      } catch (e) { showAlert('msg', e.message); }
    }));
  } catch (e) {
    showAlert('msg', e.message);
    tbody.innerHTML = `<tr><td colspan="6">${emptyStateHtml('Chargement impossible', e.message)}</td></tr>`;
  }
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
    if (!body.conditions.length) {
      showAlert('msg', 'Au moins une condition requise.');
      const field = document.getElementById('conditions_text');
      field.setAttribute('aria-invalid', 'true');
      field.focus();
      return;
    }
    document.getElementById('conditions_text').removeAttribute('aria-invalid');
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
