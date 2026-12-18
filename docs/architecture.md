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
  le cadre s'affiche sans attendre. Chaque page est rendue à la demande, pour porter le
  nonce de sa Content-Security-Policy ([ADR 0019](decisions/0019-content-security-policy.md)).
- Détails et alternatives : [ADR 0007](decisions/0007-auth-server-sessions.md).

## Flux d'un PDF (phases 3 et 4 livrées)

1. Upload (`POST /api/v1/documents`) → taille limitée avant lecture (middleware) →
   type réel, intégrité, nombre de pages (pypdfium2) → SHA-256.
2. Si l'empreinte existe déjà dans `stored_files` et que l'extraction est faite →
   document prêt tout de suite ; si elle est en cours → le document attend la même tâche.
3. Tâche Celery `pdf.extract` (file `pdf`), réclamée par un `UPDATE … RETURNING` atomique :
   couche texte (pypdfium2) → choix du modèle OCR → Docling par lots de 8 pages, avec
   progression écrite dans tous les `processing_jobs` qui attendent ce fichier →
   `document_pages` (texte + blocs positionnés) et `document_chunks`
   ([ADR 0008](decisions/0008-pdf-engine-pypdfium2-docling-rapidocr.md)).
4. Le web interroge `GET /api/v1/documents/{id}` toutes les 2,5 s tant que l'analyse dure.
5. Tâche `pdf.embed` (file `pdf`), enchaînée après l'extraction : BGE-M3 encode les
   passages une fois par fichier → `document_chunks.embedding` (1024 dimensions, index
   HNSW). Sert à « Chercher dans ce cours » ([ADR 0010](decisions/0010-embeddings-bge-m3-local.md)).
6. Résumé (`POST /documents/{id}/summaries`) : refus clairs d'abord (document pas prêt,
   IA non configurée, consentement manquant, quota). Clé de cache = SHA-256(empreinte du
   PDF, tâche, paramètres, version de l'extracteur, `PROMPT_VERSION`, modèle) → si la
   sortie existe, résumé prêt tout de suite ([ADR 0011](decisions/0011-shared-generation-cache.md)).
7. Sinon tâche Celery `ai.summary` (file `ai`) : verrou Redis par clé → prompt avec les
   passages étiquetés `[c12 | page 3]` → `AIProvider` (Gemini, sortie JSON imposée par
   schéma, [ADR 0009](decisions/0009-ai-provider-gemini-test-mode.md)) → **validation
   serveur** : sections attendues, chaque citation retrouvée mot pour mot (ou à 80 %)
   dans le passage cité, page et zone recopiées depuis l'extraction, blocs sans preuve
   reclassés en « Complément IA » → `ai_generation_cache`, `ai_usage_logs`, `summaries`.
   Erreurs 429/5xx : 3 essais espacés, puis échec avec un code lisible.
8. Le web interroge `GET /summaries/{id}` toutes les 3 s ; la visionneuse PDF (react-pdf)
   reçoit page et zone d'une citation et encadre le passage.
9. Schémas et carte mentale (`POST /summaries/{id}/visuals`) : mêmes refus et même cache
   que le résumé. Tâche `ai.visuals` : un appel IA à partir du résumé validé → contrôles
   statiques du code Mermaid → compilation dans Chromium (Playwright, page hors ligne,
   Mermaid figé dans `app/render/vendor`) → jusqu'à 2 demandes de réparation → carte
   mentale Markdown transformée en arbre et vérifiée → `visual_content`
   ([ADR 0012](decisions/0012-visuals-mermaid-chromium-markmap.md)).
10. Quiz et flashcards (`POST /summaries/{id}/revision`) : mêmes refus et même cache.
    Tâche `ai.revision` : un appel IA → chaque question et carte doit citer des blocs du
    résumé, sinon elle est retirée ; le serveur mélange les réponses et calcule le score
    (`POST /quizzes/{id}/attempts`) ([ADR 0014](decisions/0014-quiz-flashcards-server-checked.md)).
11. Export PDF (`POST /summaries/{id}/exports`) : tâche `render.export_pdf` → gabarit
    HTML échappé, polices Noto intégrées, page hors ligne, schémas dessinés par le même
    Mermaid, PDF A4 par Chromium → stockage → `GET /exports/{id}/file`
    ([ADR 0005](decisions/0005-pdf-export-playwright.md)).

## Décisions

Voir [docs/decisions](decisions/).
