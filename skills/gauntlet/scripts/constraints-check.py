#!/usr/bin/env python3
"""G0 and G10: every constraint from the owner's words is met, or changed with the owner's quoted OK (stdlib only).

Usage:
  constraints-check.py CONSTRAINTS.json [--ask ask.md] [--answers answers.json] [--answered-only] [--deliverable FILE ...]

CONSTRAINTS.json: a list (or {"constraints": [...]}) of {id, quote, kind, status, evidence?, ok_quote?, proposed_at?,
  card?, must_contain?}.
  status met              needs evidence (what in the deliverable meets it)
  status changed_with_ok  needs ok_quote (the owner's words allowing the change); it must match an owner follow-up
                          block of the run's ask.md or an owner answer in answers.json (default: the folder that
                          holds CONSTRAINTS.json; see owner_quote.py), given after the change was proposed
                          (proposed_at, ISO; or card, the decision card that proposed it). The original ask,
                          orchestrator readings and stakeholder lines never count; a paraphrased or invented OK fails
  anything else           open, which fails
  must_contain            optional text that must appear in the deliverable files (checked with --deliverable)
  kind reference          a "copy this exactly" constraint (#20 style D, #44 template parity): status met also needs
                          parity_report, the path of a passing `parity-check.py elements <reference> <build> --out`
                          report; a coarse "looks the same" is not evidence
Exit 1 when any constraint is open or unproven.

--answered-only checks only the constraints a decision card the owner (or its default) has answered names: a constraint
whose card is in answers.json, or whose id is in that card's items in cards.json (both next to CONSTRAINTS.json). The
step that applies answers runs it, so an answered card never leaves its constraints open (the Q-8 bookkeeping gap:
a card closed by its default, four constraints still open, every later gate counting them).
"""
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # never leave __pycache__ (with this machine's paths) inside the plugin
sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_quote  # noqa: E402


def visible(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    raw = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", raw, flags=re.I)
    return " ".join(re.sub(r"<[^>]+>", " ", raw).split()).lower()


def _load(p, default):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def answered_rows(rows, run_dir, answers=None):
    got = _load(answers or run_dir / "answers.json", [])
    got = got if isinstance(got, list) else got.get("answers", [])
    done = {str(a.get("card")) for a in got if isinstance(a, dict) and a.get("card")}
    cards = _load(run_dir / "cards.json", [])
    cards = cards if isinstance(cards, list) else cards.get("cards", [])
    named = {str(i) for c in cards if isinstance(c, dict) and str(c.get("id")) in done for i in (c.get("items") or [])}
    return [c for c in rows if str(c.get("card")) in done or str(c.get("id")) in named]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    if argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    path, files, ask, answers, i, in_files, answered_only = argv[1], [], None, None, 2, False, False
    while i < len(argv):
        a = argv[i]
        if a == "--answered-only":
            answered_only = True
            i += 1
            continue
        if a in ("--ask", "--answers") and i + 1 < len(argv):
            ask, answers = (argv[i + 1], answers) if a == "--ask" else (ask, argv[i + 1])
            i += 2
            continue
        if a == "--deliverable":
            in_files = True
        elif in_files:
            files.append(a)
        i += 1
    run_dir = Path(path).expanduser().resolve().parent
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("constraints", data.get("items", []))
    hay = " ".join(visible(f) for f in files) if files else ""
    if answered_only:
        rows = answered_rows(rows, run_dir, answers)
        if not rows:
            print("constraints: no constraint is named by an answered card")
            return 0
    bad = 0
    for c in rows:
        st = c.get("status", "open")
        problem = ""
        if st == "met" and not c.get("evidence"):
            problem = "marked met with no evidence"
        elif st == "changed_with_ok":
            ok, why = owner_quote.check(c.get("ok_quote"), run_dir, ask, answers, after=c.get("proposed_at"), card=c.get("card"), item=c.get("id"))
            problem = "" if ok else f"changed without the owner's quoted OK ({why})"
        elif st not in ("met", "changed_with_ok"):
            problem = f"status {st}"
        if not problem and st == "met" and c.get("kind") == "reference":
            rp = c.get("parity_report")
            q = (Path(path).parent / rp) if rp and not Path(rp).expanduser().is_absolute() else (Path(rp).expanduser() if rp else None)
            try:
                ok = bool(q and q.exists() and json.loads(q.read_text(encoding="utf-8")).get("ok") is True)
            except Exception:  # noqa: BLE001
                ok = False
            if not ok:
                problem = "reference constraint marked met without a passing element-level parity report (parity-check.py elements)"
        if not problem and files and c.get("must_contain") and str(c["must_contain"]).lower() not in hay:
            problem = f"deliverable does not contain \"{c['must_contain']}\""
        bad += 1 if problem else 0
        print(f"{'OPEN' if problem else 'ok  '} {c.get('id', '?')} [{c.get('kind', '?')}] \"{c.get('quote', '')}\"{(' - ' + problem) if problem else ''}")
    print(f"constraints: {len(rows) - bad}/{len(rows)} met or changed with OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
