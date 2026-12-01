#!/usr/bin/env bash
# Start (or resume) a recorded session and run `seamlock-team up` in the foreground.
#   start.sh           live view, as usual
#   start.sh --plain   log lines instead of the live view
# Quit with Ctrl-C. Recording stops with it; run start.sh again to resume the same
# session (e.g. after the offline test), and finish.sh at the very end.
set -euo pipefail
source "$(dirname "$0")/_common.sh"
command -v seamlock-team >/dev/null || { echo "seamlock-team is not installed" >&2; exit 1; }
NAME="$(team_name)"; [ -n "$NAME" ] || { echo "not in a team here yet: seamlock-team init / join first" >&2; exit 1; }
mkdir -p "$SESSIONS"

# Keep a history of every snapshot ref (yours and your friend's), not just the latest.
git -C "$REPO" config core.logAllRefUpdates always

S="$(open_session || true)"
if [ -n "$S" ] && [ -d "$S" ]; then
  echo "resuming session $(basename "$S")"
  log_event "$S" session "resumed"
else
  S="$SESSIONS/$NAME-$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$S"
  echo "$S" > "$CURRENT"
  START="$(now_ms)"
  # Clock offset matters: "who was first" is decided with each laptop's own clock.
  OFFSET="$( (sntp -t 3 time.apple.com 2>/dev/null || true) | grep -Eo '^[+-][0-9.]+' | head -1 || true)"
  python3 -I - "$S/info.json" "$NAME" "$REPO" "$START" "$OFFSET" \
    "$(seamlock-team --version 2>&1)" "$(seamlock --version 2>&1)" "$(git -C "$REPO" rev-parse HEAD)" \
    "$(python3 -I -c 'import json,sys; c=json.load(open(sys.argv[1])); print(c.get("project",""))' "$TEAM_JSON")" <<'PY'
import json, sys
p, name, repo, start, off, ctv, cv, head, project = sys.argv[1:]
json.dump({"name": name, "repo": repo, "project": project, "start": int(start),
           "clock_offset_s": float(off) if off else None, "seamlock_team": ctv, "seamlock": cv,
           "head_at_start": head}, open(p, "w"), indent=1)
PY
  seamlock-team doctor > "$S/doctor-start.txt" 2>&1 || true
  log_event "$S" session "started"
  echo "new session $(basename "$S")  (clock offset vs time.apple.com: ${OFFSET:-unknown} s)"
fi

START="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["start"])' "$S/info.json")"
python3 -I "$KIT/bin/record.py" "$REPO" "$S" "$START" &
REC=$!
cleanup() {
  kill "$REC" 2>/dev/null || true
  wait "$REC" 2>/dev/null || true
  log_event "$S" session "up stopped"
  echo
  echo "recording paused. resume: $KIT/bin/start.sh   ·   end the session: $KIT/bin/finish.sh"
}
trap cleanup EXIT
trap ':' INT
log_event "$S" session "up started"
seamlock-team up "$@" || true
