# PFA — Plan d’architecture et de réalisation

## Statut et consignes pour les agents

Plan à examiner avant exécution. Aucun changement de code source n’est autorisé par la seule présence de ce fichier. Lire agent.md à la racine avant de travailler. Respecter les flux MVP existants, Windows/PowerShell et UTF-8 explicite (encoding="utf-8" en Python). Aucun test automatisé à ajouter. Utiliser des vérifications manuelles, py_compile et des scripts smoke ponctuels.

Exécuter les tranches dans l’ordre après validation du plan. Les commandes ci-dessous décrivent les vérifications prévues après implémentation. Les nouveaux endpoints, paramètres et options des simulateurs sont des propositions à implémenter. Ne jamais marquer PASS sans exécution réelle.

## 1. État actuel

| Domaine | État observé | Évolution |
|---|---|---|
| Appareils | Device et champs propres aux protocoles | Format et mapping par appareil |
| Ingestion | HTTP, MQTT, CoAP, adaptateurs JSON | Décodage indépendant du transport |
| Mesures | Measurement commun | Métadonnées facultatives |
| Alertes | Une règle par appareil et métrique | Conditions multi-signaux et preuves |
| Interface | alerts.html combine règles et alertes | Deux pages dédiées |
| Monitoring | Un filtre appareil, une métrique, courbe | Plusieurs couples appareil/métrique et types de graphiques |
| SQLite | create_all au démarrage | Migrations explicites |
| Réseau | CoAP local par défaut, MQTT vers un broker | Accès LAN configurable et diagnostics |

Le service measurement_service.ingest_measurements centralise déjà la validation et la persistance. Les adaptateurs JSON actuels empêchent la réception de données binaires ou texte. MQTT utilise un thread Paho, CoAP utilise asyncio.to_thread pour SQLite. Les sessions SQLAlchemy doivent rester propres à leur thread.

Le repli CoAP actuel peut élargir un bind loopback vers 0.0.0.0. Corriger ce comportement. Le graphique actuel peut mélanger des appareils partageant une métrique. Les relations en cascade peuvent supprimer des données historiques.

## 2. Architecture cible

Appareils et simulateurs → HTTP / MQTT / CoAP / TCP / UDP / WebSocket → identification → décodage → extraction selon le mapping → validation canonique → transaction SQLite → évaluation des alertes → API et interface.

Le transport et le format sont indépendants. Le device identifié par le transport reste la référence. Conserver la table Measurement commune. Commencer par le binaire à disposition fixe et WebSocket comme troisième nouveau protocole. TLV et Modbus TCP restent des extensions possibles avec leurs propres tranches.

| Tranche | Objectif | Dépendances |
|---|---|---|
| 1 | Migrations SQLite | Aucune |
| 2 | Formats et extraction | 1 |
| 3 | Configuration et aperçu UI | 2 |
| 4 | Accès réseau LAN | 1 |
| 5 | TCP et UDP | 2, 4 |
| 6 | WebSocket | 2, 4 |
| 7 | Alertes multi-appareils | 1, 2 |
| 8 | Pages alertes dédiées | 7 |
| 9 | Monitoring multi-séries | 2 |
| 10 | Documentation et recette | Toutes |

## 3. Préparation des vérifications manuelles

Depuis la racine du projet, dans PowerShell

~~~powershell
Set-Location "C:\Users\scame\OneDrive\Desktop\S9\Projet PFA"
$env:PYTHONIOENCODING = "utf-8"
$Python = ".\.venv\Scripts\python.exe"
$Base = "http://127.0.0.1:8000/api/v1"
$env:DATABASE_URL = "sqlite:///./data/planning-verification.db"
$env:MQTT_ENABLED = "false"
$env:COAP_ENABLED = "false"
& $Python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
~~~

Dans une seconde console, définir Python et Base à nouveau. Le fichier de vérification doit être distinct de la base réelle. Utiliser une base neuve distincte si le nom existe déjà.

~~~powershell
$Base = "http://127.0.0.1:8000/api/v1"
$Python = ".\.venv\Scripts\python.exe"
Invoke-RestMethod "http://127.0.0.1:8000/health"
Invoke-RestMethod "$Base/devices"
function Send-PfaJson {
    param([string]$Uri, [object]$Body, [string]$Method = "Post")
    $Json = $Body | ConvertTo-Json -Depth 20
    Invoke-RestMethod -Uri $Uri -Method $Method `
        -ContentType "application/json; charset=utf-8" `
        -Body ([System.Text.Encoding]::UTF8.GetBytes($Json))
}
~~~

Après chaque tranche, compiler les fichiers Python modifiés avec py_compile. Les caches générés doivent rester ignorés.

~~~powershell
& $Python -m py_compile backend/app/main.py
~~~

## Tranche 1 — Migrations SQLite

**But et fichiers** — Préserver les bases existantes. Modifier backend/app/db/models.py, database.py, backend/app/main.py, backend/app/core/config.py, scripts/seed.py, .gitignore, docs/decisions.md et docs/architecture.md. Ajouter backend/app/db/migrations.py et scripts/migrate_db.py.

**Données et service** — Ajouter une version de schéma, via une table dédiée ou PRAGMA user_version. Ajouter devices.message_format et mapping_spec JSON, measurements.metadata_json facultatif, alert_rules.conditions_json, condition_mode et max_age_seconds, alerts.trigger_snapshot, acknowledged_at et note facultative. Prévoir aussi les champs de raison de résolution et d’état de suppression après résolution manuelle si retenus. Introduire les colonnes dans les tranches concernées si nécessaire, avec une version par migration.

Migrer les appareils existants vers JSON en mode legacy. Convertir les anciennes règles en listes à une condition en conservant leurs identifiants. Conserver les alertes et leurs champs historiques, ne reconstruire une preuve que si les données existent. create_all ne modifie pas les tables existantes. Prévoir migrations transactionnelles, idempotentes et sauvegardées avant application, avec refus des versions futures. Inspecter les références orphelines avant activation des clés étrangères SQLite. Pour les contraintes non modifiables directement, prévoir une reconstruction contrôlée des tables.

**API et UI** — Aucun changement fonctionnel public dans cette tranche. Ajouter le mode dry-run à l’outil de migration.

**À préserver** — Identifiants, valeurs, dates, seed existant, topics, ressources et comportements des protocoles.

**Vérification** — Arrêter tous les écrivains. Sauvegarder la base avec l’API SQLite backup si WAL est utilisé, ou copier une base arrêtée et checkpointée.

~~~powershell
Get-ChildItem .\data -File
& $Python -c "import sqlite3; s=sqlite3.connect('file:data/iot_platform.db?mode=ro',uri=True); d=sqlite3.connect('data/iot_platform.pre-upgrade.db'); s.backup(d); d.close(); s.close()"
Copy-Item .\data\iot_platform.pre-upgrade.db .\data\migration-check.db
$env:DATABASE_URL = "sqlite:///./data/migration-check.db"
& $Python scripts/migrate_db.py --dry-run
& $Python scripts/migrate_db.py
& $Python scripts/migrate_db.py
~~~

Utiliser des noms de sauvegarde libres. Comparer les comptes avant et après et vérifier quelques lignes et identifiants.

~~~powershell
& $Python -c "import sqlite3; c=sqlite3.connect('data/migration-check.db'); print([(t,c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0]) for t in ['devices','measurements','alert_rules','alerts']]); c.close()"
~~~

Attendu — deuxième migration sans changement, mêmes données, démarrage et /health fonctionnels. Risque élevé en cas de reconstruction de table. Ne jamais supprimer la base existante pour la recréer.

## Tranche 2 — Décodage et mapping

**Fichiers** — Modifier backend/app/db/models.py, schemas/device.py, schemas/measurement.py, services/device_service.py, services/measurement_service.py, api/routes/ingestion.py, adapters/http_adapter.py, mqtt_adapter.py, coap_adapter.py, services/mqtt_manager.py et coap_server.py (chemins relatifs à backend/app après le premier). Ajouter services/message_decoder.py, services/mapping_service.py, schemas/message_mapping.py, api/routes/message_preview.py et enregistrer le routeur dans main.py.

**Données** — message_format vaut json, binary, csv ou key_value. mapping_spec est versionné. Exemple JSON

~~~json
{
  "version": 1,
  "mode": "single",
  "fields": {
    "metric": "/sensor/name",
    "value": "/sensor/reading",
    "unit": "/sensor/unit",
    "timestamp": "/time"
  }
}
~~~

Utiliser JSON Pointer. Autoriser des constantes pour metric et unit. Pour les lots, mode rows, rows_path et champs relatifs à chaque ligne, avec timestamp_path commun facultatif. Métadonnées et identifiant déclaré sont facultatifs. Vérifier l’identifiant déclaré contre celui résolu par le transport.

Pour binary, définir longueur, ordre des octets, offsets, types et échelle. Exemple de configuration

~~~json
{
  "version": 1,
  "mode": "single",
  "binary": {
    "byte_order": "big",
    "length": 6,
    "fields": [
      {"name": "timestamp", "offset": 0, "type": "uint32"},
      {"name": "speed", "offset": 4, "type": "uint16", "scale": 0.1}
    ]
  },
  "constants": {"metric": "vehicle_speed", "unit": "km/h"},
  "fields": {"value": "speed", "timestamp": "timestamp"},
  "timestamp_encoding": "unix_seconds"
}
~~~

CSV accepte séparateur, en-tête facultatif et colonnes nommées ou indexées. Key-value accepte séparateurs de paires et d’affectation. Définir des types binaires autorisés et utiliser struct avec ordre explicite sans alignement natif. TLV peut être ajouté ultérieurement.

**Services et API** — Résoudre appareil et vérifier protocole et activation avant décodage des octets. Extraire, valider tout le lot, persister puis évaluer les alertes dans une transaction. Rejeter nombres non finis, booléens, champs manquants, dates invalides et tailles incorrectes. Accepter ISO 8601, secondes ou millisecondes Unix selon configuration. Heure UTC serveur si date omise. Limiter taille et nombre de mesures. Ne pas exécuter de code fourni par l’utilisateur.

Conserver les trois formes JSON legacy et POST /api/v1/ingest/http/{id}. Adapter le corps HTTP aux octets et types de contenu, et transmettre les octets MQTT/CoAP au décodeur. POST /api/v1/message-preview utilise le même décodeur sans écriture ni alertes, avec erreurs par champ. Valider les mappings lors des créations et mises à jour.

**À préserver** — Historique, formats JSON des simulateurs existants, contrôles de protocole et réponses HTTP compatibles.

**Vérification**

~~~powershell
$Device = Send-PfaJson "$Base/devices" @{
    name = "Vehicle A"; device_type = "vehicle"; protocol = "HTTP"
    message_format = "json"
    mapping_spec = @{
        version = 1; mode = "single"
        fields = @{ metric = "/sensor/name"; value = "/sensor/reading"; unit = "/sensor/unit"; timestamp = "/time" }
    }
}
$Id = $Device.id
Send-PfaJson "$Base/ingest/http/$Id" @{
    sensor = @{ name = "fuel_consumption"; reading = 2.4; unit = "L/h" }
    time = "2026-12-27T10:00:00Z"
}
Invoke-RestMethod "$Base/measurements?device_id=$Id"
~~~

Attendu — une mesure fuel_consumption 2.4 L/h en UTC. Envoyer reading="invalid" avec les autres champs requis et vérifier HTTP 422 sans insertion. Créer un appareil HTTP binary avec le mapping ci-dessus, stocker son id dans $BinaryDeviceId puis

~~~powershell
$Bytes = [byte[]](0x00,0x00,0x00,0x01,0x01,0x2C)
Invoke-RestMethod "$Base/ingest/http/$BinaryDeviceId" -Method Post `
    -ContentType "application/octet-stream" -Body $Bytes
~~~

Attendu — 30 km/h à une seconde après l’époque Unix. Répéter avec CSV et key-value selon le mapping enregistré. Risque moyen pour les clients HTTP qui supposent un objet JSON.

## Tranche 3 — Formulaire et aperçu

**Fichiers** — Modifier frontend/device-form.html, devices.html, js/api.js, css/styles.css, backend/app/schemas/device.py, services/device_service.py et api/routes/message_preview.py. Ajouter frontend/js/message-mapping.js.

**UI** — Sélecteur de format, contrôles de chemins JSON et constantes, choix des champs de lignes, disposition binaire avec types/offsets/ordre, configuration CSV et key-value. Fournir des exemples de départ et un aperçu JSON ou hexadécimal. Afficher valeurs extraites, unité, date, métadonnées et erreurs. Utiliser textContent ou les fonctions d’échappement existantes.

**API et service** — Étendre CRUD appareils avec message_format et mapping_spec. Valider l’état fusionné lors d’un PUT. Un changement de format ne doit pas conserver silencieusement un mapping incompatible. L’aperçu passe par le service de décodage de la tranche 2.

**À préserver** — Champs propres aux protocoles, édition via device-form.html?id=5, actions de liste et affichage des anciens appareils.

**Vérification** — Ouvrir http://127.0.0.1:8000/ui/device-form.html, choisir HTTP/JSON, saisir l’exemple de la tranche 2, prévisualiser puis enregistrer. Réouvrir l’appareil et comparer le mapping.

~~~powershell
Invoke-RestMethod "$Base/devices/$Id"
Invoke-RestMethod "$Base/measurements?device_id=$Id"
~~~

Changer un chemin vers un champ inexistant et vérifier une erreur d’aperçu sans insertion. Répéter avec 00 00 00 01 01 2C en hexadécimal et vérifier 30.0.

## Tranche 4 — Réseau LAN

**Fichiers** — Modifier backend/app/core/config.py, main.py, services/coap_server.py, mqtt_manager.py, .env.example, simulators/http_device.py, mqtt_device.py, coap_device.py, frontend/device-form.html, js/api.js, README.md, docs/architecture.md et docs/decisions.md.

**Configuration** — Séparer adresse de bind et adresse annoncée. Exemples à adapter

~~~dotenv
HTTP_ADVERTISE_HOST=192.168.1.50
HTTP_PORT=8000
COAP_HOST=0.0.0.0
COAP_PORT=5683
COAP_ALLOW_LOOPBACK_FALLBACK=false
MQTT_HOST=192.168.1.50
MQTT_PORT=1883
TCP_ENABLED=true
TCP_HOST=0.0.0.0
TCP_PORT=9000
UDP_ENABLED=true
UDP_HOST=0.0.0.0
UDP_PORT=9001
WEBSOCKET_ENABLED=true
~~~

**Services** — Uvicorn contrôle son bind par la ligne de commande. Ne jamais annoncer 0.0.0.0 comme destination. Exposer l’adresse réellement utilisée et l’état dégradé dans health. Autoriser un repli loopback uniquement sur demande, et ne jamais élargir automatiquement un bind local. CORS avec origines explicites pour navigateurs, sans rôle d’autorisation des appareils. Le broker MQTT doit lui-même être accessible et configuré séparément.

**Sécurité** — MVP sans authentification forte. Documenter réseau de confiance, pare-feu limité aux hôtes ou sous-réseaux nécessaires et passerelle sécurisée pour réseaux non fiables.

**À préserver** — Développement local, identités, messages existants et abonnements MQTT.

**Vérification**

~~~powershell
Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" } |
    Select-Object InterfaceAlias, IPAddress
$LanIp = "192.168.1.50"
$env:HTTP_ADVERTISE_HOST = $LanIp
$env:COAP_HOST = "0.0.0.0"
$env:COAP_ENABLED = "true"
& $Python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
~~~

Depuis une autre machine du LAN, remplacer l’adresse et utiliser les identifiants réels des appareils.

~~~powershell
Test-NetConnection -ComputerName 192.168.1.50 -Port 8000
Invoke-RestMethod "http://192.168.1.50:8000/health"
& $Python simulators/http_device.py --url "http://192.168.1.50:8000/api/v1/ingest/http/2"
& $Python simulators/coap_device.py --host 192.168.1.50 --port 5683 --device-id 3
& $Python simulators/mqtt_device.py --host 192.168.1.50 --port 1883 --topic "iot/devices/1/telemetry"
~~~

Lancer les simulateurs séparément ou arrêter chacun avec Ctrl+C. Vérifier les mesures et /health. En cas de blocage, inspecter Get-NetConnectionProfile et Get-NetFirewallProfile. Un administrateur peut autoriser les ports requis sur le profil de confiance. Tester un port occupé et vérifier le diagnostic sans arrêt des autres services optionnels.

## Tranche 5 — TCP et UDP

**Fichiers** — Modifier backend/app/schemas/device.py, db/models.py, core/config.py, main.py, services/device_service.py, measurement_service.py, frontend/device-form.html, js/api.js, css/styles.css et .env.example. Ajouter backend/app/services/tcp_server.py, udp_server.py, socket_framing.py, adapters/tcp_adapter.py, udp_adapter.py et simulators/tcp_device.py, udp_device.py.

**Protocole** — TCP propose raw (un message par connexion jusqu’à EOF), newline (une trame par ligne) et length_prefixed (longueur uint32 big-endian puis trame). Mode configuré par listener. Chaque trame contient un ID appareil uint32 big-endian suivi des octets du payload. La longueur inclut l’ID. Pour newline, restreindre le contenu de l’enveloppe et du payload afin d’éviter toute ambiguïté avec le séparateur, ou réserver ce mode aux trames textuelles encodées avec échappement documenté. Préférer length_prefixed pour le binaire. UDP contient un ID de quatre octets suivi du payload dans un datagramme.

**Données et services** — Étendre Protocol avec TCP et UDP. Utiliser asyncio.start_server et un endpoint datagramme asyncio. Accumuler les fragments TCP, traiter plusieurs trames par lecture, limiter tailles et délais. Résoudre l’appareil, contrôler son protocole et transmettre le payload au pipeline commun. Exécuter SQLite dans des workers bornés avec une session par travail. Limiter la file UDP et journaliser les pertes. Fermer sockets et tâches au shutdown. ACK TCP après commit, UDP à sens unique par défaut.

**UI** — Ajouter les protocoles, hôte annoncé, port, mode de trame et exemple d’enveloppe. Mettre à jour badges et état health.

**À préserver** — HTTP/MQTT/CoAP, modèle canonique et mappings.

**Vérification**

~~~powershell
$TcpDevice = Send-PfaJson "$Base/devices" @{
    name = "TCP Speed"; device_type = "vehicle"; protocol = "TCP"; message_format = "json"
    mapping_spec = @{
        version = 1; mode = "single"
        constants = @{ metric = "vehicle_speed"; unit = "km/h" }
        fields = @{ value = "/speed" }
    }
}
$TcpId = $TcpDevice.id
& $Python simulators/tcp_device.py --host 127.0.0.1 --port 9000 `
    --device-id $TcpId --framing length_prefixed --value 0 --interval 2
~~~

Dans une autre console, consulter Invoke-RestMethod "$Base/measurements?device_id=$TcpId". Répéter avec raw et newline après changement du mode du listener.

~~~powershell
$UdpDevice = Send-PfaJson "$Base/devices" @{
    name = "UDP Speed"; device_type = "vehicle"; protocol = "UDP"; message_format = "json"
    mapping_spec = @{
        version = 1; mode = "single"
        constants = @{ metric = "vehicle_speed"; unit = "km/h" }
        fields = @{ value = "/speed" }
    }
}
$UdpId = $UdpDevice.id
& $Python simulators/udp_device.py --host 127.0.0.1 --port 9001 `
    --device-id $UdpId --value 12 --interval 2
~~~

Répéter depuis le LAN avec l’adresse du serveur. Vérifier ID inconnu, appareil désactivé, protocole incorrect, trame trop grande ou interrompue et datagramme de moins de quatre octets. Aucune mesure invalide, listener toujours disponible.

## Tranche 6 — WebSocket

**Fichiers** — Modifier backend/app/schemas/device.py, main.py, core/config.py, services/device_service.py, frontend/device-form.html, js/api.js, css/styles.css et docs/architecture.md. Ajouter backend/app/api/routes/websocket_ingestion.py, adapters/websocket_adapter.py et simulators/websocket_device.py. Ajouter une dépendance client WebSocket épinglée dans requirements.txt si nécessaire.

**API et service** — WS /api/v1/ingest/ws/{device_id}. Ajouter WEBSOCKET au protocole. Vérifier appareil et activation à la connexion et à chaque message. Texte ou binaire selon le format, limites de taille et débit, accusé JSON après persistance. Exécuter les opérations SQLite synchrones hors de la boucle asyncio. Fermer proprement les connexions. Vérifier explicitement Origin pour les clients navigateurs. CORS HTTP ne suffit pas. Utiliser wss derrière TLS en déploiement sécurisé.

**UI** — Ajouter le protocole et afficher ws://192.168.1.50:8000/api/v1/ingest/ws/4 avec l’adresse et l’ID réels.

**À préserver** — API REST, trames TCP/UDP et stockage.

**Vérification** — Créer un appareil WEBSOCKET, placer son ID dans $WsId.

~~~powershell
& $Python simulators/websocket_device.py `
    --url "ws://127.0.0.1:8000/api/v1/ingest/ws/$WsId" --interval 2
Invoke-RestMethod "$Base/measurements?device_id=$WsId"
~~~

Répéter depuis le LAN en remplaçant l’adresse. Vérifier accusés, messages invalides et refus après désactivation. WebSocket s’intègre directement à FastAPI. Modbus TCP nécessite une conception séparée pour les registres, codes de fonction et choix de polling.

## Tranche 7 — Alertes multi-signaux

**Fichiers** — Modifier backend/app/db/models.py, db/migrations.py, schemas/alert.py, services/alert_service.py, measurement_service.py, api/routes/alerts.py, devices.py et services/device_service.py. Ajouter services/rule_evaluator.py.

**Données et API** — Conditions versionnées avec mode all ou any, seuil et fenêtre de fraîcheur. Opérateurs gt, gte, lt, lte, eq. Exemple

~~~json
{
  "condition_mode": "all",
  "max_age_seconds": 30,
  "severity": "warning",
  "conditions": [
    {"device_id": 4, "metric": "vehicle_speed", "operator": "lte", "threshold": 0.5},
    {"device_id": 5, "metric": "fuel_consumption", "operator": "gt", "threshold": 1.0}
  ]
}
~~~

Conserver les champs historiques de l’alerte pour compatibilité. Stocker trigger_snapshot avec device_id, metric, measurement_id, value, unit, timestamp, operator et threshold de chaque condition. Accepter les anciens corps de règle et les convertir. Les colonnes obligatoires de l’ancienne règle nécessitent une migration si une règle composée n’a pas d’appareil principal. Valider toutes les références. Protéger les appareils référencés contre une suppression destructrice et conserver les preuves historiques.

**Évaluation** — Après insertion du lot complet, rechercher les règles concernées et la dernière mesure de chaque couple selon measured_at puis id. Appliquer la fenêtre de fraîcheur sur une heure de référence cohérente. Définir le traitement des données futures et tardives. Une donnée manquante ou périmée donne Unknown, sans création ni résolution automatique. True ouvre une seule alerte active, False résout. Définir la logique all/any à trois états et documenter les cas mixtes. Une évaluation périodique peut être ajoutée si une expiration visible sans nouvelle mesure est nécessaire.

**Concurrence** — Transaction cohérente, index unique partiel sur rule_id pour status=active après inspection des doublons existants. Gérer conflits d’unicité et verrouillages SQLite avec reprises bornées et réévaluation. Ne jamais partager une session entre threads.

**À préserver** — IDs des règles et alertes, historique et endpoints CRUD existants. Désactivation d’une règle clôt ses alertes selon une raison explicite.

**Vérification**

~~~powershell
$SpeedDevice = Send-PfaJson "$Base/devices" @{ name = "Speed Test"; device_type = "vehicle"; protocol = "HTTP"; message_format = "json" }
$FuelDevice = Send-PfaJson "$Base/devices" @{ name = "Fuel Test"; device_type = "vehicle"; protocol = "HTTP"; message_format = "json" }
$SpeedId = $SpeedDevice.id
$FuelId = $FuelDevice.id
$Rule = Send-PfaJson "$Base/alert-rules" @{
    condition_mode = "all"; max_age_seconds = 30; severity = "warning"; is_active = $true
    conditions = @(
        @{ device_id = $SpeedId; metric = "vehicle_speed"; operator = "lte"; threshold = 0.5 },
        @{ device_id = $FuelId; metric = "fuel_consumption"; operator = "gt"; threshold = 1.0 }
    )
}
Send-PfaJson "$Base/ingest/http/$SpeedId" @{ vehicle_speed = 0.2 }
Send-PfaJson "$Base/ingest/http/$FuelId" @{ fuel_consumption = 2.4 }
Invoke-RestMethod "$Base/alerts?status=active"
Send-PfaJson "$Base/ingest/http/$FuelId" @{ fuel_consumption = 2.6 }
Send-PfaJson "$Base/ingest/http/$SpeedId" @{ vehicle_speed = 20 }
Invoke-RestMethod "$Base/alerts?status=resolved"
~~~

Attendu — une seule alerte active pour cette règle, puis résolution. Attendre plus de 30 s et envoyer uniquement fuel pour vérifier l’absence de déclenchement sur speed périmé. Refaire avec speed via TCP et fuel via HTTP. Vérifier les anciennes règles simples.

## Tranche 8 — Deux pages d’alertes

**Fichiers** — Modifier frontend/alerts.html, index.html, devices.html, device-form.html, monitoring.html, js/api.js, css/styles.css et backend/app/api/routes/alerts.py, schemas/alert.py, services/alert_service.py, db/models.py. Ajouter frontend/alert-rules.html, js/alert-rules.js et js/alerts.js. Mettre à jour tous les menus.

**Page règles** — Création, édition, activation, désactivation et suppression. Ajouter ou retirer des conditions avec appareil, métrique, opérateur, seuil, mode all/any, fraîcheur et sévérité. Afficher un résumé lisible.

**Page alertes** — Conserver alerts.html pour actifs et historique. Filtres par statut, appareil, sévérité, règle et période, pagination, détail des preuves, acquittement et résolution. Acquittement indépendant du statut actif. Ajouter PATCH /api/v1/alerts/{id}/acknowledge et GET /api/v1/alerts/{id}. Conserver PATCH /api/v1/alerts/{id}/resolve.

**Données et service** — acknowledged_at, note facultative et raison de résolution. Définir la suppression de règle en conservant les snapshots historiques. Recommandation après résolution manuelle, empêcher une nouvelle alerte tant que la condition n’est pas redevenue False puis True. Si adopté, persister cet état.

**À préserver** — Historique, liens alerts.html, rafraîchissement et résolution automatique lorsque la condition devient fausse.

**Vérification** — Ouvrir /ui/alert-rules.html et /ui/alerts.html. Créer la règle de la tranche 7, éditer un seuil, basculer son état, déclencher, inspecter les deux mesures, acquitter, résoudre, filtrer et supprimer la règle. Vérifier que les preuves restent lisibles.

~~~powershell
$Active = Invoke-RestMethod "$Base/alerts?status=active"
$AlertId = $Active[0].id
Invoke-RestMethod "$Base/alerts/$AlertId/acknowledge" -Method Patch
Invoke-RestMethod "$Base/alerts/$AlertId"
Invoke-RestMethod "$Base/alerts/$AlertId/resolve" -Method Patch
~~~

Choisir l’ID de la règle testée si plusieurs alertes existent. Vérifier également une alerte issue d’un simulateur externe.

## Tranche 9 — Monitoring multi-séries

**Fichiers** — Modifier frontend/monitoring.html, js/api.js, css/styles.css et backend/app/api/routes/measurements.py, schemas/measurement.py, services/measurement_service.py, api/routes/devices.py. Ajouter frontend/js/monitoring.js et backend/app/services/series_service.py.

**UI** — Ajouter plusieurs lignes indépendantes appareil/métrique avec libellé, couleur et axe. Choisir line, bar, area ou scatter. Area est une courbe remplie Chart.js. Scatter utilise deux séries X/Y avec tolérance d’alignement temporel explicite. Préserver les sélections pendant les rafraîchissements. Avertir si des unités incompatibles partagent un axe.

**API et service** — GET /api/v1/devices/{id}/metrics renvoie les métriques et unités observées. POST /api/v1/measurements/series reçoit series de couples device_id/metric, start, end et limit_per_series. Retourner chaque série séparément avec unité et points horodatés. Trier chronologiquement, limiter chaque série indépendamment. Ne pas inventer des points manquants. Utiliser les millisecondes Unix pour l’axe temporel Chart.js sans dépendance supplémentaire. Éviter les requêtes de rafraîchissement concurrentes.

**Données** — Aucun nouveau tableau. Envisager un index composite device_id, metric, measured_at via migration selon volume. Si les unités changent au cours du temps, distinguer les séries ou signaler le conflit.

**À préserver** — GET /measurements et ses filtres, dashboard, tableau historique et contrôle de période.

**Vérification**

~~~powershell
Send-PfaJson "$Base/ingest/http/$SpeedId" @{ vehicle_speed = 0.2 }
Send-PfaJson "$Base/ingest/http/$FuelId" @{ fuel_consumption = 2.4 }
Start-Sleep -Seconds 2
Send-PfaJson "$Base/ingest/http/$SpeedId" @{ vehicle_speed = 12 }
Send-PfaJson "$Base/ingest/http/$FuelId" @{ fuel_consumption = 1.1 }
Send-PfaJson "$Base/measurements/series" @{
    series = @(
        @{ device_id = $SpeedId; metric = "vehicle_speed" },
        @{ device_id = $FuelId; metric = "fuel_consumption" }
    )
    limit_per_series = 100
}
~~~

Ouvrir /ui/monitoring.html, ajouter les deux séries, choisir deux axes puis line, bar, area et scatter. Retirer une série, changer la période, activer l’actualisation. Vérifier deux appareils ayant la même métrique et des mesures de fréquences différentes. Refaire avec TCP et HTTP depuis le LAN.

## Tranche 10 — Documentation et recette

**Fichiers** — Modifier README.md, .env.example, requirements.txt, docs/architecture.md, decisions.md, requirements.md, manual-checks.md, demo-script.md, defense-qa.md, agent.md, scripts/seed.py et les simulateurs HTTP, MQTT, CoAP, TCP, UDP, WebSocket.

**Documentation** — Décrire formats, mappings, exemples binaires et ordre des octets, identification des appareils, framing TCP, enveloppe UDP, URL WebSocket, bind et adresse annoncée, CORS, pare-feu Windows, broker MQTT, diagnostic CoAP, migrations, sauvegarde et restauration. Documenter fraîcheur et preuves d’alertes, acquittement, résolution, graphiques et limites de sécurité et de charge.

**Seed et simulateurs** — Conserver les trois appareils de démonstration existants. Ajouter en option des appareils TCP, UDP et WebSocket sans doublons au redémarrage. Utiliser les IDs réellement attribués. Prévoir options appropriées --host, --port, --device-id, --interval, --url, --topic, --resource, --format, --value et --framing. Fournir des valeurs déterministes pour démontrer stationary/fuel et retour à la normale.

**À préserver** — Données utilisateur, documents sans rapport, rapports et diagrammes hors périmètre, absence de suite de tests automatisés.

**Recette**

~~~powershell
& $Python -m compileall -q backend simulators scripts
$env:DATABASE_URL = "sqlite:///./data/planning-verification.db"
$env:COAP_ENABLED = "true"
$env:COAP_HOST = "0.0.0.0"
$env:TCP_ENABLED = "true"
$env:UDP_ENABLED = "true"
& $Python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
~~~

Démarrer Mosquitto séparément pour la recette MQTT. Depuis une autre console

~~~powershell
Invoke-RestMethod "http://127.0.0.1:8000/health"
Invoke-RestMethod "$Base/measurements?limit=50"
Invoke-RestMethod "$Base/dashboard/summary"
Invoke-RestMethod "$Base/alerts?status=active"
~~~

Vérifier chaque protocole, création/édition/aperçu de chaque format, alertes simples et composées, pages séparées, graphiques et accès depuis une autre machine. Vérifier les erreurs de ports et l’arrêt propre. Consigner résultats réels, preuves et blocages dans docs/manual-checks.md.

## 4. Compatibilité et retour arrière

| Modification | Risque | Traitement |
|---|---|---|
| Format/mapping | Anciennes colonnes absentes | JSON legacy pour les appareils existants |
| Métadonnées | Nouvelle colonne | Nullable |
| Règles composées | Anciennes colonnes obligatoires | Conversion vers une condition, reconstruction contrôlée si nécessaire |
| Snapshots | Preuves anciennes incomplètes | Conserver les champs et ne remplir que les preuves disponibles |
| Unicité alertes | Doublons existants | Inspecter et traiter explicitement avant index |
| Protocoles | Clients supposant trois valeurs | Étendre les validations et badges |
| HTTP brut | Ancien corps JSON | Préserver les requêtes existantes |

Arrêter les écrivains, sauvegarder SQLite avec backup, exécuter dry-run sur copie, appliquer, comparer comptes et échantillons, vérifier anciens et nouveaux flux, puis migrer la base cible après validation. Pour une migration irréversible, arrêter l’application et restaurer la sauvegarde cohérente. Ne pas reseeder une base existante.

## 5. Points de vigilance

- Binaire — ordre des octets explicite, types signés ou non, offsets, longueur et échelles. Refuser les lectures hors limites.
- TCP — une lecture ne correspond pas forcément à une trame. Gérer fragmentation, regroupement, EOF et délais.
- UDP — perte, duplication et désordre possibles. Petits datagrammes, files bornées, déduplication seulement avec identifiant fiable.
- Asyncio — SQLite synchrone hors boucle événementielle, sessions par thread, arrêt des tâches et sockets. Paho possède son propre thread. Utiliser call_soon_threadsafe pour passer vers la boucle si nécessaire.
- SQLite — transactions courtes, timeout busy et reprises bornées. WAL à évaluer avec sauvegardes. Un seul worker applicatif au départ pour éviter les conflits de ports.
- Alertes — fraîcheur, mesures tardives, évaluation après lot, états Unknown, déduplication et preuves. Définir la réactivation après résolution manuelle.
- Réseau — séparer bind et destination, firewall et authentification. Un fallback local doit être visible. Ne jamais élargir silencieusement l’exposition.
- Suppression — relations cascade actuelles susceptibles d’effacer l’historique. Préférer la désactivation et vérifier les références des règles.
- Monitoring — séparer les couples appareil/métrique, unités et timestamps. Limiter chaque série et documenter la tolérance du scatter.

## 6. Points de contrôle

Après chaque tranche, réaliser les vérifications manuelles, compiler les fichiers concernés et noter les résultats. Continuer seulement après validation de la tranche. Les étapes les plus sensibles sont la migration SQLite et la concurrence des alertes multi-signaux.
