# 0015 — Mobile : mêmes sessions serveur, envoyées en jeton porteur

**Statut :** acceptée le 13/12/2026 (phase 7). Complète l'ADR 0007.

## Contexte
L'application Expo ne peut pas compter sur les cookies `HttpOnly` comme un navigateur
(pas de jar de cookies partagé fiable, pas de `SameSite`). Il faut pourtant garder les
propriétés de l'ADR 0007 : sessions révocables, jeton stocké haché, mêmes limites.

## Décision
- **Même table `user_sessions`, même durée, même hachage.** Seul le transport change :
  `POST /auth/token` et `POST /auth/token/register` renvoient le jeton dans le corps
  (`TokenOut`) au lieu de poser un cookie.
- L'application l'envoie en `Authorization: Bearer …`. Le serveur lit **d'abord le cookie**,
  puis l'en-tête (20 à 200 caractères), pour qu'un navigateur reste sur le cookie.
- Stockage sur l'appareil : **Keychain (iOS) / Keystore (Android)** via
  `expo-secure-store`. Sur Expo web (aperçu de développement uniquement), le jeton reste
  en mémoire : jamais dans `localStorage`.
- `POST /auth/logout` révoque la session dans les deux cas ; un 401 déconnecte l'app.
- Les mêmes limites de débit (`LOGIN_PER_IP`, `LOGIN_PER_EMAIL`, `REGISTER_PER_IP`)
  s'appliquent aux routes `token`.
- La vérification d'origine (CSRF) est inchangée : une app native n'envoie pas d'`Origin`
  et passe ; une requête de navigateur depuis une origine étrangère reste refusée, même
  avec un jeton valable.

## Conséquences
- Un jeton volé sur l'appareil donne accès jusqu'à expiration ou déconnexion — même
  risque qu'un cookie volé ; il est révocable côté serveur.
- La réinitialisation du mot de passe et la visionneuse PDF restent sur le site
  (ouverts dans le navigateur intégré) en phase 7.
- Alternatives écartées : JWT sans état (non révocable), cookie dans l'app native
  (comportement variable selon les plateformes).
