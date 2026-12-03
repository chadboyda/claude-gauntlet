#!/usr/bin/env python3
"""Steering inbox for a running gauntlet run: owner notes that reach the next agent step (stdlib only).

Usage:
  steer.py RUN_DIR "<note>" [--who owner] [--at ISO]       add a block (the default command; "-" reads the note from stdin)
  steer.py add RUN_DIR "<note>" [--who owner] [--at ISO]   the same, spelled out
  steer.py pending RUN_DIR --agent LABEL                   blocks this agent has not acknowledged yet (JSON)
  steer.py fold RUN_DIR --notes NOTES.json --block AT --agent LABEL --restated "..." --aspect "..." --touch "..."
  steer.py done RUN_DIR --block AT --agent LABEL --evidence "<what changed, where>"
  steer.py check RUN_DIR                                   exit 1 while any block is not folded, acknowledged and applied

RUN_DIR/steer.md is append-only: one block per note, headed "## steer | <who> | <ISO time with offset>", then the
owner's words verbatim. add also mirrors the block into RUN_DIR/ask.md (the run's log of owner messages).
fold files a block once, under a lock: the note goes into NOTES.json with the next id, the verbatim quote and
steer: <block time>; its touch items go into RUN_DIR/brief.md under "## Steered touch items"; and the agent's
acknowledgement goes into RUN_DIR/steer-ack.jsonl as {block, round, agent}. A block that is already filed is only
acknowledged. done records that a step applied the note ({..., applied: true, evidence}). check passes only when every
block is filed in a notes.json (RUN_DIR/notes.json or RUN_DIR/feedback/round-*/notes.json), acknowledged and applied.
"""
import argparse
import fcntl
import json
import os
import re
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

HEADER = re.compile(r"^## steer \| ([^|]+?) \| ([^|\s]+)(?: \|.*)?\s*$")
BRIEF_SECTION = "## Steered touch items"
COMMANDS = ("add", "pending", "fold", "done", "check")


def blocks(run):
    """Every block in steer.md, in file order: {at, who, quote}."""
    path = Path(run) / "steer.md"
    if not path.exists():
        return []
    out, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = HEADER.match(line)
        if m:
            cur = {"at": m.group(2), "who": m.group(1).strip(), "lines": []}
            out.append(cur)
        elif cur is not None:
            cur["lines"].append(line)
    return [{"at": b["at"], "who": b["who"], "quote": "\n".join(b["lines"]).strip()} for b in out]


def notes_files(run):
    run = Path(run)
    return [p for p in [run / "notes.json", *sorted(run.glob("feedback/round-*/notes.json"))] if p.exists()]


def read_notes(path):
    data = json.loads(Path(path).read_text(encoding="utf-8") or "[]")
    return data.get("notes", []) if isinstance(data, dict) else data


def write_notes(path, notes):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8") or "[]") if path.exists() else []
    if isinstance(data, dict):
        data["notes"] = notes
    else:
        data = notes
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".notes-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def filed(run):
    """block time -> (notes file, note) for every steered note in the run."""
    out = {}
    for path in notes_files(run):
        for n in read_notes(path):
            if isinstance(n, dict) and n.get("steer"):
                out.setdefault(n["steer"], (path, n))
    return out


def acks(run):
    path = Path(run) / "steer-ack.jsonl"
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def round_of(path):
    m = re.search(r"round-(\d+)", str(path))
    return m.group(1) if m else "main"


def next_id(path, notes):
    ids = [str(n.get("id", "")) for n in notes if isinstance(n, dict)]
    parsed = [m for m in (re.match(r"^(.*?)(\d+)$", i) for i in ids) if m]
    if parsed:
        prefix = parsed[-1].group(1)
        return f"{prefix}{max(int(m.group(2)) for m in parsed if m.group(1) == prefix) + 1}"
    r = round_of(path)
    return f"fb{r}-1" if r != "main" else "st-1"


@contextmanager
def locked(run):
    with open(Path(run) / ".steer.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def append(path, text):
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


def ack(run, block, path, agent, **extra):
    append(Path(run) / "steer-ack.jsonl", json.dumps({"block": block, "round": round_of(path), "agent": agent, **extra}, ensure_ascii=False) + "\n")


def add_to_brief(run, lines):
    path = Path(run) / "brief.md"
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    rows = text.splitlines()
    if BRIEF_SECTION not in rows:
        sep = "" if not text or text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        path.write_text(f"{text}{sep}{BRIEF_SECTION}\n\n" + "".join(f"{x}\n" for x in lines), encoding="utf-8")
        return
    i = rows.index(BRIEF_SECTION) + 1
    while i < len(rows) and not rows[i].startswith("## "):
        i += 1
    while i > 0 and not rows[i - 1].strip():
        i -= 1
    rows[i:i] = lines
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def cmd_add(a):
    run = Path(a.run)
    if not run.is_dir():
        sys.exit(f"steer.py: no run folder at {run}")
    note = sys.stdin.read() if a.note == "-" else a.note
    note = note.strip()
    if not note:
        sys.exit("steer.py: the note is empty")
    if any(HEADER.match(line) for line in note.splitlines()):
        sys.exit('steer.py: a line of the note looks like a block header ("## steer | ..."); indent it and retry')
    at = datetime.fromisoformat(a.at) if a.at else datetime.now().astimezone().replace(microsecond=0)
    if at.tzinfo is None:
        sys.exit("steer.py: --at needs a UTC offset, e.g. 2026-12-03T15:35:00-06:00")
    with locked(run):
        taken = {b["at"] for b in blocks(run)}
        while at.isoformat() in taken:
            at += timedelta(seconds=1)
        stamp = at.isoformat()
        append(run / "steer.md", f"\n## steer | {a.who} | {stamp}\n\n{note}\n")
        if (run / "ask.md").exists():
            append(run / "ask.md", f"\n## steer | {a.who} | {stamp} | steer.md\n\n{note}\n")
    print(json.dumps({"block": stamp, "who": a.who, "steer": str(run / "steer.md")}))


def cmd_pending(a):
    seen = {x.get("block") for x in acks(a.run) if x.get("agent") == a.agent}
    done = filed(a.run)
    out = [{**b, "note_id": done[b["at"]][1].get("id") if b["at"] in done else None} for b in blocks(a.run) if b["at"] not in seen]
    print(json.dumps(out, indent=1, ensure_ascii=False))


def cmd_fold(a):
    run = Path(a.run)
    with locked(run):
        block = next((b for b in blocks(run) if b["at"] == a.block), None)
        if not block:
            sys.exit(f"steer.py: no block at {a.block} in {run / 'steer.md'}")
        hit = filed(run).get(a.block)
        if hit:
            ack(run, a.block, hit[0], a.agent)
            print(json.dumps({"block": a.block, "id": hit[1].get("id"), "folded": False, "acknowledged": True}))
            return
        if not a.restated or not a.touch:
            sys.exit("steer.py: a block filed for the first time needs --restated and at least one --touch")
        path = Path(a.notes)
        path.parent.mkdir(parents=True, exist_ok=True)
        notes = read_notes(path) if path.exists() else []
        nid = next_id(path, notes)
        notes.append({"id": nid, "quote": block["quote"], "restated": a.restated, "aspects": a.aspect or [],
                      "touch": a.touch, "at": a.block, "steer": a.block, "steered": True})
        write_notes(path, notes)
        add_to_brief(run, [f"- steered {a.block} ({nid}): {t}" for t in a.touch])
        ack(run, a.block, path, a.agent)
    print(json.dumps({"block": a.block, "id": nid, "notes": str(path), "folded": True, "acknowledged": True}))


def cmd_done(a):
    run = Path(a.run)
    with locked(run):
        hit = filed(run).get(a.block)
        if not hit:
            sys.exit(f"steer.py: block {a.block} is not filed in any notes.json yet; fold it first")
        ack(run, a.block, hit[0], a.agent, applied=True, evidence=a.evidence)
    print(json.dumps({"block": a.block, "id": hit[1].get("id"), "applied": True}))


def cmd_check(a):
    done, log = filed(a.run), acks(a.run)
    missing = []
    for b in blocks(a.run):
        mine = [x for x in log if x.get("block") == b["at"]]
        problems = [p for p, bad in (
            ("not filed in any notes.json", b["at"] not in done),
            ("no agent acknowledged it", not mine),
            ("no step recorded applying it (steer.py done)", not any(x.get("applied") for x in mine)),
        ) if bad]
        if problems:
            missing.append({"block": b["at"], "id": done[b["at"]][1].get("id") if b["at"] in done else None, "quote": b["quote"], "problems": problems})
    print(json.dumps({"ok": not missing, "blocks": len(blocks(a.run)), "missing": missing}, indent=1, ensure_ascii=False))
    return 1 if missing else 0


def main(argv):
    if argv and argv[0] not in COMMANDS and argv[0] not in ("-h", "--help"):
        argv = ["add", *argv]
    p = argparse.ArgumentParser(prog="steer.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add", help="append an owner note to RUN_DIR/steer.md (the default command)")
    s.add_argument("run")
    s.add_argument("note", help='the owner\'s words, verbatim ("-" reads stdin)')
    s.add_argument("--who", default="owner", help="owner (default) or stakeholder (<name>)")
    s.add_argument("--at", help="ISO time with offset (default: now)")
    s = sub.add_parser("pending", help="blocks an agent has not acknowledged yet")
    s.add_argument("run")
    s.add_argument("--agent", required=True)
    s = sub.add_parser("fold", help="file a block into a notes.json and brief.md once, and acknowledge it")
    s.add_argument("run")
    s.add_argument("--notes", required=True, help="the current round's notes.json")
    s.add_argument("--block", required=True, help="the block's header time, exactly as in steer.md")
    s.add_argument("--agent", required=True)
    s.add_argument("--restated", help="one plain line")
    s.add_argument("--aspect", action="append", help="a part the note criticizes (repeat)")
    s.add_argument("--touch", action="append", help="what may change to address it (repeat)")
    s = sub.add_parser("done", help="record that a step applied a filed block")
    s.add_argument("run")
    s.add_argument("--block", required=True)
    s.add_argument("--agent", required=True)
    s.add_argument("--evidence", required=True, help="what changed and where")
    s = sub.add_parser("check", help="exit 1 while any block is not filed, acknowledged and applied")
    s.add_argument("run")
    a = p.parse_args(argv)
    return {"add": cmd_add, "pending": cmd_pending, "fold": cmd_fold, "done": cmd_done, "check": cmd_check}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
