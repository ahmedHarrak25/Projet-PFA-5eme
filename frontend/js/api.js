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

// Appelle l'API et renvoie la réponse JSON.
// Exemple : const devices = await apiFetch('/devices');
// En cas d'erreur (404, 422...), lance une exception avec le message du serveur.
// async/await : on attend la réponse du serveur sans bloquer la page.
async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    // res.ok est faux pour les codes 4xx/5xx
    throw new Error(errorMessage(data, res.status));
  }
  return data;
}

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
    el.className = "badge text-bg-success";
    el.textContent = `API OK · ${mqtt} · ${coap}`;
  } catch (e) {
    // le backend ne répond pas
    el.className = "badge text-bg-danger";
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

// Affiche un bandeau Bootstrap (rouge par défaut, vert avec type="success")
function showAlert(containerId, message, type = "danger") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show" role="alert">
    ${esc(message)}
    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
  </div>`;
}
