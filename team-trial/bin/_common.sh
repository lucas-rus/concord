# shared by the kit's scripts (sourced, not run)
KIT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SESSIONS="$KIT/sessions"
REPO="$(git rev-parse --show-toplevel 2>/dev/null || true)"
[ -n "$REPO" ] || { echo "run this inside your clone of the test project" >&2; exit 1; }
TEAM_JSON="$REPO/.seamlock/team/team.json"
team_name() { python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$TEAM_JSON" 2>/dev/null; }
now_ms() { python3 -I -c 'import time; print(int(time.time()*1000))'; }
CURRENT="$REPO/.seamlock/ct-trial-session"   # path of the open session, per clone
open_session() { [ -f "$CURRENT" ] && cat "$CURRENT"; }
log_event() {  # log_event <session-dir> <kind> <text>
  python3 -I -c 'import json,sys,time; open(sys.argv[1],"a").write(json.dumps({"t":int(time.time()*1000),"kind":sys.argv[2],"text":sys.argv[3]},ensure_ascii=False)+"\n")' \
    "$1/session.jsonl" "$2" "$3"
}
