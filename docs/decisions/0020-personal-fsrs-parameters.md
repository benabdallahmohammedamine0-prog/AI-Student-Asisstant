# 0020 — Historique des révisions et paramètres FSRS personnels

**Statut :** acceptée le 18/12/2026. Complète l'[ADR 0018](0018-spaced-repetition-fsrs.md),
qui ne gardait pas l'historique.

## Contexte
FSRS prévoit quand une carte va être oubliée, avec des paramètres calés sur une mémoire
moyenne. py-fsrs sait les recalculer pour une personne, à partir de ses réponses.

## Décision
- **Chaque réponse est gardée** dans `flashcard_reviews` : date, réponse, numéro de la
  révision, jours écoulés. Aucun contenu de cours. Ces lignes disparaissent avec la
  carte (cours supprimé, flashcards régénérées) et avec le compte.
- **Un calcul par étudiant, avec ses seules réponses**, pour lui seul. Le worker le lance
  après 720 révisions utiles (faites un autre jour que la précédente), puis toutes les
  128, ou un quart de plus que la dernière fois. Résultat dans `fsrs_profiles`.
- **Le résultat brut de py-fsrs n'est pas appliqué tel quel.** L'écart avec les
  paramètres par défaut est divisé par deux. Il est calculé quatre fois, en mettant de
  côté un quart des cartes différent à chaque fois, et n'est adopté (moyenne des quatre)
  que s'il prédit mieux les cartes mises de côté, d'au moins 0,001 en moyenne. Sinon
  l'étudiant garde les paramètres par défaut.
- **L'étudiant le voit** sur la page « Révision du jour » : révisions restantes, puis
  « calendrier adapté à ta mémoire ».

## Pourquoi ces garde-fous
Mesures sur des étudiants simulés (6 mois de révisions), erreur de prédiction sur des
révisions jamais vues, en dix-millièmes (positif = mieux que les paramètres par défaut).

Résultat brut de py-fsrs, 110 ou 250 cartes, 6 étudiants par ligne : de −59 à 0 pour une
mémoire moyenne, jusqu'à −140 pour un étudiant qui retient mieux. Il apprend aussi le
hasard.

Règle retenue, 130 ou 300 cartes, 12 étudiants par ligne :

| Mémoire simulée | Adopté | Pire cas | Gain moyen |
|---|---|---|---|
| Moyenne | 0 sur 12 | aucun | 0 |
| Oublie plus vite au début | 5 sur 12 | +7 | +8 |
| Retient mieux au début | 8 sur 12 | −1 | +13 |
| Progresse moins à chaque succès | 12 sur 12 | +46 | +61 |
| Progresse plus à chaque succès | 9 sur 12 | −21 | +21 |

Avec un seul quart mis de côté, la règle adoptait parfois des paramètres pour une mémoire
moyenne. Ces réglages ont été choisis sur ces simulations, pas sur de vrais étudiants :
à revoir quand il y aura de vraies données.

## Conséquences
- Avec une quinzaine de cartes par résumé, 720 révisions utiles demandent des mois
  d'usage régulier. Avant cela, rien ne change.
- Les cartes déjà révisées avant cette version ne comptent pas : leur début manque.
- Un calcul prend le worker pendant une minute environ ; l'historique pris en compte est
  limité aux 3 000 dernières révisions environ.
- L'état de mémoire des cartes n'est pas recalculé : les nouveaux paramètres agissent à
  partir de la réponse suivante.
