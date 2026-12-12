# Vérifications manuelles indispensables

Aucun test automatisé. Ces vérifications servent à confirmer que l'application démarre et que les flux principaux fonctionnent.

## Checklist

| ID | Objectif | Préconditions | Étapes | Résultat attendu | Résultat observé | Statut | Preuve |
|---|---|---|---|---|---|---|---|
| MANUAL-START-001 | Backend démarre | deps installées | Import app + TestClient `GET /health` (et démarrage lifespan) | JSON `status=ok` | `/health` a retourné 200 `{"status":"ok","mqtt":{"enabled":true,"connected":false},"coap":{"enabled":true,"running":true}}` (via TestClient/lifespan). CoAP serveur démarré sur 127.0.0.1:5683. | PASS | Sortie console smoke (2026-12-09) |
| MANUAL-UI-001 | Frontend se charge | Backend lancé | Ouvrir `http://127.0.0.1:8000/` | Dashboard affiché sans erreur bloquante | Non exécuté dans navigateur réel dans cet environnement (UI servie par FastAPI `/ui`, fichiers présents). | BLOCKED | À faire en local (navigateur) |
| MANUAL-HTTP-001 | Ingestion HTTP bout en bout | Backend lancé, device HTTP seedé (id=2) | POST `/api/v1/ingest/http/2` avec `{"temperature":25.5,"humidity":60,...}` | Réponse succès + mesure visible API | Réponse 200 `{"status":"success","accepted_measurements":2,...}` puis mesures visibles via `/api/v1/measurements` et dashboard (`total_measurements=2, by_protocol={'HTTP':2}`). | PASS | Sortie console smoke (2026-12-09) |
| MANUAL-MQTT-001 | Ingestion MQTT bout en bout | Mosquitto + backend lancés, device MQTT seedé (id=1) | Publier sur `iot/devices/1/telemetry` | Mesure visible API/Monitoring | Non exécuté contre un broker Mosquitto réel dans cet environnement (code MQTT + simulateur présents; client démarre sans crash). | BLOCKED | À faire avec Mosquitto local |
| MANUAL-COAP-001 | Ingestion CoAP bout en bout | Backend lancé (CoAP actif), device CoAP seedé (id=3) | POST CoAP vers `coap://127.0.0.1:5683/iot/devices/3/telemetry` | Réponse CoAP succès + mesure visible API | Réponse `2.01 Created` payload `{"status":"success","device_id":3,"accepted_measurements":2}` ; mesures COAP confirmées en DB (`co2`, `temperature`). | PASS | Sortie console smoke_coap (2026-12-09) |
| MANUAL-ALERT-001 | Alerte seuil | Backend + UI | Créer règle, dépasser seuil puis revenir normal | Alerte active puis résolue | Non exécuté manuellement bout en bout dans cet environnement. | BLOCKED | À faire en local |

## Notes d'exécution
- Renseigner "Résultat observé", "Statut" (PASS/FAIL/BLOCKED) et "Preuve" (capture/log) après exécution réelle.
- Ne pas marquer PASS sans exécution.
