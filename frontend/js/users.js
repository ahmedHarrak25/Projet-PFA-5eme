let editingUser = null;
let userDevices = [];
const byId = id => document.getElementById(id);

function resetUserForm() {
  editingUser = null;
  byId('user-form').reset();
  byId('new-name').disabled = false;
  byId('new-password').required = true;
  byId('form-title').textContent = 'Créer un utilisateur';
  byId('active-label').hidden = true;
  byId('cancel').hidden = true;
}

function editUser(user) {
  editingUser = user.id;
  byId('new-name').value = user.username;
  byId('new-name').disabled = true;
  byId('new-password').value = '';
  byId('new-password').required = false;
  byId('active').checked = user.is_active;
  for (const option of byId('grants').options) option.selected = user.device_ids.includes(Number(option.value));
  byId('form-title').textContent = 'Modifier ' + user.username;
  byId('active-label').hidden = false;
  byId('cancel').hidden = false;
  byId('grants').focus();
}

async function loadUsers() {
  const root = byId('users');
  root.setAttribute('aria-busy', 'true');
  root.textContent = 'Chargement...';
  try {
    const users = await apiFetch('/users');
    byId('users-count').textContent = `${users.length} compte(s)`;
    root.classList.remove('state-loading');
    root.removeAttribute('aria-busy');
    root.replaceChildren();
    if (!users.length) {
      root.innerHTML = emptyStateHtml('Aucun utilisateur', 'Créez un compte pour déléguer l\'accès aux appareils.');
      return;
    }
    for (const user of users) {
      const row = document.createElement('div');
      row.className = 'user-row';

      const info = document.createElement('div');
      const identity = document.createElement('div');
      identity.className = 'user-identity';

      const name = document.createElement('span');
      name.className = 'user-name';
      name.textContent = user.username;
      identity.append(name);

      const role = document.createElement('span');
      role.className = 'badge format-badge';
      role.textContent = user.role;
      identity.append(role);

      const status = document.createElement('span');
      status.className = 'status-chip ' + (user.is_active ? 'status--active-ok' : 'status--inactive');
      status.textContent = user.is_active ? 'Actif' : 'Inactif';
      identity.append(status);
      info.append(identity);

      const grants = document.createElement('div');
      grants.className = 'user-grants';
      if (user.role === 'user') {
        const names = user.device_ids.map(id => userDevices.find(d => d.id === id)?.name || '#' + id);
        grants.textContent = names.length ? 'Appareils : ' + names.join(', ') : 'Aucun appareil autorisé';
      } else {
        grants.textContent = 'Accès complet à la plateforme';
      }
      info.append(grants);
      row.append(info);

      if (user.role === 'user') {
        const button = document.createElement('button');
        button.className = 'btn btn-sm btn-outline-primary';
        button.textContent = 'Modifier';
        button.setAttribute('aria-label', `Modifier l'utilisateur ${user.username}`);
        button.onclick = () => editUser(user);
        row.append(button);
      }
      root.append(row);
    }
  } catch (err) {
    showAlert('msg', err.message);
    root.removeAttribute('aria-busy');
    root.innerHTML = emptyStateHtml('Chargement impossible', err.message);
  }
}

byId('user-form').addEventListener('submit', async event => {
  event.preventDefault();
  const device_ids = Array.from(byId('grants').selectedOptions, o => Number(o.value));
  const password = byId('new-password').value;
  const body = {device_ids};
  if (password) body.password = password;
  if (editingUser) body.is_active = byId('active').checked;
  else body.username = byId('new-name').value.trim();
  try {
    await apiFetch(editingUser ? '/users/' + editingUser : '/users', {
      method: editingUser ? 'PUT' : 'POST', body: JSON.stringify(body)
    });
    resetUserForm();
    await loadUsers();
    showAlert('msg', 'Utilisateur enregistré.', 'success');
  } catch (err) { showAlert('msg', err.message); }
});
byId('cancel').onclick = () => { resetUserForm(); byId('new-name').focus(); };
(async () => {
  try {
    userDevices = await apiFetch('/auth/devices');
    for (const device of userDevices) byId('grants').add(new Option('#' + device.id + ' ' + device.name, device.id));
    resetUserForm();
    await loadUsers();
  } catch (err) { showAlert('msg', err.message); }
})();
