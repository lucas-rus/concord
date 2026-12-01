#!/usr/bin/env bash
# Throw away ALL uncommitted work in the test project and match origin/main,
# so the next scenario starts clean. Only runs inside the sandbox (it has a .ct-sandbox file).
set -euo pipefail
source "$(dirname "$0")/_common.sh"
[ -f "$REPO/.ct-sandbox" ] || { echo "refusing: $REPO is not the ct-sandbox test project" >&2; exit 1; }
cd "$REPO"
git fetch -q origin 2>/dev/null || true
TARGET="$(git rev-parse -q --verify origin/main || git rev-parse HEAD)"
git checkout -q main 2>/dev/null || true
git reset -q --hard "$TARGET"
git clean -fdq
S="$(open_session || true)"; [ -n "$S" ] && log_event "$S" note "reset to $(git rev-parse --short HEAD)"
echo "clean at $(git rev-parse --short HEAD). wait until your seamlock-team view shows no open clashes before the next scenario."
