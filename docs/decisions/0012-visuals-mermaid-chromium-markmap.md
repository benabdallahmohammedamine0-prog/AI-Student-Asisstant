# 0012 — Schémas compilés dans Chromium, cartes mentales en arbre vérifié

**Statut :** acceptée le 13/12/2026 (phase 5). Applique §4.6 et §8.4 du cahier des charges.

## Décision
- **Entrée = le résumé validé**, pas le PDF : un appel plus court, et chaque schéma
  désigne les blocs du résumé qu'il utilise (`source_blocks`) ; le serveur en déduit les
  pages citées. Un seul appel produit 1 à 3 schémas et la carte mentale.
- **Mermaid** : refus statique avant compilation de tout ce qui peut changer la
  configuration ou exécuter du code (`%%{init}`, front matter `---`, `click`, `href`,
  `javascript:`, HTML sauf `<br>`), types limités (flowchart, sequence, state, class,
  er, timeline), 4 000 caractères au plus. Puis `mermaid.parse` + `mermaid.render` dans
  Chromium headless (Playwright), page construite en mémoire, **hors ligne** et toute
  requête bloquée. Le bundle `mermaid.min.js` 12.4.1 (MIT) est copié dans
  `backend/app/render/vendor` ; un test vérifie qu'il a la même version que le web.
  Une page chargée est réutilisée : 0,04 s par schéma après le premier (≈ 3 s).
- **Réparation** : 2 demandes au plus, avec le message d'erreur du compilateur. Les
  réparations sont journalisées (`visuals_repair`) mais ne comptent pas dans le quota de
  l'élève. Un schéma toujours invalide est gardé pour le diagnostic et jamais montré.
- **Carte mentale** : Markdown hiérarchique converti en arbre `{text, children}` par le
  serveur (1 racine, 4 à 100 idées, 5 niveaux, 120 caractères par idée). Le web
  l'affiche avec `markmap-view` (en échappant le texte, car markmap l'insère en HTML) et
  l'édite avec React Flow ; l'arbre modifié repasse par la même vérification.
- **Pas de `markmap-lib`** : il tirait des dépendances vulnérables (katex ancien,
  cheerio) ; la conversion Markdown → arbre est faite côté serveur, ce qui sert aussi
  de validation.
- La compilation tourne dans la tâche `ai.visuals` (file `ai`) plutôt que dans une
  tâche `render` séparée : une réparation demande un aller-retour IA ↔ compilateur, que
  deux files rendraient plus lent et plus fragile. Le worker doit avoir Chromium
  (`playwright install --with-deps chromium`, fait dans le Dockerfile).

## Conséquences
- Image Docker plus lourde (Chromium ≈ 150 Mo), réutilisée en phase 6 pour l'export PDF.
- Changer la version de Mermaid = mettre à jour le web **et** le fichier vendu
  (sinon le test échoue).
