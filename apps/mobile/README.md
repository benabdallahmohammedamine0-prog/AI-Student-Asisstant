# @ai-study/mobile

Application Expo (SDK 58, Expo Router) d'AI Study Assistant. Ce dossier est **hors des
workspaces npm** ([ADR 0006](../../docs/decisions/0006-mobile-outside-workspaces.md)).

## Ce que fait l'app
Connexion / création de compte (email + mot de passe), cours, import d'un PDF, création
et lecture des résumés (badges « Du cours » / « Complément IA » avec les pages), quiz et
flashcards. 6 langues, arabe en RTL. La visionneuse PDF et l'export restent sur le site.

## Lancer
```powershell
cd apps/mobile
npm install
copy .env.example .env   # puis mettre l'adresse de l'API
npx expo start
```
- Émulateur Android : l'API par défaut est `http://10.0.2.2:8000/api/v1`.
- Simulateur iOS / Expo web : `http://localhost:8000/api/v1`.
- Vrai téléphone (Expo Go, même Wi-Fi) : `.\scripts\demo.ps1 -Phone` à la racine du
  projet, puis scanner le QR code. Le script trouve l'adresse du PC, ouvre l'API au réseau
  local et règle `EXPO_PUBLIC_API_URL` : pas de `.env` à écrire.
- Expo web (port 8081) : ajouter `http://localhost:8081` à `CORS_ORIGINS` de l'API.

`EXPO_PUBLIC_*` est lisible par n'importe qui dans l'app : **aucune clé secrète ici**.
L'app n'appelle jamais le fournisseur d'IA ; elle parle uniquement à notre API.

## Sessions
Mêmes sessions serveur que le web, envoyées en `Authorization: Bearer`
([ADR 0015](../../docs/decisions/0015-mobile-bearer-sessions.md)). Le jeton est gardé
dans le Keychain (iOS) / Keystore (Android) via `expo-secure-store` ; sur Expo web, il
reste en mémoire (il faut se reconnecter après un rechargement).

## Structure
- `src/app/` : écrans (Expo Router) — `sign-in`, `index` (cours), `course/[id]`,
  `document/[id]`, `summary/[id]`, `revise/[id]`, `settings`.
- `src/lib/` : appels API, session, types, `usePoll` / `useLoad`.
- `src/i18n/strings.ts` : textes des 6 langues.

## Vérifier
```powershell
npx tsc --noEmit
npx expo lint
```
