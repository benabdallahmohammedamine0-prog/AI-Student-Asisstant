# Développement local

Guide complet pour lancer le projet sur son PC. Pour une démo rapide à montrer à des amis, voir plutôt `scripts/demo.ps1` (README, section « Try it with friends »).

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
rendu Chromium), web (types, lint, build), mobile (types, lint) et tests de bout en bout.

```powershell
npm run test:backend          # pytest (PostgreSQL doit tourner)
cd backend; uv run pytest -m slow; cd ..   # vrais modèles Docling/OCR, ~5 min
cd backend; uv run ruff check .; cd ..
cd backend; uv run python tests/eval/run_eval.py --provider mock; cd ..   # jeu d'évaluation
npm run typecheck             # TypeScript (web + shared)
npm run lint:web
npm run build:web
```

### Tests de bout en bout (Playwright)

`apps/web/e2e` pilote un vrai navigateur sur toute l'application : inscription, import
d'un PDF (lu par Docling), résumé dont la page « p. 1 » surligne le passage, quiz,
flashcards (FSRS), révision du jour et tuteur (sur un PDF et sur un cours de deux PDF) ; plus la redirection vers la connexion,
l'arabe de droite à gauche et un mauvais mot de passe. L'IA et les embeddings sont en
mode `mock` : aucune clé, et le même résultat à chaque fois.

```powershell
$env:AI_PROVIDER = "mock"; $env:EMBEDDING_PROVIDER = "mock"
.\scripts\demo.ps1 -Local          # toute la pile, avec l'IA de test
cd apps/web; npx playwright install chromium; npx playwright test; cd ../..
```

Chaque test crée son propre compte. En cas d'échec, `npx playwright show-report` ouvre
le rapport, avec la trace pas à pas. Relance ensuite `demo.ps1` sans ces variables pour
revenir à Gemini.

Disponibilité des services : `GET http://localhost:8000/api/v1/health/ready`. Il indique
l'état de PostgreSQL (et de pgvector) et de Redis, et rapporte l'IA comme `mock`,
`not_configured` (fournisseur choisi sans clé) ou `ok`.
