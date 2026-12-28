#!/bin/sh
# پشتیبان‌گیری خودکار — با cron اجرا کنید:  0 2 * * * /app/backup.sh
set -e
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p backups
if [ -n "$DATABASE_URL" ] && echo "$DATABASE_URL" | grep -q '^postgres'; then
  pg_dump "$DATABASE_URL" | gzip > "backups/db-$STAMP.sql.gz"
else
  cp db.sqlite3 "backups/db-$STAMP.sqlite3"
fi
tar czf "backups/media-$STAMP.tar.gz" media private_media 2>/dev/null || true
find backups -type f -mtime +14 -delete
