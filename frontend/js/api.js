// =============================================================================
// api.js — Fonctions partagées par toutes les pages web
// -----------------------------------------------------------------------------
// Chargé par chaque page HTML. Il contient :
//   - apiFetch : appeler l'API du backend et récupérer le JSON
//   - esc      : protéger l'affichage (anti-injection de code HTML)
//   - fmtDate, protoBadge : petites aides d'affichage
//   - loadHealthBadge : le badge d'état en haut à droite
//   - showAlert : afficher un message de succès ou d'erreur
// =============================================================================

// Adresse de l'API : même adresse que la page (ex : http://127.0.0.1:8000/api/v1)
const API_BASE = (window.API_BASE_OVERRIDE) || `${window.location.origin}/api/v1`;

// Barre de navigation partagée : un seul balisage pour toutes les pages.
// L'état actif est calculé depuis le nom du fichier, et initializeAccess()
// adapte ensuite les liens selon le rôle (admin / utilisateur normal).
const NAV_ITEMS = [
  { href: '/ui/index.html', label: 'Dashboard' },
  { href: '/ui/devices.html', label: 'Appareils' },
  { href: '/ui/monitoring.html', label: 'Monitoring' },
  { href: '/ui/alert-rules.html', label: 'Règles' },
  { href: '/ui/alerts.html', label: 'Alertes' },
];

function renderAppNav() {
  const mount = document.getElementById('app-nav');
  if (!mount) return;
  // Le formulaire d'appareil s'ouvre depuis le bouton « + Ajouter un appareil »
  // de la page Appareils : dans la barre, c'est donc « Appareils » qui reste actif.
  const page = location.pathname.split('/').pop() === 'device-form.html'
    ? 'devices.html'
    : location.pathname.split('/').pop();
  const items = page === 'users.html'
    ? [...NAV_ITEMS, { href: '/ui/users.html', label: 'Utilisateurs' }]
    : NAV_ITEMS;
  const links = items.map(item => {
    const isCurrent = page === item.href.split('/').pop();
    return `
    <li class="nav-item">
      <a class="nav-link${isCurrent ? ' active' : ''}" href="${item.href}"${isCurrent ? ' aria-current="page"' : ''}>${esc(item.label)}</a>
    </li>`;
  }).join('');
  mount.innerHTML = `
    <a class="skip-link" href="#main-content">Aller au contenu principal</a>
    <nav class="navbar navbar-expand-lg iot-navbar" aria-label="Navigation principale">
      <div class="container-fluid">
        <a class="iot-brand" href="/ui/index.html">
          <span class="brand-mark" aria-hidden="true"></span>
          <span>Plateforme IoT</span>
          <span class="brand-tag">OPS</span>
        </a>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#nav"
                aria-controls="nav" aria-expanded="false" aria-label="Ouvrir la navigation">
          <span class="navbar-toggler-icon" aria-hidden="true"></span>
        </button>
        <div class="collapse navbar-collapse" id="nav">
          <ul class="navbar-nav me-auto mb-2 mb-lg-0">${links}</ul>
          <div class="nav-tools">
            <span id="health-badge" class="status-pill pending" role="status" aria-live="polite">Vérification de l'API...</span>
          </div>
        </div>
      </div>
    </nav>`;
  const toggler = mount.querySelector('.navbar-toggler');
  const navCollapse = mount.querySelector('#nav');
  if (toggler && navCollapse) {
    navCollapse.addEventListener('shown.bs.collapse', () => toggler.setAttribute('aria-label', 'Fermer la navigation'));
    navCollapse.addEventListener('hidden.bs.collapse', () => toggler.setAttribute('aria-label', 'Ouvrir la navigation'));
  }
}
// api.js est chargé en bas du <body> : #app-nav existe déjà, donc on rend la
// barre tout de suite (les scripts de page appellent loadHealthBadge() ensuite).
renderAppNav();
loadHealthBadge();

function loadingRow(colspan, text = 'Chargement...') {
  return `<tr><td colspan="${colspan}" class="state-loading" aria-live="polite">
    <span class="skeleton" style="width:70px" aria-hidden="true"></span><span class="skeleton" style="width:120px" aria-hidden="true"></span>
    <span class="ms-2">${esc(text)}</span></td></tr>`;
}

function emptyStateHtml(title, text = '') {
  return `<div class="empty-state" role="status">
    <div class="empty-state-icon" aria-hidden="true">--</div>
    <div class="empty-state-title">${esc(title)}</div>
    ${text ? `<div class="empty-state-text">${esc(text)}</div>` : ''}
  </div>`;
}

// Appelle l'API et renvoie la réponse JSON.
// Exemple : const devices = await apiFetch('/devices');
// En cas d'erreur (404, 422...), lance une exception avec le message du serveur.
// async/await : on attend la réponse du serveur sans bloquer la page.
async function apiFetch(path, options = {}) {
  const token = sessionStorage.getItem("pfa_token");
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.headers || {}) },
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    if (res.status === 401) {
      sessionStorage.removeItem("pfa_token");
      if (!location.pathname.endsWith("/login.html")) location.replace("/ui/login.html");
    }
    // res.ok est faux pour les codes 4xx/5xx
    throw new Error(errorMessage(data, res.status));
  }
  return data;
}

async function initializeAccess() {
  if (location.pathname.endsWith("/login.html")) return;
  if (!sessionStorage.getItem("pfa_token")) {
    location.replace("/ui/login.html");
    return;
  }
  try {
    const user = await apiFetch("/auth/me");
    const monitoring = location.pathname.endsWith("/monitoring.html");
    if (user.role !== "admin" && !monitoring) {
      location.replace("/ui/monitoring.html");
      return;
    }
    const nav = document.querySelector(".navbar-nav");
    if (nav) {
      if (user.role !== "admin") {
        nav.innerHTML = '<li class="nav-item"><a class="nav-link active" href="/ui/monitoring.html" aria-current="page">Mes mesures</a></li>';
      } else if (!nav.querySelector('a[href="/ui/users.html"]')) {
        const link = document.createElement("li");
        link.className = "nav-item";
        link.innerHTML = '<a class="nav-link" href="/ui/users.html">Utilisateurs</a>';
        nav.append(link);
      }
      const logout = document.createElement("button");
      logout.type = "button";
      logout.className = "btn-nav-logout";
      logout.textContent = `Déconnexion (${user.username})`;
      logout.onclick = async () => {
        try { await apiFetch("/auth/logout", {method: "POST"}); }
        finally {
          sessionStorage.removeItem("pfa_token");
          location.replace("/ui/login.html");
        }
      };
      nav.parentElement.append(logout);
    }
  } catch {
    location.replace("/ui/login.html");
  }
}
document.addEventListener("DOMContentLoaded", initializeAccess);

// Transforme la réponse d'erreur du serveur en phrase lisible.
// Deux formes possibles :
//   - notre backend : {"detail": "Appareil introuvable"}  (un texte)
//   - validation automatique FastAPI (erreur 422) :
//     {"detail": [{"loc": ["body","name"], "msg": "String should have at most 120 characters"}, ...]}
//     (une liste) -> on affiche "name : String should have at most 120 characters"
function errorMessage(data, status) {
  const detail = data && (data.detail ?? data.error ?? data.message);
  if (Array.isArray(detail)) {
    return detail.map(d => {
      const field = Array.isArray(d.loc) ? d.loc.filter(x => x !== 'body').join('.') : '';
      const msg = String(d.msg || '').replace(/^Value error, /, '');
      return field ? `${field} : ${msg}` : msg;
    }).join(' | ');
  }
  if (typeof detail === 'string' && detail) return detail;
  if (typeof data === 'string' && data) return data;
  return `Erreur HTTP ${status}`;
}

// "Échappe" un texte avant de l'insérer dans la page : transforme < > " ' &
// en codes inoffensifs. Ainsi un nom d'appareil comme "<script>..." s'affiche
// comme du texte au lieu d'être exécuté (protection contre l'injection XSS).
function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

// Affiche une date dans l'heure locale de l'utilisateur.
// L'API renvoie des dates en UTC avec leur fuseau (ex : "2026-12-09T14:30:00Z") :
// le navigateur les convertit tout seul (au Maroc, UTC+1 : affichage 15:30).
function fmtDate(iso) {
  if (!iso) return "-";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

// Petite étiquette colorée selon le protocole (couleurs définies dans styles.css)
function protoBadge(proto) {
  const p = (proto || "").toUpperCase();
  const known = ["MQTT", "HTTP", "COAP", "TCP", "UDP", "WEBSOCKET"];
  const cls = known.includes(p) ? `badge-proto-${p}` : "text-bg-secondary";
  return `<span class="badge ${cls}">${esc(p)}</span>`;
}

// Interroge /health et met à jour le badge "API OK · MQTT connecté · CoAP actif"
async function loadHealthBadge() {
  const el = document.getElementById("health-badge");
  if (!el) return;
  try {
    const h = await fetch(`${window.location.origin}/health`).then(r => r.json());
    const mqtt = h.mqtt?.enabled ? (h.mqtt.connected ? "MQTT connecté" : "MQTT déconnecté") : "MQTT désactivé";
    const coap = h.coap?.enabled ? (h.coap.running ? "CoAP actif" : "CoAP arrêté") : "CoAP désactivé";
    el.className = "status-pill ok";
    el.textContent = `API OK · ${mqtt} · ${coap}`;
  } catch (e) {
    // le backend ne répond pas
    el.className = "status-pill bad";
    el.textContent = "API indisponible";
  }
}

// Actualisation automatique : appelle `refreshFn` toutes les `ms` millisecondes
// tant que la case "Actualisation auto" (id="auto-refresh") est cochée.
// On fait une pause quand l'onglet du navigateur n'est pas visible (inutile
// d'interroger le serveur si personne ne regarde) et on reprend au retour.
function setupAutoRefresh(refreshFn, ms = 5000) {
  const box = document.getElementById("auto-refresh");
  let timer = null;
  const stop = () => { if (timer) { clearInterval(timer); timer = null; } };
  const start = () => { stop(); timer = setInterval(refreshFn, ms); };
  const update = () => (box && box.checked && !document.hidden) ? start() : stop();
  if (box) box.addEventListener("change", update);
  document.addEventListener("visibilitychange", () => { update(); if (!document.hidden && box && box.checked) refreshFn(); });
  update();
}

// Annonce un changement d'état aux lecteurs d'écran sans déplacer le focus.
function announce(message) {
  let region = document.getElementById('a11y-status');
  if (!region) {
    region = document.createElement('div');
    region.id = 'a11y-status';
    region.className = 'visually-hidden';
    region.setAttribute('role', 'status');
    region.setAttribute('aria-live', 'polite');
    region.setAttribute('aria-atomic', 'true');
    document.body.append(region);
  }
  region.textContent = '';
  requestAnimationFrame(() => { region.textContent = message; });
}

// Affiche un bandeau Bootstrap (rouge par défaut, vert avec type="success")
function showAlert(containerId, message, type = "danger") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show" role="alert">
    ${esc(message)}
    <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Fermer le message"></button>
  </div>`;
}
