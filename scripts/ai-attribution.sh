#!/bin/sh
# Keep AI-tool attribution (Claude, Copilot and similar) out of this repository's commits.
#
#   sh scripts/ai-attribution.sh strip <commit message file>   # used by .githooks/commit-msg
#   sh scripts/ai-attribution.sh check <git revision range>     # used by CI, e.g. origin/main..HEAD
#
# "strip" removes AI co-author trailers, session links and "Generated with ..." lines from a
# commit message, and refuses a commit whose author or committer is an AI tool identity.
# "check" lists commits in the range that still carry such attribution and exits 1 if any do.
# Human co-authors ("Co-authored-by: Jane Doe <jane@example.com>") are never touched.
set -eu

# Lines removed from commit messages (matched case-insensitively). Tool trailers are recognised by
# their addresses, so a human co-author who happens to be called Claude is kept.
LINE_PATTERN='^[[:space:]]*(co-authored-by:.*(@anthropic\.com|copilot@users\.noreply\.github\.com|@openai\.com)|co-authored-by:[[:space:]]*(github )?copilot[[:space:]]*<|claude-session:|[^[:alnum:]]*generated (with|by) \[?(claude|github copilot|copilot|chatgpt|codex))'
# Author or committer identities that belong to AI tools (exact tool names, or their addresses).
IDENTITY_PATTERN='^(claude( \(session\)| code)?|(github )?copilot|copilot-swe-agent|claude\[bot\]|copilot-swe-agent\[bot\]) <|@anthropic\.com>|copilot@users\.noreply\.github\.com>|<audit@local>'

strip() {
  file="$1"
  for ident in "$(git var GIT_AUTHOR_IDENT 2>/dev/null || true)" "$(git var GIT_COMMITTER_IDENT 2>/dev/null || true)"; do
    if printf '%s\n' "$ident" | grep -Eiq "$IDENTITY_PATTERN"; then
      echo "commit refused: the author/committer is an AI tool identity: ${ident%% <*}" >&2
      echo "Set your own: git config user.name \"Your Name\" && git config user.email you@example.com" >&2
      exit 1
    fi
  done
  if grep -Eiq "$LINE_PATTERN" "$file"; then
    tmp="$file.ai-attribution"
    grep -Eiv "$LINE_PATTERN" "$file" > "$tmp" || true
    # Drop the blank lines the removed trailers leave at the end of the message.
    awk '{ lines[NR] = $0 } END { last = NR; while (last > 0 && lines[last] ~ /^[[:space:]]*$/) last--; for (i = 1; i <= last; i++) print lines[i] }' "$tmp" > "$file"
    rm -f "$tmp"
    echo "note: AI attribution lines were removed from the commit message" >&2
  fi
}

check() {
  range="$1"
  found=0
  for commit in $(git rev-list "$range"); do
    problems=""
    if git log -1 --format='%an <%ae>%n%cn <%ce>' "$commit" | grep -Eiq "$IDENTITY_PATTERN"; then
      problems="AI author/committer"
    fi
    if git log -1 --format='%B' "$commit" | grep -Eiq "$LINE_PATTERN"; then
      problems="${problems:+$problems, }AI attribution in the message"
    fi
    if [ -n "$problems" ]; then
      echo "$(git log -1 --format='%h %s' "$commit") -> $problems"
      found=1
    fi
  done
  if [ "$found" -eq 1 ]; then
    echo "Commits above carry AI-tool attribution. Amend or rewrite them before merging (see CONTRIBUTING.md)." >&2
    exit 1
  fi
  echo "No AI-tool attribution in $range."
}

case "${1:-}" in
  strip) strip "${2:?usage: $0 strip <message file>}" ;;
  check) check "${2:?usage: $0 check <revision range>}" ;;
  *) echo "usage: $0 strip <message file> | check <revision range>" >&2; exit 2 ;;
esac
