# AI Study Assistant — Cahier des charges complet & dossier de transfert

**Version 1.1 — 12 décembre 2026** · remplace la version 1.0 (archivée dans `docs/archive/`)

| Élément | Valeur |
|---|---|
| Type de projet | Plateforme éducative basée sur l'intelligence artificielle |
| Public cible | Élèves et étudiants (🆕 accueil des mineurs : point juridique ouvert, voir §10.3 et §16) |
| Plateformes | Web, Android et iOS |
| Modèle d'accès | 100 % gratuit pour les utilisateurs |
| Langues | Français, arabe, anglais, allemand, italien et espagnol |
| Design | Premium SaaS — violet, bleu et blanc |
| Authentification | Email et mot de passe uniquement |

> Document de référence destiné à être partagé avec un autre compte ChatGPT ou utilisé comme base de travail avec Claude Code. **Tous les ajouts de la version 1.1 sont signalés par 🆕.** Rien du contenu de la v1.0 n'a été supprimé.

<!-- pagebreak -->

## Journal des modifications

| Version | Date | Changements |
|---|---|---|
| 1.0 | 12/12/2026 | Version initiale (sections 1 à 15). |
| 1.1 | 12/12/2026 | Intégration de 6 améliorations issues de la recherche (citations cliquables, badges d'origine du contenu, parseur PDF structuré, mind maps markmap, validation des schémas, cache par empreinte). Comblement de 7 manques (file de tâches, stockage des fichiers, emails, recherche sémantique pgvector, outil d'export PDF, conformité mineurs, jeu d'évaluation IA). Corrections après vérification (MinIO archivé, react-pdf-highlighter non maintenu). Nouvelle section 16 « Points ouverts et risques ». Annexes A (projets de référence), B (backlog d'idées) et C (sources). |

Détail des ajouts v1.1 et où les trouver :

- Idée 1 — Citations cliquables qui ouvrent le PDF à la bonne page avec surlignage : §4.5, §4.11, §6.4.
- Idée 2 — Badges « Du cours » / « Complément IA » sur chaque bloc : §4.5, §6.4, §7.
- Idée 3 — Extraction structurée avec Docling (tableaux, formules, positions) : §4.4, §5, §8.1.
- Idée 4 — Mind maps générées avec markmap, éditées avec React Flow : §4.6, §8.1.
- Idée 5 — Validation des schémas Mermaid côté serveur avec régénération automatique : §4.6, §5, §8.4.
- Idée 6 — Cache des résultats par empreinte SHA-256 du PDF : §5, §8.7, §9, §10.2.
- Manques comblés : file de tâches Celery + Redis (§8.6), stockage abstrait sans MinIO (§8.4, §8.5), emails avec Mailpit en dev (§4.1, §8.4), pgvector (§8.1, §9), export PDF via Playwright (§4.9, §8.4), conformité et mineurs (§10.3, §16), jeu d'évaluation IA (§6.5).

## Sommaire

- 1. Présentation et vision du produit
- 2. Décisions validées
- 3. Utilisateurs cibles et langues
- 4. Fonctionnalités et modules
- 5. Parcours utilisateur et traitement PDF
- 6. AI Studio et règles de qualité
- 7. Identité visuelle et UX
- 8. Architecture technique
- 9. Base de données
- 10. Sécurité, confidentialité et modèle gratuit
- 11. Périmètre du MVP et critères d'acceptation
- 12. Roadmap de développement
- 13. Structure du dépôt
- 14. Premier prompt complet pour Claude Code (v1.1)
- 15. Instructions pour continuer dans un autre compte ChatGPT
- 🆕 16. Points ouverts et risques
- 🆕 Annexe A — Projets de référence
- 🆕 Annexe B — Backlog des idées non retenues pour l'instant
- 🆕 Annexe C — Sources de la recherche

<!-- pagebreak -->

## 1. Présentation et vision du produit

AI Study Assistant est une plateforme éducative qui transforme les cours PDF en supports d'apprentissage simples, structurés, visuels et personnalisés grâce à l'IA. Elle doit aider les élèves et étudiants à comprendre, mémoriser et réviser plus facilement.

**Mission :** permettre à un utilisateur d'importer un cours PDF, de choisir la langue et le niveau de simplification souhaités, puis d'obtenir un résumé fiable enrichi de schémas, d'illustrations, de cartes mentales et d'exemples.

**Différenciation :** le produit ne doit pas être un simple résumeur de PDF. Il doit transformer le document en une expérience d'apprentissage pédagogique et interactive, tout en reliant les informations aux pages sources.

> **Promesse produit : comprendre plus facilement un cours complexe, sans perdre les informations importantes.**

🆕 **Positionnement (issu de la recherche de décembre 2026) :** aucun produit étudié ne combine à la fois l'arabe RTL, six langues, la gratuité, des citations par page et des mind maps. NotebookLM (Google) est fort sur les réponses sourcées mais n'a pas de répétition espacée et limite fortement l'usage gratuit. Knowt et StudyFetch n'ont pas de mind maps. Les projets arabophones sur GitHub sont quasi inexistants. Le différenciateur à rendre **visible** dans l'interface est donc la traçabilité (citations cliquables + badges d'origine), combinée au multilingue avec arabe.

## 2. Décisions validées

| Élément | Décision |
|---|---|
| Nom | AI Study Assistant |
| Public | Tous les élèves et étudiants |
| Plateformes | Web + Android + iOS |
| Accès | 100 % gratuit pour les utilisateurs |
| Design | Premium SaaS — violet / bleu / blanc |
| Authentification | Email et mot de passe uniquement |
| AI initiale | API AI au début |
| Évolutivité AI | Possibilité de passer à un modèle open source ou local |
| Langues | Français, arabe, anglais, allemand, italien, espagnol |
| Langue UI | Choisie indépendamment de la langue du résumé |
| Langue du résumé | Choisie par l'utilisateur, indépendamment du PDF |
| 🆕 Traçabilité | Citations cliquables : ouverture du PDF à la page citée, passage surligné |
| 🆕 Origine du contenu | Chaque bloc porte un badge « 📄 Du cours » ou « ✨ Complément IA » |
| 🆕 Extraction PDF | pypdfium2 (détection de la couche texte, rendu ; remplace PyMuPDF, sous AGPL-3.0 — ADR 0008) + Docling (structure, tableaux, ordre de lecture, positions) + RapidOCR. MinerU en option pour les formules, après vérification de sa licence |
| 🆕 Mind maps | Génération avec markmap (Markdown → carte), édition interactive avec React Flow |
| 🆕 Schémas | Mermaid, validé côté serveur ; régénération automatique si le schéma ne compile pas |
| 🆕 Cache | Résultats réutilisés si même PDF (empreinte SHA-256) + mêmes paramètres + même version de prompt + même modèle |
| 🆕 File de tâches | Celery + Redis |
| 🆕 Stockage des fichiers | Interface `StorageProvider` : disque local en dev, stockage compatible S3 en production. Pas de MinIO |
| 🆕 Emails | Interface `EmailProvider` (SMTP) ; Mailpit en développement |
| 🆕 Recherche sémantique | pgvector dans le même PostgreSQL ; modèle d'embeddings multilingue (arabe obligatoire) |
| 🆕 Export PDF | Gabarits HTML convertis en PDF avec Playwright (Chromium) |
| 🆕 Qualité IA | Jeu d'évaluation de PDF de référence + vérifications automatiques |

## 3. Utilisateurs cibles et langues

### 3.1 Public cible

- Élèves du secondaire et étudiants de l'enseignement supérieur.
- Étudiants de différentes spécialités : informatique, sciences, économie, langues, etc.
- Toute personne qui souhaite transformer des documents de cours en supports de révision plus accessibles.

🆕 Le traitement de données d'élèves mineurs est soumis en Tunisie à des conditions strictes (article 28 de la loi organique 2004-63). Ce point est **ouvert** et doit être tranché avant le lancement public : voir §10.3 et §16. Il ne bloque pas le développement.

### 3.2 Langues

| Langue | Code | Direction |
|---|---|---|
| Français | fr | LTR |
| Arabe | ar | RTL |
| Anglais | en | LTR |
| Allemand | de | LTR |
| Italien | it | LTR |
| Espagnol | es | LTR |

L'utilisateur pourra, par exemple, utiliser l'interface en français, importer un PDF en français et demander un résumé en arabe. Le support RTL doit être pris en compte pour les pages, composants, textes, tableaux et exports en arabe.

🆕 Les emails transactionnels (réinitialisation du mot de passe) et le PDF exporté doivent aussi exister dans les six langues, avec mise en page RTL pour l'arabe.

## 4. Fonctionnalités et modules

### 4.1 Authentification

- Inscription avec email et mot de passe.
- Connexion et déconnexion.
- Mot de passe oublié et réinitialisation.
- Profil utilisateur et préférences.
- Routes protégées et sessions sécurisées.
- 🆕 Email de réinitialisation envoyé via la couche `EmailProvider` (Mailpit capture les emails en développement).
- 🆕 Jeton de réinitialisation à usage unique, stocké haché, avec expiration courte (30 à 60 minutes).

### 4.2 Dashboard

- Message de bienvenue et profil.
- Bouton principal « Upload New Course ».
- Cours récents et résumés récents.
- Accès rapide aux outils.
- Historique et état des traitements.
- 🆕 Indicateur clair du quota du jour (ex. « pages restantes aujourd'hui »), conformément au §10.2.

### 4.3 My Courses / Course Manager

- Bibliothèque personnelle des cours.
- Organisation par matière ou catégorie.
- Accès aux PDF et aux résumés associés.
- Recherche, renommage et suppression.
- Affichage des dates et statuts de traitement.

### 4.4 PDF Manager

- Importation de fichiers PDF depuis ordinateur ou mobile.
- Validation du type, de la taille et de l'intégrité du fichier.
- Extraction de texte avec pypdfium2 (ADR 0008 : remplace PyMuPDF pour raison de licence).
- OCR pour les documents scannés.
- Détection de langue et découpage en pages/sections.
- Signalement des pages illisibles ou sans texte exploitable.
- 🆕 Calcul de l'empreinte SHA-256 à l'import : un même fichier n'est stocké et extrait qu'une seule fois (déduplication).
- 🆕 Extraction structurée avec Docling : titres, paragraphes, listes, tableaux, formules, ordre de lecture.
- 🆕 Conservation de la position de chaque bloc extrait (numéro de page + zone rectangulaire), normalisée avec l'origine en haut à gauche. C'est ce qui permet le surlignage des citations.
- 🆕 Formules conservées en LaTeX et affichées avec KaTeX ; tableaux conservés en tableaux.

### 4.5 AI Studio / AI Summary

- Choix de la langue de sortie.
- Choix du niveau : très simple, normal ou détaillé.
- Choix de longueur : court, moyen ou complet.
- Résumé global et résumé par chapitre.
- Définitions, concepts clés et exemples.
- Points à mémoriser et conclusion.
- Références aux pages du PDF.
- Possibilité de modifier et sauvegarder le résumé.
- 🆕 Chaque bloc affiche un badge d'origine : « 📄 Du cours » (contenu tiré du PDF, avec citation obligatoire) ou « ✨ Complément IA » (explication ou exemple ajouté par l'IA).
- 🆕 Les références de pages sont **cliquables** : elles ouvrent la visionneuse PDF à la page citée avec le passage surligné (voir §4.11).

### 4.6 Visual Learning

- Schémas pédagogiques générés à partir des concepts du cours.
- Diagrammes de processus et de relations.
- Illustrations explicatives.
- Exemples visuels.
- Mind maps organisant les idées principales et leurs liens.
- Affichage des sources et distinction entre contenu du PDF et compléments pédagogiques.
- 🆕 Les mind maps sont générées par l'IA au format Markdown hiérarchique et affichées avec markmap ; React Flow sert à l'édition interactive.
- 🆕 Chaque schéma Mermaid est compilé côté serveur avant d'être enregistré. S'il est invalide, il est régénéré automatiquement (2 tentatives maximum), puis signalé si l'échec persiste. Un schéma invalide n'est jamais montré à l'utilisateur.

### 4.7 AI Tutor

- Questions/réponses sur le document importé.
- Réponses fondées sur le contenu du cours.
- Références aux pages utilisées.
- Possibilité de demander une explication plus simple ou un exemple.
- 🆕 Recherche des passages pertinents par similarité sémantique (pgvector) sur les extraits du cours, chacun lié à sa page et à sa position. Le module reste post-MVP, mais le schéma de données est préparé dès le début (table `document_chunks`).

### 4.8 Practice Center

- Génération de QCM.
- Quiz de révision.
- Flashcards question/réponse.
- Correction et explication des réponses.
- Questions basées sur le contenu importé.

### 4.9 Export Center

- Export du résumé en PDF.
- Mise en page professionnelle.
- Intégration des schémas et mind maps.
- Choix de la langue du document.
- Pagination, titres, sous-titres et références aux pages sources.
- 🆕 Technique : le résumé est rendu en page HTML puis converti en PDF par Playwright (Chromium). Le même gabarit sert à l'écran et au PDF ; l'arabe RTL et les schémas SVG sont rendus correctement.
- 🆕 Polices embarquées couvrant l'arabe (ex. famille Noto) ; aucune ressource chargée depuis internet pendant l'export.

### 4.10 Settings

- Langue de l'interface.
- Langue par défaut des résumés.
- Préférences d'affichage clair/sombre.
- Gestion du compte et suppression des données.

### 4.11 🆕 Visionneuse PDF et citations

- Web : affichage du PDF avec `react-pdf` (projet actif) et un calque de surlignage maison positionné à partir des zones enregistrées à l'extraction.
- `react-pdf-highlighter` sert uniquement de référence : il n'a reçu aucun commit depuis novembre 2024.
- Un clic sur une citation ouvre la page correspondante et surligne le passage ; la visionneuse peut s'afficher à côté du résumé (vue scindée) sur desktop.
- Mobile : ouverture du PDF à la bonne page dans un premier temps ; le surlignage viendra ensuite.

## 5. Parcours utilisateur et traitement PDF

**Parcours principal :** inscription → dashboard → import du PDF → configuration du résumé → analyse → génération → consultation → modification éventuelle → export PDF.

🆕 Chaîne de traitement v1.1 (elle reprend toutes les étapes de la v1.0 et ajoute la déduplication, l'extraction structurée, le cache et la validation) :

```text
Upload PDF
   |
Validation du fichier (type réel, taille, intégrité)
   |
Empreinte SHA-256 --- fichier déjà connu ? --- Oui --> réutiliser l'extraction existante
   | Non                                              (+ résultats en cache si mêmes paramètres)
Stockage (StorageProvider) + création d'un processing_job (tâche Celery)
   |
Extraction du texte (pypdfium2) : couche texte exploitable, page par page ?
   |                                   |
   Oui                                 Non --> OCR (PaddleOCR ou équivalent)
   |                                   |
   +-----------------<-----------------+
   |
Extraction structurée (Docling) : titres, tableaux, formules, ordre de lecture,
position (page + zone) de chaque bloc
   |
Signalement des pages illisibles ou sans texte exploitable
   |
Nettoyage et découpage par page/section --> extraits (chunks) liés aux pages
   |
Détection de la langue
   |
Analyse des chapitres et concepts
   |
Génération du résumé (blocs : origine + citations)          <-- cache
   |
Génération des schémas (Mermaid) et mind maps (markmap)     <-- cache
   |
Vérification des références et cohérence :
schémas compilables, pages citées existantes, blocs "document" cités
   |     \-- invalide --> régénération automatique (2 essais max) puis signalement
Sauvegarde des résultats
   |
Affichage dans l'espace étudiant (citations cliquables)
```

Les documents longs doivent être découpés en segments adaptés à la limite de contexte du modèle. Le système doit ensuite produire une synthèse globale à partir des synthèses partielles, sans perdre les références de pages.

🆕 **Suivi de progression :** chaque `processing_job` enregistre son étape (`stage`) et son avancement (`progress` de 0 à 100). Le client interroge l'état toutes les 2 à 3 secondes (polling) ; cela fonctionne sur le Web comme sur mobile. Un flux temps réel (SSE) pourra venir plus tard.

## 6. AI Studio et règles de qualité

### 6.1 Structure type du résumé

- Course Overview : présentation générale du cours.
- Simple Explanation : explication accessible.
- Chapter Summaries : résumé de chaque chapitre.
- Important Definitions : définitions essentielles.
- Key Concepts : notions à connaître.
- Practical Examples : exemples concrets.
- Visual Diagrams : schémas explicatifs.
- Mind Maps : organisation visuelle des idées.
- Important Points : points à mémoriser.
- Final Revision Summary : synthèse finale pour réviser.

### 6.2 Paramètres personnalisables

| Paramètre | Options |
|---|---|
| Langue de sortie | Français, arabe, anglais, allemand, italien, espagnol |
| Niveau | Très simple, normal, détaillé |
| Longueur | Court, moyen, complet |
| Mode | Textuel, visuel, complet |

### 6.3 Exigences de fiabilité

- Ne pas inventer de faits et ne pas présenter une information externe comme si elle figurait dans le PDF.
- Associer les affirmations importantes aux numéros de pages sources lorsque possible.
- Signaler les passages absents, ambigus ou illisibles.
- Distinguer clairement le contenu issu du document des explications supplémentaires générées par l'AI.
- Conserver les formules mathématiques, notations, tableaux et termes techniques.
- Ne pas supprimer des notions essentielles lors de la simplification.
- Vérifier que les diagrammes représentent correctement les relations décrites dans le cours.
- Permettre à l'utilisateur de signaler une erreur ou de régénérer une partie.

> **Exemple d'utilisation :** un étudiant importe un cours sur le modèle OSI. L'application produit une explication simple des sept couches, un tableau récapitulatif, un schéma des relations entre couches, un exemple concret de communication réseau, les définitions essentielles et une mind map du chapitre.

### 6.4 🆕 Format de sortie structuré

L'IA ne renvoie pas du texte libre mais des **blocs** structurés. Chaque bloc indique son origine et ses citations :

```json
{
  "section": "important_definitions",
  "blocks": [
    {
      "id": "b12",
      "type": "definition",
      "origin": "document",
      "text": "La couche transport assure la communication de bout en bout...",
      "citations": [{ "page": 12, "chunk_id": "c_0451", "bbox": [72, 140, 520, 188] }]
    },
    {
      "id": "b13",
      "type": "example",
      "origin": "ai_supplement",
      "text": "Exemple : quand tu ouvres une page web, TCP...",
      "citations": []
    }
  ]
}
```

Règles appliquées par le serveur :

- Un bloc `origin: "document"` doit avoir au moins une citation, et chaque page citée doit exister dans le document.
- Un bloc `document` sans citation valide est régénéré ou reclassé en `ai_supplement` ; il n'est jamais affiché comme venant du cours.
- `bbox` est exprimée en points PDF avec l'origine en haut à gauche ; elle est copiée depuis l'extraction (jamais inventée par l'IA).
- Les blocs `ai_supplement` sont toujours affichés avec le badge « ✨ Complément IA ».

### 6.5 🆕 Jeu d'évaluation de la qualité IA

- Dossier `backend/tests/eval/` contenant 10 à 20 PDF de référence libres de droits : cours textuel, PDF scanné, cours avec formules, cours avec tableaux, cours en arabe, document long, et le cours OSI de l'exemple ci-dessus.
- Vérifications automatiques : sections obligatoires présentes, langue de sortie conforme à la demande, pages citées existantes, texte cité retrouvé sur la page, schémas Mermaid compilables, mind map bien formée.
- Exécution en intégration continue avec le fournisseur mock ; exécution manuelle avec le vrai fournisseur avant chaque changement de prompt ou de modèle (pour maîtriser les coûts).
- Les signalements d'erreurs des utilisateurs (table `content_reports`) alimentent ce jeu au fil du temps.

## 7. Identité visuelle et expérience utilisateur

| Couleur | Code | Usage |
|---|---|---|
| Violet principal | #6654D9 | Actions principales, identité |
| Bleu | #3478F6 | Liens, accents et états |
| Blanc | #FFFFFF | Surfaces et fonds clairs |
| Dark | #17152B | Texte et mode sombre |

- Design Premium SaaS, moderne, clair et professionnel.
- Sidebar de navigation sur desktop et navigation adaptée au mobile.
- Cartes aux coins arrondis et hiérarchie typographique claire.
- Mode clair et sombre.
- Animations légères, états de chargement et messages d'erreur compréhensibles.
- Interface responsive et accessible.
- Prise en charge de l'arabe RTL.
- 🆕 Badge « 📄 Du cours » : teinte bleue légère (#3478F6). Badge « ✨ Complément IA » : teinte violette légère (#6654D9). Toujours accompagnés d'un libellé texte traduit (l'information ne doit pas reposer sur la couleur seule).
- 🆕 Citations affichées comme de petites pastilles cliquables (« p. 12 ») avec un état de survol.

## 8. Architecture technique

### 8.1 Stack recommandée

| Couche | Technologie | Rôle |
|---|---|---|
| Web | Next.js + TypeScript + App Router | Application Web |
| UI Web | Tailwind CSS + shadcn/ui | Composants et design system |
| Mobile | React Native + Expo + TypeScript | Android et iOS |
| Backend | Python + FastAPI + Pydantic | API et logique métier |
| ORM | SQLAlchemy | Accès aux données |
| Migrations | Alembic | Évolution du schéma DB |
| Database | PostgreSQL | Données applicatives |
| PDF | pypdfium2 + Docling + RapidOCR | Extraction de texte, structure, OCR (ADR 0008) |
| OCR | PaddleOCR ou équivalent | PDF scannés |
| Diagrammes | Mermaid | Schémas structurés |
| Mind maps | React Flow | Cartes mentales interactives |
| Tests | Pytest + Playwright | Tests backend et Web |
| 🆕 Extraction structurée | Docling (MIT) | Structure, tableaux, ordre de lecture, positions |
| 🆕 Formules (option) | MinerU | Formules en LaTeX — licence à vérifier avant usage |
| 🆕 Affichage formules | KaTeX | Rendu LaTeX Web et export |
| 🆕 Génération mind maps | markmap (MIT) | Markdown → mind map |
| 🆕 Visionneuse PDF | react-pdf + calque maison | Citations et surlignage |
| 🆕 File de tâches | Celery + Redis | Traitements asynchrones |
| 🆕 Recherche sémantique | pgvector | Extraits du cours pour l'AI Tutor |
| 🆕 Embeddings | Modèle multilingue via la couche AI (ex. BGE-M3, open source) | Vecteurs des extraits |
| 🆕 Export PDF | Playwright (Chromium) | HTML → PDF, RTL, SVG |
| 🆕 Emails (dev) | Mailpit | Capture des emails en local |

### 8.2 Architecture logique

🆕 Schéma mis à jour (il reprend tous les composants de la v1.0) :

```text
   WEB (Next.js)                    MOBILE (Expo)
          \                             /
           \                           /
                  FastAPI Backend
          |              |               |
   Authentication     Services       API routes
          |              |
          |              +--> Redis (file de tâches) --> Workers Celery
          |                                                  |
          |        +--------------+--------------+-----------+-----------+
          |        |              |              |                       |
     PostgreSQL  PDF Engine    AI Provider    Render Service       Storage Provider
     + pgvector  (pypdfium2,   Layer          (Playwright :        (disque local en dev,
                  Docling,     /      \        export PDF,          S3 compatible en prod)
                  OCR)     API AI   Open-source/ validation Mermaid)
                                    local model
                                    (future)
          |
     Email Provider (SMTP ; Mailpit en dev)
```

Le frontend Web et le mobile utilisent le même backend. Le frontend ne doit jamais appeler directement le fournisseur AI ni contenir de clé secrète.

### 8.3 Couche AI interchangeable

- Définir une interface commune de fournisseur AI.
- Implémenter d'abord un fournisseur API externe.
- Prévoir un fournisseur mock pour les tests et le développement sans clé API.
- Pouvoir ajouter plus tard un modèle open source ou local sans réécrire les services métier.
- Centraliser les prompts, la gestion des erreurs, les limites, les coûts et les journaux.
- 🆕 Ajouter un `EmbeddingProvider` dans la même abstraction (modèle multilingue, l'arabe est obligatoire).
- 🆕 Versionner chaque prompt (`prompt_version`) : un changement de prompt invalide le cache correspondant.
- 🆕 Journaliser chaque appel dans `ai_usage_logs` : tâche, fournisseur, modèle, jetons, latence, coût estimé, cache utilisé ou non.
- 🆕 Placer le cache (§8.7) devant le fournisseur.

### 8.4 🆕 Autres abstractions

| Interface | Implémentation dev | Implémentation production |
|---|---|---|
| `AIProvider` / `EmbeddingProvider` | Mock | API externe, puis modèle open source/local |
| `StorageProvider` | Disque local (volume Docker) | Stockage compatible S3 (fournisseur à choisir) |
| `EmailProvider` | SMTP vers Mailpit | SMTP d'un fournisseur (à choisir) |
| Render Service | Playwright local | Playwright dans le conteneur worker |

Le Render Service regroupe deux usages de Chromium : la conversion HTML → PDF (§4.9) et la compilation des schémas Mermaid pour les valider (§4.6). Mermaid est embarqué localement à une version figée, sans CDN.

### 8.5 🆕 Services Docker Compose (développement)

| Service | Rôle | Remarque |
|---|---|---|
| `postgres` | Base de données + extension pgvector | Image `pgvector/pgvector` (tag PostgreSQL à confirmer à l'installation) |
| `redis` | File de tâches Celery | — |
| `mailpit` | Capture des emails | SMTP sur le port 1025, interface Web sur le port 8025 |
| `api` | Backend FastAPI | — |
| `worker` | Workers Celery | Contient pypdfium2, Docling, OCR et Playwright |

**Pas de MinIO :** le projet a été archivé par son éditeur en 2026 (plus d'images Docker officielles, plus de correctifs de sécurité). Le développement utilise le disque local. Si un stockage S3 auto-hébergé devient nécessaire, les alternatives actives sont SeaweedFS (Apache-2.0) et Garage (AGPL-3.0).

### 8.6 🆕 File de tâches

- Celery avec Redis comme broker. L'état des traitements est enregistré dans `processing_jobs` (PostgreSQL), pas dans Redis.
- Trois files : `pdf` (extraction, OCR — gourmand en CPU), `ai` (appels au fournisseur) et `render` (export PDF, validation Mermaid).
- Tâches idempotentes (relançables sans effet de bord) avec nouvelles tentatives et délai croissant en cas d'erreur du fournisseur AI.
- Les workers tournent dans Docker : Celery n'est pas officiellement supporté sous Windows.

### 8.7 🆕 Stratégie de cache

- Fichiers : un PDF identique (même SHA-256) n'est stocké et extrait qu'une fois (tables `stored_files`, `document_pages`, `document_chunks`).
- Générations IA : clé = SHA-256 de (empreinte du fichier + tâche + paramètres + `prompt_version` + modèle). Si 30 élèves importent le même cours avec les mêmes réglages, l'IA ne travaille qu'une fois.
- Seules les sorties **non modifiées** sont mises en cache ; les modifications d'un utilisateur restent dans son propre résumé.
- Limite connue : un utilisateur pourrait déduire qu'un fichier identique a déjà été traité (réponse instantanée). Ce risque est jugé faible pour des supports de cours ; il sera mentionné dans la politique de confidentialité (voir §16).

## 9. Base de données

| Table | Rôle |
|---|---|
| users | Comptes utilisateurs |
| user_preferences | Langue, thème et préférences |
| courses | Cours et matières |
| documents | Métadonnées et chemin de stockage des PDF |
| summaries | Résumés générés et paramètres utilisés |
| chapters | Chapitres et sections extraits |
| visual_content | Schémas, illustrations et mind maps |
| quizzes | Quiz et QCM |
| flashcards | Cartes de révision |
| processing_jobs | Statut des traitements asynchrones |

🆕 Nouvelles tables v1.1 :

| Table | Rôle |
|---|---|
| stored_files | Fichier PDF unique par empreinte SHA-256 : taille, type, nombre de pages, clé de stockage |
| document_pages | Une ligne par page : texte, couche texte présente ou non, OCR utilisé, page illisible |
| document_chunks | Extraits du cours : pages de début/fin, zones (bbox), texte, empreinte, vecteur d'embedding, modèle d'embedding |
| ai_generation_cache | Résultats IA réutilisables, indexés par clé de cache |
| ai_usage_logs | Journal des appels IA : quotas, coûts, latence |
| password_reset_tokens | Jetons de réinitialisation hachés, expiration, date d'utilisation |
| content_reports | Signalements d'erreurs par les utilisateurs (bloc concerné, message) |

🆕 Tables existantes modifiées :

| Table | Changement |
|---|---|
| documents | Référence `stored_file_id` (le fichier physique est partagé, le document reste propre à l'utilisateur) |
| summaries | Contenu en blocs JSONB (§6.4) + `prompt_version`, fournisseur et modèle utilisés |
| visual_content | `format` (mermaid, markmap, reactflow), `is_valid`, `validation_error` |
| processing_jobs | `stage`, `progress`, identifiant de tâche Celery, message d'erreur |

```text
USERS 1---N COURSES
USERS 1---1 USER_PREFERENCES
COURSES 1---N DOCUMENTS
DOCUMENTS 1---N SUMMARIES
SUMMARIES 1---N CHAPTERS
SUMMARIES 1---N VISUAL_CONTENT
SUMMARIES 1---N QUIZZES
SUMMARIES 1---N FLASHCARDS
DOCUMENTS 1---N PROCESSING_JOBS
STORED_FILES 1---N DOCUMENTS            (v1.1)
STORED_FILES 1---N DOCUMENT_PAGES       (v1.1)
STORED_FILES 1---N DOCUMENT_CHUNKS      (v1.1)
USERS 1---N PASSWORD_RESET_TOKENS       (v1.1)
USERS 1---N AI_USAGE_LOGS               (v1.1)
USERS 1---N CONTENT_REPORTS             (v1.1)
SUMMARIES 1---N CONTENT_REPORTS         (v1.1)
```

Toutes les entités appartenant à un utilisateur doivent être protégées par des contrôles d'accès au niveau backend. Prévoir les clés étrangères, index, contraintes, timestamps et migrations Alembic.

🆕 Règles complémentaires :

- `stored_files`, `document_pages` et `document_chunks` sont partagés entre utilisateurs (adressés par contenu). On n'y accède **jamais** directement : toujours via une ligne `documents` appartenant à l'utilisateur connecté.
- L'extension pgvector est activée par une migration dès la phase 2. La dimension du vecteur dépend du modèle d'embeddings choisi : la colonne `embedding` est ajoutée en phase 4, avec un index HNSW. La colonne `embedding_model` permet de tout recalculer en cas de changement de modèle.

## 10. Sécurité, confidentialité et modèle gratuit

### 10.1 Sécurité

- Hashage des mots de passe avec Argon2.
- Sessions ou tokens sécurisés et expiration adaptée.
- Routes protégées et vérification des permissions côté serveur.
- Isolation stricte des fichiers et données par utilisateur.
- Validation du type réel de fichier, taille maximale et intégrité du PDF.
- Protection contre les abus, limitation des requêtes et journalisation.
- Clés API uniquement côté backend, dans les variables d'environnement.
- Fonction de suppression de compte, documents et résultats associés.
- 🆕 Fichiers jamais publics : téléchargement via un endpoint authentifié ou une URL signée de courte durée.
- 🆕 Limitation de débit renforcée sur la connexion, la réinitialisation du mot de passe et l'import de fichiers.
- 🆕 À la suppression d'un compte, un fichier partagé (`stored_files`) n'est effacé que lorsqu'aucun autre document ne le référence.

### 10.2 Gratuité

Le produit doit être gratuit pour les utilisateurs : pas d'abonnement, pas de formule Premium et pas de fonctionnalité pédagogique essentielle payante. Cependant, l'hébergement, le stockage, l'OCR et les appels aux modèles AI peuvent engendrer des coûts.

- Utiliser des offres gratuites ou open source lorsque c'est raisonnable.
- Optimiser le découpage des PDF et le nombre d'appels AI.
- Mettre en place des quotas techniques équitables si les ressources sont limitées.
- Prévoir une option de modèle open source/local selon les capacités de l'infrastructure.
- Ne jamais promettre une utilisation illimitée si les ressources ne le permettent pas.
- Expliquer clairement les limites de service sans introduire de paiement.
- 🆕 Le cache par empreinte (§8.7) est le premier levier d'économie.
- 🆕 Les quotas sont calculés à partir de `ai_usage_logs` et affichés à l'utilisateur. Pour référence, même NotebookLM limite ses comptes éducation gratuits à 10 quiz et 10 jeux de flashcards par jour.

> **Confidentialité :** ne pas utiliser les PDF des utilisateurs pour entraîner un modèle sans consentement explicite. Expliquer les éventuels transferts de documents vers un fournisseur AI externe et ne transmettre que les données nécessaires.

### 10.3 🆕 Conformité légale (à faire valider par un juriste)

- **Tunisie — loi organique n° 2004-63 :** l'article 28 n'autorise le traitement des données d'un enfant qu'avec le consentement de son tuteur **et** l'autorisation du juge de la famille. L'article 87 punit le non-respect de cette règle de deux ans d'emprisonnement et de 10 000 dinars d'amende (rappel du ministère en octobre 2026). Cela concerne directement les élèves du secondaire.
- Vérifier les formalités auprès de l'INPDP (déclaration du traitement) et l'encadrement du transfert de données vers un fournisseur AI situé à l'étranger.
- **Utilisateurs européens** (interface en allemand, italien, espagnol ou français) : RGPD. L'âge du consentement numérique varie entre 13 et 16 ans selon le pays.
- Politique de confidentialité et conditions d'utilisation dans les six langues, mentionnant le fournisseur AI, le cache partagé et les quotas.
- La décision sur l'accueil des mineurs est un point ouvert (§16).

## 11. Périmètre du MVP et critères d'acceptation

### 11.1 MVP — première version

- Inscription, connexion, déconnexion et réinitialisation du mot de passe.
- Dashboard fonctionnel.
- Importation et gestion des PDF.
- Extraction de texte et OCR de base.
- Résumé structuré multilingue.
- Choix de langue, longueur et niveau de simplification.
- Génération de diagrammes et mind maps.
- Références aux pages sources.
- Export PDF.
- Historique des cours et résumés.
- 🆕 Citations cliquables avec surlignage (Web).
- 🆕 Badges d'origine « Du cours » / « Complément IA ».
- 🆕 Extraction structurée Docling avec positions.
- 🆕 Validation des schémas Mermaid avant affichage.
- 🆕 Déduplication et cache par empreinte SHA-256.
- 🆕 Jeu d'évaluation minimal (au moins 5 PDF de référence).

### 11.2 À développer après le MVP

- AI Tutor conversationnel.
- Quiz et flashcards avancés.
- Recherche intelligente dans plusieurs PDF.
- Résumé multi-PDF.
- Éditeur avancé de résumé.
- Application mobile complète et synchronisée.
- 🆕 Idées issues de la recherche non retenues pour l'instant : voir l'Annexe B (backlog).

### 11.3 Critères d'acceptation

- Un utilisateur peut créer un compte et se connecter.
- Un utilisateur peut importer un PDF valide.
- Le système extrait le texte d'un PDF textuel.
- Le système peut traiter un PDF scanné avec OCR lorsque le moteur est configuré.
- Le système génère un résumé structuré dans les six langues.
- Le résumé conserve des références aux pages sources.
- Le système génère des schémas et mind maps cohérents.
- L'utilisateur peut exporter le résultat en PDF.
- Les interfaces Web sont utilisables sur ordinateur et mobile.
- Les documents et résultats d'un utilisateur ne sont pas accessibles aux autres utilisateurs.
- 🆕 Un clic sur une citation ouvre la bonne page du PDF avec le passage surligné.
- 🆕 Chaque bloc affiché porte un badge d'origine ; aucun bloc « Du cours » n'est affiché sans citation valide.
- 🆕 Aucun schéma invalide n'est affiché à l'utilisateur.
- 🆕 Le même PDF importé deux fois avec les mêmes paramètres est servi depuis le cache, sans nouvel appel IA (vérifiable dans `ai_usage_logs`).
- 🆕 L'email de réinitialisation est reçu (visible dans Mailpit en développement) et le lien ne fonctionne qu'une seule fois.
- 🆕 Le jeu d'évaluation passe avec le fournisseur mock en intégration continue.
- 🆕 Un tableau et une formule du PDF restent un tableau et une formule dans le résumé et dans l'export PDF.

## 12. Roadmap de développement

| Phase | Livrable | 🆕 Ajouts v1.1 |
|---|---|---|
| 1 | Fondations : monorepo, configuration, design system, dashboard initial | Docker Compose (PostgreSQL + pgvector, Redis, Mailpit) ; interfaces AI/Embedding/Storage/Email avec implémentations mock ou locales ; squelette Celery ; composants badge et citation dans le design system |
| 2 | Authentification et base de données | Réinitialisation du mot de passe via Mailpit ; toutes les tables v1.1 ; activation de pgvector |
| 3 | Upload, stockage, extraction PDF et OCR | SHA-256 et déduplication ; Docling avec positions ; `document_pages` ; workers Celery et progression ; mesure des ressources Docling |
| 4 | AI Summary et gestion multilingue | Blocs avec origine et citations ; cache et `ai_usage_logs` ; visionneuse PDF et citations cliquables ; extraits et embeddings ; jeu d'évaluation v0 |
| 5 | Visual Learning, diagrammes et mind maps | markmap ; validation Mermaid avec régénération ; édition React Flow |
| 6 | Export PDF et outils de révision | Export Playwright avec RTL, polices arabes et SVG |
| 7 | Application mobile React Native/Expo | Ouverture du PDF à la page citée |
| 8 | Tests, sécurité, optimisation et déploiement | Conformité légale (§10.3) ; stockage S3 de production ; fournisseur email de production |

> **Conseil de réalisation :** développer d'abord une version Web de qualité avec un backend stable. Le mobile réutilisera les mêmes API. Construire et tester une phase à la fois ; ne pas demander à Claude Code de développer toute la plateforme en une seule opération.

## 13. Structure du dépôt

🆕 Structure mise à jour (ajouts v1.1 marqués « v1.1 ») :

```text
ai-study-assistant/
├── apps/
│   ├── web/                 # Next.js
│   │   ├── app/
│   │   ├── components/
│   │   ├── hooks/
│   │   └── lib/
│   └── mobile/              # React Native + Expo
│       ├── app/
│       ├── components/
│       └── services/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── ai/              # AIProvider, EmbeddingProvider, prompts versionnés
│   │   ├── pdf/             # pypdfium2, Docling, OCR
│   │   ├── storage/         # v1.1 : StorageProvider (local, S3)
│   │   ├── email/           # v1.1 : EmailProvider + gabarits 6 langues
│   │   ├── render/          # v1.1 : Playwright (export PDF, validation Mermaid)
│   │   └── workers/         # Celery
│   ├── tests/
│   │   └── eval/            # v1.1 : PDF de référence + vérifications
│   └── requirements.txt
├── packages/
│   └── shared/
├── docs/
│   ├── cahier-des-charges-v1.1.md   # v1.1 : ce document
│   ├── archive/                     # v1.1 : versions précédentes
│   ├── decisions/                   # v1.1 : décisions d'architecture (ADR)
│   ├── requirements.md
│   ├── architecture.md
│   ├── database.md
│   └── development-roadmap.md
├── docker-compose.yml
├── .env.example
├── README.md
└── package.json
```

<!-- pagebreak -->

## 14. Premier prompt complet pour Claude Code (v1.1)

Copier le prompt ci-dessous dans Claude Code après avoir créé et ouvert le dossier `ai-study-assistant` (ou le dossier actuel du projet). Ce prompt concerne uniquement la Phase 1 : fondations et première interface Web. Il ne demande pas de prétendre que les intégrations futures sont déjà fonctionnelles.

🆕 Changements par rapport au prompt v1.0 : lecture du cahier des charges v1.1 ; ajout de Celery/Redis, pgvector, Mailpit, Docling, markmap, react-pdf et Playwright dans la stack ; abstractions Storage/Email/Embedding ; nouvelles tables ; interdiction de MinIO ; composants badge et citation ; dossier d'évaluation ; décisions documentées en ADR.

```text
# PROJECT: AI STUDY ASSISTANT
## Initial Project Setup — Phase 1 (specification v1.1)

Act as a Senior Full-Stack Software Architect and Senior Developer.

I want to build a professional, production-oriented educational AI platform called AI Study Assistant.

The complete specification is in docs/cahier-des-charges-v1.1.md (written in French).
Read it entirely before doing anything. Treat its decisions as validated.
Section 16 lists open points: do not decide them yourself; ask me.

Your responsibility is to create a clean, scalable, maintainable architecture that will support future development.

Do not build everything at once. Work step by step.

## 1. PROJECT VISION

AI Study Assistant is a free educational platform for students and learners.

Its main purpose is to transform PDF courses into easy-to-understand learning materials using AI.

Users will be able to:
- Upload PDF courses.
- Generate intelligent summaries.
- Simplify complex concepts.
- Extract important definitions.
- Generate educational diagrams.
- Generate mind maps.
- Create illustrated examples.
- Generate quizzes and flashcards.
- Ask questions about their courses.
- Export summaries into PDF.

Core differentiator: traceability. Every piece of content shows whether it comes from
the course ("From the course", with clickable page citations that open the PDF at the
right page with the passage highlighted) or is an AI supplement ("AI supplement").

The platform must support Web, Android and iOS.

The application must be 100% free for users.

## 2. DESIGN SYSTEM

Use a Premium SaaS visual identity.

Main colors:
- Primary Violet: #6654D9
- Blue: #3478F6
- White: #FFFFFF
- Dark: #17152B

Design requirements:
- Modern and professional interface.
- Clean dashboard.
- Elegant sidebar navigation.
- Rounded cards.
- Beautiful typography.
- Responsive layouts.
- Light and dark themes.
- Smooth and subtle animations.
- Consistent spacing and components.
- High-quality user experience.

Include in the design system from the start:
- An origin badge component: "From the course" (light blue) and "AI supplement" (light violet),
  always with a translated text label, never color alone.
- A citation chip component ("p. 12"), clickable, with hover state.

Avoid generic, outdated or amateur-looking interfaces.

## 3. TECHNOLOGY STACK

WEB:
- Next.js
- TypeScript
- App Router
- Tailwind CSS
- shadcn/ui

MOBILE:
- React Native
- Expo
- TypeScript
- Expo Router

BACKEND:
- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic

BACKGROUND JOBS:
- Celery with Redis as broker. Job state is stored in PostgreSQL (processing_jobs), not in Redis.
- Workers run in Docker (Celery is not officially supported on Windows).

DATABASE:
- PostgreSQL with the pgvector extension.

PDF PROCESSING:
- pypdfium2 (text-layer detection, page rendering; replaces PyMuPDF, see ADR 0008)
- Docling (structure, tables, reading order, position of each element)
- OCR support (PaddleOCR or equivalent)

VISUAL CONTENT:
- Mermaid (diagrams, validated server-side before being saved)
- markmap (mind map generation from hierarchical Markdown)
- React Flow for interactive diagrams and mind map editing.

PDF VIEWER (web):
- react-pdf with a custom highlight overlay.

PDF EXPORT:
- HTML templates rendered to PDF with Playwright (Chromium). Embedded fonts with Arabic support.

EMAIL:
- SMTP behind an EmailProvider abstraction. Mailpit in development.

FILE STORAGE:
- StorageProvider abstraction: local filesystem in development, S3-compatible in production.
- Do NOT use MinIO (archived upstream in 2026, no more official images or security fixes).

TESTING:
- Pytest
- Playwright

Use a monorepo structure with clear separation between applications and backend services.

## 4. LANGUAGES

The application must support:
- French (fr)
- Arabic (ar)
- English (en)
- German (de)
- Italian (it)
- Spanish (es)

Important requirements:
- Users can select their interface language.
- Users can independently select their AI summary language.
- Support Arabic right-to-left layouts.
- Use a proper internationalization architecture.
- Do not hardcode interface text throughout components.
- Transactional emails and exported PDFs must also be translatable (RTL for Arabic).

## 5. AUTHENTICATION

Email and password authentication only.

Required functionality:
- Registration
- Login
- Logout
- Forgot password
- Password reset (single-use, hashed, short-lived tokens; emails sent through EmailProvider)
- Secure password hashing (Argon2)
- Protected routes

Do not implement Google or social authentication.

## 6. MAIN APPLICATION MODULES

Prepare the architecture for:
1. Dashboard
2. My Courses
3. PDF Manager
4. AI Studio
5. AI Summary
6. Visual Learning
7. Mind Maps
8. AI Tutor
9. Quiz and Flashcards
10. Export Center
11. Settings
12. PDF Viewer with clickable citations

The first MVP will prioritize PDF upload, PDF extraction, AI summaries, visual diagrams, mind maps and PDF export.

## 7. AI ARCHITECTURE

Create an independent AI provider abstraction layer.

The first version will use an external AI API.

The architecture must allow switching to open-source or locally hosted AI models later without rewriting the entire application.

Do not hardcode an AI provider into business logic.

Use environment variables for API keys.

Do not invent API keys or expose secrets in frontend code.

Prepare interfaces for:
- Summary generation
- Content simplification
- Language translation
- Key concept extraction
- Diagram generation
- Mind map generation
- Quiz generation
- Embeddings (multilingual model, Arabic required) through an EmbeddingProvider

Additional rules:
- Version every prompt (prompt_version).
- Log every AI call in ai_usage_logs (task, provider, model, tokens, latency, estimated cost, cache hit).
- Put a cache in front of the provider. Cache key = SHA-256 of
  (file hash + task + parameters + prompt_version + model). Only unedited outputs are cached.
- Structured output: summaries are lists of blocks. Each block has
  origin ("document" | "ai_supplement") and citations [{page, chunk_id, bbox}].
  A "document" block without a valid citation (existing page) must be rejected or
  reclassified as "ai_supplement". bbox values come from extraction, never from the model.

AI-generated educational content must remain grounded in the uploaded document.

Page references should be preserved whenever possible.

## 8. DATABASE ARCHITECTURE

Prepare database models for:
- Users
- UserPreferences
- Courses
- Documents (referencing StoredFiles)
- Summaries (JSONB blocks, prompt_version, provider, model)
- Chapters
- VisualContent (format: mermaid | markmap | reactflow, is_valid, validation_error)
- Quizzes
- Flashcards
- ProcessingJobs (stage, progress, task id, error)
- StoredFiles (unique SHA-256, size, mime type, page count, storage key)
- DocumentPages (text, has_text_layer, ocr_used, unreadable flag)
- DocumentChunks (page range, bboxes, text, content hash, embedding_model;
  the vector column is added in Phase 4 once the embedding model is chosen)
- AIGenerationCache
- AIUsageLogs
- PasswordResetTokens
- ContentReports

StoredFiles, DocumentPages and DocumentChunks are shared and content-addressed.
Never query them directly: always go through a Documents row owned by the current user.

Use proper relationships, constraints, indexes and timestamps.

Create database migrations using Alembic, including enabling the pgvector extension.

## 9. PROJECT STRUCTURE

Use this initial structure:

ai-study-assistant/
  apps/
    web/
    mobile/
  backend/
    app/
      api/
      core/
      models/
      schemas/
      services/
      ai/
      pdf/
      storage/
      email/
      render/
      workers/
    tests/
      eval/
  packages/
    shared/
  docs/
    decisions/
  docker-compose.yml
  .env.example
  README.md

You may improve this structure if you identify a strong architectural reason. Document your decisions.

## 10. DEVELOPMENT RULES

Follow these rules strictly:
- Clean architecture.
- Reusable components.
- Type safety.
- Separation of concerns.
- Secure API design.
- Error handling.
- Input validation.
- Logging.
- Environment-based configuration.
- No duplicated business logic.
- No unnecessary dependencies.
- No fake implementations presented as finished features.

Use mock AI providers during initial development if no real API credentials are available.

Never invent working integrations or claim that an external service is connected when it is not.

## 11. FIRST DEVELOPMENT TASK

For this first phase:
1. Inspect the existing project directory (docs/ already contains the specification).
2. Initialize the monorepo.
3. Configure the Web application.
4. Configure the Mobile application.
5. Initialize the FastAPI backend.
6. Configure Docker Compose: PostgreSQL with pgvector, Redis, Mailpit.
7. Prepare environment configuration.
8. Create the provider abstractions (AIProvider, EmbeddingProvider, StorageProvider,
   EmailProvider) with mock or local implementations only.
9. Create the Celery application skeleton with a health-check task (no PDF processing yet).
10. Create the initial shared design system (including origin badges and citation chips).
11. Create the initial application structure.
12. Create backend/tests/eval/ with a README describing the planned reference PDFs
    (do not add copyrighted PDFs).
13. Prepare documentation.

Create these documentation files:
- docs/requirements.md
- docs/architecture.md
- docs/database.md
- docs/development-roadmap.md
- docs/decisions/ (one short ADR per key decision: Celery + Redis, storage without MinIO,
  Docling, pgvector, Playwright export)

Create a professional README.md with setup instructions.

Do not implement all business features yet.

Do not skip configuration or testing.

## 12. FIRST VISUAL RESULT

After the initial setup, create the first Web interface:

A beautiful responsive Dashboard containing:
- Sidebar navigation.
- AI Study Assistant logo and identity.
- Welcome section.
- Upload New Course button.
- Recent Courses section.
- Quick Access cards.
- Empty states for new users.
- User profile area.
- Language selector.

The dashboard must look like a real premium SaaS product.

Use realistic sample data only for the visual preview, clearly separated from actual application data.

## 13. FINAL REPORT

When this phase is complete:
- Explain the architecture.
- Show the created folder structure.
- List installed dependencies.
- Explain how to run Web, Mobile and Backend.
- Report the tests executed.
- Identify missing configurations.
- List the next recommended development tasks.

If something is ambiguous, explain your assumptions before implementing it.

Start by inspecting the project directory, then prepare the implementation plan and execute Phase 1.
```

## 15. Instructions pour continuer dans un autre compte ChatGPT

Le présent document contient le contexte du projet et le premier prompt Claude Code. Pour reprendre la discussion dans un autre compte ChatGPT, joindre ce document au nouveau chat et envoyer le message suivant :

```text
Je reprends le projet AI Study Assistant à partir de ce cahier des charges (version 1.1).
Lis attentivement l'intégralité du document joint. Il contient toutes les décisions,
fonctionnalités, choix techniques, architecture, base de données, roadmap et le prompt de la Phase 1.
Les ajouts de la version 1.1 sont signalés par 🆕.
Considère les décisions indiquées comme validées, sauf si je demande explicitement de les modifier.
Les points de la section 16 sont encore ouverts : ne les tranche pas sans moi.
Je veux continuer la conception et le développement étape par étape, sans perdre le contexte.
Commence par me confirmer que tu as compris le projet, résume les décisions essentielles,
puis accompagne-moi dans la prochaine étape.
```

<!-- pagebreak -->

## 16. 🆕 Points ouverts et risques

| # | Sujet | Pourquoi c'est important | Options | Échéance |
|---|---|---|---|---|
| 1 | Accueil des élèves mineurs | Loi 2004-63, art. 28 : consentement du tuteur **et** autorisation du juge de la famille ; sanctions pénales (art. 87) | ✅ **Décidé (13/12/2026)** : aucune condition d'âge à l'inscription, choix du porteur du projet. Risque juridique accepté et documenté (ADR 0013) ; avis juridique recommandé avant le lancement public | Avant le lancement public (ne bloque pas le développement) |
| 2 | Fournisseur AI initial | Coût, qualité en arabe, conditions de transfert de données | ✅ **Décidé (13/12/2026)** : Google Gemini pour les tests, avec consentement explicite tant que l'offre gratuite permet à Google de réutiliser les données (ADR 0009) | Avant la phase 4 |
| 3 | Modèle d'embeddings | Fixe la dimension de la colonne vecteur | ✅ **Décidé** : BGE-M3 en local, 1024 dimensions (ADR 0010) | Phase 4 |
| 4 | Hébergement et stockage S3 de production | Impact direct sur la gratuité | ✅ **Décidé (13/12/2026)** : Cloudflare R2 (compatible S3) (ADR 0013) | Phase 8 |
| 5 | Licence de MinerU | Licence propre, non standard | Vérifier, ou se limiter à Docling | Avant tout usage de MinerU |
| 6 | Cache partagé entre utilisateurs | Canal auxiliaire faible (§8.7) | ✅ **Décidé** : cache partagé, mentionné dans la politique de confidentialité (ADR 0011) | Phase 4 |
| 7 | Ressources de Docling | CPU, mémoire et modèles à télécharger : coût serveur | ✅ Mesuré : 3 à 5 s par page sur CPU (ADR 0008) | Phase 3 |
| 8 | Coordonnées des zones Docling | Origine en bas à gauche possible selon les cas | ✅ Normalisées en haut à gauche, vérifié dans la visionneuse (ADR 0008) | Phase 3 |
| 9 | Fournisseur d'emails de production | Délivrabilité des emails de réinitialisation | ✅ **Décidé (13/12/2026)** : Brevo en SMTP (ADR 0013) | Phase 8 |

## Annexe A — 🆕 Projets de référence (vérifiés le 12/12/2026)

| Projet | Étoiles GitHub | Licence | Ce qu'on peut en reprendre |
|---|---|---|---|
| HKUDS/DeepTutor | ≈ 67 000 | Apache-2.0 | Diagnostic des points faibles, questions générées selon les faiblesses, parcours guidé |
| lfnovo/open-notebook | ≈ 43 000 | MIT | Clone de NotebookLM : citations, podcasts de 1 à 4 voix, transformations |
| Cinnamon/kotaemon | ≈ 26 000 | Apache-2.0 | Questions-réponses sur documents avec citations |
| MODSetter/SurfSense | ≈ 17 000 | Apache-2.0 | Fonctionnement privé, en local |
| docling-project/docling | ≈ 72 000 | MIT | Extraction structurée retenue |
| opendatalab/MinerU | ≈ 85 000 | Licence propre | Formules en LaTeX (option) |
| datalab-to/marker | ≈ 41 000 | Apache-2.0 (poids sous conditions) | Alternative d'extraction rapide |
| PaddlePaddle/PaddleOCR | ≈ 94 000 | Apache-2.0 | OCR |
| markmap/markmap | ≈ 13 000 | MIT | Mind maps retenues |
| pgvector/pgvector | ≈ 24 000 | PostgreSQL | Recherche sémantique retenue |
| wojtekmaj/react-pdf | ≈ 11 000 | MIT | Visionneuse retenue |
| axllent/mailpit | ≈ 11 000 | MIT | Emails en développement |
| SSShooter/ebook-to-mindmap | ≈ 1 500 | MIT | PDF découpé en chapitres puis mind map |
| Li-Evan/BloomTutor | ≈ 360 | — | Tuteur socratique adaptatif |
| lynote-ai/ai-tutor | ≈ 210 | MIT | Tuteur auto-hébergé pour préparer les examens |
| open-spaced-repetition/py-fsrs, ts-fsrs | ≈ 550 / 920 | MIT | Répétition espacée (backlog, idée 7) |

Produits commerciaux étudiés : NotebookLM / Gemini Notebook (réponses sourcées, quiz, flashcards, podcasts ; pas de répétition espacée ; quotas gratuits), Knowt, Quizlet, StudyFetch, Turbolearn (pas de mind maps chez Knowt et StudyFetch selon un comparatif). Marché tunisien : ReviserBac.tn (annales, simulateur, planning ; résumés en arabe « en préparation ») et l'application « Bac 2026 » (sujets officiels corrigés).

## Annexe B — 🆕 Backlog des idées non retenues pour l'instant

Ces idées viennent de la même recherche. Elles ne font pas partie du MVP mais sont conservées ici pour ne rien perdre.

1. (7) Répétition espacée avec l'algorithme FSRS (py-fsrs / ts-fsrs) : principal avantage face à NotebookLM.
2. (8) Types de quiz variés (QCM, vrai/faux, texte à trous, réponse courte), difficulté selon la taxonomie de Bloom, bouton « pourquoi j'ai faux ? ».
3. (9) Carte des points faibles : chaque erreur rattachée à un concept, puis « concepts à retravailler ».
4. (10) Mode Feynman : l'élève explique un concept avec ses mots, l'IA vérifie par rapport au PDF.
5. (11) Tuteur socratique : indices progressifs au lieu de la réponse directe.
6. (12) Simulateur d'examen chronométré à partir du cours, puis des annales.
7. (13) Glossaire bilingue FR ↔ AR des termes techniques (en Tunisie, les sciences passent de l'arabe au français au lycée).
8. (14) Classement des cours par section du bac tunisien et planning de révision à partir de la date d'examen.
9. (15) Résumé audio / podcast multilingue (ex. podcastfy) ; qualité de la voix arabe à tester.
10. (16) Flashcards hors ligne sur mobile (Expo + SQLite).
11. (17) Partage d'un paquet de flashcards par lien avec sa classe.
12. (18) Import de photos de cahier, de PPTX et de vidéos YouTube.

## Annexe C — 🆕 Sources de la recherche

- Open Notebook : https://github.com/lfnovo/open-notebook
- DeepTutor : https://github.com/HKUDS/DeepTutor — rapport technique : https://arxiv.org/pdf/2604.26962
- Alternatives open source à NotebookLM : https://openalternative.co/alternatives/notebooklm — https://www.eweek.com/news/5-notebooklm-alternatives-2026/
- NotebookLM pour étudiants : https://blog.google/technology/google-labs/notebooklm-student-features/
- Quotas Gemini Notebook (éducation) : https://services.google.com/fh/files/misc/gemininotebook_gfe_one_pager.pdf
- Comparatifs d'outils d'étude : https://www.forasoft.com/blog/article/ai-tools-creating-study-guides — https://notibo.net/blog/best-pdf-to-flashcards-app — https://studypdf.net/reviews/best-ai-study-tools-2026
- FSRS : https://github.com/open-spaced-repetition/awesome-fsrs
- Comparatif d'extracteurs PDF : https://www.marktechpost.com/2026/07/24/datalab-marker-v2-vs-mineru-docling-and-liteparse-benchmark-breakdown/
- Docling (document et provenance) : https://docling-project.github.io/docling/reference/docling_document/
- Fin de MinIO Community Edition : https://dev.to/rosgluk/minio-ce-in-2026-retired-upstream-source-only-and-what-to-use-1k02 — https://itsfoss.com/news/minio-moves-away-from-open-source/
- Loi organique 2004-63 : https://legislation-securite.tn/latest-laws/loi-organique-n-2004-63-du-27-juillet-2004-portant-sur-la-protection-des-donnees-a-caractere-personnel/ — https://www.ins.tn/sites/default/files/2020-04/Loi%2063-2004%20Fr.pdf
- Rappel des sanctions (octobre 2026) : https://businessnews.com.tn/2026/10/01/photos-et-videos-denfants-sur-internet-jusqua-deux-ans-de-prison-et-10-000-dinars-damende/1421030/
- Protection des mineurs en droit tunisien : https://www.village-justice.com/articles/protection-mineur-egard-des-atteintes-menacant-ses-donnees-personnelles-droit,33494.html
- Marché tunisien : https://www.reviserbac.tn/en/ressources — https://mwm.ai/apps/bac-2026/6775054648

---

À noter : les choix de stack sont des recommandations de conception établies dans la discussion. Avant la mise en production, il faudra vérifier les versions compatibles, les coûts réels des fournisseurs, les conditions d'utilisation et les exigences légales applicables. 🆕 L'état des projets open source cités (activité, licences) a été vérifié le 12 décembre 2026 ; il évolue vite et doit être revérifié au moment de l'installation.
