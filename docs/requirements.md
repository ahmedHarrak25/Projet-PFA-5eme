# Exigences

## Objectif
Plateforme IoT générique, multiprotocole et configurable (PFA) : gestion appareils, ingestion multi-protocole, mapping formats, normalisation, stockage, monitoring, alertes.

## Exigences fonctionnelles
- Gestion appareils: CRUD, activation/désactivation, type, protocole, config protocolaire.
- Protocoles: MQTT, HTTP/REST, CoAP, TCP, UDP, WebSocket.
- Formats: JSON, binary, CSV, key_value; mapping configurable par device; preview avant validation.
- Normalisation: messages -> modèle canonique -> service métier commun -> DB.
- Mesures: stockage, consultation, filtres (device, metric, période), séries multi-device/métrique.
- Dashboard: stats réelles + dernières mesures.
- Monitoring: multi-séries, graphes line/bar/area/scatter, axes séparés par unité.
- Alertes: seuils simples et multi-conditions (all/any), fraîcheur `max_age_seconds`, déclenchement, anti-doublon actif, résolution, ack, historique/snapshot.
- Réseau: config LAN (bind/advertise), simulateurs externes.
- Migration DB: additive/idempotente, pas de suppression de données.

## Exigences non fonctionnelles
- Prototype exécutable localement.
- Code structuré (adaptateurs/décodeurs/services/routes/modèles).
- Validation entrées + erreurs explicites.
- Pas de secrets dans le dépôt.
- Pas de tests automatisés: vérifications manuelles indispensables.

## Hors périmètre
- Auth/RBAC production, TLS/DTLS complet, moteur alertes distribué, déploiement cloud, matériel réel.
