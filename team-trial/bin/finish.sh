#!/usr/bin/env bash
# End the session: gather everything into the session folder and pack it as one .tar.gz
# to send to your friend (or to whoever builds the timeline).
# Stop `seamlock-team up` (Ctrl-C in start.sh) first.
set -euo pipefail
source "$(dirname "$0")/_common.sh"
S="$(open_session || true)"; [ -n "$S" ] && [ -d "$S" ] || { echo "no open session" >&2; exit 1; }
if [ -f "$REPO/.seamlock/team/up.json" ] && kill -0 "$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["pid"])' "$REPO/.seamlock/team/up.json" 2>/dev/null)" 2>/dev/null; then
  echo "seamlock-team up is still running: stop it (Ctrl-C in start.sh), then run finish.sh again" >&2; exit 1
fi
cd "$REPO"
log_event "$S" session "finished"
START="$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["start"])' "$S/info.json")"
seamlock-team doctor > "$S/doctor-end.txt" 2>&1 || true

# 1. seamlock-team's own state files, with secrets (team key, relay/mailbox keys) blanked out
mkdir -p "$S/state"
for f in .seamlock/team/*.json; do
  python3 -I - "$f" "$S/state/$(basename "$f")" <<'PY'
import json, re, sys
def scrub(v):
    if isinstance(v, dict):
        return {k: ("<redacted>" if re.search(r"token|key|secret|invite|password", k, re.I) and isinstance(v[k], str) else scrub(v[k])) for k in v}
    if isinstance(v, list):
        return [scrub(x) for x in v]
    return v
try:
    d = json.load(open(sys.argv[1]))
except ValueError:
    sys.exit(0)
json.dump(scrub(d), open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
PY
done

# 2. snapshot history from the reflogs, and a diff per snapshot
mkdir -p "$S/snapshots"
: > "$S/snapshots/index.jsonl"
for ref in $(git for-each-ref --format='%(refname)' refs/seamlock); do
  label="${ref#refs/seamlock/}"; label="${label//\//-}"
  prev=""
  # reflog is newest first; walk oldest first
  git reflog show --date=unix --format='%H %gd' "$ref" 2>/dev/null | sed '1!G;h;$!d' | while read -r sha gd; do
    t="${gd##*@\{}"; t="${t%\}}"
    [ "$((t * 1000))" -ge "$START" ] || { prev="$sha"; continue; }
    from="${prev:-$(git rev-parse "$sha^" 2>/dev/null || echo "$sha")}"
    n=$(printf '%03d' "$(grep -c "\"ref\": \"$label\"" "$S/snapshots/index.jsonl" || true)")
    out="$S/snapshots/$label/$n-$t-${sha:0:8}.diff"
    mkdir -p "$S/snapshots/$label"
    git diff "$from" "$sha" > "$out" 2>/dev/null || true
    base="$(git rev-parse "$sha^" 2>/dev/null || true)"
    python3 -I - "$S/snapshots/index.jsonl" "$label" "$sha" "$t" "$from" "$(git diff --shortstat "$from" "$sha" 2>/dev/null)" \
      "$(git diff --stat=100 "$base" "$sha" 2>/dev/null | tail -n +1)" "${out#$S/}" <<'PY'
import json, sys
p, ref, sha, t, frm, step, total, diff = sys.argv[1:]
open(p, "a").write(json.dumps({"ref": ref, "sha": sha, "t": int(t) * 1000, "from": frm,
    "step": step.strip(), "vs_head": total, "diff": diff}, ensure_ascii=False) + "\n")
PY
    prev="$sha"
  done
done

# 3. a bundle with every snapshot, so the code at any moment can be checked out later
i=0
for sha in $(python3 -I -c 'import json,sys; [print(json.loads(l)["sha"]) for l in open(sys.argv[1])]' "$S/snapshots/index.jsonl" | sort -u); do
  git update-ref "refs/ct-trial/$i" "$sha"; i=$((i + 1))
done
if [ "$i" -gt 0 ]; then
  git bundle create -q "$S/snapshots.bundle" --all 2>/dev/null || git bundle create "$S/snapshots.bundle" --all
  git for-each-ref --format='%(refname)' refs/ct-trial | xargs -n1 git update-ref -d
fi
git log --all --graph --date=iso --format='%h %ad %an %s' -- . ':!.seamlock' > "$S/git-log.txt" 2>/dev/null || true

# 4. Claude Code transcripts of sessions in this folder during the test
CDIR="$HOME/.claude/projects/$(printf '%s' "$REPO" | sed 's/[^A-Za-z0-9]/-/g')"
if [ -d "$CDIR" ]; then
  mkdir -p "$S/claude"
  python3 -I - "$CDIR" "$S/claude" "$START" <<'PY'
import glob, os, shutil, sys
src, dst, start = sys.argv[1], sys.argv[2], int(sys.argv[3]) / 1000
for f in glob.glob(os.path.join(src, "*.jsonl")):
    if os.path.getmtime(f) >= start:
        shutil.copy2(f, dst)
PY
fi

python3 -I - "$S/info.json" <<'PY'
import json, sys, time
p = sys.argv[1]; d = json.load(open(p)); d["end"] = int(time.time() * 1000); json.dump(d, open(p, "w"), indent=1)
PY
rm -f "$CURRENT" "$S/.recorder.json"
tar -czf "$S.tar.gz" -C "$(dirname "$S")" "$(basename "$S")"
echo "session saved: $S"
echo "packed:        $S.tar.gz"
echo "It contains your Claude transcripts from this session (claude/). Look through them before sending."
echo "Send the .tar.gz to your friend, put theirs in $SESSIONS/, then run:  $KIT/bin/timeline.py"
