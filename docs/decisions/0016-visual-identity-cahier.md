# 0016 — Identité visuelle « Cahier »

**Statut :** acceptée le 15/12/2026. Remplace la palette du cahier des charges §7.

## Contexte
La première interface suivait le §7 à la lettre (violet #6654D9, rail de navigation
sombre, cartes « SaaS »). En l'essayant, le porteur du projet l'a trouvée générique et
a demandé quelque chose de plus créatif tout en restant professionnel. Trois directions
ont été proposées (Cahier, Folio, Sidi Bou Saïd) ; il a choisi « Cahier ».

## Décision
Le site reprend l'image d'un cahier d'écolier, au service de la promesse du produit
(chaque idée reliée à son passage) :
- **Papier quadrillé** (#FBFCFF, grille #E6EBF6), **marge rouge** (#E5484D) du côté du
  début de ligne, donc à droite en arabe.
- **Encre bleue** (#1B3FA0) : actions et contenu « Du cours » (trait plein).
- **Crayon** (#5B6478) : « Complément IA » (trait pointillé). La distinction reste aussi
  portée par l'icône et le libellé, jamais par la couleur seule (§7).
- **Surligneur** (#FFE66B) : uniquement le passage cité (dans le PDF, sur la pastille de
  page active) et les points clés. Le texte posé dessus reste à l'encre (#16213E).
- **Typographie** : titres en Bricolage Grotesque, texte en IBM Plex Sans ; en arabe,
  IBM Plex Sans Arabic pour les deux.
- **Une seule animation** : le surligneur passe une fois sur la phrase d'accroche de la
  page de connexion (désactivée si l'utilisateur réduit les animations).
- **Mode sombre** : le même cahier la nuit (papier bleu nuit, encre craie) ; le
  surligneur y est plus léger (40 %) pour garder le contraste du texte clair.

Tout passe par les jetons CSS de `apps/web/app/globals.css` : les composants n'ont pas de
couleur codée en dur, sauf la page de PDF d'exemple (toujours blanche).

## Conséquences
- Le violet du §7 n'est plus utilisé. L'app mobile reprend les mêmes valeurs dans
  `apps/mobile/src/constants/theme.ts` (copie, voir l'ADR 0006) : papier, encre, crayon,
  surligneur, marge rouge, titres en Bricolage Grotesque (polices embarquées dans l'app).
  React Native n'a pas de bordure pointillée d'un seul côté : le bloc « Complément IA »
  y est marqué par un trait plus fin, un fond crayon et une pastille pointillée.
- Les captures d'écran du README ont été refaites avec cette identité.
