#!/bin/sh
# Daily database backup to the private R2 bucket (docs/deployment.md).
# Cron on the server, e.g. every night at 03:00:
#   0 3 * * * cd /opt/ai-study && ./deploy/backup.sh >> /var/log/ai-study-backup.log 2>&1
set -eu
COMPOSE="docker compose -f docker-compose.prod.yml --env-file .env.production"
POSTGRES_USER=$(grep '^POSTGRES_USER=' .env.production | cut -d= -f2)
POSTGRES_DB=$(grep '^POSTGRES_DB=' .env.production | cut -d= -f2)

echo "$(date -u +%FT%TZ) backup start"
# -Fc: compressed custom format, restored with pg_restore. The api container checks
# that what arrives really is a dump before storing it, then reads it back.
$COMPOSE exec -T postgres pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc \
  | $COMPOSE run --rm -T --no-deps api python -m app.ops.backup
