# AI Study Assistant

[![CI](https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant/actions/workflows/ci.yml/badge.svg)](https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant/actions/workflows/ci.yml)

Plateforme **gratuite** qui transforme des cours PDF en résumés clairs, schémas et cartes
mentales, en six langues (français, arabe, anglais, allemand, italien, espagnol), avec
**chaque idée reliée à sa page source**.

> **État : phases 1 (fondations), 2 (authentification) et 3 (import et extraction des PDF) terminées.** Aucun fournisseur
> IA réel n'est connecté : la couche IA tourne sur un fournisseur `mock` clairement
> étiqueté : aucun résumé IA n'est encore produit (phase 4). On peut importer des PDF et
> lire leur texte extrait ; un aperçu des futurs résumés, signalé comme exemple, est sur
> `/fr/preview`. Voir la [roadmap](docs/development-roadmap.md).

## Contenu du dépôt

```text
apps/
  web/            Next.js 16 · Tailwind 4 · shadcn/ui — dashboard en 6 langues, RTL
  mobile/         Expo 58 · Expo Router — app iOS/Android (hors workspaces npm)
packages/
  shared/         Types et constantes partagés (langues, blocs, citations, couleurs)
backend/
  app/            FastAPI · SQLAlchemy 2 · Celery · abstractions IA/stockage/email
  alembic/        Migrations (schéma initial : 17 tables + pgvector)
  tests/          Tests unitaires ; tests/eval/ = futur jeu d'évaluation IA
docs/             Cahier des charges v1.1, exigences, architecture, base, ADR
docker-compose.yml  PostgreSQL 17 + pgvector, Redis, Mailpit (+ api/worker en profil full)
```

## Prérequis

- Node.js 20+ et npm
- Python 3.12 et [uv](https://docs.astral.sh/uv/)
- Docker Desktop (PostgreSQL, Redis, Mailpit)

## Démarrage

```powershell
# 1. Variables d'environnement (valeurs de développement, aucun secret réel)
Copy-Item .env.example .env
Copy-Item .env.example backend/.env

# 2. Services
docker compose up -d postgres redis mailpit

# 3. Backend
cd backend
uv sync
uv run playwright install chromium            # compile les schémas Mermaid (une fois)
uv run alembic upgrade head
uv run uvicorn app.main:app --reload            # http://localhost:8000/docs

# 4. Worker Celery (autre terminal)
cd backend
uv run celery -A app.workers.celery_app worker -Q default,pdf,ai,render --pool=solo

# 5. Web (autre terminal, à la racine)
npm install
npm run dev:web                                 # http://localhost:3000
```

Ouvre http://localhost:3000 : tu arrives sur la connexion. Crée un compte, puis teste
« Mot de passe oublié » : l'email arrive dans Mailpit (http://localhost:8025).
Importe un PDF : le worker Celery doit tourner (étape 4). La première analyse télécharge
les modèles Docling et OCR (quelques centaines de Mo, une seule fois) et prend environ
une minute ; ensuite, compter 3 à 5 s par page.
Une fois le PDF analysé, « Générer le résumé » fonctionne d'abord avec le fournisseur
`mock` (étiqueté « Mode démonstration », ce n'est pas de l'IA). La recherche dans le
cours utilise BGE-M3 en local : jusqu'à 4,3 Go téléchargés une fois, environ 60 s de chargement
au démarrage de l'API et du worker.

### Tester avec Google Gemini

1. Crée une clé sur https://aistudio.google.com/apikey (compte Google du projet).
2. Dans `backend/.env` (jamais dans `apps/web`, jamais commité) :
   `AI_PROVIDER=gemini`, `GEMINI_API_KEY=<ta clé>`, `AI_PROVIDER_MAY_USE_DATA=true`.
3. Redémarre l'API et le worker. `GET /api/v1/ai/status` doit répondre `configured: true`.

Sur l'offre gratuite, Google peut réutiliser les textes envoyés : l'élève doit cocher un
accord avant chaque résumé ([ADR 0009](docs/decisions/0009-ai-provider-gemini-test-mode.md)).
Quota de l'offre gratuite : quelques requêtes par minute ; une erreur 429 est réessayée
trois fois, puis le résumé passe en échec avec un bouton « Réessayer ».

L'aperçu avec données d'exemple reste visible sans compte sur `/fr/preview`.
Tout lancer dans Docker, API et worker compris : `docker compose --profile full up -d`.

## Vérifications

La CI GitHub Actions (`.github/workflows/ci.yml`) lance les mêmes contrôles à chaque push
sur `main` et à chaque pull request : backend (ruff, migrations, tests avec PostgreSQL,
rendu Chromium), web (types, lint, build) et mobile (types, lint).

```powershell
npm run test:backend          # pytest (PostgreSQL doit tourner)
cd backend; uv run pytest -m slow; cd ..   # vrais modèles Docling/OCR, ~5 min
cd backend; uv run ruff check .; cd ..
cd backend; uv run python tests/eval/run_eval.py --provider mock; cd ..   # jeu d'évaluation
npm run typecheck             # TypeScript (web + shared)
npm run lint:web
npm run build:web
```

Disponibilité des services : `GET http://localhost:8000/api/v1/health/ready`. Il indique
l'état de PostgreSQL (et de pgvector) et de Redis, et rapporte l'IA comme `mock`,
`not_configured` (fournisseur choisi sans clé) ou `ok`.

## Principes

- **Aucun secret dans le frontend.** Les clés API vivent uniquement dans les variables
  d'environnement du backend ; le frontend n'appelle jamais un fournisseur IA.
- **Traçabilité.** Chaque bloc de résumé porte une origine (« Du cours » ou « Complément
  IA ») et des citations `{page, chunk_id, bbox}` issues de l'extraction, jamais du modèle.
- **Honnêteté.** Un service non configuré est présenté comme tel (`mock`, bandeau
  d'exemple, « Bientôt »).
- **Confidentialité.** Les PDF des utilisateurs ne servent jamais à entraîner un modèle
  sans consentement explicite.

## Documentation

- [Cahier des charges v1.1](docs/cahier-des-charges-v1.1.md) — source de vérité
- [Exigences](docs/requirements.md) · [Architecture](docs/architecture.md) ·
  [Base de données](docs/database.md) · [Roadmap](docs/development-roadmap.md)
- [Décisions d'architecture](docs/decisions/)
- [Déploiement](docs/deployment.md) · [Conformité légale](docs/legal.md)
- Point ouvert restant du §16 : n° 5 (licence de MinerU), seulement si MinerU est un
  jour utilisé — le projet utilise Docling.
