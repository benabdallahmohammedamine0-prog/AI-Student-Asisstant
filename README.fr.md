# AI Study Assistant

[![CI](https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant/actions/workflows/ci.yml/badge.svg)](https://github.com/benabdallahmohammedamine0-prog/AI-Student-Asisstant/actions/workflows/ci.yml)

[English](README.md) · **Français**

Importe un cours en PDF et obtiens un résumé clair, des schémas, un quiz et des
flashcards, en six langues, où **chaque idée renvoie à la page d'où elle vient**. Un clic
sur un numéro de page, et le passage exact s'allume dans le PDF.

![Un bloc du résumé cite « p. 1 » : un clic et le passage s'allume dans le PDF ; les réponses du tuteur IA fonctionnent pareil](docs/screenshots/demo.gif)

## Ce qui le rend différent

La plupart des outils de révision par IA reformulent un cours et demandent qu'on leur
fasse confiance. Celui-ci est conçu pour que l'élève puisse tout vérifier :

- **Des résumés sourcés.** Chaque bloc indique s'il vient *du cours* (avec ses pages) ou
  s'il est un *complément IA* (une explication absente du PDF). Les numéros de page et
  les zones surlignées viennent de l'extraction du PDF, jamais du modèle : ils ne peuvent
  pas être inventés.
- **Des schémas vérifiés.** Les schémas et cartes mentales sont du code Mermaid écrit
  par l'IA, puis compilé par le serveur avant d'être affiché. Un schéma cassé n'est
  jamais montré.
- **Des révisions qui expliquent.** Les corrections du quiz et les flashcards renvoient
  à la page du cours qui contient la réponse.
- **Répétition espacée.** Les flashcards suivent FSRS : réponds « À revoir »,
  « Difficile », « Bien » ou « Facile », et chaque carte revient au moment où tu risques
  de l'oublier. La « Révision du jour » rassemble les cartes dues de tous tes cours.
  Avec assez de révisions, le calendrier s'adapte à ta mémoire. Les cartes s'exportent
  aussi vers Anki.
- **Un tuteur IA qui montre ses sources.** Pose une question sur un cours : chaque bloc
  tiré du cours renvoie à sa page, et le tuteur dit clairement quand le cours ne répond
  pas. « Plus simple » et « Un exemple » retravaillent les mêmes passages. La question
  porte sur un PDF ou sur tout le cours : chaque page indique alors son PDF.
- **Six langues,** dont l'arabe avec une interface entièrement de droite à gauche ; aussi
  le français, l'anglais, l'allemand, l'italien et l'espagnol. Le choix suit ton compte
  d'un appareil à l'autre.
- **Les PDF scannés aussi,** grâce à l'OCR.

| Quiz avec correction et page source | Flashcards |
|---|---|
| ![Quiz : mauvaise réponse en rouge, bonne réponse en vert, explication et page du cours](docs/screenshots/quiz.png) | ![Flashcard montrant la réponse et sa page du cours](docs/screenshots/flashcards.png) |

| Schéma vérifié avant affichage | Arabe, de droite à gauche |
|---|---|
| ![Diagramme de séquence de la poignée de main TCP, d'après la page 1](docs/screenshots/diagram.png) | ![La même page de résumé avec l'interface en arabe](docs/screenshots/summary-arabic.png) |

**Tuteur IA.** Les réponses tirées du cours citent leur page ; l'explication ajoutée par
l'IA est marquée à part. Un clic sur une page ouvre le PDF sur le passage.

![Tuteur IA : une question sur TCP et UDP, des blocs « Du cours » avec leur page, un complément IA, et le PDF avec le passage surligné](docs/screenshots/tutor.png)

### Application mobile

L'app iOS/Android (Expo) utilise la même API : cours, résumés, quiz, flashcards et
tuteur. Chaque numéro de page ouvre le lecteur PDF intégré sur le passage surligné, avec
zoom au pincement et par boutons.

<p>
  <img src="docs/screenshots/mobile-tutor.png" width="280" alt="Tuteur sur mobile : blocs « Du cours » avec leur page, et un complément IA">
  &nbsp;&nbsp;
  <img src="docs/screenshots/mobile-pdf.png" width="280" alt="Lecteur PDF sur mobile : la page 1 avec le passage cité surligné, boutons de page et de zoom">
</p>

Aussi : l'**export PDF** des résumés, la modification et le signalement d'erreur sur
chaque bloc.

## Comment ça marche

```mermaid
flowchart LR
    U[Élève<br/>web ou mobile] --> W[Next.js 16<br/>site web]
    U --> M[App Expo]
    W -- /api/v1 --> A[FastAPI]
    M -- jeton Bearer --> A
    A --> P[(PostgreSQL 17<br/>+ pgvector)]
    A --> R[(Redis)]
    R --> C[Workers Celery]
    C --> D[Docling + RapidOCR<br/>texte, pages, zones]
    C --> E[BGE-M3<br/>embeddings en local]
    C --> G[Gemini<br/>résumé, quiz, schémas]
    C --> X[Chromium<br/>vérif. Mermaid, export PDF]
    C --> S[(Fichiers : disque ou<br/>Cloudflare R2)]
```

1. **Extraction.** Docling lit le PDF (RapidOCR pour les scans) et garde, pour chaque
   morceau de texte, sa page et sa position dans la page.
2. **Recherche.** Les morceaux sont vectorisés en local avec BGE-M3 et rangés dans
   pgvector.
3. **Génération.** Gemini reçoit les morceaux utiles et doit répondre dans un schéma JSON
   strict, en citant le passage derrière chaque bloc « du cours ». Le serveur ne garde
   une citation que si ce passage figure vraiment dans un morceau envoyé, puis y attache
   la vraie page et la vraie zone de l'étape 1. Un bloc sans preuve devient
   *complément IA*.
4. **Cache partagé.** Un même cours, dans la même langue et avec les mêmes options, n'est
   généré qu'une fois, puis réutilisé : le quota d'IA gratuit va plus loin.

## Points techniques

- **Plus de 240 tests automatiques** (pytest + PostgreSQL), plus des tests de rendu dans
  Chromium et un jeu d'évaluation de 5 PDF de référence (dont un scan en arabe).
- **Tests de bout en bout** (Playwright) sur toute la pile dans la CI : inscription,
  import d'un PDF lu par Docling, résumé dont « p. 1 » surligne bien le passage, quiz,
  révision d'une flashcard, question au tuteur ; plus l'arabe de droite à gauche et la
  connexion.
- **CI à chaque push** (GitHub Actions) : lint, vérification des migrations et tests du
  backend ; types, lint et build du web ; types et lint du mobile ; tests de bout en bout.
- **Sécurité par défaut :** sessions côté serveur dans des cookies `HttpOnly`, contrôle
  de l'origine contre les requêtes venant d'autres sites, limite de tentatives de
  connexion, en-têtes de sécurité stricts, et un garde-fou qui empêche la production de
  démarrer avec des réglages dangereux (HTTP simple, mots de passe de développement, IA
  factice, stockage local…).
- **Aucun secret dans le front :** le site et l'app n'appellent jamais le fournisseur IA.
- **Confidentialité :** les PDF ne servent jamais à entraîner un modèle sans accord
  explicite ; avec l'offre IA gratuite, un avertissement demande l'accord avant tout
  envoi.
- **Prêt pour la production :** Docker Compose avec Caddy (HTTPS automatique), stockage
  privé sur Cloudflare R2, sauvegarde de la base chaque nuit — répétition complète
  réussie.
- **18 décisions d'architecture** documentées dans [docs/decisions](docs/decisions/).

## Technologies

| Domaine | Outils |
|---|---|
| Web | Next.js 16 (App Router), React 19, Tailwind CSS 4, shadcn/ui |
| Mobile | Expo SDK 58, Expo Router, React Native |
| API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic |
| Tâches | Celery, Redis |
| Données | PostgreSQL 17, pgvector |
| IA | Google Gemini, BGE-M3 (local), Docling, RapidOCR, Mermaid, FSRS |
| Exploitation | Docker, Caddy, GitHub Actions, uv, Playwright |

## L'essayer avec des amis

Sans serveur, sans nom de domaine, sans frais : l'app tourne sur ton PC et un
[Cloudflare Quick Tunnel](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)
gratuit donne un lien `https://….trycloudflare.com` à partager.

1. Faire une fois l'installation de [docs/development.md](docs/development.md) (Docker
   Desktop, Node.js, Python avec uv, `backend/.env`).
2. Installer une fois l'outil de tunnel :
   ```powershell
   winget install --id Cloudflare.cloudflared
   ```
3. Tout lancer et obtenir le lien :
   ```powershell
   .\scripts\demo.ps1
   ```
4. Tout arrêter :
   ```powershell
   .\scripts\demo-stop.ps1
   ```

Le lien marche tant que ton PC est allumé, et change à chaque lancement. `-Local` lance
sans tunnel (seulement `http://localhost:3000`), `-SkipBuild` réutilise le dernier build,
et `-Mobile` ouvre aussi l'app mobile dans le navigateur sur `http://localhost:8081`
(sur ton PC seulement).
Avec l'offre gratuite de Gemini, le quota d'IA du jour est partagé entre tous ceux qui
utilisent ton lien.

## État du projet

La version 1 est terminée : les huit phases du
[cahier des charges](docs/cahier-des-charges-v1.1.md) sont développées et testées.
C'est un projet personnel, lancé en local et partagé avec des amis ; il n'est pas
hébergé publiquement. Le [guide de déploiement](docs/deployment.md) décrit ce qu'une
mise en ligne publique demanderait.

## Documentation

- [Développement local](docs/development.md) · [Déploiement](docs/deployment.md) ·
  [Notes juridiques](docs/legal.md)
- [Cahier des charges](docs/cahier-des-charges-v1.1.md) ·
  [Exigences](docs/requirements.md) · [Architecture](docs/architecture.md) ·
  [Base de données](docs/database.md) · [Roadmap](docs/development-roadmap.md) ·
  [Décisions](docs/decisions/)
