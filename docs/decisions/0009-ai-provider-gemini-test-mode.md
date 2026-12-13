# 0009 — Gemini pour les tests, avec consentement explicite

**Statut :** acceptée le 13/12/2026 par le porteur du projet (§16 n° 2).

## Contexte
Le résumé (phase 4) demande un modèle de langue bon en arabe et en français, capable de
renvoyer un JSON structuré. La plateforme est gratuite pour les élèves (§10.2).

## Décision
- `AIProvider` gagne une implémentation `GeminiProvider` (SDK officiel `google-genai`).
  Modèle configurable (`GEMINI_MODEL`, `gemini-3.8-flash` par défaut, version stable).
- La sortie est forcée au format du schéma JSON des blocs (`response_json_schema`),
  puis **revérifiée par le serveur** (§6.4) : l'IA cite une étiquette de passage et une
  courte citation ; le serveur vérifie la citation et prend page et zone dans l'extraction.
- La clé `GEMINI_API_KEY` reste côté serveur. Sans clé, l'API répond `ai_not_configured` :
  rien n'est simulé.
- **Offre gratuite = mode test.** Les conditions de Google indiquent que les contenus de
  l'offre gratuite peuvent servir à améliorer ses produits (pas l'offre payante). Tant
  que `AI_PROVIDER_MAY_USE_DATA=true`, l'élève voit un avertissement et doit cocher une
  case avant tout envoi ; l'heure de l'accord est enregistrée (`summaries.data_use_accepted_at`).
  Seul le texte extrait est envoyé, jamais le nom ou l'email.
- Quota : 10 générations réelles par élève et par jour (configurable) ; un résultat
  servi depuis le cache ne compte pas. Chaque appel est journalisé dans `ai_usage_logs`.
- Erreurs 429 / 5xx / délai dépassé : 3 tentatives (30 s, puis 60 s), puis échec propre
  avec un code affiché à l'élève et un bouton « Réessayer ».

## Conséquences
- Le quota gratuit de Gemini est faible (quelques requêtes par minute, quelques dizaines
  par jour selon le modèle, à lire dans AI Studio) : un résumé = un seul appel, tout le
  cours dans le contexte (≈ 150 000 jetons au plus).
- Avant d'ouvrir le service à de vrais élèves : passer à l'offre payante (ou à un autre
  fournisseur), mettre `AI_PROVIDER_MAY_USE_DATA=false`, relancer le jeu d'évaluation.
- Un changement de modèle ou de prompt (`PROMPT_VERSION`) change la clé de cache.
