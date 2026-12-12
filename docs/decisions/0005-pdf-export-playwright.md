# 0005 — Export PDF par Playwright

**Statut :** acceptée (§2) — mise en œuvre en phase 6

## Contexte
L'export doit gérer l'arabe (RTL, ligatures), les tableaux, les formules et les schémas
SVG avec la même fidélité que l'écran.

## Décision
Gabarits HTML rendus par Chromium via Playwright (file Celery `render`). Le même moteur
sert à valider les schémas Mermaid côté serveur (phase 5).

## Conséquences
- Rendu identique à l'interface ; polices web arabes disponibles.
- Chromium doit être installé dans l'image du worker `render` (image plus lourde, isolée
  des autres workers).
