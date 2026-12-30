# Authentification et accès aux mesures

## Premier administrateur

Depuis la racine du projet, créer un compte avec la commande interactive suivante.
Le mot de passe doit contenir au moins 12 caractères. Aucun mot de passe par défaut n’est créé.

~~~powershell
$env:PYTHONIOENCODING = "utf-8"
python -m scripts.create_admin
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
~~~

La commande utilise DATABASE_URL et la configuration .env de l’application.
Sauvegarder la base SQLite avant la mise à niveau. Les nouvelles tables de comptes et de sessions sont créées au démarrage.
Ouvrir http://127.0.0.1:8000/ pour se connecter.

## Rôles

- L’administrateur gère la plateforme, crée les utilisateurs normaux et choisit les appareils dont ils peuvent consulter les mesures.
- Un utilisateur normal accède au monitoring et aux mesures des appareils attribués. Sans attribution, aucune mesure n’est visible.
- Les droits sont vérifiés par le serveur à chaque requête de lecture. Les changements de droits prennent effet dès la requête suivante.
- L’administrateur peut modifier les droits, changer le mot de passe ou désactiver un compte depuis Utilisateurs. La désactivation et le changement de mot de passe révoquent les sessions.

## API

- POST /api/v1/auth/login avec username et password renvoie un jeton Bearer valable huit heures.
- GET /api/v1/auth/me et POST /api/v1/auth/logout permettent de consulter le compte et de fermer la session.
- GET /api/v1/auth/devices et GET /api/v1/auth/devices/{id}/metrics renvoient les appareils et métriques autorisés.
- GET /api/v1/measurements, GET /api/v1/measurements/latest et POST /api/v1/measurements/series appliquent les droits.
- GET/POST /api/v1/users et PUT /api/v1/users/{id} sont réservés aux administrateurs.

Exemple de création avec un jeton administrateur déjà obtenu

~~~json
{"username":"lecteur","password":"MotDePasseLongExemple","device_ids":[2,3]}
~~~

## Sécurité du déploiement

Les mots de passe sont hachés avec scrypt et un sel aléatoire. Seule une empreinte des jetons est stockée en base. Le navigateur conserve le jeton dans sessionStorage.
Utiliser HTTPS pour les connexions sur le réseau et protéger le fichier SQLite. La limitation des tentatives de connexion est locale au processus et convient au prototype à un seul worker.
Les entrées de télémétrie restent accessibles aux appareils selon leur configuration de transport. Elles ne sont pas protégées par les comptes utilisateurs. Pour un réseau non fiable, prévoir des identifiants propres aux appareils, un broker sécurisé et une passerelle avec contrôle d’accès et TLS avant exposition.

## Vérification manuelle

1. Se connecter comme administrateur et créer un utilisateur avec deux appareils autorisés.
2. Se connecter dans une autre session de navigateur et ouvrir le monitoring.
3. Vérifier que seules les mesures de ces appareils sont disponibles.
4. Retirer un appareil depuis le compte administrateur et actualiser le monitoring.
5. Vérifier qu’un accès direct à une mesure ou une série non autorisée renvoie HTTP 403.
6. Vérifier que les API de gestion renvoient HTTP 403 pour un utilisateur normal et HTTP 401 sans connexion.
