# 0001 — Celery + Redis pour les traitements longs

**Statut :** acceptée (cahier des charges v1.1, §2 et §8.6)

## Contexte
L'extraction Docling, l'OCR, les appels IA et l'export PDF prennent de quelques secondes à
plusieurs minutes. Ils ne peuvent pas tourner dans une requête HTTP.

## Décision
Celery avec Redis comme broker. Quatre files : `default`, `pdf`, `ai`, `render`, pour
dimensionner séparément les workers gourmands en CPU (pdf, render) et ceux qui attendent
le réseau (ai). Réglages : `acks_late`, `prefetch_multiplier=1`, sérialisation JSON.
L'avancement est écrit dans `processing_jobs` (`stage`, `progress`), pas dans le backend
de résultats de Celery.

## Conséquences
- Une tâche peut être rejouée si un worker meurt : les tâches doivent être idempotentes
  (le SHA-256 et la clé de cache y aident).
- Redis devient un service obligatoire, déjà présent dans Docker Compose.
- Alternatives écartées : `BackgroundTasks` de FastAPI (pas de reprise, pas de file
  séparée), RQ et Dramatiq (écosystème plus petit, moins de documentation).
