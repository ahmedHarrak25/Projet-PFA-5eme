# Architecture

## Vue logique
- **Simulateurs / appareils** : MQTT, HTTP, CoAP
- **Points d'entrée** :
  - MQTT : broker Mosquitto -> client Paho dans le backend
  - HTTP : `POST /api/v1/ingest/http/{device_id}` (FastAPI)
  - CoAP : serveur aiocoap UDP/5683 (`/iot/devices/{id}/telemetry`)
- **Adaptateurs** : `mqtt_adapter`, `http_adapter`, `coap_adapter` (parsing -> payload normalisable)
- **Service métier commun** : `measurement_service` (validation, normalisation, persistance) + `alert_service` (évaluation règles)
- **Stockage** : SQLite (`devices`, `measurements`, `alert_rules`, `alerts`)
- **API consultation** : `/api/v1/devices|measurements|alerts|dashboard`
- **Frontend** : pages HTML/JS (dashboard, devices, monitoring, alertes) appelant l'API

## Flux de données (commun)
1. Réception message (MQTT/HTTP/CoAP)
2. Identification appareil + vérifications (actif, protocole)
3. Parsing adaptateur
4. Normalisation -> mesures canoniques
5. Insertion DB
6. Évaluation règles d'alerte
7. Affichage dashboard/monitoring/alertes

## Extensibilité
Ajouter un protocole = nouvel adaptateur + point d'entrée, sans modifier le service métier ni le modèle de stockage.
