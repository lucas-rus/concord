"""Background recorder for a seamlock-team session.

Every second it reads seamlock-team's state in <repo>/.seamlock/team and appends
what changed to JSONL files in the session folder, because seamlock-team itself
only keeps the latest state (feed: last 50 lines; inbox: emptied when the AI
reads it; open clashes: current only; snapshots: overwritten).

  feed.jsonl       every feed line (clashes, verdict flips, resolutions, messages, online)
  clashes.jsonl    open/changed/resolved, with the full finding (detail, verdict, AI advice)
  inbox.jsonl      every notice queued for the AI, before the AI picks it up
  snapshots.jsonl  each of your snapshots: files and symbols with their first-touch times
  peers.jsonl      each teammate snapshot as it reached this laptop

usage: record.py <repo> <session-dir> <session-start-ms>
"""
import hashlib
import json
import os
import signal
import sys
import time

repo, out, start = sys.argv[1], sys.argv[2], int(sys.argv[3])
td = os.path.join(repo, ".seamlock", "team")
STATE = os.path.join(out, ".recorder.json")


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def emit(name, obj):
    obj = {"rec": int(time.time() * 1000), **obj}
    with open(os.path.join(out, name), "a") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def h(*parts):
    return hashlib.sha1("\x00".join(map(str, parts)).encode()).hexdigest()[:16]


st = load(STATE, {"feed": [], "clashes": {}, "inbox": [], "snap": None, "peers": {}})
feed_seen, inbox_seen = set(st["feed"]), set(st["inbox"])
running = True


def stop(*_):
    global running
    running = False


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)


def tick():
    changed = False
    for e in load(os.path.join(td, "feed.json"), []):
        k = h(e.get("t"), e.get("text"))
        if e.get("t", 0) >= start and k not in feed_seen:
            feed_seen.add(k)
            emit("feed.jsonl", {"t": e["t"], "text": e.get("text", "")})
            changed = True

    now = load(os.path.join(td, "seen.json"), None)
    if now is not None:
        old = st["clashes"]
        for k, f in now.items():
            if k not in old:
                emit("clashes.jsonl", {"event": "opened", "key": k, "finding": f})
            elif (f.get("verdict"), f.get("you_fix")) != (old[k].get("verdict"), old[k].get("you_fix")):
                emit("clashes.jsonl", {"event": "changed", "key": k, "finding": f, "before": old[k].get("verdict")})
        for k, f in old.items():
            if k not in now:
                emit("clashes.jsonl", {"event": "resolved", "key": k, "finding": f})
        if now != old:
            st["clashes"] = now
            changed = True

    for i in load(os.path.join(td, "inbox.json"), []):
        k = h(i.get("key"), i.get("kind"), i.get("text"))
        if k not in inbox_seen:
            inbox_seen.add(k)
            emit("inbox.jsonl", i)
            changed = True

    meta = (load(os.path.join(td, "state.json"), {}) or {}).get("meta") or {}
    if meta.get("sha") and (meta.get("sha"), meta.get("urgent")) != tuple(st["snap"] or (None, None)):
        st["snap"] = [meta["sha"], meta.get("urgent")]
        emit("snapshots.jsonl", meta)
        changed = True

    team = load(os.path.join(td, "team_cache.json"), {})
    for u, v in team.items():
        m = (v or {}).get("meta") or {}
        sig = h(m.get("sha"), m.get("urgent"))
        if m.get("sha") and st["peers"].get(u) != sig:
            st["peers"][u] = sig
            emit("peers.jsonl", {"user": u, **m})
            changed = True

    if changed:
        st["feed"], st["inbox"] = sorted(feed_seen), sorted(inbox_seen)
        tmp = STATE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(st, f)
        os.replace(tmp, STATE)


while running:
    try:
        tick()
    except Exception as e:  # never die mid-session; note it and keep going
        emit("recorder-errors.jsonl", {"error": repr(e)[:300]})
    time.sleep(1)
tick()
