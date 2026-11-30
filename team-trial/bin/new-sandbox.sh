#!/usr/bin/env bash
# Create the test project as a fresh git repo (host only, once).
#   new-sandbox.sh <dir> [git-remote-url]
# Then push it to a private GitHub repo your friend can clone, e.g.:
#   gh repo create ct-sandbox --private --source <dir> --push
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
DIR="${1:?usage: new-sandbox.sh <dir> [git-remote-url]}"
[ -e "$DIR" ] && { echo "$DIR already exists; pick a new folder" >&2; exit 1; }
mkdir -p "$DIR"
cp -R "$KIT/sandbox/." "$DIR/"
cd "$DIR"
git init -q -b main
git add -A
git commit -q -m "ct-sandbox: starting point"
if [ -n "${2:-}" ]; then
  git remote add origin "$2"
  git push -q -u origin main
  git remote set-head origin main
fi
echo "created $DIR ($(git rev-parse --short HEAD))"
