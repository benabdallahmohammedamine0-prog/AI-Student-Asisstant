# Architecture

## Vue d'ensemble

```text
┌──────────────┐   ┌──────────────┐
│  apps/web    │   │ apps/mobile  │   Next.js 16 / Expo 58
│  (Next.js)   │   │   (Expo)     │   aucun secret, aucun appel IA direct
└──────┬───────┘   └──────┬───────┘
       │  HTTPS /api/v1   │
       └────────┬─────────┘
         ┌──────▼──────┐
         │  backend    │  FastAPI — auth, permissions, quotas, API
         │  (FastAPI)  │
         └──┬───┬───┬──┘
            │   │   └──────────────► StorageProvider (local → S3)
            │   └──────────────────► EmailProvider (Mailpit → SMTP prod)
            │
   ┌────────▼───────┐   ┌─────────┐   ┌───────────────────────────┐
   │ PostgreSQL 17  │   │  Redis  │◄──┤ Celery workers            │
   │ + pgvector     │   │ broker  │   │ queues: default pdf ai    │
   └────────────────┘   └─────────┘   │         render            │
                                      │ → AIProvider (mock → API) │
                                      └───────────────────────────┘
```

## Monorepo

| Dossier | Rôle |
|---|---|
| `apps/web` | Application Next.js (App Router, `cacheComponents`), Tailwind 4, shadcn/ui (Base UI) |
| `apps/mobile` | Application Expo Router — **hors des workspaces npm** ([ADR 0006](decisions/0006-mobile-outside-workspaces.md)) |
| `packages/shared` | Types et constantes partagés : langues, blocs de contenu, citations, jetons de design |
| `backend` | API FastAPI, modèles SQLAlchemy, migrations Alembic, workers Celery |
| `docs` | Cahier des charges, exigences, architecture, décisions (ADR) |

## Backend

```text
backend/app/
  api/        routes HTTP (/api/v1), deps    core/      config, logs, DB, sécurité, CSRF
  services/   logique métier (auth, limitation de débit)
  models/     SQLAlchemy 2.0 typé (17 tables) schemas/   modèles Pydantic d'E/S
  ai/         AIProvider, EmbeddingProvider, cache de génération
  storage/    StorageProvider (LocalStorage)  email/     EmailProvider (SMTP, mémoire)
  workers/    application Celery et tâches    pdf/       extraction (phase 3)
  render/     Mermaid, markmap, export PDF (phases 5–6)
```

**Règles :**

- Les routes ne parlent jamais directement à un fournisseur : elles passent par les
  fabriques `get_ai_provider()`, `get_storage()`, `get_email_provider()`.
- En phase 1, seules les implémentations `mock` (IA, embeddings), `local` (stockage) et
  `smtp`/`memory` (email) existent. La configuration refuse toute autre valeur
  (`Literal[...]`), ce qui empêche de croire qu'un fournisseur réel est branché.
- `/api/v1/health` = vivacité ; `/api/v1/health/ready` = vérifie PostgreSQL, l'extension
  pgvector et Redis, et rapporte l'IA comme `mock`.

## Web

- Toutes les routes vivent sous `app/[lang]/`. `app/[lang]/layout.tsx` est le layout
  racine : il pose `<html lang dir>` et le `DirectionProvider` de Base UI.
- `proxy.ts` (ex-middleware de Next 16) redirige `/` vers `/{langue}` : cookie
  `NEXT_LOCALE`, sinon `Accept-Language`, sinon français.
- Dictionnaires JSON par langue (`i18n/dictionaries/*.json`), chargés côté serveur via
  `next/root-params`. Le français est la référence de forme (`Dictionary = typeof fr`).
- Les 6 langues sont pré-rendues statiquement (`generateStaticParams`).
- Le contenu des cours garde son propre sens d'écriture (`dir="auto"`) : un cours
  français reste LTR dans l'interface arabe ; la page PDF reste toujours LTR.
- Composants du design system propres au produit : `OriginBadge` (couleur + icône +
  texte, jamais la couleur seule) et `CitationChip`.
- Données d'exemple : uniquement dans `lib/preview/sample-data.ts`, signalées à l'écran
  par un bandeau. À supprimer quand l'API fournira les vraies données.

## Authentification (phase 2)

```text
navigateur ──POST /api/v1/auth/login──► Next.js (rewrite) ──► FastAPI
          ◄── Set-Cookie: ai_study_session (HttpOnly, SameSite=Lax) ──┘
page /fr  ──► proxy.ts : cookie présent ? sinon → /fr/login?next=/fr
          ──► lib/auth.ts (serveur) : GET /auth/me avec le cookie → utilisateur
```

- Le navigateur n'appelle que `/api/v1` sur le domaine du site ; l'URL interne de l'API
  (`API_INTERNAL_URL`) ne sert qu'au serveur Next.js.
- Les parties de page qui dépendent de l'utilisateur sont rendues dans un `<Suspense>` :
  le cadre reste pré-rendu (Partial Prerender).
- Détails et alternatives : [ADR 0007](decisions/0007-auth-server-sessions.md).

## Flux cible d'un PDF (phases 3–4)

1. Upload → vérification du type réel et de la taille → SHA-256.
2. Si l'empreinte existe déjà dans `stored_files` → réutilisation (pas de nouveau stockage).
3. Tâche Celery `pdf` : PyMuPDF (couche texte, rendu) puis Docling (structure, positions)
   → `document_pages`, `document_chunks` (bbox normalisées, origine en haut à gauche).
4. Tâche Celery `ai` : clé de cache → si présente, réutilisation ; sinon appel
   `AIProvider`, validation du JSON de blocs, vérification que chaque bloc `document`
   cite un extrait existant, écriture dans `ai_generation_cache` et `ai_usage_logs`.
5. Tâche Celery `render` : validation Mermaid / markmap, export PDF Playwright.

## Décisions

Voir [docs/decisions](decisions/).
