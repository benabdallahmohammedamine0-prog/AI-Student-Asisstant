# Décisions d'architecture (ADR)

Chaque fichier explique une décision, son contexte et ses conséquences. Une décision
n'est jamais modifiée : on en écrit une nouvelle qui la remplace.

| # | Décision | Statut |
|---|---|---|
| [0001](0001-celery-redis-task-queue.md) | Celery + Redis pour les traitements longs | Acceptée |
| [0002](0002-storage-provider-without-minio.md) | `StorageProvider` : disque local en dev, S3 en prod, pas de MinIO | Acceptée |
| [0003](0003-pdf-extraction-pymupdf-docling.md) | PyMuPDF + Docling pour l'extraction | Modifiée par 0008 |
| [0004](0004-pgvector-same-database.md) | pgvector dans le même PostgreSQL | Acceptée (1024 dimensions, ADR 0010) |
| [0005](0005-pdf-export-playwright.md) | Export PDF par Playwright | Acceptée |
| [0006](0006-mobile-outside-workspaces.md) | Application mobile hors des workspaces npm | Acceptée |
| [0007](0007-auth-server-sessions.md) | Sessions serveur dans un cookie HttpOnly | Acceptée |
| [0008](0008-pdf-engine-pypdfium2-docling-rapidocr.md) | pypdfium2 + Docling + RapidOCR (remplace PyMuPDF) | Acceptée |
| [0009](0009-ai-provider-gemini-test-mode.md) | Gemini pour les tests, avec consentement explicite | Acceptée |
| [0010](0010-embeddings-bge-m3-local.md) | Embeddings BGE-M3 en local (1024 dimensions) | Acceptée |
| [0011](0011-shared-generation-cache.md) | Cache des générations partagé entre utilisateurs | Acceptée |
| [0012](0012-visuals-mermaid-chromium-markmap.md) | Schémas compilés dans Chromium, cartes mentales en arbre vérifié | Acceptée |
| [0013](0013-open-points-minors-r2-brevo.md) | Mineurs sans condition d'âge, Cloudflare R2, Brevo | Acceptée |
| [0014](0014-quiz-flashcards-server-checked.md) | Quiz et flashcards vérifiés et corrigés par le serveur | Acceptée |
| [0015](0015-mobile-bearer-sessions.md) | Mobile : mêmes sessions serveur en jeton porteur | Acceptée |
| [0016](0016-visual-identity-cahier.md) | Identité visuelle « Cahier » (remplace la palette du §7) | Acceptée |
| [0017](0017-ai-tutor.md) | Tuteur IA : questions asynchrones, réponses sourcées | Acceptée |
| [0018](0018-spaced-repetition-fsrs.md) | Répétition espacée des flashcards avec FSRS | Acceptée |
| [0019](0019-content-security-policy.md) | Content-Security-Policy avec un nonce par page | Acceptée |
| [0020](0020-personal-fsrs-parameters.md) | Historique des révisions et paramètres FSRS personnels | Acceptée |
