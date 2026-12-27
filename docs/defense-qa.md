# Questions de soutenance (préparation)

## Pourquoi MQTT, HTTP et CoAP ?
- MQTT : pub/sub léger, adapté IoT (broker Mosquitto).
- HTTP/REST : universel, simple à intégrer.
- CoAP : protocole REST-like léger pour objets contraints (UDP), complémentaire.
Les 3 sont ingérés puis normalisés vers le même modèle.

## Qu'est-ce qui rend la plateforme générique ?
- Modèle `Device` + `Measurement` commun, métriques dynamiques (pas de table par type de capteur).
- Ajout d'un type de capteur = config (nom/type/métriques) sans changer le code.

## Qu'est-ce qui rend la plateforme configurable ?
- CRUD appareils depuis l'UI, champs spécifiques selon protocole (topic MQTT, endpoint HTTP, ressource CoAP), seuils d'alerte configurables en base.

## Comment fonctionne la normalisation ?
- Chaque adaptateur (HTTP/MQTT/CoAP) parse le payload et le convertit en mesures canoniques.
- Le service `measurement_service` valide, stocke et déclenche l'évaluation des alertes (commun aux 3).

## Comment ajouter un nouveau protocole ?
- Créer un adaptateur qui implémente `parse_message` -> format canonique.
- Brancher un listener/endpoint qui appelle `measurement_service.ingest_measurements(...)`.
- Aucun changement au stockage/alertes/frontend de consultation.

## Limites
- Pas d'auth forte / pas de DTLS CoAP / pas de scaling multi-noeuds.
- SQLite local, pas de bus d'événements temps réel (WebSocket non implémenté).
- Vérifications manuelles uniquement (pas de tests automatisés).


## Addendum Q/R (tranches 2-10)
- **Pourquoi mapping par device ?** Formats h?t?rog?nes; normalisation commune apr?s d?codage.
- **Pourquoi preview ?** Valider mapping/payload sans polluer la DB.
- **Pourquoi bind vs advertise ?** Bind = interface d'?coute; advertise = adresse ? donner aux devices LAN.
- **TCP/UDP comment identifier device ?** Enveloppe device_id uint32 big-endian (simple/robuste).
- **WS r?le ?** Canal full-duplex simple; m?me pipeline que autres protocoles.
- **Alerte multi-device ?** Conditions ?valu?es sur derni?res mesures fra?ches; snapshot conserv?.
- **Pourquoi pas scheduler ?** MVP: ?valuation sur ingestion; freshness v?rifi?e au moment ?valuation.
