# 0008 — pypdfium2 + Docling + RapidOCR (remplace PyMuPDF)

**Statut :** acceptée (phase 3, validée par le porteur du projet). Modifie l'[ADR 0003](0003-pdf-extraction-pymupdf-docling.md).

## Contexte
Le §2 retenait PyMuPDF pour la couche texte et le rendu. PyMuPDF est sous **AGPL-3.0** :
un service web qui l'utilise doit publier tout son code sous AGPL, sauf licence
commerciale d'Artifex. Le dépôt est public et n'a pas encore de licence.

## Décision
| Rôle | Bibliothèque | Licence |
|---|---|---|
| Validation, nombre de pages, couche texte par page | pypdfium2 (PDFium de Chrome) | Apache-2.0 / BSD-3 |
| Structure, ordre de lecture, tableaux, positions | Docling 2.158 | MIT |
| OCR | RapidOCR (modèles PP-OCR) sur onnxruntime | Apache-2.0 / MIT |
| Arabe dans RapidOCR | python-bidi | LGPL-3.0 (bibliothèque non modifiée) |
| Détection de langue | lingua | Apache-2.0 |

Chaîne (`backend/app/pdf/extraction.py`) :
1. pypdfium2 lit la couche texte de chaque page ; elle est « exploitable » si elle a au
   moins 20 lettres et moins de 20 % de caractères de remplacement ou privés.
2. Pour les pages sans texte exploitable, la page 1 de ces pages est lue avec le modèle
   OCR **arabe** pour choisir l'écriture : il lit aussi le latin (mesuré), alors que le
   modèle latin transforme l'arabe en suite de lettres sans sens. Un cours bilingue
   français/arabe reçoit donc le modèle arabe.
3. Docling traite les pages par lots de 8 (progression entre les lots). Les pages sans
   texte exploitable passent en **OCR pleine page** : en mode « zones d'image
   seulement », Docling rendait l'arabe scanné avec les mots dans l'ordre inverse.
4. Blocs → passages (`document_chunks`) par section, avec toutes leurs zones ;
   positions en points PDF, origine en haut à gauche (§16 n° 8 réglé).

## Mesures (§16 n° 7) — CPU, Windows, sans GPU
| Fichier | Premier passage (modèles à charger) | Modèles déjà en mémoire |
|---|---|---|
| Cours français, 2 pages, texte | 45–60 s | 9 s |
| Cours arabe, 1 page, texte | — | 7 s |
| Cours français scanné, 2 pages | — | 20 s |
| Cours arabe scanné, 1 page | 60 s (+ modèle arabe) | 10 s |

- Environ **3 à 5 s par page** une fois les modèles chargés : 300 pages ≈ 15 à 25 min.
- Mémoire : environ 1 Go par jeu de modèles ; au plus 2 jeux gardés en mémoire.
- Disque : environnement Python passé de 89 Mo à 1,5 Go (PyTorch) ; modèles téléchargés
  une fois depuis Hugging Face (cache `HF_HOME`, volume `model-cache` dans Docker).

## Conséquences
- Limites de service : 50 Mo et 300 pages par PDF, 30 imports par heure et par compte.
- **Formules** : gardées en texte. La conversion en LaTeX (`do_formula_enrichment`)
  demande un modèle de vision de plus, très lent sur CPU ; à réévaluer avec un GPU.
- **Qualité OCR arabe** : bonne sur un scan propre, avec quelques mots collés ; à
  mesurer sur le jeu d'évaluation avec de vrais cours scannés.
- En production, une fois les modèles en cache, mettre `HF_HUB_OFFLINE=1` pour que le
  worker ne contacte plus Hugging Face au démarrage.
- Revenir à PyMuPDF reste possible : seuls `validation.py` et `read_text_layer` en dépendent.
