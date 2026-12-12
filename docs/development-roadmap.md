# Roadmap de développement

Reprise du §12 du cahier des charges, avec l'état réel du dépôt.

| Phase | Livrable | État |
|---|---|---|
| 1 | Fondations : monorepo, Docker Compose, abstractions mock/local, Celery, design system, dashboard | **Terminée** (voir ci-dessous) |
| 2 | Authentification (email + mot de passe), réinitialisation via Mailpit, tables appliquées | À faire |
| 3 | Upload, SHA-256 et déduplication, PyMuPDF + Docling, `document_pages`, workers et progression | À faire |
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
  santé et disponibilité, 20 tests.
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

## Prochaine étape : phase 2

1. Endpoints `POST /auth/register`, `/auth/login`, `/auth/logout`, `/auth/password/forgot`,
   `/auth/password/reset`. Proposition à valider : session par cookie `HttpOnly` plutôt qu'un jeton stocké dans le navigateur (le §10.1 laisse le choix).
2. Limitation de débit sur connexion et réinitialisation.
3. Email de réinitialisation envoyé à Mailpit ; lien à usage unique, expiration courte.
4. Pages web : inscription, connexion, mot de passe oublié, dans les 6 langues.
5. Tests : parcours complet, jeton réutilisé refusé, isolation entre utilisateurs.
