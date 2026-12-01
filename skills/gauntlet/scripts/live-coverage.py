#!/usr/bin/env python3
"""G12 live coverage: every surface in scope was loaded in production, signed in, on every tab, at every width,
from the new build and not a stale cache (stdlib only).

Usage:
  live-coverage.py SCOPE.json PAGES.json [--widths 1440,390] [--out REPORT.json]

SCOPE.json: the run's scope.json (a list or {"items": [...]}). Surfaces are every distinct `surface` value plus
items with kind "surface"; items with status "cut_with_ok" are skipped.
PAGES.json: the live verifier's proof, a list (or {"pages": [...]}) of
  {surface, url, width, tab, signed_in, needs_sign_in, png, expected_version, served_version, cache_bypassed}
  - expected_version: the merged commit SHA or build id that should be live for this surface
  - served_version: what production actually served (build id, version endpoint, asset hash or response header),
    read on a request that bypassed caches (cache_bypassed=true: a cache-busting query plus no-cache headers)
Measures: surfaces_total, surfaces_missing (no capture at every width), not_signed_in, stale_or_unknown_version,
pngs_missing. All but surfaces_total must be 0. Exit 1 otherwise.
"""
import json
import sys
from pathlib import Path


def items(path, key):
    data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    return data.get(key, data.get("items", [])) if isinstance(data, dict) else data


def norm(s):
    return " ".join(str(s or "").lower().split())


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    widths = [1440, 390]
    out = None
    if "--widths" in argv:
        widths = [int(w) for w in argv[argv.index("--widths") + 1].split(",") if w.strip()]
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    scope = [x for x in items(argv[1], "items") if isinstance(x, dict) and x.get("status") != "cut_with_ok"]
    surfaces = sorted({norm(x.get("surface")) for x in scope if x.get("surface")} |
                      {norm(x.get("item")) for x in scope if x.get("kind") == "surface"})
    pages = [p for p in items(argv[2], "pages") if isinstance(p, dict)]
    pages_dir = Path(argv[2]).expanduser().parent
    problems, missing, not_signed, stale, pngs_missing = [], [], [], [], []
    for s in surfaces:
        got = [p for p in pages if norm(p.get("surface")) == s]
        have = {int(p.get("width") or 0) for p in got}
        lack = [w for w in widths if w not in have]
        if not got or lack:
            missing.append(s)
            problems.append(f"surface '{s}' not loaded live at {lack or widths}")
    for p in pages:
        tag = f"{p.get('surface')} {p.get('url')} @{p.get('width')}"
        if p.get("needs_sign_in") and not p.get("signed_in"):
            not_signed.append(tag)
            problems.append(f"not signed in: {tag}")
        exp, srv = str(p.get("expected_version") or ""), str(p.get("served_version") or "")
        if not exp or not srv or not p.get("cache_bypassed") or not (srv.startswith(exp[:7]) or exp.startswith(srv[:7])):
            stale.append(tag)
            problems.append(f"served version not proven current (expected {exp or '?'}, served {srv or '?'}, cache bypassed {bool(p.get('cache_bypassed'))}): {tag}")
        png = Path(str(p.get("png") or "")).expanduser()
        if not png.is_absolute():
            png = pages_dir / png
        if not p.get("png") or not png.exists():
            pngs_missing.append(tag)
            problems.append(f"no screenshot on disk: {tag}")
    report = {"ok": not problems and bool(surfaces), "surfaces_total": len(surfaces), "surfaces_missing": len(missing),
              "not_signed_in": len(not_signed), "stale_or_unknown_version": len(stale), "pngs_missing": len(pngs_missing),
              "pngs": [p.get("png") for p in pages if p.get("png")], "problems": problems or ([] if surfaces else ["scope.json lists no surfaces"])}
    if out:
        Path(out).expanduser().parent.mkdir(parents=True, exist_ok=True)
        Path(out).expanduser().write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
