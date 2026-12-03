#!/usr/bin/env python3
"""Steering inbox for a running gauntlet run: owner notes that reach the next agent step (stdlib only).

Usage:
  steer.py RUN_DIR "<note>" [--who owner] [--at ISO]       add a block (the default command; "-" reads the note from stdin)
  steer.py add RUN_DIR "<note>" [--who owner] [--at ISO]   the same, spelled out
  steer.py pending RUN_DIR --agent LABEL --notes NOTES.json  blocks this agent has not acknowledged, and what to do
  steer.py fold RUN_DIR --notes NOTES.json --block AT --agent LABEL --restated "..." --aspect "..." --touch "..."
  steer.py done RUN_DIR --block AT --agent LABEL --evidence "<what changed, where>"
  steer.py check RUN_DIR                                   exit 1 while any block is not filed, acknowledged and applied
  steer.py --self-test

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

sys.dont_write_bytecode = True   # never leave __pycache__ (with this machine's paths) inside the plugin
sys.path.insert(0, str(Path(__file__).resolve().parent))
from owner_quote import HEADER  # noqa: E402  (the one block-header grammar shared with ask.md)

BRIEF_SECTION = "## Steered touch items"
SELF = f"python3 {Path(__file__).resolve()}"


def blocks(run):
    """Every steer block in steer.md, in file order: {at, who, quote}."""
    path = Path(run) / "steer.md"
    if not path.exists():
        return []
    out, cur = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = HEADER.match(line)
        if m:
            cur = {"at": m.group("at"), "who": m.group("who").strip(), "lines": []} if m.group("kind").strip() == "steer" else None
            if cur:
                out.append(cur)
        elif cur is not None:
            cur["lines"].append(line)
    return [{"at": b["at"], "who": b["who"], "quote": "\n".join(b["lines"]).strip()} for b in out]


def notes_files(run):
    run = Path(run)
    return [p for p in [run / "notes.json", *sorted(run.glob("feedback/round-*/notes.json"))] if p.exists()]


def load_notes(path):
    """(container as stored, its notes list): notes.json is a list or {"notes": [...]}."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8") or "[]") if path.exists() else []
    return data, (data.get("notes", []) if isinstance(data, dict) else data)


def save_notes(path, data, notes):
    if isinstance(data, dict):
        data["notes"] = notes
    else:
        data = notes
    fd, tmp = tempfile.mkstemp(dir=Path(path).parent, prefix=".notes-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def filed(run):
    """block time -> (notes file, note) for every steered note in the run."""
    out = {}
    for path in notes_files(run):
        for n in load_notes(path)[1]:
            if isinstance(n, dict) and n.get("steer"):
                out.setdefault(n["steer"], (path, n))
    return out


def acks(run):
    path = Path(run) / "steer-ack.jsonl"
    out = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def round_of(path):
    m = re.search(r"round-(\d+)", str(path))
    return m.group(1) if m else "main"


def next_id(path, notes):
    parsed = [m for m in (re.match(r"^(.*?)(\d+)$", str(n.get("id", ""))) for n in notes if isinstance(n, dict)) if m]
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
    note = (sys.stdin.read() if a.note == "-" else a.note).strip()
    if not note:
        sys.exit("steer.py: the note is empty")
    if any(HEADER.match(line) for line in note.splitlines()):
        sys.exit('steer.py: a line of the note looks like a block header ("## <kind> | <who> | <time>"); indent it and retry')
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
    open_ = [{**b, "note_id": done[b["at"]][1].get("id") if b["at"] in done else None} for b in blocks(a.run) if b["at"] not in seen]
    if not open_:
        print("No new owner steer blocks. Go on with the step.")
        return
    base = f'{SELF} fold {a.run} --notes {a.notes} --block "<at>" --agent "{a.agent}"'
    print(f"""{len(open_)} owner steer block(s) arrived during the run. Each is owner feedback with the same weight as the feedback notes and the original ask:
{json.dumps(open_, indent=1, ensure_ascii=False)}
For each block, before you start the step:
1. File and acknowledge it: {base}
   When its note_id is null (not filed yet), add --restated "<one plain line>", --aspect "<the exact part it criticizes>" and --touch "<what may change for it, and nothing more>" (repeat both as needed). That adds it to the round's notes with the next id and its verbatim quote, and its touch items to brief.md marked steered. Steered touch items are in scope like any other touch item.
2. Then do the step with it in force. A step that changes the work applies the note within its own scope, then runs: {SELF} done {a.run} --block "<at>" --agent "{a.agent}" --evidence "<what changed, where>". A judging or checking step judges against it.
Never edit steer.md or steer-ack.jsonl by hand.""")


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
        data, notes = load_notes(path)
        nid = next_id(path, notes)
        notes.append({"id": nid, "quote": block["quote"], "restated": a.restated, "aspects": a.aspect or [],
                      "touch": a.touch, "at": a.block, "steer": a.block})
        save_notes(path, data, notes)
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
    bs, done, log = blocks(a.run), filed(a.run), acks(a.run)
    missing = []
    for b in bs:
        mine = [x for x in log if x.get("block") == b["at"]]
        problems = [p for p, bad in (
            ("not filed in any notes.json", b["at"] not in done),
            ("no agent acknowledged it", not mine),
            ("no step recorded applying it (steer.py done)", not any(x.get("applied") for x in mine)),
        ) if bad]
        if problems:
            missing.append({"block": b["at"], "id": done[b["at"]][1].get("id") if b["at"] in done else None, "quote": b["quote"], "problems": problems})
    print(json.dumps({"ok": not missing, "blocks": len(bs), "missing": missing}, indent=1, ensure_ascii=False))
    return 1 if missing else 0


def parser():
    p = argparse.ArgumentParser(prog="steer.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("add", help="append an owner note to RUN_DIR/steer.md (the default command)")
    s.set_defaults(fn=cmd_add)
    s.add_argument("run")
    s.add_argument("note", help='the owner\'s words, verbatim ("-" reads stdin)')
    s.add_argument("--who", default="owner", help="owner (default) or stakeholder (<name>)")
    s.add_argument("--at", help="ISO time with offset (default: now)")
    s = sub.add_parser("pending", help="blocks an agent has not acknowledged yet, and what to do with them")
    s.set_defaults(fn=cmd_pending)
    s.add_argument("run")
    s.add_argument("--agent", required=True)
    s.add_argument("--notes", required=True, help="the current round's notes.json")
    s = sub.add_parser("fold", help="file a block into a notes.json and brief.md once, and acknowledge it")
    s.set_defaults(fn=cmd_fold)
    s.add_argument("run")
    s.add_argument("--notes", required=True, help="the current round's notes.json")
    s.add_argument("--block", required=True, help="the block's header time, exactly as in steer.md")
    s.add_argument("--agent", required=True)
    s.add_argument("--restated", help="one plain line")
    s.add_argument("--aspect", action="append", help="a part the note criticizes (repeat)")
    s.add_argument("--touch", action="append", help="what may change to address it (repeat)")
    s = sub.add_parser("done", help="record that a step applied a filed block")
    s.set_defaults(fn=cmd_done)
    s.add_argument("run")
    s.add_argument("--block", required=True)
    s.add_argument("--agent", required=True)
    s.add_argument("--evidence", required=True, help="what changed and where")
    s = sub.add_parser("check", help="exit 1 while any block is not filed, acknowledged and applied")
    s.set_defaults(fn=cmd_check)
    s.add_argument("run")
    return p, sub


def main(argv):
    p, sub = parser()
    if argv and argv[0] not in sub.choices and argv[0] not in ("-h", "--help"):
        argv = ["add", *argv]
    a = p.parse_args(argv)
    return a.fn(a) or 0


def _self_test():
    import contextlib
    import io
    bad = []

    def run(*argv):
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                code = main(list(argv))
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
        return code, out.getvalue()

    with tempfile.TemporaryDirectory() as sd:
        rd = Path(sd) / "feedback" / "round-5"
        rd.mkdir(parents=True)
        (rd / "notes.json").write_text(json.dumps([{"id": "fb5-19", "quote": "earlier"}]))
        (Path(sd) / "brief.md").write_text("# Brief\n")
        (Path(sd) / "ask.md").write_text("the ask\n")
        at, notes = "2026-12-03T15:35:00-06:00", str(rd / "notes.json")
        run(sd, "i keep hearing the same 5 | clips", "--at", at)
        if json.loads(run(sd, "a second note", "--at", at)[1]).get("block") == at:
            bad.append("two blocks got the same header time")
        if run("check", sd)[0] != 1:
            bad.append("check passed with unfiled blocks")
        if "i keep hearing the same 5 | clips" not in run("pending", sd, "--agent", "build", "--notes", notes)[1]:
            bad.append("pending does not list the block with its verbatim quote")
        fold = lambda agent, *extra: run("fold", sd, "--notes", notes, "--block", at, "--agent", agent, *extra)  # noqa: E731
        if json.loads(fold("build", "--restated", "vary the voice", "--touch", "show.js take selection")[1]).get("id") != "fb5-20":
            bad.append("fold did not file the block with the next id")
        fold("judge")
        if [n.get("steer") for n in json.loads((rd / "notes.json").read_text())].count(at) != 1:
            bad.append("a second fold filed the block again")
        if f"steered {at} (fb5-20): show.js take selection" not in (Path(sd) / "brief.md").read_text():
            bad.append("fold did not add the touch item to brief.md marked steered")
        if f"## steer | owner | {at} | steer.md" not in (Path(sd) / "ask.md").read_text():
            bad.append("add did not mirror the block into ask.md")
        log = acks(sd)
        if not any(x["agent"] == "build" and x["round"] == "5" for x in log) or not any(x["agent"] == "judge" for x in log):
            bad.append("acknowledgements lack {block, round, agent}")
        if at in run("pending", sd, "--agent", "build", "--notes", notes)[1]:
            bad.append("pending still lists a block the agent acknowledged")
        run("done", sd, "--block", at, "--agent", "build", "--evidence", "rotated the intro take per visit in show.js")
        code, out = run("check", sd)
        left = json.loads(out).get("missing", [])
        if code != 1 or len(left) != 1 or left[0]["block"] == at:
            bad.append("check does not clear the applied block or keep the open one")
        if run("pending", sd, "--agent", "new", "--notes", notes)[0] != 0 or run("check", str(Path(sd) / "none"))[0] != 0:
            bad.append("pending or check fails on a run with nothing open")
    for b in bad:
        print(f"FAIL {b}")
    print("steer self-test: ok" if not bad else f"steer self-test: {len(bad)} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        sys.exit(_self_test())
    sys.exit(main(sys.argv[1:]))
