# Décisions techniques

## D-001 Stack
- FastAPI + SQLAlchemy + SQLite pour un monolithe simple et local.
- Paho-MQTT pour MQTT, aiocoap pour CoAP.

## D-002 Modèle canonique
- Toute mesure ingérée (MQTT/HTTP/CoAP) est convertie en structure canonique `{device_id, protocol, metric, value, unit, measured_at}` avant stockage/alertes.

## D-003 Protocoles
- HTTP : endpoint REST `POST /api/v1/ingest/http/{device_id}`.
- MQTT : abonnement wildcard `iot/devices/+/telemetry` + topics configurés par appareil ; identification par topic.
- CoAP : serveur CoAP sur UDP/5683, ressource `/iot/devices/{device_id}/telemetry` (POST/PUT JSON) ; identification par ressource ou id dans le path.

## D-004 Alertes
- Évaluation synchrone après chaque mesure ingérée.
- Anti-doublon : une seule alerte active par règle tant que la condition reste vraie.
- Résolution automatique quand la valeur revient à la normale.

## D-005 Qualité
- Aucun test automatisé. Vérifications manuelles indispensables documentées dans `docs/manual-checks.md`.

## D-006 Frontend
- HTML/JS/Bootstrap/Chart.js servi par FastAPI (`/ui`) pour éviter les problèmes CORS en local.
