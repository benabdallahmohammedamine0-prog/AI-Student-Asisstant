# Base de données

PostgreSQL 17 + pgvector (image `pgvector/pgvector:pg17`). Schéma géré par Alembic
(`backend/alembic/versions/` : `0001` schéma initial, `0002` sessions, `0003` extraction).

## Conventions

- Clés primaires UUID (`id`), `created_at` partout, `updated_at` sur les entités modifiables.
- Noms de contraintes déterministes (`pk_`, `fk_`, `uq_`, `ix_`, `ck_`), pour des
  migrations stables.
- Énumérations stockées en `VARCHAR(32)` + contrainte `CHECK` (pas d'enum natif
  PostgreSQL : ajouter une valeur ne demande qu'une migration simple).
- `JSONB` pour les blocs de résumé, citations et zones (bbox).

## Tables (19, colonnes ajoutées en phases 3 à 6)

| Domaine | Tables |
|---|---|
| Comptes | `users`, `user_preferences`, `password_reset_tokens`, `user_sessions` (phase 2) |
| Cours et fichiers | `courses`, `documents`, `stored_files`, `document_pages`, `document_chunks` |
| Apprentissage | `summaries`, `chapters`, `visual_content`, `quizzes`, `flashcards`, `flashcard_reviews`, `fsrs_profiles`, `summary_exports` (phase 6) |
| Exploitation | `processing_jobs`, `ai_generation_cache`, `ai_usage_logs`, `content_reports` |

## Relations

```text
users 1─1 user_preferences          users 1─N password_reset_tokens
users 1─N user_sessions
users 1─N courses 1─N documents     users 1─N ai_usage_logs
stored_files 1─N documents          stored_files 1─N document_pages
stored_files 1─N document_chunks    documents 1─N processing_jobs
documents 1─N summaries 1─N chapters | visual_content | quizzes | flashcards 1─N flashcard_reviews
summaries 1─N content_reports       users 1─N content_reports
```

## Règles importantes

- **Extraction partagée (migration `0003`).** `stored_files` porte l'état de l'extraction
  (`extraction_status`, `extraction_error`, `extractor_version`, `detected_language`) ;
  `document_pages` porte la taille de la page et `blocks` (JSONB) : type, texte, niveau
  de titre, lignes de tableau et zone `[gauche, haut, droite, bas]` en points PDF, origine
  en haut à gauche. Quand plus aucun document ne pointe vers un fichier, le fichier, ses
  pages et ses passages sont supprimés.
- **Fichiers partagés par contenu.** `stored_files.sha256` est unique : deux
  utilisateurs qui importent le même PDF partagent le fichier physique, ses pages et ses
  extraits, mais chacun a sa propre ligne `documents`. Les tables partagées ne sont
  **jamais** lues directement : toujours via un `documents` de l'utilisateur connecté.
- `documents.stored_file_id` est en `ON DELETE RESTRICT` : un fichier n'est supprimé que
  lorsqu'aucun document ne le référence plus (§10.1).
- `documents.user_id` est dénormalisé pour filtrer par propriétaire sans jointure.
- `user_sessions` ne contient que l'empreinte SHA-256 du jeton de session, son expiration
  et la date de dernière activité ; la déconnexion supprime la ligne ([ADR 0007](decisions/0007-auth-server-sessions.md)).
- `password_reset_tokens` ne contient que l'empreinte SHA-256 du jeton, son expiration et
  sa date d'utilisation (usage unique).
- `ai_usage_logs.user_id` passe à `NULL` si le compte est supprimé : les statistiques de
  coût restent, sans donnée personnelle.
- **Embeddings (migration `0004`).** `document_chunks.embedding vector(1024)` (BGE-M3,
  [ADR 0010](decisions/0010-embeddings-bge-m3-local.md)), index HNSW `vector_cosine_ops` ;
  état par fichier dans `stored_files.embedding_status` / `embedding_error`.
  Changer de modèle = nouvelle migration et recalcul.
- **Résumés (migration `0004`).** `summaries` gagne `status` (pending, running, done,
  failed), `error_code`, `cache_key`, `from_cache`, `started_at`, `finished_at` et
  `data_use_accepted_at` (heure de l'accord de l'élève quand le fournisseur peut
  réutiliser les données, [ADR 0009](decisions/0009-ai-provider-gemini-test-mode.md)).
  `content` garde la sortie validée ; une modification d'élève marque le bloc `edited` et
  `is_edited`, sans toucher `ai_generation_cache`.
- **Schémas et cartes mentales (migration `0005`).** `summaries.visuals_status`,
  `visuals_error_code`, `visuals_cache_key`, `visuals_data_use_accepted_at`,
  `visuals_started_at`, `visuals_finished_at`. `visual_content` gagne `position`,
  `caption`, `attempts` (compilations essayées) et `edited_source` (arbre modifié par
  l'élève ; `source` garde la version générée). `is_valid = false` : gardé pour le
  diagnostic, jamais renvoyé au web.
- **Quiz, flashcards et export PDF (migration `0006`).** `summaries.revision_status`,
  `revision_error_code`, `revision_cache_key`, `revision_data_use_accepted_at`,
  `revision_started_at`, `revision_finished_at` (même modèle que les schémas).
  `quizzes` gagne `last_score`, `best_score`, `attempts` ; `flashcards` gagne `position`
  et `known` (« je savais »). Ces valeurs sont personnelles : elles ne vont jamais dans le
  cache partagé. Nouvelle table `summary_exports` (statut, clé de stockage, taille, nombre
  de pages) : seul le dernier export d'un résumé est gardé ; son fichier est supprimé avec
  le résumé, le document, le cours ou le compte.
- **Historique des révisions (migration `0010`).** `flashcard_reviews` : une ligne par
  réponse (date, réponse de 1 à 4, numéro, jours écoulés), effacée avec la carte ou le
  compte. `fsrs_profiles` : paramètres FSRS calculés pour un étudiant, `null` si ceux par
  défaut prédisent aussi bien ([ADR 0020](decisions/0020-personal-fsrs-parameters.md)).
- **Cache partagé.** `ai_generation_cache.cache_key` est unique ; la sortie y est copiée
  vers chaque résumé qui la demande ([ADR 0011](decisions/0011-shared-generation-cache.md)).

## Commandes

```powershell
cd backend
uv run alembic upgrade head          # appliquer
uv run alembic upgrade head --sql    # voir le SQL sans base
uv run alembic revision --autogenerate -m "message"
```
