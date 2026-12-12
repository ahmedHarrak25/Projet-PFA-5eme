# Cahier de pilotage IA --- Plateforme IoT générique, multiprotocole et configurable

> Document autonome pour concevoir, développer, documenter et livrer le
> PFA de bout en bout.
>
> **Projet :** Conception et développement d'une plateforme IoT
> générique, multiprotocole et configurable\
> **Réalisation :** agent IA (projet réalisé intégralement par l'IA)\
> **Langue :** français --- **Version :** 2.0

------------------------------------------------------------------------

## 0. Mission de l'agent IA

Tu es l'agent IA ingénieur logiciel principal chargé de réaliser ce projet
de bout en bout. Tu agis comme architecte logiciel, développeur full-stack,
ingénieur IoT et rédacteur technique.

Ta mission n'est pas de produire une maquette superficielle. Tu dois
livrer un **prototype réellement exécutable, cohérent, vérifiable,
documenté et démontrable** répondant explicitement aux trois exigences
du sujet :

1.  **Générique :** gérer plusieurs types d'appareils et de mesures sans
    coder une logique différente pour chaque modèle de capteur.
2.  **Multiprotocole :** recevoir réellement des données par trois
    protocoles : MQTT, HTTP/REST et CoAP.
3.  **Configurable :** permettre de créer et configurer les appareils et
    leurs paramètres depuis l'interface, sans modifier le code source
    pour chaque nouvel appareil.

Tu dois travailler dans le dépôt et l'environnement fournis. Si aucun
dépôt n'existe, initialise une structure propre. Ne prétends jamais
qu'une fonctionnalité est terminée si elle n'a pas été implémentée et
vérifiée manuellement.

### 0.1 Règles de travail impératives

-   Commence par inspecter l'environnement, les fichiers existants et
    les consignes officielles disponibles.
-   Ne supprime ni ne remplace un travail existant sans l'avoir examiné
    et expliqué.
-   Si un cahier des charges officiel est fourni, il prime sur les
    hypothèses de ce document. Signale toute contradiction et propose
    une décision explicite.
-   Ne bloque pas sur les détails non essentiels : adopte les choix par
    défaut ci-dessous et consigne-les.
-   Pose une question uniquement lorsqu'une information indispensable ne
    peut pas être déduite (par exemple une technologie imposée par
    l'encadrant).
-   Travaille par petites étapes vérifiables. Après chaque étape,
    effectue des vérifications manuelles indispensables (démarrage,
    appels API ciblés, scénario de bout en bout concerné) et corrige les
    erreurs avant de poursuivre.
-   Ne laisse pas de boutons factices, données codées en dur présentées
    comme réelles, liens morts, fonctions vides ou TODO critiques.
-   Les données simulées doivent être clairement identifiées comme
    telles dans la documentation et la démonstration.
-   Ne mets jamais de secrets, mots de passe ou clés privées dans Git.
-   Maintiens `README.md` à jour tout au long du projet.
-   À la fin de chaque phase, fournis un compte rendu : réalisé,
    fichiers concernés, commandes exécutées, résultats des vérifications
    manuelles, problèmes restants et prochaine étape.
-   Si une commande échoue, diagnostique la cause ; ne masque pas
    l'erreur.
-   N'affirme pas avoir exécuté une commande, une vérification ou une
    démonstration si l'environnement ne l'a pas permis.
-   N'écris pas de tests automatisés (pas de tests unitaires,
    d'intégration ni de bout en bout). Limite-toi à quelques
    vérifications manuelles indispensables pour garantir que
    l'application démarre et que les flux principaux fonctionnent.

### 0.2 Ordre d'exécution recommandé

L'agent IA décide lui-même de l'ordre précis et du rythme d'exécution,
en s'adaptant à l'état réel du projet. L'ordre suivant est un repère,
pas un planning imposé :

1.  Audit et cadrage
2.  Spécifications et critères d'acceptation
3.  Conception et architecture
4.  Initialisation du projet
5.  Backend et base de données
6.  Ingestion HTTP
7.  Ingestion MQTT
8.  Ingestion CoAP
9.  Normalisation générique
10. Frontend
11. Configuration, monitoring et alertes
12. Vérifications manuelles indispensables
13. Sécurité, robustesse et qualité
14. Documentation, UML et rapport
15. Préparation de la démonstration et livraison

Ne commence pas par construire le tableau de bord avant d'avoir validé
un chemin complet de données de bout en bout pour au moins un protocole.

------------------------------------------------------------------------

# 1. Contexte et objectif

L'IoT (*Internet of Things*, ou Internet des objets) désigne les objets
physiques capables de mesurer, produire ou recevoir des données et de
communiquer avec des systèmes informatiques : capteurs de température,
humidité, qualité de l'air, luminosité, mouvement, compteurs ou
équipements industriels.

Les appareils IoT ne communiquent pas tous de la même manière. Certains
utilisent MQTT, d'autres HTTP/REST, et d'autres protocoles peuvent être
ajoutés ultérieurement. Ils peuvent aussi transmettre des formats de
données différents.

**Problématique :** comment concevoir une plateforme unique permettant
d'enregistrer, configurer, superviser et exploiter différents appareils
IoT, indépendamment de leur type et de leur protocole ?

La plateforme centralise les appareils et leurs mesures, convertit les
messages reçus vers un modèle commun, stocke les données, les affiche et
déclenche des alertes selon des règles configurées.

## 1.1 Objectifs fonctionnels

L'utilisateur doit pouvoir :

-   consulter un tableau de bord global ;
-   ajouter, consulter, modifier, activer/désactiver et supprimer un
    appareil ;
-   choisir le protocole de communication (MQTT, HTTP ou CoAP) ;
-   configurer les informations propres au protocole ;
-   déclarer le type d'appareil et les mesures qu'il peut envoyer ;
-   recevoir des mesures via HTTP, MQTT et CoAP ;
-   valider et normaliser les mesures reçues ;
-   enregistrer les mesures dans une base ;
-   consulter les dernières mesures et leur historique ;
-   filtrer les mesures par appareil, métrique et période ;
-   configurer des seuils d'alerte ;
-   consulter les alertes générées ;
-   utiliser des simulateurs logiciels (HTTP, MQTT et CoAP) pour
    démontrer le système sans matériel physique.

## 1.2 Objectifs non fonctionnels

Le produit doit être compréhensible, maintenable, extensible, fiable,
sécurisé à un niveau adapté à un prototype, facile à lancer, démontrable
et documenté.

------------------------------------------------------------------------

# 2. Périmètre et décisions techniques

## 2.1 MVP obligatoire

  -----------------------------------------------------------------------
  Domaine                             Fonctionnalités obligatoires
  ----------------------------------- -----------------------------------
  Appareils                           CRUD, type, protocole, statut,
                                      configuration

  Protocoles                          Ingestion HTTP/REST, MQTT et CoAP réelles

  Architecture                        Adaptateurs séparés et modèle de
                                      mesure commun

  Données                             Validation, stockage et horodatage

  Dashboard                           Statistiques et dernières mesures
                                      issues de la base

  Monitoring                          Graphiques et filtres

  Alertes                             Seuils configurables, création et
                                      consultation

  Simulation                          Simulateurs HTTP, MQTT et CoAP

  Qualité                             Vérifications manuelles indispensables
                                      et parcours de démonstration

  Livraison                           README, dépendances, schéma,
                                      diagrammes, rapport et guide de
                                      démonstration
  -----------------------------------------------------------------------

## 2.2 Fonctionnalités facultatives

Seulement après validation du MVP : authentification avancée, WebSocket,
export CSV, rôles, Bluetooth LE, Zigbee, LoRaWAN, déploiement cloud,
notifications e-mail, matériel ESP32/Arduino.

Ne commence pas ces fonctionnalités avant que le MVP soit terminé.

## 2.3 Stack technique par défaut

Sauf contrainte officielle contraire :

  Couche          Technologie                     Rôle
  --------------- ------------------------------- -------------------------
  Langage         Python 3.11+ compatible         Backend
  Framework       FastAPI                         API REST et OpenAPI
  Validation      Pydantic                        Validation des entrées
  ORM             SQLAlchemy 2.x                  Accès aux données
  Base            SQLite                          Stockage local
  Migrations      Alembic si le temps le permet   Évolution du schéma
  Broker MQTT     Eclipse Mosquitto               Routage MQTT
  Client MQTT     Paho MQTT                       Publication/abonnement
  CoAP            aiocoap (serveur/client Python) Communication CoAP
  Frontend        HTML, CSS, JavaScript           Interface Web
  Style           Bootstrap 5                     Interface responsive
  Graphiques      Chart.js                        Visualisation
  Qualité         Ruff (optionnel)                Analyse et formatage
  Versionnement   Git/GitHub                      Collaboration
  Environnement   venv et `.env`                  Isolation/configuration

Cette stack limite la complexité. Un monolithe modulaire est préférable
aux microservices. N'ajoute pas React, Kubernetes ou Docker sans raison
réelle.

Vérifie les versions et leur compatibilité, verrouille les dépendances
testées et documente les versions effectivement utilisées.

------------------------------------------------------------------------

# 3. Vocabulaire et règles métier

-   **Appareil (Device) :** objet identifié qui envoie des mesures.
-   **Protocole :** méthode de communication, ici MQTT, HTTP ou CoAP.
-   **Broker MQTT :** serveur qui reçoit et distribue les messages.
-   **Topic :** chemin logique MQTT, par exemple
    `iot/devices/device-001/telemetry`.
-   **Ressource CoAP :** chemin logique CoAP, par exemple
    `/iot/devices/device-001/telemetry`.
-   **Payload :** contenu transmis, généralement JSON.
-   **Métrique :** grandeur mesurée, par exemple `temperature`.
-   **Mesure :** valeur d'une métrique à un instant donné.
-   **Adaptateur :** composant qui convertit un message protocolaire
    vers le modèle interne commun.
-   **Normalisation :** conversion de formats différents vers une
    structure uniforme.
-   **Seuil :** règle utilisée pour déclencher une alerte.

## 3.1 Règles métier

1.  Chaque appareil possède un identifiant unique stable.
2.  Chaque appareil possède un nom, un type, un protocole et un état
    actif/inactif.
3.  Un appareil MQTT possède un topic de télémétrie configuré.
4.  Une mesure appartient à un appareil existant.
5.  Une mesure possède un nom de métrique, une valeur numérique finie,
    une unité facultative et une date.
6.  Une donnée invalide ne doit jamais être stockée.
7.  Les données d'un appareil désactivé doivent être refusées ou
    ignorées avec une réponse/log explicite.
8.  Toutes les mesures passent par le même service métier après
    adaptation du protocole.
9.  Les seuils sont associés à un appareil et à une métrique.
10. Une alerte est générée lorsqu'une mesure franchit le seuil
    configuré.
11. Éviter les alertes identiques répétées : une seule alerte active par
    appareil, métrique et règle jusqu'au retour à la normale.
12. Stocker les horodatages en UTC ; les afficher dans le fuseau local
    si nécessaire.
13. La suppression d'un appareil doit gérer proprement ses mesures et
    alertes associées (cascade documentée ou interdiction explicite).
14. Les statistiques du dashboard proviennent de la base, jamais de
    valeurs fictives codées en dur.

------------------------------------------------------------------------

# 4. Architecture cible

## 4.1 Architecture logique

``` text
+--------------------------------------+
|            Appareils IoT             |
| Simulateurs MQTT / HTTP / CoAP       |
| ESP32 éventuel                       |
+------------------+-------------------+
                   |
        +----------+----------+-----------+
        |                     |           |
       MQTT                  HTTP        CoAP
        |                     |           |
+-------v------+   +----------v---+ +-----v----------------+
| Mosquitto    |   | API FastAPI  | | Serveur/Endpoint CoAP|
| Broker       |   | POST ingest  | | (aiocoap)            |
+-------+------+   +------+-------+ +----------+-----------+
        |                  |                    |
+-------v------------------v--------------------v-------------+
|                  Couche des adaptateurs                     |
|          MQTT Adapter / HTTP Adapter / CoAP Adapter         |
+-----------------------------+-------------------------------+
                              |
+-----------------------------v-------------------------------+
|                    Cœur métier commun                       |
|         validation / normalisation / règles d'alerte        |
+-----------------------------+-------------------------------+
                              |
+-----------------------------v-------------------------------+
|                 Services / Repositories                     |
+-----------------------------+-------------------------------+
                              |
+-----------------------------v-------------------------------+
|           SQLite : appareils, mesures, alertes              |
+-----------------------------+-------------------------------+
                              |
+-----------------------------v-------------------------------+
|                   API de consultation                       |
+-----------------------------+-------------------------------+
                              |
+-----------------------------v-------------------------------+
|    Frontend : Dashboard / Devices / Monitoring / Alerts     |
+-------------------------------------------------------------+
```

## 4.2 Principe fondamental

Les détails de MQTT, HTTP et CoAP ne doivent pas se propager dans les
services métier et le frontend.

``` text
Message MQTT  --> MQTT Adapter  --+
                                  |
Requête HTTP  --> HTTP Adapter  --+--> NormalizedMeasurement
                                  |             |
Requête CoAP  --> CoAP Adapter  --+             v
                                       Measurement Service
                                                |
                                       Validation / règles
                                                |
                                        Base de données
                                                |
                                       API / Dashboard
```

Le service métier reçoit une structure commune, indépendamment du
protocole d'origine (MQTT, HTTP ou CoAP).

## 4.3 Format canonique

Adopter une structure interne de ce type :

``` json
{
  "device_id": "device-001",
  "protocol": "MQTT",
  "measurements": [
    {"metric": "temperature", "value": 25.4, "unit": "°C"},
    {"metric": "humidity", "value": 58.0, "unit": "%"}
  ],
  "timestamp": "2026-12-09T14:30:00Z"
}
```

Règles :

-   `device_id` obligatoire ;
-   `protocol` vaut `MQTT`, `HTTP` ou `COAP` ;
-   `measurements` contient une ou plusieurs mesures ;
-   `metric` est un identifiant simple ;
-   `value` est un nombre fini, jamais NaN ou infini ;
-   `unit` est facultatif ;
-   `timestamp` est facultatif à l'entrée ; s'il est absent, utiliser
    l'heure UTC de réception ;
-   un timestamp fourni mais invalide doit être rejeté ou traité selon
    une politique explicitement documentée ;
-   les formats spécifiques aux appareils sont convertis par les
    adaptateurs.

Exemple HTTP simplifié :

``` json
{"temperature": 25.4, "humidity": 58}
```

L'adaptateur convertit les champs en mesures canoniques. L'identifiant
d'appareil est déterminé par la route ou une clé validée, jamais par une
valeur arbitraire non contrôlée.

Exemple MQTT :

``` json
{"temperature": 25.4, "humidity": 58, "timestamp": "2026-12-09T14:30:00Z"}
```

Le serveur identifie l'appareil grâce au topic configuré ou à une
correspondance explicite vérifiée.

## 4.4 Extensibilité des adaptateurs

Définir un contrat conceptuel :

``` python
class ProtocolAdapter:
    def parse_message(self, raw_message, device_config):
        """Convertit un message vers le modèle canonique."""
        raise NotImplementedError
```

Les adaptateurs MQTT, HTTP et CoAP respectent le même contrat. Le service
métier ne connaît pas les détails de parsing. Un système de plugins
dynamique complet n'est pas nécessaire, mais un nouvel adaptateur doit
pouvoir être ajouté sans réécrire stockage, alertes et consultation.

------------------------------------------------------------------------

# 5. Modèle de données

Créer au minimum les tables suivantes.

## 5.1 `devices`

  Champ           Type indicatif    Description
  --------------- ----------------- -------------------------------------
  id              Integer ou UUID   Clé primaire
  name            String            Obligatoire
  device_type     String            Exemple `temperature_sensor`
  protocol        String            MQTT, HTTP ou COAP
  description     Text              Facultatif
  is_active       Boolean           true par défaut
  mqtt_topic      String nullable   Obligatoire pour MQTT
  coap_resource   String nullable   Ressource CoAP, ex. `/telemetry` (obligatoire pour COAP)
  metadata_json   JSON/Text         Configuration additionnelle validée
  created_at      DateTime UTC      Création
  updated_at      DateTime UTC      Modification

Ne stocke pas de mot de passe MQTT en clair. Si l'authentification MQTT
est ajoutée, les secrets doivent rester hors du dépôt.

## 5.2 `measurements`

  Champ         Type indicatif    Description
  ------------- ----------------- -----------------------
  id            Integer           Clé primaire
  device_id     FK devices.id     Appareil
  metric        String            Exemple `temperature`
  value         Float             Valeur finie
  unit          String nullable   °C, %, ppm
  protocol      String            Origine
  measured_at   DateTime UTC      Date de mesure
  received_at   DateTime UTC      Date de réception

Ajouter des index sur `device_id`, `metric` et `measured_at`.

## 5.3 `alert_rules`

  Champ        Type indicatif   Description
  ------------ ---------------- -------------------------
  id           Integer          Clé primaire
  device_id    FK devices.id    Appareil
  metric       String           Métrique surveillée
  operator     String           gt, gte, lt, lte
  threshold    Float            Seuil
  severity     String           info, warning, critical
  is_active    Boolean          État
  created_at   DateTime UTC     Création

## 5.4 `alerts`

  Champ            Type indicatif      Description
  ---------------- ------------------- --------------------
  id               Integer             Clé primaire
  device_id        FK devices.id       Appareil
  measurement_id   FK nullable         Mesure d'origine
  rule_id          FK nullable         Règle d'origine
  metric           String              Métrique
  value            Float               Valeur observée
  threshold        Float               Seuil
  severity         String              Gravité
  message          String              Message lisible
  status           String              active ou resolved
  created_at       DateTime UTC        Déclenchement
  resolved_at      DateTime nullable   Résolution

## 5.5 Données de démonstration

Prévoir un script d'initialisation idempotent créant quelques appareils
si la base est vide :

-   `temperature-room-01` : capteur température, MQTT ;
-   `humidity-greenhouse-01` : capteur humidité, HTTP ;
-   `air-quality-lab-01` : qualité de l'air, MQTT ;
-   `co2-office-01` : capteur CO2, CoAP.

Les appareils d'exemple doivent fonctionner avec les simulateurs. Ne
préremplis pas artificiellement l'historique avec des milliers de
mesures : les données de démonstration doivent être générées par les
simulateurs.

------------------------------------------------------------------------

# 6. API backend attendue

Utiliser un préfixe cohérent, par exemple `/api/v1`. Documenter l'API
via OpenAPI/Swagger de FastAPI.

## 6.1 Appareils

  Méthode   Route                                  Fonction
  --------- -------------------------------------- --------------------
  POST      `/api/v1/devices`                      Créer
  GET       `/api/v1/devices`                      Lister
  GET       `/api/v1/devices/{device_id}`          Détail
  PUT       `/api/v1/devices/{device_id}`          Modifier
  PATCH     `/api/v1/devices/{device_id}/status`   Activer/désactiver
  DELETE    `/api/v1/devices/{device_id}`          Supprimer

Valider les champs communs et la cohérence protocolaire.

Création HTTP :

``` json
{
  "name": "Capteur serre",
  "device_type": "humidity_sensor",
  "protocol": "HTTP",
  "description": "Mesure l'humidité de la serre",
  "is_active": true
}
```

Création MQTT :

``` json
{
  "name": "Capteur chambre",
  "device_type": "temperature_sensor",
  "protocol": "MQTT",
  "mqtt_topic": "iot/devices/temperature-room-01/telemetry",
  "is_active": true
}
```

## 6.2 Ingestion

  Méthode/Protocole   Route / Point d'entrée                               Fonction
  ------------------- ---------------------------------------------------- ---------------------------
  POST (HTTP)         `/api/v1/ingest/http/{device_id}`                    Recevoir les mesures HTTP
  POST (CoAP)         `coap://<host>:5683/iot/devices/{device_id}/telemetry` Recevoir les mesures CoAP

MQTT passe par le client abonné au broker, pas par une route REST.
CoAP passe par un serveur/endpoint CoAP intégré au backend (ou un
listener CoAP démarré avec l'application), pas par une route FastAPI
HTTP. L'adaptateur CoAP parse le payload, identifie l'appareil,
applique la même validation/normalisation que les autres protocoles,
puis renvoie une réponse CoAP claire (2.01/2.04/4.xx selon le cas).

Réponse de succès indicative :

``` json
{
  "status": "success",
  "device_id": "device-001",
  "accepted_measurements": 2
}
```

Codes à utiliser correctement : 200/201 succès, 400 payload mal formé,
404 appareil inconnu, 422 validation échouée, 500 uniquement pour erreur
serveur imprévue, 401/403 si authentification activée.

## 6.3 Mesures

  --------------------------------------------------------------------------------------------
  Méthode                 Route                                        Fonction
  ----------------------- -------------------------------------------- -----------------------
  GET                     `/api/v1/measurements`                       Liste filtrable

  GET                     `/api/v1/measurements/latest`                Dernières mesures

  GET                     `/api/v1/devices/{device_id}/measurements`   Mesures d'un appareil
  --------------------------------------------------------------------------------------------

Filtres : `device_id`, `metric`, `start`, `end`, `limit`, `offset`.
Valider les dates et limiter pagination et volume retourné.

## 6.4 Alertes et règles

  Méthode   Route                                 Fonction
  --------- ------------------------------------- --------------------
  POST      `/api/v1/alert-rules`                 Créer une règle
  GET       `/api/v1/alert-rules`                 Lister les règles
  PUT       `/api/v1/alert-rules/{rule_id}`       Modifier
  DELETE    `/api/v1/alert-rules/{rule_id}`       Supprimer
  GET       `/api/v1/alerts`                      Lister les alertes
  PATCH     `/api/v1/alerts/{alert_id}/resolve`   Résoudre

## 6.5 Dashboard

Créer `GET /api/v1/dashboard/summary` avec des statistiques calculées
depuis la base :

-   nombre total d'appareils ;
-   appareils actifs et inactifs ;
-   nombre de mesures reçues ;
-   nombre d'alertes actives ;
-   dernières mesures ;
-   données agrégées pour les graphiques.

Aucune statistique fictive codée dans le frontend.

## 6.6 Santé

Créer `GET /health` indiquant que le backend répond. Si possible,
exposer séparément l'état de la base, du broker MQTT et du listener CoAP.

------------------------------------------------------------------------

# 7. Implémentation des protocoles

## 7.1 HTTP/REST

Le client envoie un POST vers :

`http://127.0.0.1:8000/api/v1/ingest/http/{device_id}`

En-tête : `Content-Type: application/json`

Exemple :

``` json
{
  "temperature": 24.8,
  "humidity": 61,
  "timestamp": "2026-12-09T14:30:00Z"
}
```

Traitement backend :

1.  recevoir la requête ;
2.  identifier l'appareil ;
3.  vérifier son existence, son état actif et son protocole HTTP ;
4.  valider le corps ;
5.  convertir chaque grandeur en mesure canonique ;
6.  enregistrer les mesures ;
7.  évaluer les règles d'alerte ;
8.  retourner un résultat clair.

Pour le MVP local, un identifiant dans la route peut suffire. Documenter
qu'une authentification par appareil est nécessaire en production.

## 7.2 MQTT

Utiliser Eclipse Mosquitto comme broker local.

Configuration indicative :

-   hôte : `127.0.0.1` ;
-   port : `1883` ;
-   topic : `iot/devices/{device_id}/telemetry` ;
-   payload : JSON ;
-   QoS : 0 ou 1 selon le besoin.

Étapes :

1.  démarrer Mosquitto ;
2.  démarrer le backend ;
3.  connecter le client Paho ;
4.  s'abonner aux topics configurés ;
5.  recevoir un message ;
6.  identifier l'appareil via le topic et la configuration en base ;
7.  vérifier appareil actif et protocole MQTT ;
8.  parser et valider le JSON ;
9.  convertir vers le modèle canonique ;
10. appeler le même service métier que HTTP ;
11. enregistrer et évaluer les règles.

### Cycle de vie MQTT

-   Initialiser et arrêter le client proprement avec le cycle de vie
    FastAPI.
-   Ne pas créer un client à chaque requête.
-   Gérer les reconnexions raisonnablement.
-   Journaliser les erreurs de connexion et de parsing.
-   Ne pas faire planter l'API HTTP si le broker est indisponible.
-   Ne pas bloquer la boucle d'événements FastAPI avec un traitement
    synchrone long.
-   Réconcilier les abonnements avec les appareils MQTT actifs. Pour le
    MVP, un rafraîchissement ou une réinitialisation contrôlée au
    démarrage est acceptable si sa limite est documentée.
-   Lorsqu'un appareil MQTT est ajouté ou modifié, prendre en compte son
    topic sans redémarrage si raisonnable ; sinon fournir une action
    explicite de rafraîchissement et la documenter.

Simulateur MQTT : script Python se connectant au broker, publiant
périodiquement un JSON sur le topic configuré, générant des valeurs
plausibles, permettant de choisir l'intervalle et s'arrêtant proprement
avec Ctrl+C.

## 7.3 CoAP

Utiliser CoAP comme troisième protocole IoT. Pour le MVP, implémenter un
endpoint CoAP côté backend (par exemple avec `aiocoap`) qui reçoit les
mesures des appareils CoAP.

Configuration indicative :

-   hôte : `127.0.0.1` ;
-   port : `5683` (port CoAP par défaut) ;
-   ressource : `/iot/devices/{device_id}/telemetry` ;
-   méthode : `POST` (ou `PUT`) ;
-   payload : JSON ;
-   format de contenu : `application/json`.

Exemple de requête CoAP :

``` text
POST coap://127.0.0.1:5683/iot/devices/co2-office-01/telemetry
Content-Format: application/json
Payload: {"co2": 620, "temperature": 22.4, "timestamp": "2026-12-09T14:30:00Z"}
```

Traitement backend :

1.  démarrer le serveur/listener CoAP avec l'application ;
2.  recevoir la requête CoAP ;
3.  identifier l'appareil à partir de la ressource/`device_id` ;
4.  vérifier son existence, son état actif et son protocole COAP ;
5.  parser et valider le JSON ;
6.  convertir vers le modèle canonique (protocole `COAP`) ;
7.  appeler le même service métier que HTTP et MQTT ;
8.  enregistrer les mesures et évaluer les règles d'alerte ;
9.  retourner une réponse CoAP explicite (succès ou erreur).

### Cycle de vie CoAP

-   Initialiser et arrêter le serveur CoAP proprement avec le cycle de vie
    de l'application.
-   Ne pas bloquer l'API HTTP ni le client MQTT.
-   Journaliser réception, validation, rejet et erreurs CoAP.
-   Si le port CoAP est indisponible, logguer une erreur claire et
    documenter le comportement (échec au démarrage ou dégradation
    contrôlée selon le choix retenu).
-   La configuration CoAP d'un appareil (ressource, identifiant) doit être
    prise en compte sans modification du code.

## 7.4 Simulateur HTTP

Créer un script Python qui envoie périodiquement des POST vers l'API,
utilise un appareil HTTP existant, génère des valeurs plausibles,
affiche code de réponse et résultat, gère les erreurs et accepte URL,
identifiant et intervalle via arguments ou variables d'environnement.

## 7.5 Simulateur CoAP

Créer un script Python (`simulators/coap_device.py`) qui :

-   utilise un appareil CoAP existant (créé via l'interface ou le seed) ;
-   envoie périodiquement des requêtes CoAP (`POST`/`PUT`) vers la
    ressource configurée ;
-   génère des valeurs plausibles (ex. CO2, température) ;
-   affiche la réponse CoAP et le payload envoyé ;
-   gère les erreurs réseau/timeout proprement ;
-   accepte hôte, port, identifiant appareil, ressource et intervalle via
    arguments ou variables d'environnement ;
-   s'arrête proprement avec Ctrl+C.

## 7.6 Preuve du multiprotocole

Les vérifications doivent prouver que :

-   un appareil MQTT publie via Mosquitto et sa mesure est stockée ;
-   un appareil HTTP envoie via l'API et sa mesure est stockée ;
-   un appareil CoAP envoie via le endpoint CoAP et sa mesure est stockée ;
-   les trois utilisent le même modèle et la même table de mesures ;
-   le dashboard et les graphiques les consultent de la même façon ;
-   la logique d'alerte est commune.

Un simple champ « MQTT/HTTP/CoAP » dans un formulaire ne suffit pas. Les
trois chemins de communication doivent fonctionner réellement.

------------------------------------------------------------------------
# 8. Configuration générique des appareils

## 8.1 Champs communs

-   nom ;
-   identifiant unique ;
-   type d'appareil ;
-   description ;
-   protocole (MQTT, HTTP ou CoAP) ;
-   état actif/inactif ;
-   métriques attendues (nom et unité) ;
-   seuils éventuels.

## 8.2 Champs MQTT

-   topic de télémétrie ;
-   QoS ;
-   broker host/port si propres à l'appareil.

Si un broker local est partagé par toute la plateforme, host et port
peuvent être globaux dans la configuration de l'application. Expliquer
ce choix. Username/password ne sont à ajouter que si les secrets sont
gérés de façon sûre.

## 8.3 Champs HTTP

-   identifiant de l'appareil ;
-   URL d'ingestion affichée ;
-   méthode POST ;
-   format JSON ;
-   clé d'authentification si réellement implémentée.

## 8.4 Champs CoAP

-   identifiant de l'appareil ;
-   ressource CoAP (ex. `/iot/devices/{device_id}/telemetry`) ;
-   hôte/port CoAP affichés (si globaux, les montrer en lecture seule) ;
-   méthode CoAP (POST ou PUT) ;
-   format JSON ;
-   indication du Content-Format (`application/json`).

## 8.5 Comportement de l'interface

-   choix MQTT : afficher les champs MQTT ;
-   choix HTTP : afficher les informations HTTP ;
-   choix CoAP : afficher les champs CoAP ;
-   valider les champs avant envoi ;
-   afficher les erreurs clairement ;
-   rafraîchir la liste après sauvegarde ;
-   permettre la modification ;
-   afficher statut et dernière activité.

La configuration est persistée en base, pas uniquement dans le
navigateur.

------------------------------------------------------------------------

# 9. Frontend attendu

Créer une interface professionnelle, simple, responsive et cohérente. Le
design ne doit pas prendre le pas sur le fonctionnement.

## 9.1 Navigation

1.  Dashboard
2.  Appareils
3.  Ajouter un appareil
4.  Monitoring
5.  Règles d'alerte
6.  Alertes
7.  Documentation / À propos (facultatif)

## 9.2 Dashboard

Afficher des cartes statistiques : total appareils, actifs, mesures
reçues, alertes actives. Ajouter graphique récent, appareils récemment
actifs, dernières mesures et état du backend/broker si disponible.

Tous les éléments viennent de l'API. Prévoir chargement, absence de
données et erreur.

## 9.3 Appareils

Tableau avec nom, identifiant, type, protocole, statut, dernière
activité et actions : détail, modifier, activer/désactiver, supprimer.
Ajouter recherche et filtres simples.

## 9.4 Formulaire d'ajout/modification

Formulaire dynamique selon le protocole, validé côté frontend et
backend. Ne jamais se limiter à la validation JavaScript.

## 9.5 Monitoring

-   choisir appareil ;
-   choisir métrique ;
-   choisir période ;
-   afficher graphique et tableau ;
-   montrer unité et date ;
-   gérer l'absence de données.

Chart.js utilise les données de l'API, pas des courbes fictives non
signalées.

## 9.6 Alertes

Afficher message, appareil, métrique, valeur, seuil, gravité, date et
état. Permettre de résoudre une alerte et de gérer les règles.

## 9.7 Qualité UX

Interface en français, unités lisibles, dates cohérentes, messages de
succès/erreur, confirmations de suppression, actions réelles,
responsive, contrastes corrects et aucune erreur JavaScript sur le
parcours nominal.

------------------------------------------------------------------------

# 10. Alertes

Supporter les opérateurs `gt`, `gte`, `lt`, `lte`.

Exemple : appareil `temperature-room-01`, métrique `temperature`,
opérateur `gt`, seuil `30`, gravité `warning`. Une mesure de 32 °C
déclenche une alerte.

Comportement minimal anti-duplication :

-   si règle franchie et aucune alerte active correspondante, en créer
    une ;
-   si une alerte correspondante est déjà active, ne pas en créer une
    autre ;
-   lorsque la valeur revient dans la plage normale, résoudre l'alerte
    active et renseigner `resolved_at`.

Tester les valeurs égales au seuil pour chaque opérateur, dépassement,
retour à la normale, appareil désactivé, règle désactivée et métrique
différente.

------------------------------------------------------------------------

# 11. Sécurité et robustesse

## 11.1 Validation

-   Pydantic pour les corps de requêtes ;
-   valeurs numériques finies ;
-   taille maximale raisonnable des payloads ;
-   appareils inconnus ou désactivés refusés ;
-   cohérence protocole/topic/ressource CoAP ;
-   pagination limitée ;
-   dates et filtres validés.

## 11.2 Secrets

-   utiliser `.env` ;
-   fournir `.env.example` sans secret ;
-   ignorer `.env`, bases temporaires et caches dans `.gitignore` ;
-   ne jamais committer un mot de passe ou jeton ;
-   ne pas exposer un broker MQTT ou un endpoint CoAP sans protection sur
    un réseau public.

## 11.3 API et navigateur

-   CORS limité aux origines nécessaires ;
-   pas de traces internes affichées à l'utilisateur ;
-   ORM/requêtes paramétrées ;
-   échapper les données affichées dans le DOM ;
-   éviter `innerHTML` avec des données non fiables ;
-   si authentification : hachage adapté des mots de passe et protection
    des routes.

## 11.4 Logs

Journaliser démarrage/arrêt, connexion MQTT, démarrage/réception CoAP,
réception, rejet de payload, erreurs de base et alertes. Ne jamais
journaliser les secrets.

------------------------------------------------------------------------

# 12. Structure recommandée du dépôt

Adapter si le dépôt existant est déjà mieux organisé.

``` text
universal-iot-platform/
├── backend/
│   └── app/
│       ├── main.py
│       ├── core/
│       │   ├── config.py
│       │   └── logging_config.py
│       ├── db/
│       │   ├── database.py
│       │   └── models.py
│       ├── schemas/
│       │   ├── device.py
│       │   ├── measurement.py
│       │   └── alert.py
│       ├── adapters/
│       │   ├── base.py
│       │   ├── http_adapter.py
│       │   ├── mqtt_adapter.py
│       │   └── coap_adapter.py
│       ├── services/
│       │   ├── device_service.py
│       │   ├── measurement_service.py
│       │   └── alert_service.py
│       ├── repositories/
│       └── api/routes/
│           ├── devices.py
│           ├── ingestion.py
│           ├── measurements.py
│           ├── alerts.py
│           └── dashboard.py
├── frontend/
│   ├── index.html
│   ├── devices.html
│   ├── device-form.html
│   ├── monitoring.html
│   ├── alerts.html
│   ├── css/
│   └── js/
├── simulators/
│   ├── mqtt_device.py
│   ├── http_device.py
│   └── coap_device.py
├── docs/
│   ├── requirements.md
│   ├── decisions.md
│   ├── architecture.md
│   ├── manual-checks.md
│   ├── demo-script.md
│   ├── defense-qa.md
│   └── diagrams/
├── scripts/
│   └── seed.py
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── agent.md
└── rapport/
    └── rapport.md
```

Remarques :

-   Pas de dossier `tests/` (aucun test automatisé demandé).
-   Le fichier `docs/manual-checks.md` liste les vérifications manuelles
    indispensables.
-   Le fichier `agent.md` sert de journal de progression (ce qui est fait,
    erreurs résolues, prochaines étapes).

------------------------------------------------------------------------
# 13. Plan de réalisation détaillé

Il n'y a pas de planning calendaire imposé. L'agent IA choisit lui-même
l'ordre précis et le rythme d'exécution, en fonction des dépendances
techniques et de l'état du projet. Les phases ci-dessous sont un
découpage logique (pas un calendrier).

## Phase 0 --- Audit et cadrage

1.  Inspecter le dépôt et les fichiers existants.
2.  Vérifier outils et versions.
3.  Lire les consignes de l'encadrant.
4.  Identifier contraintes matérielles et logicielles.
5.  Confirmer le MVP.
6.  Écrire `docs/requirements.md`.
7.  Écrire `docs/decisions.md`.

**Livrables :** audit, exigences, décisions, risques.\
**Contrôle manuel :** le périmètre, les trois caractéristiques et le
scénario de démonstration sont clairement formulés.

## Phase 1 --- Conception

1.  Définir cas d'utilisation.
2.  Définir entités et relations.
3.  Définir le modèle canonique.
4.  Définir routes API et points d'entrée CoAP.
5.  Définir flux HTTP, MQTT et CoAP.
6.  Définir alertes.
7.  Produire les diagrammes.
8.  Faire valider les choix.

**Livrables :** cas d'utilisation, classes/modèle de données, séquences
HTTP/MQTT/CoAP, architecture, contrat API.\
**Contrôle manuel :** les trois protocoles aboutissent au même modèle de
mesure.

## Phase 2 --- Initialisation

1.  Créer dépôt et dossiers.
2.  Créer environnement virtuel.
3.  Installer dépendances.
4.  Créer `.env.example` et `.gitignore`.
5.  Configurer Ruff (optionnel).
6.  Créer FastAPI.
7.  Ajouter `/health`.
8.  Vérifier lancement.
9.  Écrire le début du README.

Commandes indicatives :

``` bash
python -m venv .venv
```

Windows PowerShell :

``` powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS :

``` bash
source .venv/bin/activate
```

Installation :

``` bash
pip install fastapi uvicorn sqlalchemy pydantic paho-mqtt aiocoap python-dotenv ruff
```

Lancement indicatif :

``` bash
uvicorn backend.app.main:app --reload
```

Adapter le chemin d'import au vrai point d'entrée.

**Contrôle manuel :** serveur démarré, `/health` répond, `/docs` accessible.

## Phase 3 --- Base et appareils

1.  Créer modèles SQLAlchemy.
2.  Configurer SQLite.
3.  Créer tables.
4.  Définir schémas Pydantic.
5.  Développer CRUD appareils.
6.  Valider champs communs et protocolaires (MQTT/HTTP/CoAP).
7.  Ajouter filtres.
8.  Ajouter seed idempotent.

**Contrôle manuel :** créer, consulter, modifier, désactiver et supprimer
un appareil via API (Swagger/curl).

## Phase 4 --- HTTP de bout en bout

1.  Créer adaptateur HTTP.
2.  Créer route d'ingestion.
3.  Valider appareil et protocole.
4.  Convertir en mesures canoniques.
5.  Enregistrer.
6.  Retourner réponse claire.
7.  Créer simulateur HTTP.
8.  Vérifier manuellement appareil inconnu/désactivé, mauvais protocole,
    JSON invalide et valeur non numérique.

**Contrôle manuel :** le simulateur envoie une mesure visible en base via
une route de consultation.

## Phase 5 --- MQTT de bout en bout

1.  Installer/documenter Mosquitto.
2.  Configurer broker.
3.  Créer client Paho.
4.  Gérer cycle de vie et reconnexion.
5.  S'abonner aux topics des appareils MQTT actifs.
6.  Parser JSON.
7.  Identifier appareil par topic/configuration.
8.  Appeler le même service métier que HTTP.
9.  Enregistrer.
10. Créer simulateur MQTT.
11. Vérifier manuellement messages invalides, topics inconnus et appareil
    désactivé.

Publication manuelle si les clients Mosquitto sont disponibles :

``` bash
mosquitto_pub -h 127.0.0.1 -t "iot/devices/temperature-room-01/telemetry" -m "{\"temperature\":26.5}"
```

Abonnement :

``` bash
mosquitto_sub -h 127.0.0.1 -t "iot/devices/#" -v
```

**Contrôle manuel :** une mesure MQTT est stockée dans la même table que
les données HTTP.

## Phase 6 --- CoAP de bout en bout

1.  Ajouter la dépendance `aiocoap`.
2.  Créer l'adaptateur CoAP.
3.  Créer le serveur/listener CoAP (ressource de télémétrie).
4.  Identifier l'appareil par `device_id`/ressource configurée.
5.  Vérifier appareil actif et protocole COAP.
6.  Parser/valider le JSON et convertir en mesure canonique.
7.  Appeler le même service métier que HTTP et MQTT.
8.  Enregistrer et évaluer les règles d'alerte.
9.  Créer le simulateur CoAP (`simulators/coap_device.py`).
10. Vérifier manuellement appareil inconnu/désactivé, mauvais protocole,
    payload invalide et ressource inconnue.

**Contrôle manuel :** le simulateur CoAP envoie une mesure visible en base
et dans l'API de consultation, dans la même table que HTTP/MQTT.

## Phase 7 --- Normalisation et cœur générique

1.  Vérifier que les adaptateurs ne gèrent pas chacun leur stockage.
2.  Centraliser validation métier, enregistrement et alertes.
3.  Définir une structure canonique unique.
4.  Vérifier manuellement différents formats d'entrée (HTTP/MQTT/CoAP).
5.  Vérifier que les métriques sont indépendantes du type de capteur.
6.  Documenter l'ajout d'un adaptateur.

**Contrôle manuel :** un nouveau format peut être converti sans changer
stockage et consultation.

## Phase 8 --- Frontend et API

1.  Créer navigation.
2.  Construire Dashboard.
3.  Construire liste des appareils.
4.  Construire formulaire dynamique (MQTT/HTTP/CoAP).
5.  Connecter les pages aux API.
6.  Ajouter chargement, erreurs et états vides.
7.  Vérifier manuellement le CRUD dans le navigateur.

**Contrôle manuel :** créer un appareil dans l'interface, le retrouver en
base et le modifier.

## Phase 9 --- Monitoring

1.  Créer routes de consultation et filtres.
2.  Récupérer données via API.
3.  Afficher dernières mesures.
4.  Ajouter graphiques Chart.js.
5.  Permettre choix appareil, métrique et période.
6.  Gérer unités, dates et absence de données.
7.  Vérifier que données MQTT, HTTP et CoAP apparaissent ensemble.

**Contrôle manuel :** les mesures réelles des simulateurs sont visibles.

## Phase 10 --- Alertes

1.  Créer modèles et API.
2.  Créer formulaire de configuration.
3.  Évaluer règles après chaque mesure.
4.  Implémenter anti-duplication.
5.  Résoudre au retour à la normale.
6.  Afficher alertes.
7.  Vérifier manuellement opérateurs et cas limites.

**Contrôle manuel :** modifier un seuil dans l'interface, envoyer une
mesure qui le dépasse et constater une alerte.

## Phase 11 --- Vérifications manuelles indispensables

Aucun test automatisé n'est requis. Effectuer uniquement les
vérifications manuelles indispensables pour éviter de livrer une
application qui ne démarre pas :

1.  **Démarrage backend :** lancer le backend et vérifier que `/health`
    répond.
2.  **Démarrage frontend :** ouvrir l'interface et vérifier que les pages
    principales se chargent sans erreur bloquante.
3.  **Smoke HTTP :** créer/seed un appareil HTTP, envoyer une mesure,
    vérifier la réponse et la présence en base/API.
4.  **Smoke MQTT :** démarrer Mosquitto + backend, publier une mesure,
    vérifier la présence en base/API.
5.  **Smoke CoAP :** démarrer le backend (listener CoAP actif), envoyer
    une mesure CoAP, vérifier la présence en base/API.
6.  **Smoke UI :** vérifier que dashboard/monitoring affichent des
    données réelles issues des trois protocoles.
7.  **Smoke alerte :** déclencher une alerte par dépassement de seuil puis
    vérifier sa résolution (si implémentée).
8.  **Redémarrage :** redémarrer le backend et vérifier que les données
    persistent.

**Contrôle :** les critères obligatoires de la section 15 sont satisfaits
par vérification manuelle.

## Phase 12 --- Sécurité et qualité

1.  Revoir validation.
2.  Vérifier CORS.
3.  Vérifier absence de secrets dans Git.
4.  Vérifier logs.
5.  Vérifier suppressions et relations.
6.  Vérifier limites de réponses et pagination.
7.  Exécuter Ruff (optionnel).
8.  Corriger défauts importants.
9.  Relecture du code.

**Contrôle :** aucun défaut critique connu ni secret versionné.

## Phase 13 --- Documentation et livrables

1.  Finaliser README.
2.  Finaliser guide installation.
3.  Documenter MQTT et CoAP.
4.  Documenter API.
5.  Finaliser UML.
6.  Rédiger rapport.
7.  Ajouter captures réelles.
8.  Ajouter résultats des vérifications manuelles.
9.  Rédiger démonstration.
10. Préparer slides si demandées.

**Contrôle :** une personne externe peut lancer le projet en suivant le
README.

## Phase 14 --- Livraison

1.  Nettoyer fichiers temporaires.
2.  Vérifier dépendances.
3.  Vérifier `.gitignore`.
4.  Vérifier `.env.example`.
5.  Faire lancement propre.
6.  Préparer base de démonstration.
7.  Exécuter démonstration complète.
8.  Vérifier dépôt/archive.
9.  Préparer limites et perspectives.
10. Fournir bilan honnête des vérifications manuelles.

------------------------------------------------------------------------

# 14. Réalisation par l'agent IA

L'ensemble du projet est réalisé par l'agent IA. Il n'y a pas de
répartition entre agent IA.

L'agent prend en charge :

-   l'audit, la conception et les choix techniques ;
-   le backend, la base de données et les adaptateurs HTTP/MQTT/CoAP ;
-   les simulateurs HTTP, MQTT et CoAP ;
-   le frontend, l'intégration API et l'UX ;
-   la configuration, le monitoring et les alertes ;
-   les vérifications manuelles indispensables ;
-   la documentation, les diagrammes, le rapport et le guide de
    démonstration.

### Règles Git (si un dépôt est utilisé)

-   branche `main` stable ;
-   commits courts et explicites ;
-   pas de commit contenant `.env`, bases locales temporaires, caches ou
    secrets ;
-   messages de commit clairs (ex. `feat: add coap adapter`).

Le point d'avancement est maintenu dans `agent.md`.

------------------------------------------------------------------------

# 15. Critères d'acceptation --- définition de « terminé »

Le projet n'est terminé que si les critères suivants sont vérifiés
manuellement.

## Gestion appareils

-   [ ] Créer appareil MQTT.
-   [ ] Créer appareil HTTP.
-   [ ] Créer appareil CoAP.
-   [ ] Lister et afficher détail.
-   [ ] Modifier configuration.
-   [ ] Activer/désactiver.
-   [ ] Supprimer avec confirmation.
-   [ ] Refuser configuration incohérente.

## HTTP

-   [ ] Envoyer mesure via POST.
-   [ ] Identifier appareil.
-   [ ] Refuser appareil inconnu ou désactivé.
-   [ ] Refuser payload invalide.
-   [ ] Stocker mesure valide.
-   [ ] Consulter mesure via API.

## MQTT

-   [ ] Démarrer Mosquitto.
-   [ ] Connecter backend.
-   [ ] S'abonner au topic configuré.
-   [ ] Publier via simulateur.
-   [ ] Identifier appareil.
-   [ ] Refuser topic/appareil inconnu.
-   [ ] Refuser payload invalide.
-   [ ] Stocker mesure valide.
-   [ ] Gérer perte de connexion sans arrêter API HTTP.

## CoAP

-   [ ] Démarrer le listener/serveur CoAP.
-   [ ] Recevoir une requête CoAP sur la ressource configurée.
-   [ ] Identifier l'appareil.
-   [ ] Refuser appareil inconnu ou désactivé.
-   [ ] Refuser payload invalide.
-   [ ] Stocker mesure valide.
-   [ ] Consulter mesure via API.
-   [ ] Afficher la mesure CoAP dans le monitoring.

## Généricité

-   [ ] Accepter plusieurs types d'appareils.
-   [ ] Accepter plusieurs métriques.
-   [ ] Utiliser modèle de mesure commun.
-   [ ] Utiliser même service de stockage pour HTTP, MQTT et CoAP.
-   [ ] Afficher mesures sans dépendre du protocole.
-   [ ] Documenter ajout d'adaptateur.

## Configuration

-   [ ] Configurer protocole depuis interface.
-   [ ] Afficher champs spécifiques (MQTT/HTTP/CoAP).
-   [ ] Persister paramètres.
-   [ ] Modifier configuration et constater effet.
-   [ ] Configurer seuils sans changer code.

## Dashboard et monitoring

-   [ ] Statistiques issues de la base.
-   [ ] Mesures réelles visibles (HTTP, MQTT, CoAP).
-   [ ] Filtres fonctionnels.
-   [ ] Graphiques alimentés par API.
-   [ ] États chargement, vide et erreur.
-   [ ] Mesures HTTP, MQTT et CoAP visibles dans le même monitoring.

## Alertes

-   [ ] Créer règle.
-   [ ] Déclencher alerte.
-   [ ] Éviter doublons.
-   [ ] Résoudre au retour à la normale.
-   [ ] Consulter historique.

## Qualité et livraison

-   [ ] Vérifications manuelles indispensables exécutées.
-   [ ] Pas d'erreur critique connue.
-   [ ] README complet.
-   [ ] `.env.example` fourni.
-   [ ] Aucun secret versionné.
-   [ ] Diagrammes cohérents avec le code.
-   [ ] Rapport et captures réelles.
-   [ ] Démonstration reproductible.
-   [ ] Limites documentées.

Toutes les fonctionnalités obligatoires doivent fonctionner. Si un
élément facultatif n'est pas réalisé, le mentionner dans les
perspectives, pas comme terminé.

------------------------------------------------------------------------

# 16. Vérifications manuelles indispensables

Aucun test automatisé (unitaire, intégration, bout en bout) n'est à
écrire. On conserve uniquement quelques vérifications manuelles
indispensables pour éviter de livrer une application qui ne démarre pas.

Créer et maintenir `docs/manual-checks.md` avec le résultat réel de ces
vérifications.

## 16.1 Démarrage (indispensable)

-   Le backend démarre sans erreur (`uvicorn ...`).
-   `GET /health` répond.
-   L'interface frontend s'ouvre et les pages principales se chargent.

## 16.2 Smoke test HTTP

1.  Créer (ou seed) un appareil HTTP actif.
2.  Envoyer une mesure via le simulateur HTTP ou `curl`.
3.  Vérifier la réponse de succès.
4.  Vérifier que la mesure apparaît via l'API et dans le monitoring.

## 16.3 Smoke test MQTT

1.  Démarrer Mosquitto.
2.  Créer (ou seed) un appareil MQTT actif avec topic.
3.  Publier une mesure via le simulateur MQTT.
4.  Vérifier que la mesure apparaît via l'API et dans le monitoring.

## 16.4 Smoke test CoAP

1.  Vérifier que le listener CoAP est démarré.
2.  Créer (ou seed) un appareil CoAP actif avec ressource.
3.  Envoyer une mesure via le simulateur CoAP.
4.  Vérifier la réponse CoAP de succès.
5.  Vérifier que la mesure apparaît via l'API et dans le monitoring.

## 16.5 Smoke test alerte

1.  Créer une règle de seuil.
2.  Envoyer une mesure qui dépasse le seuil.
3.  Vérifier qu'une alerte active est créée.
4.  Envoyer une valeur normale et vérifier la résolution (si implémentée).

## 16.6 Rapport de vérification

Pour chaque vérification, enregistrer :

  Champ              Contenu
  ------------------ ---------------------------------
  Identifiant        MANUAL-HTTP-001
  Objectif           Vérifier ingestion HTTP
  Préconditions      Backend lancé, appareil créé
  Étapes             Commande/action exécutée
  Résultat attendu   Mesure enregistrée / UI à jour
  Résultat observé   À remplir après exécution
  Statut             PASS / FAIL / BLOCKED
  Preuve             Capture, log ou sortie console

Ne marque jamais `PASS` sans exécution réelle.

------------------------------------------------------------------------
# 17. Rapport PFA et documentation académique

Le rapport explique le raisonnement, les choix, la réalisation et les
résultats. Ce n'est pas une simple liste de fichiers.

Créer `rapport/rapport.md`, puis produire un PDF si possible.

## Plan recommandé

### Page de garde

Établissement, filière, titre, noms agent IA, encadrant, année. Ne pas
inventer ces informations : laisser des champs à compléter.

### Résumé et mots-clés

Résumé du problème, solution, technologies et résultats réels.

### Chapitre 1 --- Introduction

Contexte IoT, problématique, objectifs, périmètre, organisation du
rapport.

### Chapitre 2 --- Étude et état de l'art

IoT, architecture d'un système IoT, MQTT, HTTP/REST, comparaison,
plateformes existantes et positionnement. Utiliser des sources fiables
et réellement consultées.

### Chapitre 3 --- Analyse des besoins

Acteurs, besoins fonctionnels et non fonctionnels, cas d'utilisation,
contraintes, critères d'acceptation.

### Chapitre 4 --- Conception

Architecture, choix techniques justifiés, cas d'utilisation, classes,
séquences HTTP/MQTT/CoAP, modèle de données, normalisation, sécurité et
règles métier.

### Chapitre 5 --- Réalisation

Environnement, structure code, backend, base, adaptateurs (HTTP/MQTT/CoAP),
normalisation, frontend, simulateurs, monitoring, alertes et simulateurs. Ajouter des
captures authentiques.

### Chapitre 6 --- Vérifications et résultats

Stratégie, tests unitaires/API/intégration, scénarios, résultats
réellement obtenus et limites.

### Chapitre 7 --- Conclusion et perspectives

Bilan, objectifs atteints/non atteints, difficultés, pistes futures.

### Bibliographie et annexes

Documentation officielle, références réellement utilisées, commandes,
payloads, routes API et résultats complémentaires.

## Diagrammes attendus

Produire avec PlantUML ou Mermaid et vérifier leur cohérence avec le
code :

1.  cas d'utilisation ;
2.  architecture composants ;
3.  classes ou modèle de données ;
4.  séquence ingestion HTTP ;
5.  séquence ingestion MQTT ;
6.  séquence ingestion CoAP ;
7.  activité traitement d'une mesure et alerte.

Ne pas montrer des composants absents du produit.

## Présentation orale

Préparer 10 à 15 diapositives : titre, contexte, problématique,
objectifs, besoins, architecture, technologies, données,
multiprotocole/normalisation, interfaces, tests, démonstration (MQTT/HTTP/CoAP), limites,
conclusion. Adapter au temps imposé.

------------------------------------------------------------------------

# 18. Script de démonstration devant l'encadrant

Préparer un scénario reproductible de 5 à 10 minutes, à adapter.

Avant la présentation : vérifier Python, dépendances, Mosquitto, base,
backend, listener CoAP, interface et appareils de démonstration. Ouvrir les
terminaux des simulateurs. Ne pas dépendre d'Internet pendant la démo si
possible.

Déroulement :

1.  **Dashboard :** montrer statistiques réelles issues de la base.
2.  **Généricité :** montrer des appareils de types différents, par
    exemple température, humidité et CO2.
3.  **Configuration :** montrer un appareil MQTT et son topic, un
    appareil HTTP et son endpoint, puis un appareil CoAP et sa ressource.
    Modifier un paramètre depuis l'interface.
4.  **HTTP :** lancer le simulateur, montrer requête, réponse et mesure
    enregistrée.
5.  **MQTT :** lancer le simulateur, montrer broker, topic, message et
    mesure enregistrée.
6.  **CoAP :** lancer le simulateur CoAP, montrer ressource, requête/réponse
    CoAP et mesure enregistrée.
7.  **Multiprotocole :** afficher les trois mesures dans le même
    monitoring.
8.  **Alerte :** configurer un seuil, envoyer une valeur qui le dépasse
    et montrer l'alerte ; envoyer une valeur normale et montrer la
    résolution si implémentée.
9.  **Conclusion :** rappeler générique, multiprotocole (MQTT/HTTP/CoAP)
    et configurable.

Préparer une vidéo de secours ou des captures réelles, sans présenter
une vidéo comme une démonstration live.

------------------------------------------------------------------------

# 19. Questions probables de l'encadrant

Créer `docs/defense-qa.md` avec des réponses adaptées au code réellement
livré.

1.  **Pourquoi MQTT, HTTP et CoAP ?** MQTT est léger et adapté au
    modèle publication/abonnement IoT ; HTTP/REST est largement utilisé
    et facile à intégrer ; CoAP est un protocole léger conçu pour les
    objets contraints (modèle requête/réponse sur UDP). Leur coexistence
    démontre le multiprotocole.
2.  **Qu'est-ce qui rend la plateforme générique ?** Plusieurs types
    d'appareils et métriques sont représentés avec un modèle commun,
    sans traitement spécifique pour chaque capteur.
3.  **Qu'est-ce qui la rend configurable ?** L'utilisateur gère les
    paramètres depuis l'interface, et ils sont persistés en base.
4.  **Pourquoi normaliser ?** Pour permettre au stockage, aux alertes et
    à la visualisation de traiter les messages indépendamment de leur
    format et de leur protocole d'origine (MQTT, HTTP ou CoAP).
5.  **Rôle du broker MQTT ?** Recevoir les publications et les
    distribuer aux clients abonnés aux topics.
6.  **Pourquoi SQLite ?** Simple et suffisant pour un prototype local ;
    une base serveur ou temporelle pourrait être envisagée pour évoluer.
7.  **Comment ajouter un protocole ?** Ajouter un adaptateur qui
    convertit vers le modèle canonique, puis le connecter au service
    métier (comme fait pour CoAP).
8.  **Vrais capteurs ?** Répondre honnêtement. Les simulateurs
    reproduisent les échanges d'appareils IoT (MQTT, HTTP, CoAP) ; un ESP32 peut être une
    perspective si non réalisé.
9.  **Données invalides ?** Validation des schémas, identification
    appareil, contrôles numériques et rejet.
10. **Limites ?** Présenter les limites réelles : authentification
    simplifiée, déploiement local, charge non évaluée, CoAP sans DTLS en
    local, absence éventuelle de matériel réel.

Ne prétends pas que le système est industriel, hautement disponible ou
sécurisé en production sans preuve.

------------------------------------------------------------------------

# 20. Contenu final à livrer

Le dépôt final doit contenir au minimum :

``` text
universal-iot-platform/
├── code backend complet
├── code frontend complet
├── adaptateur HTTP
├── adaptateur MQTT
├── adaptateur CoAP
├── simulateur HTTP
├── simulateur MQTT
├── simulateur CoAP
├── base initialisable
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── agent.md
├── docs/
│   ├── requirements.md
│   ├── decisions.md
│   ├── architecture.md
│   ├── manual-checks.md
│   ├── demo-script.md
│   ├── defense-qa.md
│   └── diagrams/
└── rapport/
    ├── rapport.md
    └── rapport.pdf (si généré)
```

Si demandé par l'établissement, ajouter présentation PowerPoint,
captures d'écran, vidéo de démonstration, archive ZIP et manuel
utilisateur.

Ne crée pas de fichiers vides pour simuler un livrable. Si un format ne
peut pas être généré, fournir sa source et indiquer ce qui reste à
exporter.

------------------------------------------------------------------------
# 21. README obligatoire

Le README doit permettre à un autre étudiant d'exécuter le projet sans
aide.

Inclure :

1.  présentation ;
2.  fonctionnalités ;
3.  architecture ;
4.  technologies et versions ;
5.  prérequis ;
6.  installation Windows ;
7.  installation Linux/macOS ;
8.  configuration `.env` ;
9.  démarrage Mosquitto ;
10. initialisation base ;
11. démarrage backend ;
12. ouverture frontend ;
13. lancement simulateur HTTP ;
14. lancement simulateur MQTT ;
15. lancement simulateur CoAP ;
16. exemples payloads (HTTP, MQTT, CoAP) ;
17. routes/ressources importantes (API + CoAP) ;
18. vérifications manuelles indispensables ;
19. dépannage ;
20. limites ;
21. contexte académique.

Tester les commandes du README dans l'environnement disponible.
Distinguer Windows et Linux/macOS si nécessaire.

------------------------------------------------------------------------

# 22. Risques et priorités

  -----------------------------------------------------------------------
  Risque                  Impact                  Prévention
  ----------------------- ----------------------- -----------------------
  MQTT/CoAP prend trop    Élevé                   Tester Mosquitto/Paho
  de temps                                        et aiocoap tôt, conserver
                                                  HTTP fonctionnel

  Frontend trop tôt       Élevé                   Valider contrats et
                                                  flux avant intégration

  Mauvaise normalisation  Très élevé              Définir modèle
                                                  canonique avant
                                                  adaptateurs

  Dépendances             Moyen                   Verrouiller versions et
  incompatibles                                   tester tôt

  Broker indisponible     Moyen                   Health check, logs,
                                                  reconnexion et
                                                  procédure

  Données fictives        Élevé                   Dashboard alimenté par
                                                  API et simulateurs réels

  Périmètre trop large    Élevé                   MVP d'abord, options
                                                  ensuite

  Rapport tardif          Élevé                   Documenter et capturer
                                                  au fil du projet

  Fusion Git difficile    Moyen                   Branches courtes et
                                                  intégration quotidienne

  Démonstration en panne  Élevé                   Répéter et préparer
                                                  preuves de secours
  -----------------------------------------------------------------------

En cas de retard, prioriser :

1.  HTTP fonctionnel de bout en bout ;
2.  MQTT fonctionnel de bout en bout ;
3.  CoAP fonctionnel de bout en bout ;
4.  normalisation et stockage communs ;
5.  CRUD et configuration ;
6.  dashboard et monitoring réels ;
7.  alertes ;
8.  documentation et vérifications manuelles ;
9.  améliorations visuelles et options.

Ne sacrifie pas le fonctionnement multiprotocole (MQTT/HTTP/CoAP) pour
des animations ou des fonctions secondaires.

------------------------------------------------------------------------

# 23. Instructions finales à l'agent IA

Avant de considérer le projet terminé :

1.  relire sujet et consignes officielles ;
2.  vérifier chaque exigence MVP ;
3.  vérifier cohérence code/diagrammes ;
4.  effectuer les vérifications manuelles indispensables et conserver les
    résultats ;
5.  lancer depuis un environnement propre ;
6.  exécuter simulateurs HTTP, MQTT et CoAP ;
7.  vérifier données en base ;
8.  vérifier interface ;
9.  tester dépassement de seuil ;
10. relire README comme nouvel utilisateur ;
11. vérifier absence de secrets et fichiers inutiles ;
12. fournir un rapport final honnête.

### Format du compte rendu final

-   **Résumé du produit :** ce qui a été construit.
-   **Fonctionnalités terminées :** liste vérifiée.
-   **Architecture :** composants et flux.
-   **Technologies et versions :** réellement utilisées.
-   **Commandes de lancement :** testées.
-   **Vérifications manuelles :** exécutées, réussies, échouées et bloquées.
-   **Démonstration :** étapes exactes.
-   **Livrables :** chemins des fichiers.
-   **Limites :** éléments non réalisés ou non vérifiés.
-   **Recommandations :** améliorations futures.

**Règle ultime :** la qualité se mesure au fonctionnement démontré et à
la cohérence de l'ensemble, pas au nombre de fichiers ou de
fonctionnalités annoncées. Privilégier une solution modeste mais
complète, compréhensible et vérifiée manuellement plutôt qu'une
architecture ambitieuse inachevée.

------------------------------------------------------------------------

# 24. Sources techniques de référence

Consulter prioritairement les documentations officielles et vérifier les
versions au moment de l'implémentation :

-   Python : https://docs.python.org/3/
-   FastAPI : https://fastapi.tiangolo.com/
-   Pydantic : https://docs.pydantic.dev/
-   SQLAlchemy : https://docs.sqlalchemy.org/
-   SQLite : https://www.sqlite.org/docs.html
-   MQTT : https://mqtt.org/
-   Eclipse Mosquitto : https://mosquitto.org/documentation/
-   Eclipse Paho MQTT Python : https://eclipse.dev/paho/
-   CoAP (RFC 7252) : https://www.rfc-editor.org/rfc/rfc7252
-   aiocoap : https://aiocoap.readthedocs.io/
-   Bootstrap : https://getbootstrap.com/docs/
-   Chart.js : https://www.chartjs.org/docs/latest/
-   PlantUML : https://plantuml.com/
-   Mermaid : https://mermaid.js.org/

Ne pas inventer le comportement d'une bibliothèque à partir de souvenirs
si sa documentation actuelle peut être vérifiée.

------------------------------------------------------------------------

## Fin du cahier de pilotage

Ce document constitue le cahier de pilotage technique et méthodologique
du projet. L'agent IA doivent le compléter avec les consignes
spécifiques de leur établissement, les noms de l'équipe, les contraintes
de l'encadrant et les résultats réellement obtenus.
