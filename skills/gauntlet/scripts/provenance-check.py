#!/usr/bin/env python3
"""Image provenance check: every generated image is logged with its model, and no banned model made any (stdlib only).

Usage:
  provenance-check.py MANIFEST.json --banned flux,other [--scan DIR ...] [--out REPORT.json]

MANIFEST.json: a list (or {"images": [...]}) of {path, model, provider, cost_usd, step}. The templates write one
entry per generated image to RUN/art/provenance.json and save every generated image under RUN/art/.
--banned: comma-separated model names; a hit is any entry whose model or provider contains one (case-insensitive).
--scan: folders of generated images; any image there with no manifest entry is unlogged.

Prints {ok, images, banned_model_hits, unlogged_images, missing_fields, total_cost_usd, problems}. Exit 1 on any problem.
A missing manifest with no images in the scan folders is fine (nothing was generated).
"""
import json
import sys
from pathlib import Path

IMG = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    manifest = Path(argv[1]).expanduser()
    banned, scans, out, i = [], [], None, 2
    while i < len(argv):
        if argv[i] == "--banned":
            banned = [b.strip().lower() for b in argv[i + 1].split(",") if b.strip()]
            i += 2
        elif argv[i] == "--scan":
            i += 1
            while i < len(argv) and not argv[i].startswith("--"):
                scans.append(Path(argv[i]).expanduser())
                i += 1
        elif argv[i] == "--out":
            out, i = argv[i + 1], i + 2
        else:
            i += 1
    entries = []
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8") or "[]")
        entries = data.get("images", data.get("items", [])) if isinstance(data, dict) else data
    problems, hits, missing, cost = [], 0, 0, 0.0
    logged = set()
    for e in entries:
        if not isinstance(e, dict):
            continue
        p = Path(str(e.get("path", ""))).expanduser()
        if not p.is_absolute():
            p = manifest.parent / p
        logged.add(str(p.resolve()))
        model = f"{e.get('model', '')} {e.get('provider', '')}".lower()
        for b in banned:
            if b in model:
                hits += 1
                problems.append(f"banned model '{b}' made {e.get('path')}")
        if not str(e.get("model", "")).strip() or not str(e.get("provider", "")).strip() or "cost_usd" not in e:
            missing += 1
            problems.append(f"entry for {e.get('path')} lacks model, provider or cost_usd")
        try:
            cost += float(e.get("cost_usd") or 0)
        except (TypeError, ValueError):
            pass
    unlogged = []
    for d in scans:
        if d.exists():
            for f in d.rglob("*"):
                if f.suffix.lower() in IMG and f.resolve().as_posix() not in logged and f.name != "sheet.png":
                    unlogged.append(str(f))
    problems += [f"no provenance entry for {u}" for u in unlogged]
    report = {"ok": not problems, "images": len(entries), "banned_model_hits": hits, "unlogged_images": len(unlogged),
              "missing_fields": missing, "total_cost_usd": round(cost, 4), "problems": problems}
    if out:
        Path(out).expanduser().parent.mkdir(parents=True, exist_ok=True)
        Path(out).expanduser().write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
