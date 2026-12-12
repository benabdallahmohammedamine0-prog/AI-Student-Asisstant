# @ai-study/web

Application web Next.js 16 d'AI Study Assistant. Voir le [README principal](../../README.md)
et [docs/architecture.md](../../docs/architecture.md).

```powershell
npm run dev:web      # depuis la racine du dépôt → http://localhost:3000
```

- Routes localisées : `app/[lang]/` (fr, ar, en, de, it, es) ; redirection dans `proxy.ts`.
- Textes : `i18n/dictionaries/*.json` (le français est la référence).
- Données d'exemple du dashboard : `lib/preview/sample-data.ts` uniquement.
