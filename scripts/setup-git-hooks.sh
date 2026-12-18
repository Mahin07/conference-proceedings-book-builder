#!/bin/sh
# Turn on this repository's Git hooks (.githooks/) for the current clone. Run once after cloning:
#   sh scripts/setup-git-hooks.sh
# On Windows (PowerShell or Git Bash) the same command works:  git config core.hooksPath .githooks
set -eu
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
echo "Git hooks enabled (core.hooksPath=.githooks): AI attribution is removed from commit messages."
