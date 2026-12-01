#!/usr/bin/env python3
"""Merge the recorded sessions of everyone on the team into one timeline and report.

  timeline.py                 every session folder or .tar.gz in ../sessions
  timeline.py A.tar.gz B/     only these

Writes ../sessions/report/timeline.md: a summary (clashes, whether both laptops
agreed on the verdict, how long detection, delivery to the AI and resolution
took) and the full timeline, split into sections at markers like "S3 start".
Times are corrected with each laptop's clock offset when start.sh measured one.
"""
import datetime as dt
import glob
import json
import os
import re
import sys
import tarfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SESSIONS = os.path.join(KIT, "sessions")
OUT = os.path.join(SESSIONS, "report")
CLASH_ICONS = ("✖", "⚠", "ℹ", "✎", "↺", "✓ resolved")
NOTICE_MARKS = ("seamlock-team", "What to do:", "→ you ", "✖ ", "⚠ ", "✉ ", "resolved:")


def jl(path):
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding="utf-8"):
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out


def sessions(args):
    paths = args or sorted(glob.glob(os.path.join(SESSIONS, "*")))
    dirs = []
    for p in paths:
        if p.endswith(".tar.gz"):
            name = os.path.basename(p)[: -len(".tar.gz")]
            d = os.path.join(SESSIONS, name)
            if not os.path.isdir(d):
                with tarfile.open(p) as t:
                    try:
                        t.extractall(SESSIONS, filter="data")
                    except TypeError:  # Python < 3.12
                        t.extractall(SESSIONS)
            p = d
        if os.path.isfile(os.path.join(p, "info.json")) and p not in dirs:
            dirs.append(p)
    return dirs


def offset_text(p):
    o = p.get("clock_offset_s")
    return "unknown" if o is None else f"{o:+.2f}s"


def hm(ms):
    return dt.datetime.fromtimestamp(ms / 1000).strftime("%H:%M:%S")


def secs(a, b):
    return f"{(b - a) / 1000:.0f}s" if a is not None and b is not None else "–"


def cell(s, n=240):
    s = " ".join(str(s).split())
    return (s[: n - 1] + "…" if len(s) > n else s).replace("|", "\\|")


def iso_ms(s):
    try:
        return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)
    except (ValueError, AttributeError):
        return None


def text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(text_of(c.get("text") or c.get("content") or "") if isinstance(c, dict) else str(c) for c in content)
    return ""


def claude_events(d, who, off):
    """Prompts, edits, team notices that reached Claude, and Claude's replies about them."""
    ev = []
    for f in sorted(glob.glob(os.path.join(d, "claude", "*.jsonl"))):
        sid = os.path.basename(f)[:8]
        for e in jl(f):
            t = iso_ms(e.get("timestamp"))
            if t is None or e.get("isSidechain"):
                continue
            t += off
            typ, msg = e.get("type"), e.get("message") or {}
            raw = json.dumps(e, ensure_ascii=False)
            if typ == "user" and isinstance(msg.get("content"), str) and not msg["content"].startswith("<"):
                ev.append((t, who, "prompt", f"🗣 prompt: {msg['content']}", {"sid": sid}))
            elif typ == "assistant":
                for c in msg.get("content") or []:
                    if c.get("type") == "tool_use":
                        i = c.get("input") or {}
                        what = i.get("file_path") or i.get("command") or i.get("pattern") or ""
                        ev.append((t, who, "tool", f"🔧 Claude {c.get('name')}: {what}", {"sid": sid}))
                    elif c.get("type") == "text" and re.search(r"seamlock|clash|teammate|signature|yield|adapt", c.get("text", ""), re.I):
                        ev.append((t, who, "reply", f"💬 Claude: {c['text']}", {"sid": sid}))
            elif any(m in raw for m in NOTICE_MARKS):
                body = text_of(msg.get("content")) if msg else ""
                if not body:
                    a = e.get("attachment") or {}
                    body = a.get("content") or a.get("stdout") or a.get("text") or raw
                if typ == "user" and isinstance(msg.get("content"), list) and any(
                        isinstance(c, dict) and c.get("type") == "tool_result" for c in msg["content"]):
                    kind, label = "tool-result", "📄 seamlock output Claude read"
                else:
                    kind, label = "notice", "📨 team notice reached Claude"
                ev.append((t, who, kind, f"{label}: {body}", {"sid": sid, "raw": raw}))
    return ev


def main():
    dirs = sessions(sys.argv[1:])
    if not dirs:
        sys.exit(f"no sessions found in {SESSIONS} (each person runs finish.sh and shares the .tar.gz)")
    rows, people = [], {}
    clashes = {}  # key -> who -> {"opened","resolved","verdicts","fixer","finding"}
    snaps, received, queued, notices = {}, [], [], []

    for d in dirs:
        info = json.load(open(os.path.join(d, "info.json")))
        who = info["name"]
        off = int((info.get("clock_offset_s") or 0) * 1000)
        people[who] = {**info, "dir": d, "off": off}
        stats = {x["sha"]: x for x in jl(os.path.join(d, "snapshots", "index.jsonl"))}

        for e in jl(os.path.join(d, "session.jsonl")):
            rows.append((e["t"] + off, who, e["kind"], ("📍 " if e["kind"] == "note" else "· ") + e["text"], {}))
        for e in jl(os.path.join(d, "feed.jsonl")):
            if not e["text"].startswith(CLASH_ICONS):
                rows.append((e["t"] + off, who, "feed", e["text"], {}))
        for e in jl(os.path.join(d, "clashes.jsonl")):
            f, t = e["finding"], e["rec"] + off
            c = clashes.setdefault(e["key"], {}).setdefault(who, {"opened": None, "resolved": None, "verdicts": [], "fixer": None, "finding": f})
            if e["event"] == "opened":
                c["opened"] = c["opened"] or t
                c["verdicts"].append(f.get("verdict", ""))
                c["fixer"] = f.get("fixer")
                rows.append((t, who, "clash", f"{f.get('icon', '')} {f.get('head')} — {f.get('detail', '')} {f.get('verdict', '')}", {}))
            elif e["event"] == "changed":
                c["verdicts"].append(f.get("verdict", ""))
                c["fixer"] = f.get("fixer")
                rows.append((t, who, "clash", f"↺ verdict changed: {f.get('head')} — now {f.get('verdict', '')}", {}))
            else:
                c["resolved"] = t
                rows.append((t, who, "clash", f"✓ resolved: {f.get('head')}", {}))
        for e in jl(os.path.join(d, "snapshots.jsonl")):
            t = (e.get("at") or e["rec"]) + off
            snaps.setdefault(who, []).append((t, e))
            st = stats.get(e["sha"], {})
            files = ", ".join(sorted(e.get("files") or {})) or "no changes vs main"
            extra = f" ({st['step']})" if st.get("step") else ""
            urgent = " · URGENT" if e.get("urgent") else ""
            rows.append((t, who, "snapshot", f"📸 snapshot {e['sha'][:8]}: {files}{extra}{urgent}", {}))
        for e in jl(os.path.join(d, "peers.jsonl")):
            received.append((e["rec"] + off, who, e))
        for e in jl(os.path.join(d, "inbox.jsonl")):
            queued.append((e.get("rec", 0) + off, who, e))
        for ev in claude_events(d, who, off):
            rows.append(ev)
            if ev[2] == "notice":
                notices.append(ev)

    rows.sort(key=lambda r: r[0])
    names = sorted(people)
    L = ["# seamlock-team trial: what happened", ""]
    L.append("People: " + ", ".join(
        f"**{n}** ({hm(p['start'])}–{hm(p['end']) if p.get('end') else 'not finished'}, clock offset "
        f"{offset_text(p)})" for n, p in people.items()))
    L.append("")
    if any(p.get("clock_offset_s") is None for p in people.values()):
        L += ["> Some clock offsets are unknown, so times across laptops may be off by a few seconds.", ""]

    # --- summary
    kinds = {}
    for k in clashes:
        kinds[k.split("|")[0]] = kinds.get(k.split("|")[0], 0) + 1
    L += ["## Summary", ""]
    L.append(f"- Snapshots: " + ", ".join(f"{n} {len(snaps.get(n, []))}" for n in names))
    L.append(f"- Distinct clashes: {len(clashes)} (" + ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())) + ")")
    msgs = [r for r in rows if r[2] == "feed" and r[3].startswith("✉")]
    L.append(f"- Messages: {len(msgs)} · Claude sessions: " + ", ".join(
        f"{n} {len(glob.glob(os.path.join(people[n]['dir'], 'claude', '*.jsonl')))}" for n in names))
    L.append(f"- Team notices that reached Claude: " + ", ".join(f"{n} {sum(1 for x in notices if x[1] == n)}" for n in names))
    L.append("")

    # --- clashes
    if clashes:
        L += ["## Clashes", "",
              "| clash | " + " | ".join(f"{n}: seen → resolved" for n in names) + " | who fixes (per laptop) | agree? | verdicts |",
              "|---|" + "---|" * len(names) + "---|---|---|"]
        for k, per in sorted(clashes.items(), key=lambda kv: min(v["opened"] or 9e15 for v in kv[1].values())):
            head = next(iter(per.values()))["finding"].get("head", k)
            seen = [f"{hm(per[n]['opened']) if n in per and per[n]['opened'] else '–'} → "
                    f"{hm(per[n]['resolved']) if n in per and per[n]['resolved'] else ('open' if n in per else '–')}" for n in names]
            fixers = {n: per[n]["fixer"] for n in per if per[n]["fixer"]}
            agree = "–" if len(fixers) < 2 else ("yes" if len(set(fixers.values())) == 1 else "**NO**")
            vs = "; ".join(f"{n}: " + " ⇒ ".join(per[n]["verdicts"]) for n in per)
            L.append(f"| {cell(head, 120)} | " + " | ".join(seen) + f" | {cell(', '.join(f'{a}: {b}' for a, b in fixers.items()) or '–')} | {agree} | {cell(vs, 300)} |")
        L.append("")

    # --- latencies
    L += ["## How fast", ""]
    det = []
    for k, per in clashes.items():
        for n, c in per.items():
            if not c["opened"]:
                continue
            before = [t for who in snaps for t, _ in snaps[who] if t <= c["opened"]]
            if before:
                det.append((c["opened"] - max(before)) / 1000)
    if det:
        det.sort()
        L.append(f"- Clash shown after the snapshot that caused it (approx.): median {det[len(det) // 2]:.0f}s, max {det[-1]:.0f}s, n={len(det)}")
    prop = []
    by_sha = {e["sha"]: t for who in snaps for t, e in snaps[who]}
    for t, who, e in received:
        if e["sha"] in by_sha and e.get("user") != who:
            prop.append((t - by_sha[e["sha"]]) / 1000)
    if prop:
        prop.sort()
        L.append(f"- A snapshot reached the other laptop after: median {prop[len(prop) // 2]:.0f}s, max {prop[-1]:.0f}s, n={len(prop)}")
    lat = []
    for t, who, item in queued:
        if item.get("kind") != "new":
            continue
        head = item.get("text", "").split("\n")[0].lstrip("✖⚠ℹ✎ ").strip()[:60]
        hit = next((n[0] for n in notices if n[1] == who and n[0] >= t - 1000 and head and head in n[4].get("raw", "")), None)
        lat.append((who, head, t, hit))
    if lat:
        got = sorted((h - t) / 1000 for _, _, t, h in lat if h)
        L.append(f"- Clash notices queued for an AI: {len(lat)}, found in Claude's transcript: {len(got)}"
                 + (f" (median delay {got[len(got) // 2]:.0f}s, max {got[-1]:.0f}s)" if got else ""))
        has_claude = {n for n in names if glob.glob(os.path.join(people[n]["dir"], "claude", "*.jsonl"))}
        for n in sorted(set(w for w, *_ in lat) - has_claude):
            L.append(f"  - {n}: no Claude Code transcripts recorded (another tool, or Claude was not used)")
        missing = [(w, h) for w, h, _, hit in lat if not hit and w in has_claude]
        for w, h in missing[:10]:
            L.append(f"  - not seen by {w}'s Claude: {cell(h, 100)}")
    res = [(per[n]["resolved"] - per[n]["opened"]) / 1000 for per in clashes.values() for n in per
           if per[n]["opened"] and per[n]["resolved"]]
    if res:
        res.sort()
        L.append(f"- Open until resolved: median {res[len(res) // 2]:.0f}s, max {res[-1]:.0f}s")
    L.append("")

    # --- timeline, sectioned by markers like "S3 ..."
    L += ["## Timeline", ""]
    header = ["| time | who | what |", "|---|---|---|"]
    L += header
    section = None
    for t, who, kind, text, _ in rows:
        m = re.match(r"📍 (S\d+)", text) if kind == "note" else None
        if m and m.group(1) != section:
            section = m.group(1)
            L += ["", f"### {cell(text[2:], 100)} ({hm(t)}, {who})", ""] + header
            continue
        L.append(f"| {hm(t)} | {who} | {cell(text)} |")
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "timeline.md")
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"wrote {path} ({len(rows)} events from {', '.join(names)})")


if __name__ == "__main__":
    main()
