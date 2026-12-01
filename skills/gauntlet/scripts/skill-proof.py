#!/usr/bin/env python3
"""G1 skill proof on disk: every skill entry's artifact exists and was written during this run (stdlib only).

Usage:
  skill-proof.py SKILLS.json --since STARTED_FILE [--run RUN_DIR] [--out REPORT.json]

SKILLS.json: the run's skills.json (a list, or {"skills": [...]}) of entries {step, role, skill, changed, proof,
artifact?, ...} written from the template's skill log.
--since: a file whose mtime marks the start of the run (the templates create RUN/.started at intake).
--run: resolves relative artifact paths.

Checks per entry:
  - an `artifact` that is a local path must exist, and its mtime must be at or after the run start
    (a file from an earlier run, or a path that was never written, is a claimed skill with no work behind it);
  - a URL artifact (a decision pack, a published page) is accepted as given;
  - `proof` and `changed` must be specific: at least 24 characters and 5 distinct words, and not a generic
    claim such as "ran the skill", "applied fixes", "done" or "invoked impeccable".
Prints {ok, checked, problems: [{step, role, skill, problem}]}. Exit 1 when any problem is found.
"""
import json
import re
import sys
from pathlib import Path

GENERIC = re.compile(
    r"^\s*(ran|run|invoked|invoke|used|use|applied|apply|done|completed|complete|executed|called|checked|ok|yes|n/?a|none|"
    r"see above|as required|per (the )?(skill|brief)|skill (ran|invoked|used))\b[\w\s:,.-]{0,40}$",
    re.I,
)


def specific(text):
    t = (text or "").strip()
    if len(t) < 24:
        return False
    if len({w.lower() for w in re.findall(r"[A-Za-z0-9]{2,}", t)}) < 5:
        return False
    return not GENERIC.match(t)


def main(argv):
    if len(argv) < 2 or "--since" not in argv:
        print(__doc__)
        return 2
    path = Path(argv[1]).expanduser()
    opts = {argv[i]: argv[i + 1] for i in range(2, len(argv) - 1) if argv[i].startswith("--")}
    since_file = Path(opts["--since"]).expanduser()
    run = Path(opts.get("--run", str(path.parent))).expanduser()
    problems = []
    if not since_file.exists():
        problems.append({"step": "-", "role": "-", "skill": "-", "problem": f"run start marker {since_file} is missing"})
        since = None
    else:
        since = since_file.stat().st_mtime - 1
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        print(json.dumps({"ok": False, "checked": 0, "problems": [{"step": "-", "role": "-", "skill": "-", "problem": f"cannot read {path}: {e}"}]}))
        return 1
    entries = data.get("skills", data.get("items", [])) if isinstance(data, dict) else data
    for e in entries:
        if not isinstance(e, dict):
            continue
        tag = {"step": str(e.get("step", "")), "role": str(e.get("role", "")), "skill": str(e.get("skill", ""))}
        for field in ("proof", "changed"):
            if not specific(e.get(field, "")):
                problems.append({**tag, "problem": f"{field} is not specific: {str(e.get(field, ''))[:80]!r}"})
        art = str(e.get("artifact") or "").strip()
        if art and not re.match(r"^https?://", art):
            p = Path(art).expanduser()
            if not p.is_absolute():
                p = run / p
            if not p.exists():
                problems.append({**tag, "problem": f"artifact does not exist: {art}"})
            elif since is not None and p.stat().st_mtime < since:
                problems.append({**tag, "problem": f"artifact predates this run: {art}"})
    report = {"ok": not problems, "checked": len(entries), "problems": problems}
    if "--out" in opts:
        Path(opts["--out"]).expanduser().parent.mkdir(parents=True, exist_ok=True)
        Path(opts["--out"]).expanduser().write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
