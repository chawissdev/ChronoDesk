#!/bin/sh
# Daily Postgres backup, run by the "backup" service in docker-compose.yml.
# Writes a pg_dump (custom format) to /backups (= ./backups on the host) once at
# start-up and then every day at BACKUP_HOUR_UTC:00, keeping the newest BACKUP_KEEP files.
# Neo4j is not backed up: the graph is rebuilt from Postgres (uv run chronodesk-graph --rebuild).
set -eu

KEEP="${BACKUP_KEEP:-7}"
HOUR="${BACKUP_HOUR_UTC:-3}"

backup() {
  file="/backups/chronodesk-$(date -u +%Y%m%d-%H%M).dump"
  if pg_dump -h postgres -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f "$file.part"; then
    mv "$file.part" "$file"
    echo "$(date -u +%FT%TZ) backup: wrote $file ($(du -h "$file" | cut -f1))"
  else
    rm -f "$file.part"
    echo "$(date -u +%FT%TZ) backup: pg_dump FAILED" >&2
    return 0
  fi
  # Keep only the newest $KEEP backups.
  ls -1t /backups/chronodesk-*.dump 2>/dev/null | tail -n +"$((KEEP + 1))" | while read -r old; do
    rm -f "$old" && echo "backup: removed old $old"
  done
}

until pg_isready -h postgres -U "$POSTGRES_USER" -q; do sleep 5; done
backup
while true; do
  next=$(date -u -d "today ${HOUR}:00" +%s)
  [ "$next" -le "$(date -u +%s)" ] && next=$(date -u -d "tomorrow ${HOUR}:00" +%s)
  sleep $((next - $(date -u +%s)))
  backup
done
