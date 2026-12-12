# 0004 — pgvector dans le même PostgreSQL

**Statut :** acceptée ; dimension du vecteur en attente (§16 n° 3)

## Contexte
La recherche sémantique (tuteur, extraits pertinents) a besoin d'embeddings. Le volume
attendu au lancement est modeste.

## Décision
Extension `vector` dans la base principale (image `pgvector/pgvector:pg17`), activée par
la migration initiale. La colonne `document_chunks.embedding` sera ajoutée en phase 4,
quand le modèle d'embeddings (et donc la dimension) sera choisi. Le modèle doit gérer
l'arabe (BGE-M3 est le candidat open source).

## Conséquences
- Un seul système à sauvegarder et à sécuriser ; jointures directes avec les droits
  d'accès.
- Une base vectorielle dédiée ne sera envisagée que si les volumes l'exigent.
