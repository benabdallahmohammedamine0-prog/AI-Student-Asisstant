# 0010 — Embeddings BGE-M3 en local

**Statut :** acceptée le 13/12/2026 par le porteur du projet (§16 n° 3).

## Décision
- `BAAI/bge-m3` (licence MIT), via `sentence-transformers`, sur le serveur. Vecteurs
  normalisés de 1024 dimensions dans `document_chunks.embedding` (pgvector), index HNSW
  en distance cosinus (migration `0004`).
- Calcul une fois par fichier (tâche `pdf.embed`, après l'extraction), partagé par tous
  les documents qui pointent vers ce fichier. Au démarrage, le worker rattrape les
  fichiers sans embeddings (`pdf.embed_backlog`).
- Utilisation en phase 4 : « Chercher dans ce cours » (`GET /documents/{id}/search`).
  Le tuteur IA s'en servira ensuite.

## Mesures (CPU, Windows)
- Disque : 2,2 Go (poids d'origine) + 2,1 Go (conversion safetensors téléchargée par
  `transformers`) = 4,3 Go une fois ; chargement ≈ 60 s ; ≈ 1,3 à 1,8 Go de mémoire par processus.
- 40 passages courts : 2,6 s. Un fichier de 2 passages : 0,9 s une fois le modèle chargé.
- Qualité sur 5 passages fr/ar : les 4 questions de test trouvent le bon passage, y compris
  une question en anglais vers un passage en arabe (score 0,66 contre ≤ 0,42).

## Conséquences
- Le texte des cours ne quitte pas le serveur pour cette étape.
- L'API charge aussi le modèle pour transformer la question (première recherche ≈ 60 s).
  Si la mémoire manque en production, déplacer l'encodage des questions vers le worker.
- Le dépôt officiel ne fournit que `pytorch_model.bin` ; `transformers` télécharge une
  conversion `safetensors` (format sans exécution de code). Une fois le cache rempli,
  mettre `HF_HUB_OFFLINE=1`.
- Changer de modèle = nouvelle migration (dimension) et recalcul des embeddings.
