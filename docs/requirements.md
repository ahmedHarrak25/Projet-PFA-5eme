# Exigences (MVP)

## Objectif
Plateforme IoT générique, multiprotocole et configurable permettant de gérer des appareils, ingérer des mesures via MQTT/HTTP/CoAP, normaliser/stocker/visualiser les données et déclencher des alertes.

## Exigences fonctionnelles
- Gestion appareils : CRUD, activation/désactivation, type, protocole, configuration protocolaire.
- Protocoles : ingestion réelle MQTT, HTTP/REST, CoAP.
- Normalisation : tous les messages passent par un modèle canonique puis un service métier commun.
- Mesures : stockage, consultation, filtres (device, metric, période).
- Dashboard : statistiques réelles depuis la base + dernières mesures.
- Monitoring : liste + graphique filtrable.
- Alertes : règles de seuil (gt/gte/lt/lte), déclenchement, anti-doublon actif, résolution au retour à la normale.
- Simulateurs : HTTP, MQTT, CoAP.

## Exigences non fonctionnelles
- Prototype exécutable localement.
- Code structuré (adaptateurs / services / routes / modèles).
- Validation des entrées et gestion d'erreurs.
- Pas de secrets dans le dépôt.
- Pas de tests automatisés : vérifications manuelles indispensables uniquement.

## Hors périmètre (MVP)
- Auth avancée, WebSocket, export CSV, rôles, déploiement cloud, matériel réel, DTLS CoAP.
