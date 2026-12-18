# 0019 — Content-Security-Policy avec un nonce par page

**Statut :** acceptée le 18/12/2026. Complète les en-têtes de sécurité (§10.1 du cahier
des charges).

## Contexte
Le site affiche du contenu qu'il n'a pas écrit : texte de PDF, réponses de l'AI, schémas
Mermaid, cartes mentales. Chaque rendu l'échappe ou l'assainit, mais une seule erreur
suffirait pour qu'un script s'exécute dans la session de l'étudiant. La CSP d'origine ne
bloquait que les iframes et les plugins, car Next.js place ses propres scripts en ligne
dans chaque page.

## Décision
- **Un nonce par page, posé par `proxy.ts`.** Seuls les scripts qui portent ce nonce
  s'exécutent, plus les morceaux qu'ils chargent (`strict-dynamic`). Next.js ajoute le
  nonce à ses scripts, le layout racine au script du thème. La politique est écrite dans
  `apps/web/lib/csp.ts`.
- **Rien ne sort du site :** `connect-src`, `form-action`, `img-src` et `font-src`
  limités à la même origine (plus `data:`, et `blob:` pour les images) ; iframes et
  plugins interdits.
- **Les pages sont rendues à chaque requête.** Un HTML préparé au build n'aurait pas de
  nonce et ses scripts seraient bloqués. Le layout lit donc le nonce hors `<Suspense>`
  (`instant = false`).

## Alternatives écartées
- **`script-src 'unsafe-inline'`** : garde le pré-rendu, mais laisse passer exactement ce
  qu'on veut bloquer.
- **Empreintes (SRI de Next.js)** : garde le pré-rendu, mais l'option est expérimentale
  et ne couvre pas les scripts en ligne produits à chaque requête.

## Conséquences
- On perd le shell prégénéré : le serveur calcule chaque page (quelques dizaines de
  millisecondes mesurées en local). Pas de cache CDN possible pour le HTML.
- `style-src` garde `'unsafe-inline'` : Mermaid et markmap écrivent des `<style>` dans
  leurs SVG. Un style injecté peut gêner l'affichage, pas exécuter du code.
- Les adresses avec un point (fichiers, 404 de fichiers) ne passent pas par le proxy et
  gardent la CSP courte de `next.config.ts`.
- Tout nouveau service externe appelé par le navigateur devra être ajouté à la politique.
- Les tests de bout en bout échouent si la CSP bloque quelque chose d'utilisé, et
  vérifient qu'un script injecté ne s'exécute pas.
