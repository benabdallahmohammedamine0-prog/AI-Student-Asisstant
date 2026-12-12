# 0006 — Application mobile hors des workspaces npm

**Statut :** acceptée (phase 1)

## Contexte
Next.js 16.5 utilise React 19.3.1 ; Expo SDK 58 fige React 19.3.0 et React Native 0.88.
Dans un même workspace npm, une seule version de React est remontée à la racine, ce qui
casse l'une des deux applications (erreurs « invalid hook call »).

## Décision
`apps/mobile` garde son propre `package.json` et son propre `node_modules`. Les workspaces
racine ne contiennent que `apps/web` et `packages/*`. Les jetons de design sont recopiés
dans `apps/mobile/src/constants/theme.ts`, avec un commentaire qui renvoie à
`packages/shared`.

## Conséquences
- `npm install` à la racine n'installe pas le mobile : `cd apps/mobile && npm install`.
- Les types partagés seront consommés en phase 7 via la configuration Metro
  (`watchFolders`) ou un paquet local ; à décider à ce moment-là.
