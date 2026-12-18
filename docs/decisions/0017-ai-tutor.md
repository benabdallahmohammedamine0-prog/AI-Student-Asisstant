# 0017 — Tuteur IA : questions asynchrones, réponses sourcées

**Statut :** acceptée le 17/12/2026. Met en œuvre le §4.7 du cahier des charges.

## Contexte
Le §4.7 prévoit un tuteur qui répond aux questions de l'étudiant à partir de son cours,
avec « plus simple » et « un exemple », et qui dit clairement quand la réponse ne vient
pas du PDF. Les passages du cours sont déjà indexés (BGE-M3, pgvector) pour la recherche.

## Décision
- **Une ligne par échange** (`tutor_turns`) : question, mode, passages utilisés, réponse.
  Même circuit que les résumés : l'API vérifie accès, accord et quota, enregistre la
  question en attente et la confie au worker (file « ai ») ; le client interroge l'état
  toutes les 2,5 s. Une seule question en cours par étudiant.
- **Le worker choisit les passages** (les 6 plus proches de la question) et les garde sur
  la ligne. « Plus simple » et « Un exemple » réutilisent exactement ces passages : la
  reformulation reste sur le même contenu.
- **Mêmes preuves que les résumés (§6.4)** : chaque bloc « Du cours » doit citer un
  passage et une phrase exacte ; le serveur retrouve la page et le cadre à surligner
  dans l'extraction. Un bloc sans preuve devient « Complément IA ». Si aucun bloc n'est
  prouvé, la réponse est marquée « hors du cours ».
- **Pas de cache partagé** : une question est personnelle, contrairement à un résumé.
- **Même quota quotidien** que les autres générations ; chaque question compte pour une.
- La question et les passages sont transmis au modèle comme données, jamais comme
  instructions ; la question est limitée à 1 000 caractères.

## Conséquences
- Les questions sont des données personnelles : la politique de confidentialité les
  mentionne, l'étudiant peut effacer une conversation, et la suppression du compte ou du
  PDF les efface (clé étrangère en cascade).
- Pas de réponse en flux (streaming) : la réponse s'affiche d'un bloc, après
  vérification des citations. C'est le prix de la vérification serveur.
- L'application mobile a le même tuteur (mêmes routes d'API). Ses pages citées ouvrent
  le lecteur PDF de l'application, passage surligné.

## Complément du 18/12/2026 : le tuteur sur tout un cours
- Une question porte sur **un PDF ou sur tous les PDF d'un cours** (`document_id` ou
  `course_id`, jamais les deux : contrainte en base). Les deux conversations sont séparées.
- Pour un cours, le worker prend les **10 passages les plus proches** parmi les PDF déjà
  indexés. Un PDF encore en analyse est ignoré, il n'empêche pas de poser la question.
- **Chaque citation indique son PDF**, car les numéros de page se répètent d'un fichier à
  l'autre. Le serveur cherche la page et le cadre dans ce PDF-là.
- Les **noms de fichiers ne sont pas envoyés à l'IA** (ils peuvent contenir un nom) : elle
  voit « PDF 1 », « PDF 2 », et l'application affiche le vrai nom à côté de la page.
- **Supprimer un PDF efface les réponses du cours qui l'ont lu**, puisqu'elles le citent.
