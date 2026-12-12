# 0007 — Sessions serveur dans un cookie HttpOnly

**Statut :** acceptée (phase 2, validée par le porteur du projet)

## Contexte
Le §10.1 demande des « sessions ou tokens sécurisés ». Les comptes sont par email et mot
de passe uniquement (§2). Le web passe par Next.js ; le mobile (phase 7) appellera la
même API.

## Décision
- **Session serveur.** À la connexion, le backend crée une ligne `user_sessions` et
  renvoie un jeton aléatoire de 256 bits dans un cookie. Seule l'empreinte SHA-256 du
  jeton est stockée. La déconnexion supprime la ligne : le cookie volé ne sert plus à rien.
- **Cookie** `ai_study_session` : `HttpOnly` (illisible en JavaScript, donc hors de portée
  d'une faille XSS), `SameSite=Lax`, `Secure` en production, durée 30 jours.
- **Même origine.** Le navigateur appelle `/api/v1/*` sur le domaine du site ; Next.js
  relaie vers FastAPI (`rewrites`). Le cookie est donc « first-party », sans CORS ni
  cookie tiers, et aucune URL d'API n'est exposée au client.
- **CSRF.** `SameSite=Lax` + un middleware qui refuse toute requête modifiante dont
  l'en-tête `Origin` n'est pas le site, ou dont `Sec-Fetch-Site` vaut `cross-site`.
- **Mots de passe.** Argon2 ; 8 à 128 caractères, sans règle de composition (NIST
  SP 800-63B). Un échec de connexion coûte le même temps que le compte existe ou non.
- **Réinitialisation.** Jeton à usage unique, valable 30 minutes, stocké haché ; un
  nouveau lien retire les anciens ; la réussite déconnecte toutes les sessions. La
  réponse est identique que l'email ait un compte ou non, et l'email part après la
  réponse (pas d'indice par le temps de réponse).
- **Limitation de débit** (Redis, fenêtre fixe) : connexion 5 / 15 min par email et
  20 / 15 min par IP ; inscription 10 / h par IP ; mot de passe oublié 3 / h par email et
  10 / h par IP ; réinitialisation 10 / h par IP.

## Conséquences
- Une lecture en base par requête authentifiée (index unique sur `token_hash`) ; la
  date de dernière activité n'est réécrite qu'une fois par heure.
- **IP derrière les proxys.** Uvicorn ne croit `X-Forwarded-For` que des proxys listés
  dans `--forwarded-allow-ips`. En production, le proxy HTTPS devant Next.js doit
  transmettre l'IP réelle ; sinon les limites par IP deviennent communes à tous.
- Le mobile pourra utiliser le même mécanisme (cookie) ou recevoir un jeton porteur ;
  à décider en phase 7.
- Alternatives écartées : JWT sans état (impossible à révoquer avant expiration),
  jeton dans `localStorage` (lisible par toute faille XSS).
