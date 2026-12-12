# 0002 — `StorageProvider` : local en dev, S3 en prod, pas de MinIO

**Statut :** acceptée (§2, §8.4)

## Contexte
Les PDF doivent être stockés hors de la base, jamais exposés publiquement. MinIO, souvent
proposé pour simuler S3 en local, a vu son dépôt communautaire archivé en 2026.

## Décision
Interface `StorageProvider` (`save`, `read`, `exists`, `delete`). Implémentation
`LocalStorage` en développement : clés adressées par contenu
(`pdf/ab/cd/<sha256>.pdf`), écriture atomique, refus de toute clé qui sortirait du
dossier racine. Une implémentation S3 sera ajoutée en phase 8.

## Conséquences
- Le code métier ne connaît que l'interface ; changer de stockage = changer la config.
- Le choix de l'hébergeur S3 reste ouvert (§16 n° 4 : fournisseur compatible S3,
  SeaweedFS ou Garage).
