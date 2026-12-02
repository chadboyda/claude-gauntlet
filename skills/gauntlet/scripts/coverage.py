#!/usr/bin/env python3
"""G8 coverage table from scope.json (stdlib only).

Usage:
  coverage.py SCOPE.json [--out coverage.json] [--html coverage.html] [--not-done REPORT.json ...]
              [--ask ask.md] [--answers answers.json]

SCOPE.json: a list (or {"items": [...]}) of {id, item, source_quote, surface, status, evidence?, ok_quote?,
proposed_at?, card?}.
An item passes only when status is "verified" (with evidence) or "cut_with_ok" (with ok_quote, the owner's words).
A cut's ok_quote must match an owner follow-up block of the run's ask.md or an owner answer in answers.json (both
default to the folder that holds SCOPE.json; see owner_quote.py), given after the cut was proposed: proposed_at is
when the cut was put to the owner (ISO), or card names the decision card that proposed it. The original ask,
orchestrator readings and stakeholder lines never count, and a made-up or paraphrased OK fails.
"built" is not enough: it still needs verifying. Any builder report with a non-empty not_done list also fails.
Exit 1 when anything is open.
"""
import html
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # never leave __pycache__ (with this machine's paths) inside the plugin
sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_quote  # noqa: E402


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    if argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    scope_path, out, page, not_done, i = argv[1], None, None, [], 2
    ask = answers = None
    while i < len(argv):
        if argv[i] == "--ask":
            ask, i = argv[i + 1], i + 2
        elif argv[i] == "--answers":
            answers, i = argv[i + 1], i + 2
        elif argv[i] == "--out":
            out, i = argv[i + 1], i + 2
        elif argv[i] == "--html":
            page, i = argv[i + 1], i + 2
        elif argv[i] == "--not-done":
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                not_done.append(argv[i])
                i += 1
        else:
            i += 1
    data = json.loads(Path(scope_path).read_text(encoding="utf-8"))
    items = data if isinstance(data, list) else data.get("items", data.get("scope", []))
    run_dir = Path(scope_path).expanduser().resolve().parent
    rows, open_n = [], 0
    for it in items:
        st = str(it.get("status", "open"))
        if st == "verified":
            ok, why = bool(it.get("evidence")), "needs evidence"
        elif st == "cut_with_ok":
            ok, why = owner_quote.check(it.get("ok_quote"), run_dir, ask, answers, after=it.get("proposed_at"), card=it.get("card"), item=it.get("id"))
            why = "" if ok else f"needs the owner's quoted OK: {why}"
        else:
            ok, why = False, f"status {st}"
        why = "" if ok else why
        open_n += 0 if ok else 1
        rows.append({"id": it.get("id"), "item": it.get("item"), "surface": it.get("surface", ""), "status": st, "ok": ok, "why": why,
                     "evidence": it.get("evidence", ""), "source_quote": it.get("source_quote", "")})
    for rp in not_done:
        rep = json.loads(Path(rp).read_text(encoding="utf-8"))
        for x in rep.get("not_done", []) or []:
            open_n += 1
            rows.append({"id": f"not-done:{Path(rp).stem}", "item": x, "surface": "", "status": "not_done", "ok": False, "why": "builder reported it not done", "evidence": "", "source_quote": ""})
    for r in rows:
        print(f"{'ok  ' if r['ok'] else 'OPEN'} {r['id']}: {r['item']} [{r['status']}]{'' if r['ok'] else ' - ' + r['why']}")
    print(f"coverage: {len(rows) - open_n}/{len(rows)} closed, {open_n} open")
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps({"rows": rows, "open": open_n}, indent=2))
    if page:
        trs = "".join(
            f"<tr class={'ok' if r['ok'] else 'open'}><td>{html.escape(str(r['id']))}</td><td>{html.escape(str(r['item']))}</td>"
            f"<td>{html.escape(str(r['surface']))}</td><td>{html.escape(r['status'])}</td><td>{html.escape(r['evidence'] or r['why'])}</td></tr>"
            for r in rows)
        Path(page).parent.mkdir(parents=True, exist_ok=True)
        Path(page).write_text(
            "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Coverage</title>"
            "<style>:root{--bg:#fff;--fg:#111;--ok:#1a7f37;--open:#cf222e;--line:#d8dee4}@media(prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--line:#30363d}}"
            "body{background:var(--bg);color:var(--fg);font:15px/1.45 system-ui,sans-serif;margin:16px}table{border-collapse:collapse;width:100%}"
            "td,th{border-bottom:1px solid var(--line);padding:8px;text-align:left;vertical-align:top}tr.ok td:nth-child(4){color:var(--ok)}tr.open td:nth-child(4){color:var(--open);font-weight:600}</style>"
            f"<h1>Coverage: {len(rows) - open_n} of {len(rows)} closed</h1><table><tr><th>ID</th><th>Item</th><th>Surface</th><th>Status</th><th>Evidence</th></tr>{trs}</table>")
    return 1 if open_n else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
