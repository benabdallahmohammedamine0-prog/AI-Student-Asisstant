# Exigences — AI Study Assistant

> Source de vérité : [cahier des charges v1.1](cahier-des-charges-v1.1.md). Ce document en
> extrait les exigences vérifiables. En cas de doute, le cahier des charges fait foi.

## 1. Produit

Plateforme **gratuite** qui transforme des cours PDF en résumés structurés, schémas et
cartes mentales, **chaque idée étant reliée à sa page source**. Web d'abord, puis
Android et iOS (Expo).

## 2. Exigences fonctionnelles (MVP, §11.1)

| ID | Exigence | Phase |
|---|---|---|
| F-01 | Inscription, connexion, déconnexion par email et mot de passe (pas de connexion sociale) | 2 |
| F-02 | Réinitialisation du mot de passe par email ; lien à usage unique | 2 |
| F-03 | Dashboard : cours récents, import, accès rapide, état vide | 1 (visuel), 3 (données) |
| F-04 | Import de PDF (type réel vérifié, 50 Mo max), stockage, déduplication SHA-256 | 3 |
| F-05 | Extraction du texte (pypdfium2), structure et positions (Docling), OCR (RapidOCR) | 3 ✔ |
| F-06 | Résumé structuré multilingue (fr, ar, en, de, it, es), langue indépendante du PDF | 4 ✔ |
| F-07 | Paramètres : langue, longueur, niveau de simplification, mode | 4 ✔ (sans « mode ») |
| F-08 | Blocs avec origine `document` / `ai_supplement` et citations `{page, chunk_id, bbox}` | 4 ✔ |
| F-09 | Citations cliquables : PDF ouvert à la bonne page, passage surligné (Web) | 4 ✔ |
| F-10 | Schémas Mermaid validés côté serveur, régénérés s'ils ne compilent pas | 5 ✔ |
| F-11 | Mind maps : génération markmap, édition React Flow | 5 ✔ |
| F-12 | Export PDF (Playwright), RTL et polices arabes inclus | 6 ✔ |
| F-16 | Quiz (QCM corrigé par le serveur) et flashcards, chaque élément relié aux pages du cours | 6 ✔ |
| F-13 | Historique des cours et résumés | 3–4 |
| F-14 | Signalement d'une erreur sur un bloc (`content_reports`) | 4 ✔ |
| F-15 | Interface en 6 langues, arabe en RTL, langue de l'interface ≠ langue du résumé | 1 |

Après le MVP (§11.2) : tuteur IA, quiz et flashcards avancés (répétition espacée FSRS, autres types de questions), recherche multi-PDF,
résumé multi-PDF, éditeur avancé, visionneuse PDF et export dans l'app mobile.

## 3. Exigences non fonctionnelles

| ID | Exigence |
|---|---|
| NF-01 | Aucune clé API ni secret dans le frontend ; clés uniquement en variables d'environnement backend |
| NF-02 | Mots de passe hachés avec Argon2 ; jetons de réinitialisation stockés hachés |
| NF-03 | Isolation stricte par utilisateur ; les tables partagées (`stored_files`, pages, extraits) ne sont lues qu'à travers un `documents` de l'utilisateur |
| NF-04 | Fichiers jamais publics (endpoint authentifié ou URL signée courte) |
| NF-05 | Limitation de débit sur connexion, réinitialisation et import |
| NF-06 | Couche IA interchangeable (`AIProvider`, `EmbeddingProvider`) ; passage possible à un modèle local |
| NF-07 | Cache des générations : SHA-256(fichier + tâche + paramètres + version du prompt + modèle) |
| NF-08 | Traitements longs en tâches Celery avec progression |
| NF-09 | Responsive ordinateur et mobile ; focus clavier visible ; mouvement réduit respecté |
| NF-10 | Gratuité : quotas techniques affichés, jamais de promesse d'usage illimité |
| NF-11 | Les PDF des utilisateurs ne servent jamais à entraîner un modèle sans consentement explicite |
| NF-12 | Aucun service externe présenté comme connecté s'il ne l'est pas (les mocks sont étiquetés) |

## 4. Critères d'acceptation

Repris tels quels du §11.3 du cahier des charges ; ils seront transformés en tests de
bout en bout au fil des phases.

## 5. Points ouverts

Les 9 points du §16 (mineurs, fournisseur IA, embeddings, hébergement S3, MinerU, cache
partagé, ressources Docling, coordonnées Docling, email de production) **ne sont pas
tranchés dans le code**. Ils attendent une décision du porteur du projet.
