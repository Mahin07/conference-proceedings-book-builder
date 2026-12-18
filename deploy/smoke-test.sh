#!/bin/sh
# Check a running ConferenceBookManager site from the outside, without signing in and without
# changing any data. Use it after every deployment and upgrade:
#
#   sh deploy/smoke-test.sh https://books.example.edu
#
# Exit status 0 means every check passed. Each check prints PASS or FAIL with what was seen.
# For a local trial on https://localhost (Caddy's own certificate authority), pass the root
# certificate:  SMOKE_CURL_OPTS="--cacert caddy-root.crt" sh deploy/smoke-test.sh https://localhost
#
# One check sends a webhook with a wrong signature; the API rejects it (nothing is stored) and
# logs one "rejected webhook" warning. That warning in the log is expected.
set -u
SITE="${1:-}"
if [ -z "$SITE" ]; then echo "usage: $0 https://your-site" >&2; exit 2; fi
SITE="${SITE%/}"
OPTS="${SMOKE_CURL_OPTS:-}"
failures=0

pass() { echo "PASS  $1"; }
fail() { echo "FAIL  $1"; failures=$((failures + 1)); }

# status <method> <path> -> prints the HTTP status code (000 when the request failed)
status() {
  # shellcheck disable=SC2086
  curl -sS $OPTS -o /dev/null -w '%{http_code}' --max-time 20 -X "$1" \
    -H 'Content-Type: application/json' -d '{}' "$SITE$2" 2>/dev/null || true
}
get_status() {
  # shellcheck disable=SC2086
  curl -sS $OPTS -o /dev/null -w '%{http_code}' --max-time 20 "$SITE$1" 2>/dev/null || true
}
headers() {
  # shellcheck disable=SC2086
  curl -sS $OPTS -D - -o /dev/null --max-time 20 "$SITE$1" 2>/dev/null | tr -d '\r'
}
expect() {  # expect <description> <actual> <allowed codes separated by spaces>
  desc="$1"; actual="$2"; shift 2
  for code in "$@"; do
    if [ "$actual" = "$code" ]; then pass "$desc ($actual)"; return; fi
  done
  fail "$desc (got $actual, expected $*)"
}
has_header() {  # has_header <description> <headers> <case-insensitive pattern>
  if printf '%s\n' "$2" | grep -qi "$3"; then pass "$1"; else fail "$1 (header missing: $3)"; fi
}

echo "Checking $SITE"

# 1. The API is up and every readiness check (database, migrations, storage, job worker) is green.
# shellcheck disable=SC2086
ready="$(curl -sS $OPTS --max-time 20 "$SITE/api/health/ready" 2>&1 || true)"
if printf '%s' "$ready" | grep -q '"status":"ready"'; then pass "API ready (/api/health/ready)"
else fail "API ready (/api/health/ready answered: $(printf '%s' "$ready" | head -c 300))"; fi

# 2. The web app serves its public pages.
expect "home page" "$(get_status /)" 200
expect "university sign-in page" "$(get_status /university/login)" 200
expect "platform admin sign-in page" "$(get_status /admin/login)" 200

# 3. HTTPS: plain HTTP is redirected, and browsers are told to stay on HTTPS.
case "$SITE" in
  https://*)
    host="${SITE#https://}"
    # shellcheck disable=SC2086
    redirect="$(curl -sS $OPTS -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 20 "http://$host/" 2>/dev/null || true)"
    case "$redirect" in
      30[1278]\ https://*) pass "HTTP redirects to HTTPS ($redirect)" ;;
      *) fail "HTTP redirects to HTTPS (got: $redirect)" ;;
    esac
    web_headers="$(headers /)"
    has_header "HSTS header on the web app" "$web_headers" '^strict-transport-security:'
    ;;
  *) web_headers="$(headers /)"; echo "SKIP  HTTPS checks (site is not https://)" ;;
esac

# 4. Security headers.
has_header "Content-Security-Policy on the web app" "$web_headers" '^content-security-policy:'
api_headers="$(headers /api/health)"
has_header "API: X-Content-Type-Options nosniff" "$api_headers" '^x-content-type-options: *nosniff'
has_header "API: X-Frame-Options DENY" "$api_headers" '^x-frame-options: *deny'
has_header "API: no caching of API responses" "$api_headers" '^cache-control:.*no-store'

# 5. Production lock-down: no API explorer, no payment simulator, private data needs a session.
expect "API docs hidden (/api/docs)" "$(get_status /api/docs)" 404
expect "OpenAPI schema hidden (/api/openapi.json)" "$(get_status /api/openapi.json)" 404
expect "payment simulator absent" "$(status POST /api/subscriptions/mock-payments/simulate)" 404 405
expect "signed-out user cannot read their account (/api/auth/me)" "$(get_status /api/auth/me)" 401
expect "signed-out user cannot list conferences" "$(get_status /api/conferences)" 401

# 6. Payments: a webhook with a wrong signature is refused (400), or payments are switched off (503).
# shellcheck disable=SC2086
webhook="$(curl -sS $OPTS -o /dev/null -w '%{http_code}' --max-time 20 -X POST \
  -H 'Content-Type: application/json' -H 'X-Razorpay-Signature: smoke-test-invalid' \
  -H 'X-Razorpay-Event-Id: smoke-test' -d '{"event":"payment.captured"}' \
  "$SITE/api/subscriptions/payments/razorpay/webhook" 2>/dev/null || true)"
expect "webhook with a wrong signature is refused" "$webhook" 400 503
if [ "$webhook" = "503" ]; then echo "NOTE  online payment is switched off (no Razorpay keys set)"; fi

# 7. Response time of the readiness check.
# shellcheck disable=SC2086
seconds="$(curl -sS $OPTS -o /dev/null -w '%{time_total}' --max-time 20 "$SITE/api/health/ready" 2>/dev/null || echo 99)"
if awk -v t="$seconds" 'BEGIN { exit !(t < 2.0) }'; then pass "readiness answers in ${seconds}s"
else fail "readiness answers in ${seconds}s (slower than 2s)"; fi

echo
if [ "$failures" -eq 0 ]; then echo "All checks passed."; exit 0; fi
echo "$failures check(s) failed."; exit 1
