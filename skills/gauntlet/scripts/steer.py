#!/usr/bin/env python3
"""Steer a running gauntlet run: the owner's notes reach the next agent step (stdlib only).

  steer.py RUN "<note>" [--who owner]          add a note ("-" reads stdin; also: steer.py add RUN ...)
  steer.py show RUN                             every note, numbered, applied or OPEN
  steer.py ack RUN N --label STEP --how "..."   a step applied note N
  steer.py open RUN                             unapplied notes; exit 1 when there are any

Notes: RUN/steer.md (append-only "## steer | <who> | <ISO time>" blocks), mirrored to ask.md. Each step reads it at
its start, so a note never changes a prompt and never breaks resume.
"""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
HEAD = re.compile(r"^## steer \| (?P<who>[^|]+) \| (?P<at>.+)$")


def notes(run):
    p = Path(run) / "steer.md"
    out, cur = [], None
    for line in (p.read_text().splitlines() if p.exists() else []):
        m = HEAD.match(line)
        if m:
            cur = {"n": len(out) + 1, "who": m["who"].strip(), "at": m["at"].strip(), "text": ""}
            out.append(cur)
        elif cur is not None:
            cur["text"] = (cur["text"] + "\n" + line).strip()
    return out


def acks(run):
    p = Path(run) / "steer-ack.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def add(run, text, who="owner"):
    text = sys.stdin.read() if text == "-" else text
    at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    block = f"## steer | {who} | {at}\n{text.strip()}\n\n"
    Path(run).mkdir(parents=True, exist_ok=True)
    for name in ("steer.md", "ask.md"):
        with open(Path(run) / name, "a", encoding="utf-8") as f:
            f.write(block)
    print(f"note {len(notes(run))} added")


def show(run, only_open=False):
    done = {a["n"] for a in acks(run)}
    rows = [n for n in notes(run) if not (only_open and n["n"] in done)]
    for n in rows:
        print(f"[{n['n']}] {'applied' if n['n'] in done else 'OPEN'} | {n['at']} | {n['text']}")
    if only_open:
        print(f"{len(rows)} open note(s)")
        return 1 if rows else 0
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = (argv[0], argv[1:]) if argv[0] in ("add", "show", "ack", "open") else ("add", argv)
    if cmd == "add":
        who = rest[rest.index("--who") + 1] if "--who" in rest else "owner"
        add(rest[0], rest[1], who)
        return 0
    if cmd == "show":
        return show(rest[0])
    if cmd == "open":
        return show(rest[0], only_open=True)
    run, n = rest[0], int(rest[1])
    opt = lambda k: rest[rest.index(k) + 1] if k in rest else ""  # noqa: E731
    with open(Path(run) / "steer-ack.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"n": n, "label": opt("--label"), "how": opt("--how")}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
