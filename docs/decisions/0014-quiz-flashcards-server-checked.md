# 0014 — Quiz et flashcards vérifiés et corrigés par le serveur

**Statut :** acceptée le 13/12/2026 (phase 6). Applique §4.8 du cahier des charges.

## Décision
- **Entrée = le résumé validé** (comme les schémas, ADR 0012) : un seul appel IA produit
  5 à 10 questions à 4 choix et 6 à 15 flashcards, selon la taille du résumé.
- **Traçabilité obligatoire** : chaque élément cite les blocs du résumé (`source_blocks`)
  ; un élément sans bloc connu est retiré. Les pages affichées viennent de ces blocs,
  donc des citations déjà vérifiées du résumé.
- **Contrôles** : exactement 4 choix distincts (sans tenir compte de la casse), une seule
  bonne réponse d'index valide, longueurs bornées. Moins de 3 questions ou 3 cartes
  valides : la génération échoue (`revision_invalid`) et peut être relancée.
- **Le serveur place la bonne réponse** : les modèles la mettent souvent en premier. Le
  mélange est déterministe (graine = question), pour que le cache partagé donne le même
  ordre à tout le monde.
- **Score calculé par le serveur** (`POST /quizzes/{id}/attempts`) à partir du quiz
  enregistré. La bonne réponse est envoyée avec le quiz pour corriger chaque question
  aussitôt, comme sur une feuille d'exercices : ce n'est pas un examen.
- **Données personnelles hors du cache** : scores, nombre d'essais et cartes « sues »
  appartiennent à l'élève ; le cache partagé ne contient que les questions et les cartes.
- La répétition espacée (FSRS) reste dans le backlog (annexe B, idée 7).
