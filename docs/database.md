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

## Tables (18, colonnes ajoutées en phase 3)

| Domaine | Tables |
|---|---|
| Comptes | `users`, `user_preferences`, `password_reset_tokens`, `user_sessions` (phase 2) |
| Cours et fichiers | `courses`, `documents`, `stored_files`, `document_pages`, `document_chunks` |
| Apprentissage | `summaries`, `chapters`, `visual_content`, `quizzes`, `flashcards` |
| Exploitation | `processing_jobs`, `ai_generation_cache`, `ai_usage_logs`, `content_reports` |

## Relations

```text
users 1─1 user_preferences          users 1─N password_reset_tokens
users 1─N user_sessions
users 1─N courses 1─N documents     users 1─N ai_usage_logs
stored_files 1─N documents          stored_files 1─N document_pages
stored_files 1─N document_chunks    documents 1─N processing_jobs
documents 1─N summaries 1─N chapters | visual_content | quizzes | flashcards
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
- **Colonne vecteur reportée en phase 4.** Sa dimension dépend du modèle d'embeddings,
  qui est un point ouvert (§16 n° 3). La migration initiale active déjà l'extension
  `vector`.

## Commandes

```powershell
cd backend
uv run alembic upgrade head          # appliquer
uv run alembic upgrade head --sql    # voir le SQL sans base
uv run alembic revision --autogenerate -m "message"
```
