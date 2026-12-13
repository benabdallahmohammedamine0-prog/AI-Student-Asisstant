# 0005 — Export PDF par Playwright

**Statut :** acceptée (§2) — mise en œuvre le 13/12/2026 (phase 6)

## Contexte
L'export doit gérer l'arabe (RTL, ligatures), les tableaux, les formules et les schémas
SVG avec la même fidélité que l'écran.

## Décision
Gabarits HTML rendus par Chromium via Playwright (file Celery `render`). Le même moteur
sert à valider les schémas Mermaid côté serveur (phase 5).

## Mise en œuvre (phase 6)
- `app/render/export_pdf.py` : tout le texte est échappé ; le code Mermaid est placé dans
  un `<script type="text/plain">` (jamais interprété comme HTML) puis dessiné par le
  Mermaid figé du dépôt. Polices Noto Sans et Noto Naskh Arabic (OFL, 265 Ko) intégrées
  en `data:` ; contexte Chromium hors ligne, toute requête bloquée.
- Un seul Chromium par worker (`app/render/browser.py`), partagé avec la validation
  Mermaid : l'API synchrone de Playwright n'accepte qu'un pilote par thread.
- Mesuré : ≈ 4,5 s pour le premier export (démarrage de Chromium), ≈ 2 s ensuite, pour un
  résumé de 6 pages avec 2 schémas.

## Conséquences
- Rendu identique à l'interface ; polices web arabes disponibles.
- Chromium doit être installé dans l'image du worker `render` (image plus lourde, isolée
  des autres workers).
