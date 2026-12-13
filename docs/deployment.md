# Déploiement en production

Stack : un serveur avec Docker, `docker-compose.prod.yml` (PostgreSQL + pgvector, Redis,
API, worker Celery, web Next.js, Caddy pour HTTPS). Fichiers sur **Cloudflare R2**,
emails par **Brevo** ([ADR 0013](decisions/0013-open-points-minors-r2-brevo.md)).

> Rien de tout cela n'est connecté tant que les comptes ci-dessous ne sont pas créés et
> que leurs clés ne sont pas dans `.env.production` sur le serveur.

## 1. Serveur
- Linux avec Docker et Docker Compose ; **8 Go de RAM minimum** (BGE-M3 ≈ 2,5 Go,
  Docling/OCR, Chromium pour les exports), 40 Go de disque (modèles, base).
- Un nom de domaine dont l'enregistrement A pointe vers le serveur ; ports 80 et 443
  ouverts. Caddy obtient et renouvelle le certificat HTTPS tout seul.

## 2. Comptes à créer (par l'exploitant)
| Service | Quoi créer | Variables |
|---|---|---|
| Google AI Studio | Clé API Gemini (rotation recommandée) | `GEMINI_API_KEY` |
| Cloudflare R2 | Un bucket **privé** ; un jeton API « Object Read & Write » limité à ce bucket | `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` |
| Brevo | Clé SMTP (SMTP & API) ; domaine expéditeur authentifié (SPF, DKIM, DMARC) | `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM` |

Brevo gratuit : 300 emails par jour (réinitialisations de mot de passe seulement).

## 3. Configuration
```bash
cp .env.production.example .env.production   # sur le serveur uniquement
chmod 600 .env.production
# remplir toutes les valeurs vides ; mot de passe PostgreSQL long et aléatoire
```
Au démarrage, l'API et le worker vérifient la configuration et **refusent de démarrer**
s'il reste un réglage dangereux : cookie non sécurisé, `http://`, mot de passe de base de
développement, IA ou recherche en mode mock, stockage local, SMTP sans TLS, etc. Le
message liste chaque problème.

## 4. Lancement
```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production logs -f api worker
curl https://<domaine>/api/v1/health/ready
```
Les migrations Alembic s'appliquent au démarrage de l'API. Le premier traitement de PDF
et la première recherche téléchargent les modèles (quelques Go) dans le volume
`model-cache`.

## 5. Sauvegardes
- Base : `pg_dump` quotidien hors du serveur, par exemple :
  `docker compose -f docker-compose.prod.yml exec -T postgres pg_dump -U study study | gzip > study-$(date +%F).sql.gz`
- Fichiers : R2 ; activer si besoin une règle de cycle de vie pour les exports.
- Tester une restauration avant d'ouvrir le service.

## 6. Application mobile
Construire avec EAS en mettant `EXPO_PUBLIC_API_URL=https://<domaine>/api/v1` et
`EXPO_PUBLIC_WEB_URL=https://<domaine>`. Aucune clé secrète dans l'app.

## 7. Sécurité en place
- En-têtes de sécurité sur l'API (CSP stricte, `nosniff`, refus d'iframe, HSTS en
  production) et sur le web ; documentation de l'API désactivée en production.
- Seul Caddy est exposé ; PostgreSQL, Redis, l'API et le web restent sur le réseau
  interne Docker.
- TLS vérifié (certificat et nom d'hôte) pour l'envoi d'emails.
- Clés uniquement dans `.env.production` côté serveur.

## 8. Avant l'ouverture au public
Voir [legal.md](legal.md) : relecture juridique, INPDP, mineurs.
