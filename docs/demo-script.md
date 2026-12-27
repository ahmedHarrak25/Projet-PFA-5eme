# Script de démonstration (5–10 min)

## Préparation
- Démarrer Mosquitto (port 1883).
- Démarrer le backend : `uvicorn backend.app.main:app --reload`.
- Ouvrir `http://127.0.0.1:8000/`.
- Vérifier `GET /health` (mqtt connecté si broker lancé, coap running).

## Déroulé
1. **Dashboard** : montrer stats réelles (devices/mesures/alertes) et graphique par protocole.
2. **Généricité** : montrer les 3 appareils seedés (température MQTT, humidité HTTP, CO2 CoAP).
3. **Configuration** : ouvrir un device MQTT (topic), HTTP (endpoint), CoAP (ressource). Modifier un champ et sauvegarder.
4. **HTTP** : lancer `python simulators/http_device.py --url http://127.0.0.1:8000/api/v1/ingest/http/2` ; montrer réponse et mesure dans Monitoring.
5. **MQTT** : lancer `python simulators/mqtt_device.py --topic iot/devices/1/telemetry` ; montrer mesure dans Monitoring.
6. **CoAP** : lancer `python simulators/coap_device.py --device-id 3` ; montrer réponse CoAP et mesure dans Monitoring.
7. **Multiprotocole** : filtrer/afficher les mesures des 3 protocoles dans la même page Monitoring (même modèle).
8. **Alerte** : créer règle `temperature > 30` sur device MQTT ; attendre une mesure > 30 (alerte active) puis < 30 (résolution).
9. **Conclusion** : rappeler générique + multiprotocole (MQTT/HTTP/CoAP) + configurable.


## Addendum tranches 2-10
- Montrer config device: format+mapping+preview (JSON ou binary) puis ingestion.
- Montrer TCP/UDP/WS: simulateur envoie -> mesure visible dashboard/monitoring.
- Montrer r?gle multi-conditions (all/any) + d?clenchement + ack/resolve + historique.
- Montrer monitoring multi-s?ries (2 m?triques/unit?s), changement type graphe.
- Montrer /health avec bind/advertise par protocole.
