#!/bin/sh
# On the deployment host (operator crontab, host-local time):
# 15 2 * * * cd /srv/sms && /usr/bin/docker compose --env-file /etc/sms/production.env --profile operations run --rm -T backup
# Restoring: use only a clean isolated database, not the live service. Check
# gzip -t and restore as its owner with psql -X -v ON_ERROR_STOP=1 -1. See README.
set -eu
umask 077

fail() { printf '%s\n' "backup: $*" >&2; exit 1; }
[ "${SMS_BACKUP_ENCRYPTED_STORAGE:-0}" = 1 ] || fail 'confirm the encrypted backup mount before enabling backups'
[ "${PGUSER:-}" = sms_backup ] || fail 'the dedicated sms_backup login is required'
[ -n "${PGHOST:-}" ] || fail 'PGHOST is required'
[ -n "${PGDATABASE:-}" ] || fail 'PGDATABASE is required'
case "$PGDATABASE" in
    *[!a-z0-9_]*) fail 'invalid database name' ;;
    sms|sms_?*) ;;
    *) fail 'expected an SMS database name' ;;
esac
[ -z "${PGPASSWORD:-}" ] || fail 'use a private PGPASSFILE, not PGPASSWORD'
[ -z "${PGSERVICE:-}${PGSERVICEFILE:-}${PGHOSTADDR:-}" ] || fail 'unexpected libpq connection override'
[ -n "${PGPASSFILE:-}" ] && [ -f "$PGPASSFILE" ] && [ -r "$PGPASSFILE" ] && [ ! -L "$PGPASSFILE" ] || fail 'a readable, private PGPASSFILE is required'

private() {
    # Match any group/other permission bit without relying on GNU stat.
    exposed=$(find "$1" -maxdepth 0 \( -perm -0040 -o -perm -0020 -o -perm -0010 -o -perm -0004 -o -perm -0002 -o -perm -0001 \) -print) || return 1
    [ -z "$exposed" ]
}
private "$PGPASSFILE" || fail 'PGPASSFILE must have no group or other permissions'
dir=${SMS_BACKUP_DIR:-/backups}
[ -d "$dir" ] && [ ! -L "$dir" ] && [ -w "$dir" ] || fail 'use a pre-created protected backup directory'
private "$dir" || fail 'backup directory must not allow group or other access'
cd "$dir"
# mkdir is atomic across concurrent invocations. Verify no process is running
# before removing a stale lock after an unclean shutdown.
mkdir .sms-backup.lock 2>/dev/null || fail 'another backup is running or its lock needs review'
tmp=''
compressor=''
fifo=''
cleanup() {
    [ -z "$compressor" ] || kill "$compressor" 2>/dev/null || :
    [ -z "$fifo" ] || rm -f -- "$fifo"
    [ -z "$tmp" ] || rm -f -- "$tmp"
    rmdir .sms-backup.lock
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
name=school_db_$(date -u '+%Y-%m-%d_%H%M').sql.gz
[ ! -e "$name" ] && [ ! -L "$name" ] || fail 'the UTC minute already has a backup'
tmp=$(mktemp .sms-backup.XXXXXXXX)
# Stream through a private FIFO, not a plaintext temporary file. Observe both
# exit codes, including when pg_dump was built without gzip support.
export PGCONNECT_TIMEOUT=10
fifo=.sms-backup.lock/dump
mkfifo "$fifo"
gzip -6 <"$fifo" >"$tmp" &
compressor=$!
if ! pg_dump --no-password --format=plain --no-owner --no-privileges \
    --lock-wait-timeout=10s --dbname="$PGDATABASE" >"$fifo"; then
    wait "$compressor" || :
    compressor=''
    fail 'pg_dump failed; previous backups retained'
fi
if ! wait "$compressor"; then
    compressor=''
    fail 'compression failed; previous backups retained'
fi
compressor=''
[ -s "$tmp" ] && gzip -t "$tmp" || fail 'gzip verification failed'
# Publish atomically without an overwrite (hard link within the same mount).
ln "$tmp" "$name" || fail 'could not publish safely without overwriting'
rm -f -- "$tmp"
tmp=''
# Match only this job's regular output files older than 30 complete 24h periods.
find . -maxdepth 1 -type f -name 'school_db_[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]_[0-9][0-9][0-9][0-9].sql.gz' -mtime +29 -delete
printf 'Backup complete (UTC): %s\n' "$name"
