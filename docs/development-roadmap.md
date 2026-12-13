# Roadmap de développement

Reprise du §12 du cahier des charges, avec l'état réel du dépôt.

| Phase | Livrable | État |
|---|---|---|
| 1 | Fondations : monorepo, Docker Compose, abstractions mock/local, Celery, design system, dashboard | **Terminée** (voir ci-dessous) |
| 2 | Authentification (email + mot de passe), réinitialisation via Mailpit, tables appliquées | **Terminée** |
| 3 | Upload, SHA-256 et déduplication, pypdfium2 + Docling + OCR, `document_pages`, workers et progression | **Terminée** |
| 4 | Résumé IA en blocs avec origine et citations, cache, `ai_usage_logs`, visionneuse PDF, embeddings, jeu d'évaluation v0 | À faire — demande les décisions §16 n° 2, 3 et 6 |
| 5 | Schémas Mermaid validés, mind maps markmap + React Flow | À faire |
| 6 | Export PDF Playwright (RTL, polices arabes, SVG), outils de révision | À faire |
| 7 | Application mobile Expo | Squelette seulement |
| 8 | Tests, sécurité, conformité légale, S3 et email de production, déploiement | À faire — demande les décisions §16 n° 1, 4 et 9 |

## Phase 1 — ce qui est livré

- Monorepo npm (web + shared), mobile autonome, backend Python géré par uv.
- Docker Compose : PostgreSQL 17 + pgvector, Redis 7, Mailpit ; `api` et `worker` sous le
  profil `full`.
- Backend : configuration typée, 17 modèles et migration initiale, abstractions IA /
  embeddings / stockage / email (mock ou local), Celery (4 files, tâche `system.ping`),
  santé et disponibilité, 20 tests (38 après la phase 2, 74 après la phase 3).
- Web : routes localisées en 6 langues, RTL, thème clair/sombre, design system (badge
  d'origine, puce de citation), dashboard responsive avec données d'exemple signalées et
  état vide.

## Phase 1 — vérifié sur l'environnement réel

- Migration appliquée sur PostgreSQL 17 : 17 tables, `vector` 1.0.0, 14 contraintes CHECK,
  aucun écart entre les modèles et la base ; une valeur invalide est bien refusée.
- `/api/v1/health/ready` : base `ok` (pgvector activé), Redis `ok`, IA `mock`.
- Celery : une tâche envoyée dans chacune des 4 files est exécutée une seule fois.
- Mailpit : un email envoyé par `EmailProvider` arrive dans la boîte de test.

## Phase 1 — ce qui n'est pas fait (volontairement)

- Aucun fournisseur IA réel ; aucune clé API.
- Aucune authentification réelle ; l'avatar et le nom sont des données d'exemple.
- Le bouton « Importer un cours » explique que l'import arrive en phase 3.

## Phase 2 — ce qui est livré

- API : `POST /auth/register`, `/auth/login`, `/auth/logout`, `/auth/password/forgot`,
  `/auth/password/reset`, `GET /auth/me` ([ADR 0007](decisions/0007-auth-server-sessions.md)).
- Sessions serveur (`user_sessions`, migration `0002`) dans un cookie `HttpOnly`,
  `SameSite=Lax` ; contrôle d'origine contre le CSRF ; limitation de débit Redis.
- Email de réinitialisation dans la langue de l'utilisateur (6 langues, arabe en RTL),
  lien à usage unique de 30 minutes ; la réussite déconnecte toutes les sessions.
- Web : connexion, inscription, mot de passe oublié, nouveau mot de passe, en 6 langues ;
  dashboard réservé aux comptes connectés (prénom réel, état vide réel) ; menu du compte
  avec déconnexion ; l'aperçu avec données d'exemple reste public sur `/{langue}/preview`.
- Tests : 38 tests backend, dont 18 sur l'authentification contre un vrai PostgreSQL
  (base `study_test` construite par les migrations Alembic).
- Vérifié dans le navigateur : inscription, déconnexion, email reçu dans Mailpit,
  réinitialisation, lien refusé à la 2ᵉ utilisation, ancien mot de passe refusé,
  connexion en arabe.

## Phase 2 — points laissés ouverts

- **Mineurs (§16 n° 1)** : l'inscription ne demande ni âge ni consentement parental.
  Ce choix juridique doit être fait avant le lancement public.
- **Vérification de l'adresse email** : non demandée par le cahier des charges ; un compte
  est utilisable dès l'inscription. À décider (utile contre les comptes jetables).
- **Suppression de compte** (§10.1) : prévue avec la gestion des documents (phase 3).

## Phase 3 — ce qui est livré

- API : cours (liste, détail, renommage, suppression), documents (import, état,
  pages extraites, fichier, relance, suppression), suppression de compte avec mot de passe.
- Import : taille bornée avant lecture, type réel et intégrité vérifiés (pypdfium2),
  50 Mo et 300 pages au plus, 30 imports par heure et par compte, SHA-256 et
  déduplication (un fichier identique n'est stocké et analysé qu'une fois).
- Extraction (tâche Celery `pdf.extract`) : couche texte, OCR pleine page pour les scans
  (modèle arabe ou latin choisi automatiquement), structure Docling (titres, listes,
  tableaux) avec positions, pages sans texte signalées, passages par section, langue
  détectée. Tâche idempotente, reprise si un worker meurt.
- Web : import par bouton ou glisser-déposer avec barre d'envoi ; « Mes cours » avec
  recherche ; page du cours ; page « Texte extrait » qui suit l'analyse en direct ;
  « Paramètres » avec suppression du compte. Six langues, arabe en RTL.
- Tests : 70 tests rapides + 4 tests lents qui lancent les vrais modèles sur des PDF
  français et arabes, en texte et scannés (`uv run pytest -m slow`).
- Vérifié de bout en bout (navigateur + worker Celery + PostgreSQL) : scan français,
  scan arabe, fichier abîmé refusé, même PDF renommé prêt instantanément, mobile en arabe.
- Mesures et choix : [ADR 0008](decisions/0008-pdf-engine-pypdfium2-docling-rapidocr.md).

## Phase 3 — limites connues

- Formules gardées en texte (pas encore de LaTeX) ; qualité OCR arabe à mesurer sur de
  vrais cours scannés ; environ 3 à 5 s par page sur CPU.

## Prochaine étape : phase 4

Résumé IA en blocs avec origine et citations, cache, `ai_usage_logs`, visionneuse PDF,
embeddings. Demande les décisions §16 n° 2 (fournisseur IA), 3 (modèle d'embeddings)
et 6 (cache partagé).
