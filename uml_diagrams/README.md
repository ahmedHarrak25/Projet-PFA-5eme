# Diagrammes UML — Plateforme IoT multiprotocole

Les 7 diagrammes demandés par le guide du PFA. Ils suivent le code actuel du dépôt.

| # | Diagramme | Source (Mermaid) | Image |
|---|---|---|---|
| 1 | Cas d'utilisation | `01_cas_utilisation.mmd` | `images/01_cas_utilisation.png` / `.svg` |
| 2 | Composants (architecture) | `02_architecture_composants.mmd` | `images/02_architecture_composants.png` / `.svg` |
| 3 | Classes (modèle de données + services) | `03_classes_modele_donnees.mmd` | `images/03_classes_modele_donnees.png` / `.svg` |
| 4 | Séquence — ingestion HTTP | `04_sequence_http.mmd` | `images/04_sequence_http.png` / `.svg` |
| 5 | Séquence — ingestion MQTT | `05_sequence_mqtt.mmd` | `images/05_sequence_mqtt.png` / `.svg` |
| 6 | Séquence — ingestion CoAP | `06_sequence_coap.mmd` | `images/06_sequence_coap.png` / `.svg` |
| 7 | Activité — traitement d'une mesure + alertes | `07_activite_mesure_alerte.mmd` | `images/07_activite_mesure_alerte.png` / `.svg` |

## Comment les voir

- **Images prêtes pour le rapport** : dossier `images/` (PNG haute résolution, SVG vectoriel).
- **Page interactive** : `index.html` (tous les diagrammes + boutons « Télécharger SVG / PNG » + « Voir la source »).
  Elle charge la bibliothèque Mermaid depuis internet. Ouvrez-la via un petit serveur local :
  ```powershell
  python -m http.server 8765 --directory uml_diagrams
  ```
  puis http://127.0.0.1:8765/index.html
- **Modifier un diagramme** : éditer le fichier `.mmd` (syntaxe Mermaid, lisible comme du texte).
  VS Code (extension Mermaid), GitHub et https://mermaid.live l'affichent directement.
  Après modification, réexporter l'image depuis `index.html` (la page contient une copie des sources :
  penser à la mettre à jour aussi, ou à exporter depuis mermaid.live).

## Points du code représentés

- 3 chemins d'entrée réels (MQTT via Mosquitto, HTTP via FastAPI, CoAP via aiocoap) → 3 adaptateurs → **un seul** service de normalisation/stockage → **un seul** moteur d'alertes.
- MQTT : abonnement générique `iot/devices/+/telemetry` + topics personnalisés non couverts (anti-doublon), mis à jour à chaud après chaque création/modification/suppression d'appareil ; appareil identifié uniquement par son topic configuré.
- Codes de réponse exacts : HTTP 200/400/404/422 ; CoAP 2.01/4.00/4.03/4.04/5.00.
- Alertes : anti-doublon (pas de 2e alerte active pour la même règle) et résolution automatique ; désactiver une règle résout son alerte en cours.
