#!/usr/bin/env bash
# Put a timestamped marker in your session log, e.g.  mark.sh "S3 start"  or  mark.sh "verdict felt wrong"
# Markers that start with S<number> become sections in the timeline.
set -euo pipefail
source "$(dirname "$0")/_common.sh"
S="$(open_session)"; [ -n "$S" ] || { echo "no open session: run start.sh first" >&2; exit 1; }
[ $# -gt 0 ] || { echo "usage: mark.sh <text>" >&2; exit 1; }
log_event "$S" note "$*"
echo "$(date +%H:%M:%S) marked: $*"
