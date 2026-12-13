# 0011 — Cache des générations partagé entre utilisateurs

**Statut :** acceptée le 13/12/2026 par le porteur du projet (§16 n° 6).

## Décision
- Clé = SHA-256 de (empreinte du PDF, tâche, langue, niveau, longueur, version de
  l'extracteur, `PROMPT_VERSION`, modèle). Une sortie validée est stockée dans
  `ai_generation_cache` et servie à tout élève qui demande la même chose.
- Pendant une génération, un verrou Redis par clé empêche deux workers de payer deux fois
  le même appel : le second attend puis lit le cache.
- Seule la sortie d'origine est en cache : les modifications d'un élève restent dans son
  résumé (`summaries.is_edited`).
- Les hits sont journalisés (`ai_usage_logs.cache_hit = true`) et ne comptent pas dans le
  quota de l'élève.

## Conséquences
- 30 élèves avec le même cours et les mêmes réglages = 1 appel IA (critère §11.3, vérifié
  par les tests).
- Canal auxiliaire faible : une réponse instantanée révèle qu'un fichier identique a déjà
  été résumé. À mentionner dans la politique de confidentialité (phase 8).
