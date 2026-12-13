# 0003 — PyMuPDF + Docling pour l'extraction

**Statut :** modifiée par l'[ADR 0008](0008-pdf-engine-pypdfium2-docling-rapidocr.md) (pypdfium2 à la place de PyMuPDF, pour la licence)

## Contexte
Les citations cliquables exigent le texte **et** sa position (bbox) page par page, ainsi
que la structure (titres, tableaux, ordre de lecture).

## Décision
- PyMuPDF : détection de la couche texte, rendu des pages, extraction rapide.
- Docling : structure du document, tableaux, ordre de lecture, positions.
- Les bbox sont normalisées à l'ingestion avec l'origine en haut à gauche (§16 n° 8) ;
  elles viennent toujours de l'extraction, jamais du modèle IA.
- MinerU (formules) seulement après vérification de sa licence (§16 n° 5).

## Conséquences
- Docling consomme CPU, mémoire et modèles téléchargés : à mesurer en phase 3 (§16 n° 7).
- L'extraction tourne dans la file Celery `pdf`.
