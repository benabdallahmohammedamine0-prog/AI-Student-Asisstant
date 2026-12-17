# 0018 — Répétition espacée des flashcards avec FSRS

**Statut :** acceptée le 18/12/2026. Met en œuvre l'idée 7 du backlog (§15 du cahier des
charges) et remplace la marque manuelle « Je savais ».

## Contexte
Les flashcards n'avaient qu'une marque « sue / à revoir » posée par l'étudiant. Rien ne
disait quand revoir une carte. La recherche de décembre 2026 (§15) cite la répétition
espacée comme le principal avantage possible face à NotebookLM, et nomme FSRS
(open-spaced-repetition, licence MIT).

## Décision
- **Bibliothèque py-fsrs (MIT), côté serveur.** Après chaque carte, l'étudiant répond
  « À revoir », « Difficile », « Bien » ou « Facile » ; `POST /flashcards/{id}/reviews`
  met à jour l'état de mémoire de la carte (`fsrs_card`) et sa prochaine date
  (`due_at`). Paramètres par défaut de FSRS 6 (rétention visée 90 %).
- **Le serveur décide, avec son horloge.** L'API renvoie `is_due` et, pour chaque
  réponse, l'intervalle qu'elle donnerait (`next_intervals`). Une horloge de téléphone
  fausse ne change donc rien, et web et mobile affichent les mêmes intervalles.
- **Pas de « fuzzing ».** FSRS peut décaler un peu les dates pour étaler les révisions ;
  nous le coupons pour que l'intervalle écrit sur le bouton soit exactement celui
  obtenu.
- **Une carte jamais révisée est due tout de suite** (`due_at` vide). Pas de limite de
  nouvelles cartes par jour : les paquets font une quinzaine de cartes.
- **Séance.** Les cartes dues passent une à une. Une carte qui revient dans moins de
  20 minutes (« À revoir », étapes d'apprentissage) repasse en fin de séance ; les autres
  sortent. « Toutes les cartes » permet toujours de feuilleter le paquet.
- **Révision du jour.** `GET /revision/due` renvoie les cartes dues de tous les cours
  (d'abord les révisions en retard, puis les nouvelles), au plus 50 à la fois, avec le
  total. Page `/practice/today` sur le web, écran « Révision du jour » sur mobile,
  annoncé sur la liste des quiz et l'accueil mobile.
- **`known` reste, mais c'est FSRS qui le pose** : vrai quand la carte a quitté les
  étapes d'apprentissage. La migration remet toutes les marques à faux : l'ancienne
  marque n'était pas une révision.

## Conséquences
- Le calendrier est personnel, comme les scores : il n'entre jamais dans le cache
  partagé. Régénérer le quiz et les flashcards d'un résumé repart de cartes neuves.
- On ne garde pas l'historique des réponses, seulement l'état FSRS. Optimiser les
  paramètres de FSRS pour chaque étudiant demanderait cet historique : ce sera une table
  à ajouter si on le veut un jour.
- Les intervalles sont affichés par le web avec `Intl.NumberFormat` ; le mobile utilise
  ses propres textes, car Hermes ne garantit pas les unités d'`Intl` sur Android.
