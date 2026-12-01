#!/usr/bin/env python3
"""G17 spot-check sampler: random items plus known-bad cases, reproducible and never repeating (stdlib only).

Usage:
  spot-sample.py MANIFEST [--n 12] [--seed TEXT] [--known-bad FILE] [--exclude SEEN.json] [--record SEEN.json]

MANIFEST: a JSON list (strings or objects with "id"), {"items": [...]}, or a text file with one item per line.
--known-bad: same formats; every known-bad item not yet seen is added on top of the random draw.
--exclude/--record: a JSON list of ids already sampled; a fresh round draws only unseen items and --record appends
this round's ids, so "until a fresh random sample is clean" means a sample no earlier round has looked at.
Prints the sample as JSON. Exit 1 when the manifest is empty.
"""
import hashlib
import json
import random
import sys
from pathlib import Path


def load(path):
    p = Path(path)
    if not p.exists():
        return []
    raw = p.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return [{"id": line.strip()} for line in raw.splitlines() if line.strip()]
    if isinstance(data, dict):
        data = data.get("items", data.get("rows", []))
    return [x if isinstance(x, dict) else {"id": str(x)} for x in data]


def key(x):
    return str(x.get("id") or x.get("path") or x.get("url") or json.dumps(x, sort_keys=True))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    opts, i = {"n": "12", "seed": "", "known-bad": None, "exclude": None, "record": None}, 2
    while i < len(argv):
        k = argv[i].lstrip("-")
        if k in opts and i + 1 < len(argv):
            opts[k], i = argv[i + 1], i + 2
        else:
            i += 1
    items = load(argv[1])
    if not items:
        print(f"empty manifest: {argv[1]}")
        return 1
    seen = set(json.loads(Path(opts["exclude"]).read_text())) if opts["exclude"] and Path(opts["exclude"]).exists() else set()
    pool = [x for x in items if key(x) not in seen]
    rng = random.Random(int(hashlib.sha256((opts["seed"] or argv[1]).encode()).hexdigest(), 16))
    n = min(int(opts["n"]), len(pool))
    sample = [dict(x, known_bad=False) for x in rng.sample(pool, n)] if n else []
    picked = {key(x) for x in sample}
    for x in load(opts["known-bad"]) if opts["known-bad"] else []:
        if key(x) not in seen and key(x) not in picked:
            sample.append(dict(x, known_bad=True))
            picked.add(key(x))
    if opts["record"]:
        Path(opts["record"]).parent.mkdir(parents=True, exist_ok=True)
        Path(opts["record"]).write_text(json.dumps(sorted(seen | picked), indent=2))
    print(json.dumps({"manifest": argv[1], "total": len(items), "unseen_before": len(pool), "sample": sample}, indent=2))
    if not pool:
        print("note: every item has been sampled already", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
