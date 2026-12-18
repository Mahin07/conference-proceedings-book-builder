#!/bin/sh
# Create .env.production on the server, with new random secrets made on the server itself.
#
#   sh deploy/make-env.sh books.example.edu
#
# The database password and the session-signing secret (JWT_SECRET) are generated here and written
# straight into .env.production, which only the current user can read. They are never printed, so
# they never pass through chat, email, a terminal recording or Git.
#
# Afterwards, open the file on the server (for example: nano .env.production) to add the email
# (SMTP) settings, SUPPORT_EMAIL and, when you are ready, Razorpay TEST keys.
set -eu
SITE="${1:-}"
if [ -z "$SITE" ]; then echo "usage: $0 <site address, e.g. books.example.edu>" >&2; exit 2; fi
case "$SITE" in
  *[!A-Za-z0-9.:/-]*) echo "The site address may only contain letters, digits and . : / -" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="$ROOT/.env.production"
if [ -e "$TARGET" ]; then
  echo "$TARGET already exists. It was not changed." >&2
  echo "Edit it by hand, or move it away first if you really want a new one (a new JWT_SECRET signs" >&2
  echo "everyone out; a new POSTGRES_PASSWORD does not change the password of an existing database)." >&2
  exit 1
fi

random_hex() { od -An -tx1 -N32 /dev/urandom | tr -d ' \n'; }   # 32 random bytes as 64 hex characters

HOST="${SITE#http://}"; HOST="${HOST#https://}"; HOST="${HOST%%/*}"; HOST="${HOST%%:*}"
CBM_SITE="$SITE"
CBM_HOST="$HOST"
CBM_DB_PASSWORD="$(random_hex)"
CBM_JWT="$(random_hex)"
export CBM_SITE CBM_HOST CBM_DB_PASSWORD CBM_JWT

umask 077
# Secrets reach awk through the environment (not the command line), so they do not show up in ps.
awk '
  /^SITE_ADDRESS=/      { print "SITE_ADDRESS=" ENVIRON["CBM_SITE"]; next }
  /^POSTGRES_PASSWORD=/ { print "POSTGRES_PASSWORD=" ENVIRON["CBM_DB_PASSWORD"]; next }
  /^JWT_SECRET=/        { print "JWT_SECRET=" ENVIRON["CBM_JWT"]; next }
  /^SMTP_FROM=/         { print "SMTP_FROM=ConferenceBookManager <no-reply@" ENVIRON["CBM_HOST"] ">"; next }
  { print }
' "$ROOT/.env.production.example" > "$TARGET.tmp"
mv "$TARGET.tmp" "$TARGET"
chmod 600 "$TARGET"

echo "Created $TARGET (readable only by $(id -un))."
echo "Generated and stored, not shown: POSTGRES_PASSWORD, JWT_SECRET."
echo "Still to fill in on this server when you have them: SMTP_HOST/SMTP_USERNAME/SMTP_PASSWORD,"
echo "SMTP_FROM (an address your mail provider lets you send from), SUPPORT_EMAIL, ALERT_WEBHOOK_URL,"
echo "and later RAZORPAY_KEY_ID/RAZORPAY_KEY_SECRET/RAZORPAY_WEBHOOK_SECRET (test keys first)."
