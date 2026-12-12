const API_BASE = (window.API_BASE_OVERRIDE) || `${window.location.origin}/api/v1`;

async function apiFetch(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const msg = (data && (data.detail || data.error || data.message)) || `Erreur HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function fmtDate(iso) {
  if (!iso) return "-";
  const d = new Date(iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleString();
}

function protoBadge(proto) {
  const p = (proto || "").toUpperCase();
  const cls = p === "MQTT" ? "badge-proto-MQTT" : p === "HTTP" ? "badge-proto-HTTP" : "badge-proto-COAP";
  return `<span class="badge ${cls}">${esc(p)}</span>`;
}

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
    el.className = "badge text-bg-danger";
    el.textContent = "API indisponible";
  }
}

function showAlert(containerId, message, type = "danger") {
  const el = document.getElementById(containerId);
  if (!el) return;
  el.innerHTML = `<div class="alert alert-${type} alert-dismissible fade show" role="alert">
    ${esc(message)}
    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
  </div>`;
}
