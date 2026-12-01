#!/usr/bin/env python3
"""Yield check for reject-only gates and batches: the share of items that ended with a passing output (stdlib only).

Usage:
  yield-check.py MANIFEST.json [--target 0.8] [--out REPORT.json]

MANIFEST.json: a list (or {"items": [...]}) of {id, ok} or {id, status} items, one per input item (every listing,
card, banner or row the batch was meant to cover, including the ones a judge rejected). An item passes when
ok is true or status is one of pass, passed, approved, accepted, shipped, ok.
Prints {ok, n, passed, yield, target, failed_ids}. Exit 1 when the yield is below the target or the manifest is empty.
"""
import json
import sys
from pathlib import Path

PASS = {"pass", "passed", "approved", "accepted", "shipped", "ok", "done"}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    target = float(argv[argv.index("--target") + 1]) if "--target" in argv else 0.8
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    p = Path(argv[1]).expanduser()
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    rows = data.get("items", data.get("rows", [])) if isinstance(data, dict) else data
    rows = [r for r in rows if isinstance(r, dict)]
    good = [r for r in rows if r.get("ok") is True or str(r.get("status", "")).lower() in PASS]
    n = len(rows)
    y = len(good) / n if n else 0.0
    report = {"ok": n > 0 and y >= target, "n": n, "passed": len(good), "yield": round(y, 4), "target": target,
              "failed_ids": [str(r.get("id", "?")) for r in rows if r not in good][:200]}
    if out:
        Path(out).expanduser().parent.mkdir(parents=True, exist_ok=True)
        Path(out).expanduser().write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
