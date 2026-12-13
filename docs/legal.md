# Conformité légale — état au 13/12/2026

Ce document n'est pas un avis juridique. Les textes ci-dessous sont des **projets** à
faire relire par un juriste avant le lancement public (cahier des charges §10.3).

## Ce qui est en place
- Politique de confidentialité et conditions d'utilisation dans les 6 langues :
  `/{langue}/legal/privacy` et `/{langue}/legal/terms` (source : `apps/web/content/legal.ts`).
  Elles mentionnent le fournisseur d'IA (Gemini, hors de Tunisie, réutilisation possible
  sur l'offre gratuite), le **cache partagé**, les quotas, R2 et Brevo, la durée de
  conservation, les droits et l'unique cookie de session.
- Lien vers les deux textes sous le formulaire d'inscription, dans le pied des pages de
  connexion, dans Paramètres et dans l'app mobile.
- Accord explicite avant tout envoi à Gemini quand le fournisseur peut réutiliser les
  données ; aucun entraînement sur les PDF des utilisateurs.
- L'identité de l'exploitant et l'adresse de contact viennent de `LEGAL_OPERATOR` et
  `LEGAL_CONTACT_EMAIL`. Sans elles, la page l'indique en clair ; rien n'est inventé.

## Ce qui reste à faire (par l'exploitant)
1. **Mineurs** — décision prise : pas de condition d'âge ([ADR 0013](decisions/0013-open-points-minors-r2-brevo.md)).
   Risque documenté : en Tunisie, l'article 28 de la loi organique 2004-63 exige pour un
   enfant le consentement du tuteur **et** l'autorisation du juge de la famille ;
   l'article 87 prévoit jusqu'à deux ans d'emprisonnement et 10 000 dinars d'amende.
   Les textes demandent aux moins de 18 ans l'accord d'un parent, ce qui ne remplace pas
   l'autorisation du juge. Avis juridique fortement recommandé.
2. **INPDP** : déclaration du traitement et encadrement du transfert de données vers un
   fournisseur situé à l'étranger (Google).
3. **RGPD** pour les utilisateurs européens : base légale, registre des traitements,
   âge du consentement numérique (13 à 16 ans selon le pays).
4. Renseigner `LEGAL_OPERATOR` (nom ou raison sociale, adresse) et
   `LEGAL_CONTACT_EMAIL`, puis reconstruire l'image web.
5. Faire relire et, si besoin, adapter les traductions par des personnes de langue
   maternelle.
