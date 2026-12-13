# 0013 — Points ouverts §16 n° 1, 4 et 9

**Statut :** acceptée le 13/12/2026, décisions du porteur du projet.

## 1. Élèves mineurs — aucune condition d'âge
- Décision : l'inscription ne demande ni âge ni accord parental (« tout le monde peut
  l'utiliser, l'âge n'est pas nécessaire »).
- Risque accepté en connaissance de cause : la loi tunisienne 2004-63 (art. 28) exige,
  pour traiter les données d'un enfant, l'accord de son tuteur **et** l'autorisation du
  juge de la famille ; l'art. 87 prévoit des sanctions pénales.
- Atténuations prévues dans le code : données minimales (email, nom affiché, langue),
  aucune donnée vendue ni utilisée pour entraîner un modèle sans consentement explicite,
  suppression du compte et des fichiers à la demande, politique de confidentialité
  rédigée simplement.
- À refaire avant le lancement public : avis d'un juriste ; si nécessaire, ajouter une
  case d'âge ou un parcours parental (le modèle `users` le permet sans migration lourde).

## 4. Stockage de production — Cloudflare R2
- Compatible S3 : le fournisseur `s3` existant (ADR 0002) suffit, configuré par
  variables d'environnement (point d'accès `https://<compte>.r2.cloudflarestorage.com`,
  région `auto`). En développement, le stockage local reste utilisé ; MinIO reste exclu.
- Le compte Cloudflare et les clés sont créés par le porteur du projet ; aucune clé
  dans le dépôt.

## 9. Emails de production — Brevo (SMTP)
- `smtp-relay.brevo.com:587` avec STARTTLS ; identifiants en variables
  d'environnement. Offre gratuite : 300 emails par jour. Mailpit reste l'outil de
  développement.
- L'adresse d'expédition doit appartenir à un domaine vérifié dans Brevo (SPF, DKIM).
