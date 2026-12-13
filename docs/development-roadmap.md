# Roadmap de développement

Reprise du §12 du cahier des charges, avec l'état réel du dépôt.

| Phase | Livrable | État |
|---|---|---|
| 1 | Fondations : monorepo, Docker Compose, abstractions mock/local, Celery, design system, dashboard | **Terminée** (voir ci-dessous) |
| 2 | Authentification (email + mot de passe), réinitialisation via Mailpit, tables appliquées | **Terminée** |
| 3 | Upload, SHA-256 et déduplication, pypdfium2 + Docling + OCR, `document_pages`, workers et progression | **Terminée** |
| 4 | Résumé IA en blocs avec origine et citations, cache, `ai_usage_logs`, visionneuse PDF, embeddings, jeu d'évaluation v0 | **Terminée** |
| 5 | Schémas Mermaid validés, mind maps markmap + React Flow | **Terminée** |
| 6 | Export PDF Playwright (RTL, polices arabes, SVG), outils de révision | **Terminée** |
| 7 | Application mobile Expo | **Terminée** |
| 8 | Tests, sécurité, conformité légale, S3 et email de production, déploiement | **Terminée** côté code — comptes R2/Brevo et relecture juridique à faire par l'exploitant |

## Phase 1 — ce qui est livré

- Monorepo npm (web + shared), mobile autonome, backend Python géré par uv.
- Docker Compose : PostgreSQL 17 + pgvector, Redis 7, Mailpit ; `api` et `worker` sous le
  profil `full`.
- Backend : configuration typée, 17 modèles et migration initiale, abstractions IA /
  embeddings / stockage / email (mock ou local), Celery (4 files, tâche `system.ping`),
  santé et disponibilité, 20 tests (38 après la phase 2, 74 après la phase 3).
- Web : routes localisées en 6 langues, RTL, thème clair/sombre, design system (badge
  d'origine, puce de citation), dashboard responsive avec données d'exemple signalées et
  état vide.

## Phase 1 — vérifié sur l'environnement réel

- Migration appliquée sur PostgreSQL 17 : 17 tables, `vector` 1.0.0, 14 contraintes CHECK,
  aucun écart entre les modèles et la base ; une valeur invalide est bien refusée.
- `/api/v1/health/ready` : base `ok` (pgvector activé), Redis `ok`, IA `mock`.
- Celery : une tâche envoyée dans chacune des 4 files est exécutée une seule fois.
- Mailpit : un email envoyé par `EmailProvider` arrive dans la boîte de test.

## Phase 1 — ce qui n'est pas fait (volontairement)

- Aucun fournisseur IA réel ; aucune clé API.
- Aucune authentification réelle ; l'avatar et le nom sont des données d'exemple.
- Le bouton « Importer un cours » explique que l'import arrive en phase 3.

## Phase 2 — ce qui est livré

- API : `POST /auth/register`, `/auth/login`, `/auth/logout`, `/auth/password/forgot`,
  `/auth/password/reset`, `GET /auth/me` ([ADR 0007](decisions/0007-auth-server-sessions.md)).
- Sessions serveur (`user_sessions`, migration `0002`) dans un cookie `HttpOnly`,
  `SameSite=Lax` ; contrôle d'origine contre le CSRF ; limitation de débit Redis.
- Email de réinitialisation dans la langue de l'utilisateur (6 langues, arabe en RTL),
  lien à usage unique de 30 minutes ; la réussite déconnecte toutes les sessions.
- Web : connexion, inscription, mot de passe oublié, nouveau mot de passe, en 6 langues ;
  dashboard réservé aux comptes connectés (prénom réel, état vide réel) ; menu du compte
  avec déconnexion ; l'aperçu avec données d'exemple reste public sur `/{langue}/preview`.
- Tests : 38 tests backend, dont 18 sur l'authentification contre un vrai PostgreSQL
  (base `study_test` construite par les migrations Alembic).
- Vérifié dans le navigateur : inscription, déconnexion, email reçu dans Mailpit,
  réinitialisation, lien refusé à la 2ᵉ utilisation, ancien mot de passe refusé,
  connexion en arabe.

## Phase 2 — points laissés ouverts

- **Mineurs (§16 n° 1)** : l'inscription ne demande ni âge ni consentement parental.
  Ce choix juridique doit être fait avant le lancement public.
- **Vérification de l'adresse email** : non demandée par le cahier des charges ; un compte
  est utilisable dès l'inscription. À décider (utile contre les comptes jetables).
- **Suppression de compte** (§10.1) : prévue avec la gestion des documents (phase 3).

## Phase 3 — ce qui est livré

- API : cours (liste, détail, renommage, suppression), documents (import, état,
  pages extraites, fichier, relance, suppression), suppression de compte avec mot de passe.
- Import : taille bornée avant lecture, type réel et intégrité vérifiés (pypdfium2),
  50 Mo et 300 pages au plus, 30 imports par heure et par compte, SHA-256 et
  déduplication (un fichier identique n'est stocké et analysé qu'une fois).
- Extraction (tâche Celery `pdf.extract`) : couche texte, OCR pleine page pour les scans
  (modèle arabe ou latin choisi automatiquement), structure Docling (titres, listes,
  tableaux) avec positions, pages sans texte signalées, passages par section, langue
  détectée. Tâche idempotente, reprise si un worker meurt.
- Web : import par bouton ou glisser-déposer avec barre d'envoi ; « Mes cours » avec
  recherche ; page du cours ; page « Texte extrait » qui suit l'analyse en direct ;
  « Paramètres » avec suppression du compte. Six langues, arabe en RTL.
- Tests : 70 tests rapides + 4 tests lents qui lancent les vrais modèles sur des PDF
  français et arabes, en texte et scannés (`uv run pytest -m slow`).
- Vérifié de bout en bout (navigateur + worker Celery + PostgreSQL) : scan français,
  scan arabe, fichier abîmé refusé, même PDF renommé prêt instantanément, mobile en arabe.
- Mesures et choix : [ADR 0008](decisions/0008-pdf-engine-pypdfium2-docling-rapidocr.md).

## Phase 3 — limites connues

- Formules gardées en texte (pas encore de LaTeX) ; qualité OCR arabe à mesurer sur de
  vrais cours scannés ; environ 3 à 5 s par page sur CPU.

## Phase 4 — livrée (13/12/2026)

- Décisions §16 : Gemini pour les tests avec consentement ([ADR 0009](decisions/0009-ai-provider-gemini-test-mode.md)),
  BGE-M3 en local ([ADR 0010](decisions/0010-embeddings-bge-m3-local.md)),
  cache partagé ([ADR 0011](decisions/0011-shared-generation-cache.md)).
- Résumé structuré : 6 langues, 3 niveaux, 3 longueurs ; sections dans un ordre fixe ;
  blocs paragraphe, définition, point clé, exemple, liste, tableau, formule.
- Citations vérifiées par le serveur : l'IA cite une étiquette de passage et une courte
  citation ; page, zone et passage viennent de l'extraction. Un bloc « Du cours » sans
  citation valide devient « Complément IA ». Pages sans texte lisible signalées.
- Visionneuse PDF (react-pdf) à côté du résumé : un clic sur une page citée ouvre la page
  et encadre le passage ; plein écran sur mobile.
- Modifier un bloc (la version d'origine reste en cache), signaler une erreur,
  supprimer, réessayer. Liste « Résumé IA ».
- Cache partagé + verrou Redis par clé, `ai_usage_logs` (jetons, latence, coût, hit),
  quota de 10 générations par jour et par élève.
- Recherche par le sens dans un cours (BGE-M3, pgvector HNSW).
- Jeu d'évaluation : 6 cours (fr, ar, en ; texte et scannés ; tableau ; formules),
  `tests/eval/run_eval.py`.
- Tests : 123 tests rapides (dont fournisseur Gemini simulé, cache, verrou, quota,
  consentement) + 4 lents.
- Vérifié de bout en bout avec le fournisseur `mock` et le vrai BGE-M3 : résumé fr et ar,
  surlignage du passage et du tableau cités, modification, signalement, recherche,
  mobile en arabe.

## Phase 4 — limites connues

- **Pas encore testé avec une vraie clé Gemini** : il faut la clé du porteur du projet
  dans `backend/.env` (voir README), puis `uv run python tests/eval/run_eval.py --provider gemini`.
- Offre gratuite de Gemini : quota faible et données réutilisables par Google → mode test
  uniquement, avec consentement.
- BGE-M3 sur CPU : 4,3 Go sur disque, ≈ 1,3 à 1,8 Go de mémoire par processus (API et worker), chargement ≈ 60 s.

## Test réel avec Gemini (13/12/2026)

- Jeu d'évaluation, `gemini-3.8-flash` : 7 cas sur 8 réussissent tous les contrôles
  (couverture des notions 100 %, 0 citation rejetée, 0 bloc reclassé, y compris
  français → arabe et anglais → français). Le 8ᵉ a échoué sur `ai_unavailable` :
  Google surchargé trois fois de suite, pas un problème de qualité.
- Corrigé grâce à ce test : le SDK réessayait seul (jusqu'à 20 min par appel) ; une
  connexion coupée n'était pas réessayée ; un 429 de quota **journalier** est maintenant
  un échec immédiat et clair (`ai_provider_quota`) au lieu de trois essais inutiles ;
  les tests ne lisent plus le `.env` du développeur ; une génération laissée « en
  attente » par un worker arrêté est reprise au démarrage (`ai.backlog`).
- Quota gratuit observé : 20 requêtes par jour et par modèle.

## Phase 5 — livrée (13/12/2026)

- Schémas Mermaid et carte mentale générés **à partir du résumé validé** (un appel IA),
  chaque élément rattaché aux blocs du résumé, donc aux pages du PDF.
- Contrôles avant tout affichage ([ADR 0012](decisions/0012-visuals-mermaid-chromium-markmap.md)) :
  types de schéma autorisés, directives `%%{init}`, front matter, `click`, liens et HTML
  refusés ; compilation dans Chromium (Playwright, hors ligne) avec la même version de
  Mermaid que le web ; 2 réparations au plus, sinon le schéma n'est jamais montré.
- Carte mentale : Markdown → arbre vérifié par le serveur (profondeur, taille, texte),
  affichée avec markmap-view, modifiable avec React Flow ; « Revenir à la version générée ».
- Cache partagé et quota comme le résumé ; les réparations ne comptent pas dans le quota.
- Page « Schémas et cartes mentales » ; menus Schémas et Cartes mentales actifs.
- Tests : 150 rapides + vrai Chromium en test lent. Vérifié de bout en bout avec Gemini.

## Phase 6 — livrée (13/12/2026)

- **Export PDF** : bouton « Exporter en PDF » sur chaque résumé, page « Export PDF ».
  Le résumé tel qu'il est (modifications comprises), badges « Du cours » / « Complément
  IA » avec les pages, tableaux, formules, schémas dessinés, carte mentale en plan,
  pied de page numéroté. Arabe en RTL avec Noto Naskh Arabic ; aucune ressource
  chargée depuis internet. Seul le dernier export est gardé.
- **Quiz et flashcards** : un appel IA à partir du résumé ; chaque question ou carte
  doit citer des blocs du résumé, sinon elle est retirée ; réponses mélangées et score
  calculé par le serveur ; « Je savais / À revoir » sur les cartes ; page « Quiz et
  flashcards » avec le meilleur score ([ADR 0014](decisions/0014-quiz-flashcards-server-checked.md)).
- Décisions §16 n° 1, 4 et 9 enregistrées ([ADR 0013](decisions/0013-open-points-minors-r2-brevo.md)).
- Vérifié de bout en bout avec Gemini : 8 questions et 15 cartes valides, export de
  6 pages téléchargé.

## Phase 7 — livrée (13/12/2026)

- **Application Expo** (iOS, Android ; aperçu web pour le développement) :
  connexion et création de compte (email + mot de passe), liste des cours, import d'un
  PDF (50 Mo max), progression de l'analyse, création d'un résumé (langue, niveau,
  longueur, accord Gemini), lecture du résumé avec badges « Du cours » / « Complément
  IA » et pages, quiz corrigé par le serveur, flashcards « Je savais / À revoir ».
- Interface en 6 langues, arabe en RTL ; texte du résumé dans son propre sens d'écriture.
- **Sessions mobiles** : mêmes sessions serveur que le web, envoyées en
  `Authorization: Bearer`, jeton dans le Keychain / Keystore
  ([ADR 0015](decisions/0015-mobile-bearer-sessions.md)).
- Vérifié sur Expo web contre l'API réelle : connexion, import, résumé Gemini,
  6 questions et 13 cartes, correction avec page, interface arabe.

## Phase 7 — limites connues

- Pas de visionneuse PDF ni d'export dans l'app : lien « Ouvrir avec le PDF sur le
  site ». Réinitialisation du mot de passe sur le site.
- Pas encore testée sur un vrai téléphone (Expo Go) ni publiée sur les stores.
- Le choix de langue de l'app est gardé sur l'appareil (pas encore synchronisé avec le
  compte).

## Phase 8 — livrée (13/12/2026)

- **Stockage Cloudflare R2** (`STORAGE_BACKEND=s3`, boto3) : bucket privé, clés
  vérifiées avant tout appel, fichier absent traité comme sur disque ; testé sans réseau
  avec le `Stubber` de botocore. Pas de repli silencieux vers le disque si un réglage
  manque.
- **Emails Brevo** : SMTP avec STARTTLS (ou TLS implicite sur 465) et **certificat
  vérifié** — avant, `starttls()` sans contexte acceptait n'importe quel certificat.
- **Garde-fou production** : avec `ENVIRONMENT=production`, l'API et le worker refusent
  de démarrer si un réglage est dangereux ou factice (liste dans
  [deployment.md](deployment.md)).
- **En-têtes de sécurité** sur l'API et le web ; documentation de l'API coupée en
  production.
- **Textes légaux** dans les 6 langues (confidentialité, conditions) reliés depuis
  l'inscription, la connexion, les paramètres et le mobile ([legal.md](legal.md)).
- **Déploiement** : `docker-compose.prod.yml` (Caddy HTTPS, seuls 80/443 exposés),
  Dockerfile web, `.env.production.example`, guide [deployment.md](deployment.md).

## Ce qui reste avant le lancement public (hors code)

- Créer les comptes R2 et Brevo, mettre les clés dans `.env.production` sur le serveur.
- Faire tourner la clé Gemini utilisée pendant les tests.
- Relecture juridique, INPDP, question des mineurs ([legal.md](legal.md)).
- Tester l'app mobile sur de vrais téléphones et la publier (EAS).
