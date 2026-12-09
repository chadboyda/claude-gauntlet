#!/usr/bin/env python3
"""Run folder, calls, spend cap, owner facts and outcome of a gauntlet run (stdlib; tests: check-workflows.mjs).

  run.py init RUN --template T (--ask TEXT | --ask-file F) [--cap USD] [--stop-at S] [--at ISO]
  run.py call RUN "<the call, plain words>" --why "<source>" --undo "<how>"
  run.py spend RUN USD --what "<paid step>" [--estimate]   exit 1 past the cap (or with no cap)
  run.py facts-check RUN FILE...                          exit 1 if an owner fact is gone or a date invented
  run.py finish RUN --result RESULT.json [--wf RUN_ID]     write outcome.json; exit 1 if it does not add up
"""
import argparse, glob, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
STATES, STATUSES = ("PASS", "PASS_WITH_RESIDUALS", "BLOCKED"), ("fixed", "refuted", "deferred", "open")
MON = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?"
DATE = re.compile(rf"\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b{MON} \d{{1,2}}(?:st|nd|rd|th)?\b", re.I)
now = lambda: datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")  # noqa: E731


def load(p, default):
    p = Path(p)
    return json.loads(p.read_text()) if p.exists() else default


def rows(p):
    p = Path(p)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def add_row(p, row):
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def spent(run):
    return sum(float(r.get("usd", 0)) for r in rows(run / "spend.jsonl") if not r.get("estimate"))


def init(a, run):
    run.mkdir(parents=True, exist_ok=True)
    text = a.ask if a.ask is not None else Path(a.ask_file).read_text()
    at = a.at or now()
    with open(run / "ask.md", "a", encoding="utf-8") as f:
        f.write(f"## ask | owner | {at}\n{text.strip()}\n\n")
    meta = load(run / "run.json", {})
    meta.setdefault("started_at", at)
    meta.update(template=a.template, cap_usd=a.cap, stop_at=a.stop_at)
    (run / "run.json").write_text(json.dumps(meta, indent=1))
    print(run)


def spend(a, run):
    cap, s = load(run / "run.json", {}).get("cap_usd"), spent(run)
    if cap is None and a.estimate and a.usd > 0:
        sys.exit(print(f"NO CAP: a ${a.usd:.2f} paid step needs a cap or the owner's OK. Hold it.") or 1)
    if cap is not None and s + a.usd > float(cap):
        sys.exit(print(f"OVER CAP: ${s:.2f} spent + ${a.usd:.2f} > ${float(cap):.2f}. Hold it for the owner's OK.") or 1)
    add_row(run / "spend.jsonl", {"usd": a.usd, "what": a.what, "estimate": a.estimate, "at": now()})
    print(f"ok: ${s + (0 if a.estimate else a.usd):.2f} spent")


def facts_check(a, run):
    facts = load(run / "facts.json", [])
    known = {d.lower() for d in DATE.findall(((run / "ask.md").read_text() if (run / "ask.md").exists() else "") + json.dumps(facts))}
    bad = []
    for f in a.files:
        text = Path(f).read_text(errors="replace")
        bad += [f"{f}: owner fact missing: {x['fact']!r} ({x.get('source', '?')})" for x in facts
                if x.get("keep") and x.get("fact") and x["fact"].lower() not in text.lower()]
        bad += [f"{f}: date {d!r} is in no owner source; use a phase with done_when or cite the owner" for d in
                sorted({d for d in DATE.findall(text) if d.lower() not in known})]
    sys.exit(print("\n".join(bad) or "ok: owner facts kept, no new dates") or (1 if bad else 0))


def finish(a, run):
    res, meta = json.loads(Path(a.result).read_text()), load(run / "run.json", {})
    wf = next((json.loads(Path(p).read_text()) for p in glob.glob(os.path.expanduser("~/.claude/projects/*/*/workflows/wf_*.json"))
               if a.wf and Path(p).stem == a.wf), {})
    fs, status, problems, m = res.get("findings", []), res.get("status"), [], res.get("metrics") or {}
    count = {k: sum(f.get("status") == k for f in fs) for k in STATUSES}
    if status not in STATES:
        problems.append(f"status {status!r} is not one of {STATES}")
    if len(fs) != sum(count.values()):
        problems.append(f"found {len(fs)} != fixed + refuted + deferred + open {count}")
    if status == "PASS" and (res.get("gaps") or any(f.get("status") == "open" and f.get("severity") != "low" for f in fs)):
        problems.append("PASS with open medium+ findings or gaps must be PASS_WITH_RESIDUALS")
    if len(res.get("calls") or []) > 3:
        problems.append("more than 3 calls in the report")
    started = meta.get("started_at")
    wall = round((datetime.now(timezone.utc) - datetime.fromisoformat(started)).total_seconds() / 60, 1) if started else None
    out = {"status": status, "template": meta.get("template"), "found": len(fs), **count,
           "residuals": res.get("residuals", []), "gaps": res.get("gaps", []), "held": res.get("held", []),
           "calls": (res.get("calls") or [r["call"] for r in rows(run / "calls.jsonl")])[:3],
           "agents": wf.get("agentCount", res.get("agents")), "tokens": wf.get("totalTokens", m.get("tokens")),
           "active_min": round(wf["durationMs"] / 60000, 1) if wf.get("durationMs") else m.get("wall_min"), "wall_min": wall,
           "spend_usd": round(spent(run), 2), "finished_at": now(), "problems": problems}
    (run / "outcome.json").write_text(json.dumps(out, indent=1))
    tok = f"{out['tokens'] / 1e6:.2f}M tokens" if out["tokens"] else "tokens n/a"
    print(f"{status} | {out['agents']} agents | {tok} | active {out['active_min']} min | wall {wall} min | ${out['spend_usd']}")
    [print("PROBLEM:", p) for p in problems]
    sys.exit(1 if problems else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("init"); s.add_argument("run"); s.add_argument("--template", required=True); s.add_argument("--ask")
    s.add_argument("--ask-file"); s.add_argument("--cap", type=float); s.add_argument("--stop-at"); s.add_argument("--at")
    s = sub.add_parser("call"); s.add_argument("run"); s.add_argument("text"); s.add_argument("--why", required=True); s.add_argument("--undo", required=True)
    s = sub.add_parser("spend"); s.add_argument("run"); s.add_argument("usd", type=float); s.add_argument("--what", required=True); s.add_argument("--estimate", action="store_true")
    s = sub.add_parser("facts-check"); s.add_argument("run"); s.add_argument("files", nargs="+")
    s = sub.add_parser("finish"); s.add_argument("run"); s.add_argument("--result", required=True); s.add_argument("--wf")
    a = ap.parse_args()
    if a.cmd == "call":
        return add_row(Path(a.run) / "calls.jsonl", {"call": a.text, "why": a.why, "undo": a.undo, "at": now()})
    fn = {"init": init, "spend": spend, "facts-check": facts_check, "finish": finish}.get(a.cmd)
    return fn(a, Path(a.run)) if fn else ap.print_help()


if __name__ == "__main__":
    main()
