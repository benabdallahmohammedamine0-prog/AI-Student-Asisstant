# Mise en ligne — guide pas à pas

Stack : un serveur Linux avec Docker et `docker-compose.prod.yml` (PostgreSQL + pgvector,
Redis, API, worker Celery, web Next.js, Caddy pour le HTTPS). Fichiers sur
**Cloudflare R2**, emails par **Brevo** ([ADR 0013](decisions/0013-open-points-minors-r2-brevo.md)).

> Rien n'est connecté tant que les comptes de l'étape 2 ne sont pas créés et que leurs
> clés ne sont pas dans `.env.production` **sur le serveur**.

Répétition faite le 14/12/2026 sur un poste de développement, avec de fausses clés :
les 6 services démarrent, migrations appliquées, HTTPS par Caddy, cookie `Secure`,
en-têtes de sécurité, documentation de l'API masquée, garde-fou de production actif,
sauvegarde `pg_dump` → stockage vérifiée.

## Étape 1 — Serveur et domaine (à toi)

- Un VPS Linux (Ubuntu 24.04 LTS par exemple) avec **8 Go de RAM minimum** (BGE-M3,
  Docling/OCR, Chromium pour les exports), 4 vCPU conseillés, **40 Go de disque**.
  Le processeur peut être x86 ou ARM : PyTorch y tourne en version CPU.
- Un nom de domaine. Chez le gestionnaire du domaine, créer un enregistrement **A** (et
  **AAAA** si le serveur a une IPv6) qui pointe vers l'adresse du serveur.

## Étape 2 — Comptes des services (à toi)

| Service | À créer | Variables de `.env.production` |
|---|---|---|
| Google AI Studio | Une **nouvelle** clé API Gemini (celle des tests a été vue dans un chat) | `GEMINI_API_KEY` |
| Cloudflare R2 | Un bucket **privé** (pas de domaine public) ; un jeton API « Object Read & Write » limité à ce bucket | `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY` |
| Brevo | Le domaine expéditeur authentifié (enregistrements SPF, DKIM, DMARC à ajouter au DNS) ; une clé SMTP | `SMTP_USERNAME`, `SMTP_PASSWORD`, `EMAIL_FROM` |

Sur R2, ajouter une **règle de cycle de vie** sur le préfixe `backups/` (par exemple :
supprimer après 30 jours) pour que les sauvegardes ne s'accumulent pas.

Brevo gratuit : 300 emails par jour (ils ne servent qu'à la réinitialisation du mot de
passe).

## Étape 3 — Préparer le serveur

```bash
# Docker (méthode officielle)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # puis se reconnecter

# Pare-feu : seulement SSH, HTTP et HTTPS
sudo ufw allow OpenSSH && sudo ufw allow 80,443/tcp && sudo ufw enable

# Le code
sudo mkdir -p /opt/ai-study && sudo chown $USER /opt/ai-study
git clone https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant.git /opt/ai-study
cd /opt/ai-study
```

## Étape 4 — Configuration

```bash
cp .env.production.example .env.production
chmod 600 .env.production
nano .env.production
```
Remplir **toutes** les valeurs vides :
- `DOMAIN`, `WEB_URL`, `CORS_ORIGINS` avec ton domaine ;
- `POSTGRES_PASSWORD` : long et aléatoire (`openssl rand -base64 32`) ;
- les clés de l'étape 2 ;
- `LEGAL_OPERATOR` et `LEGAL_CONTACT_EMAIL` (affichés dans les pages légales,
  voir [legal.md](legal.md)).

L'API et le worker **refusent de démarrer** s'il reste un réglage dangereux ou factice
(cookie non sécurisé, `http://`, mot de passe de base de développement, IA ou recherche
en mode test, stockage local, SMTP sans TLS…). Le message liste chaque problème.

## Étape 5 — Lancement

```bash
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
docker compose -f docker-compose.prod.yml --env-file .env.production ps
docker compose -f docker-compose.prod.yml --env-file .env.production logs -f api worker
```
Le premier lancement construit les images (une dizaine de minutes). Les migrations
s'appliquent au démarrage de l'API. Le premier PDF traité et la première recherche
téléchargent les modèles (quelques Go) dans le volume `model-cache`.

## Étape 6 — Vérifier que tout est vraiment branché

`/api/v1/health/ready` vérifie la base, pgvector et Redis. Pour R2, Brevo et Gemini, il
dit seulement qu'ils sont **configurés**, pas qu'ils répondent. Il faut donc les essayer :

1. `curl https://<domaine>/api/v1/health/ready` → `"status":"ok"`.
2. **R2** : `./deploy/backup.sh` → `backup stored: backups/db/…`. Le fichier doit
   apparaître dans le bucket.
3. **Brevo** : créer un compte sur le site, puis « Mot de passe oublié » → l'email arrive.
4. **Gemini** : importer un PDF et créer un résumé.
5. Ouvrir les pages `/fr/legal/privacy` et `/fr/legal/terms` : plus aucun
   « [à compléter] ».

## Étape 7 — Sauvegardes automatiques

```bash
crontab -e
# chaque nuit à 3 h :
0 3 * * * cd /opt/ai-study && ./deploy/backup.sh >> /var/log/ai-study-backup.log 2>&1
```
Le script fait un `pg_dump` compressé et l'envoie dans `backups/` sur R2. La commande
refuse de stocker autre chose qu'un vrai dump (message d'erreur, flux vide) et relit le
fichier après l'envoi.

**Restaurer** (à tester une fois avant l'ouverture au public) : télécharger le fichier
`.dump` depuis le tableau de bord R2, puis :
```bash
docker compose -f docker-compose.prod.yml --env-file .env.production exec -T postgres \
  pg_restore -U study -d study --clean --if-exists < study-AAAAMMJJ….dump
```

## Étape 8 — Mettre à jour

```bash
cd /opt/ai-study && git pull
docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build
```
Les migrations éventuelles s'appliquent toutes seules. La CI GitHub doit être verte
avant de mettre à jour.

## Application mobile

Construire avec EAS en mettant `EXPO_PUBLIC_API_URL=https://<domaine>/api/v1` et
`EXPO_PUBLIC_WEB_URL=https://<domaine>`. Aucune clé secrète dans l'app.

## Sécurité en place

- En-têtes de sécurité sur l'API (CSP stricte, `nosniff`, refus d'iframe, HSTS) et sur
  le web ; documentation de l'API masquée en production.
- Sur le web, la CSP n'exécute que les scripts de l'application (nonce par page) et
  interdit tout appel vers un autre site ([ADR 0019](decisions/0019-content-security-policy.md)).
- Seul Caddy est exposé (ports 80 et 443) ; PostgreSQL, Redis, l'API et le web restent
  sur le réseau interne Docker.
- TLS vérifié (certificat et nom d'hôte) pour l'envoi d'emails.
- Clés uniquement dans `.env.production` côté serveur (droits `600`).

## Avant l'ouverture au public

Voir [legal.md](legal.md) : relecture juridique, INPDP, mineurs.
