#!/usr/bin/env python3
"""G2 real-context check for design options and final renders (stdlib only).

Usage:
  context-check.py META.json [META.json ...] [--out REPORT.json] [--measured]

Each META.json (written next to a direction's or the final design's renders) must say where and how it was rendered:
  {
    "rendered_in": "https://... or a local copy of the REAL page (never a blank canvas or a gray stand-in page)",
    "surrounding": [{"element": "buy box", "present": true, "png": "path"}, ...],   # the real content around the change
    "added_height_px": 64,                                   # measured, at 1440
    "data_source": "live API /api/v2/deals/x/ on 2026-11-20 (n=7,600)",   # real data, not invented
    "widths": [1440, 390],                                   # 1440 first
    "pngs": ["...1440-light.png", "...390-light.png"]
  }
Measures (all must hold): rendered_in_real_page, surrounding_missing == 0, added_height_measured, real_data, desktop_first.
--measured adds the measured-polish checks of a final render (the design track's converge step, and a build's UI pass):
    "widths" also covers the phone widths 360, 390 and 430;
    "off_scale": {"before": N, "after": 0}   off-scale spacing and type values from the measure skill's grid audit,
                                             counted before and after, driven to 0;
    "render_lint": "path"                    a render-lint.mjs --out report of the final pages at 1440, 430, 390 and
                                             360 with no hits (aspect ratio, crop, overflow, split tokens).
Prints {ok, metas: [{path, measures, problems}], totals}. Exit 1 on any problem.
"""
import json
import re
import sys
from pathlib import Path

FAKE = re.compile(r"\b(blank|canvas|placeholder|lorem|mock(ed)? data|fake|dummy|stand-?in|gray page|grey page|sample data|invented)\b", re.I)


PHONES = (360, 390, 430)


def measured(p, meta, m, probs):
    widths = [int(w) for w in (meta.get("widths") or []) if str(w).isdigit()]
    lacking = [w for w in PHONES if w not in widths]
    m["phone_widths_missing"] = len(lacking)
    if lacking:
        probs.append(f"phone widths not rendered: {lacking} (render 360, 390 and 430)")
    off = meta.get("off_scale") or {}
    before, after = off.get("before"), off.get("after")
    m["off_scale_measured"] = isinstance(before, (int, float)) and isinstance(after, (int, float))
    m["off_scale_after"] = after if isinstance(after, (int, float)) else -1
    if not m["off_scale_measured"]:
        probs.append("off_scale {before, after} not measured (run the measure skill's grid and type audit)")
    elif after > 0:
        probs.append(f"{after} off-scale value(s) left after polish (was {before})")
    rl = meta.get("render_lint")
    q = Path(str(rl)).expanduser() if rl else None
    if q and not q.is_absolute():
        q = p.parent / q
    try:
        rep = json.loads(q.read_text(encoding="utf-8")) if q and q.exists() else None
    except Exception:  # noqa: BLE001
        rep = None
    hits = (rep or {}).get("hits")
    checked = " ".join(str(c) for c in (rep or {}).get("checked", []))
    m["render_lint_hits"] = len(hits) if isinstance(hits, list) else -1
    if rep is None:
        probs.append(f"no render-lint report at {rl!r} (node render-lint.mjs <final pages> --widths 1440,430,390,360 --out ...)")
    elif hits:
        probs.append(f"render-lint has {len(hits)} hit(s) on the final pages (aspect ratio, crop, overflow): {[h.get('check') for h in hits][:6]}")
    elif checked and not all(re.search(rf"\b{w}\b", checked) for w in PHONES):
        probs.append("render-lint did not check every phone width (360, 390, 430)")


def check(path, strict=False):
    p = Path(path).expanduser()
    probs, m = [], {}
    try:
        meta = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"path": str(p), "measures": {}, "problems": [f"cannot read: {e}"]}
    where = str(meta.get("rendered_in") or "")
    m["rendered_in_real_page"] = bool(where) and not FAKE.search(where)
    if not m["rendered_in_real_page"]:
        probs.append(f"not rendered in a real page: {where!r}")
    sur = meta.get("surrounding") or []
    missing = [s for s in sur if not (isinstance(s, dict) and s.get("present") is True)]
    m["surrounding_missing"] = len(missing) + (1 if not sur else 0)
    if not sur:
        probs.append("no surrounding real elements listed (for example the buy box, header, nav)")
    probs += [f"surrounding element missing: {s.get('element') if isinstance(s, dict) else s}" for s in missing]
    h = meta.get("added_height_px")
    m["added_height_measured"] = isinstance(h, (int, float))
    if not m["added_height_measured"]:
        probs.append("added_height_px not measured")
    src = str(meta.get("data_source") or "")
    m["real_data"] = bool(src) and not FAKE.search(src)
    if not m["real_data"]:
        probs.append(f"no real data source: {src!r}")
    widths = meta.get("widths") or []
    m["desktop_first"] = bool(widths) and widths[0] == 1440
    if not m["desktop_first"]:
        probs.append(f"desktop 1440 is not first: {widths}")
    for png in meta.get("pngs") or []:
        q = Path(str(png)).expanduser()
        if not q.is_absolute():
            q = p.parent / q
        if not q.exists():
            probs.append(f"render missing: {png}")
    if strict:
        measured(p, meta, m, probs)
    return {"path": str(p), "measures": m, "problems": probs}


def main(argv):
    files = [a for a in argv[1:] if not a.startswith("--")]
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    if out in files:
        files.remove(out)
    if not files:
        print(__doc__)
        return 2
    metas = [check(f, "--measured" in argv) for f in files]
    totals = {
        "rendered_in_real_page": all(x["measures"].get("rendered_in_real_page") for x in metas),
        "surrounding_missing": sum(x["measures"].get("surrounding_missing", 1) for x in metas),
        "added_height_measured": all(x["measures"].get("added_height_measured") for x in metas),
        "real_data": all(x["measures"].get("real_data") for x in metas),
        "desktop_first": all(x["measures"].get("desktop_first") for x in metas),
    }
    report = {"ok": not any(x["problems"] for x in metas), "metas": metas, "totals": totals}
    if out:
        Path(out).expanduser().parent.mkdir(parents=True, exist_ok=True)
        Path(out).expanduser().write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
