#!/usr/bin/env python3
"""Element-level parity with an approved reference or cloned template, and duplicate heroes (stdlib only).

Usage:
  parity-check.py elements REFERENCE.html BUILD.html [--allow ALLOW.json] [--min-similarity 0.85] [--out REPORT.json]
      G9 for copy and email work (#20 style D interpreted instead of copied, #44 hero parity gaps). Compares the
      build against the approved reference (or the template it was cloned from) element by element:
        - skeleton: the sequence of structural elements (tables, sections, headings, paragraphs, lists, images,
          buttons, dividers); similarity must be at least --min-similarity (default 0.85);
        - style: every style declaration the reference uses for color, background, border, border-radius,
          font-family, font-size, font-weight, line-height, padding, margin, text-align, width and max-width
          (inline style attributes and <style> blocks) must appear in the build;
        - counts: images, buttons, headings, dividers and links must not drop.
      Text changes are expected and never counted. ALLOW.json lists intentional differences, each with its source:
        [{"style": "border-radius: 4px", "why": "...", "source": "<link or quote>"},
         {"count": "images", "delta": -1, "why": "...", "source": "..."}]
      An allowed difference without a source does not count.
  parity-check.py heroes PAGE.html PAGE.html ... [--max-similarity 0.85] [--out REPORT.json]
      #76: the same hero on every page. The hero is the text and skeleton before the second heading (or the first
      120 words). Any two pages whose heroes are at least --max-similarity alike are duplicates.
Exit 1 when a check fails. Prints a JSON report.
"""
import difflib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

STYLE_PROPS = {"color", "background", "background-color", "border", "border-radius", "font-family", "font-size",
               "font-weight", "line-height", "padding", "margin", "text-align", "width", "max-width", "border-color"}
BLOCK = {"table", "section", "header", "footer", "main", "article", "h1", "h2", "h3", "h4", "h5", "h6", "p", "ul",
         "ol", "li", "img", "hr", "button", "blockquote"}


def _decls(style):
    out = set()
    for part in (style or "").split(";"):
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        k, v = k.strip().lower(), " ".join(v.strip().lower().replace("!important", "").split())
        if k in STYLE_PROPS and v:
            out.add(f"{k}: {v}")
    return out


class _Parse(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skel, self.styles, self.text = [], set(), []
        self.counts = {"images": 0, "buttons": 0, "headings": 0, "dividers": 0, "links": 0}
        self._in_style, self._skip = False, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "style":
            self._in_style = True
        if tag in ("script", "noscript", "template"):
            self._skip += 1
        self.styles |= _decls(a.get("style"))
        cls = (a.get("class") or "").lower()
        style = (a.get("style") or "").lower()
        is_button = tag == "button" or (tag == "a" and ("btn" in cls or "button" in cls or ("background" in style and "padding" in style)))
        if is_button:
            self.skel.append("button")
            self.counts["buttons"] += 1
        elif tag in BLOCK:
            self.skel.append(tag)
        if tag == "img":
            self.counts["images"] += 1
        if re.fullmatch(r"h[1-6]", tag):
            self.counts["headings"] += 1
        if tag == "hr":
            self.counts["dividers"] += 1
        if tag == "a":
            self.counts["links"] += 1

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False
        if tag in ("script", "noscript", "template") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_style:
            for block in re.findall(r"{([^}]*)}", data):
                self.styles |= _decls(block)
        elif not self._skip:
            self.text.append(data)


def parse(path):
    p = _Parse()
    p.feed(Path(path).read_text(encoding="utf-8", errors="replace"))
    return p


def opt(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def write(report, argv):
    out = opt(argv, "--out")
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


def cmd_elements(argv):
    ref, build = argv[2], argv[3]
    min_sim = float(opt(argv, "--min-similarity", 0.85))
    allow = json.loads(Path(opt(argv, "--allow")).read_text()) if opt(argv, "--allow") else []
    allowed_styles = {" ".join(str(x["style"]).lower().split()) for x in allow if x.get("style") and x.get("source")}
    allowed_counts = {str(x["count"]): int(x.get("delta", 0)) for x in allow if x.get("count") and x.get("source")}
    unsourced = [x for x in allow if not x.get("source")]
    r, b = parse(ref), parse(build)
    sim = difflib.SequenceMatcher(None, r.skel, b.skel, autojunk=False).ratio() if (r.skel or b.skel) else 1.0
    missing_styles = sorted(s for s in r.styles - b.styles if s not in allowed_styles)
    extra_styles = sorted(b.styles - r.styles)
    deltas = {k: b.counts[k] - r.counts[k] for k in r.counts}
    dropped = {k: d for k, d in deltas.items() if d < 0 and d < allowed_counts.get(k, 0)}
    missing_elements = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, r.skel, b.skel, autojunk=False).get_opcodes():
        if op in ("delete", "replace"):
            missing_elements.append({"reference_elements": r.skel[i1:i2], "build_has": b.skel[j1:j2], "at": i1})
    problems = []
    if sim < min_sim:
        problems.append(f"structure similarity {sim:.2f} is below {min_sim} (the build interprets the reference instead of copying it)")
    if missing_styles:
        problems.append(f"{len(missing_styles)} style declaration(s) from the reference are missing")
    for k, d in dropped.items():
        problems.append(f"{-d} fewer {k} than the reference")
    for x in unsourced:
        problems.append(f"allowed difference without a source does not count: {x}")
    report = {"ok": not problems, "reference": str(Path(ref).resolve()), "build": str(Path(build).resolve()),
              "skeleton_similarity": round(sim, 3), "missing_styles": missing_styles, "extra_styles": extra_styles[:40],
              "count_deltas": deltas, "missing_elements": missing_elements[:40], "problems": problems}
    return write(report, argv)


def hero(path):
    p = parse(path)
    text = " ".join(" ".join(p.text).split())
    words = text.split()
    heads = re.findall(r"<h[1-6][^>]*>(.*?)</h[1-6]>", Path(path).read_text(encoding="utf-8", errors="replace"), re.I | re.S)
    cut = len(words)
    if len(heads) >= 2:
        second = " ".join(re.sub(r"<[^>]+>", " ", heads[1]).split())
        idx = text.find(second)
        if idx > 0:
            cut = len(text[:idx].split())
    cut = min(cut, 120)
    skel_cut = p.skel.index("h2") if "h2" in p.skel else min(len(p.skel), 12)
    return " ".join(words[:cut]).lower(), p.skel[:skel_cut]


def cmd_heroes(argv):
    files = [a for a in argv[2:] if not a.startswith("--") and a not in (opt(argv, "--out"), opt(argv, "--max-similarity"))]
    max_sim = float(opt(argv, "--max-similarity", 0.85))
    heroes = {f: hero(f) for f in files}
    dups = []
    for i, f in enumerate(files):
        for g in files[i + 1:]:
            (ta, sa), (tb, sb) = heroes[f], heroes[g]
            t = difflib.SequenceMatcher(None, ta.split(), tb.split(), autojunk=False).ratio()
            s = difflib.SequenceMatcher(None, sa, sb, autojunk=False).ratio()
            score = round(0.7 * t + 0.3 * s, 3)
            if score >= max_sim:
                dups.append({"a": f, "b": g, "similarity": score})
    report = {"ok": not dups, "pages": len(files), "duplicate_heroes": dups,
              "problems": [f"same hero: {d['a']} and {d['b']} ({d['similarity']})" for d in dups]}
    return write(report, argv)


def main(argv):
    if len(argv) >= 4 and argv[1] == "elements":
        return cmd_elements(argv)
    if len(argv) >= 4 and argv[1] == "heroes":
        return cmd_heroes(argv)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
