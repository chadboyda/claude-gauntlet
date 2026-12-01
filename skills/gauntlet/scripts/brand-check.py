#!/usr/bin/env python3
"""G3 token and palette diff against the brand sheet, banned palettes and banned fonts.

Usage:
  brand-check.py --brand BRAND_FILE [--profile P] [--out report.json] [--tolerance 10] FILE...

BRAND_FILE: the run's ground-truth/brand.md (or any .md/.css/.json/.html) listing the brand colors as hex or rgb().
FILE: .html/.css/.svg/.js (colors and font-family declarations are read) or .png/.jpg (dominant colors, needs Pillow).

Reports, and exits 1 on any:
  off_palette   colors used that are not within --tolerance (CIE76 delta E) of a brand color; neutral grays pass
  banned_hits   beige, cream or "warm paper" surfaces (light, low-saturation warm hues) used as backgrounds or as a
                dominant image color; plus fonts the profile bans (bans.fonts) in font-family declarations
"""
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gauntlet_profile  # noqa: E402

HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
RGB = re.compile(r"rgba?\(\s*(\d{1,3})[\s,]+(\d{1,3})[\s,]+(\d{1,3})")
BG = re.compile(r"background(?:-color)?\s*:\s*([^;}{]+)", re.I)
FONT = re.compile(r"font-family\s*:\s*([^;}{]+)", re.I)


def hex_rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def colors_in(text):
    out = [hex_rgb(m) for m in HEX.findall(text)]
    out += [tuple(int(x) for x in m) for m in RGB.findall(text)]
    return out


def lab(rgb):
    def lin(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    x = (r * 0.4124 + g * 0.3576 + b * 0.1805) / 0.95047
    y = r * 0.2126 + g * 0.7152 + b * 0.0722
    z = (r * 0.0193 + g * 0.1192 + b * 0.9505) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def de(a, b):
    la, lb = lab(a), lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb)) ** 0.5


def hsl(rgb):
    r, g, b = (c / 255 for c in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    light = (mx + mn) / 2
    if mx == mn:
        return 0.0, 0.0, light
    d = mx - mn
    sat = d / (2 - mx - mn) if light > 0.5 else d / (mx + mn)
    if mx == r:
        hue = ((g - b) / d) % 6
    elif mx == g:
        hue = (b - r) / d + 2
    else:
        hue = (r - g) / d + 4
    return hue * 60, sat, light


def is_neutral(rgb):
    _, a, b = lab(rgb)
    return (a * a + b * b) ** 0.5 < 4


def is_beige(rgb):
    """Light, low-to-mid saturation warm hue: beige, cream, warm paper, parchment."""
    h, s, l = hsl(rgb)
    return 25 <= h <= 60 and 0.12 <= s <= 0.75 and l >= 0.80 and not is_neutral(rgb)


def image_colors(path, k=8):
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return None
    im = Image.open(path).convert("RGB")
    im.thumbnail((400, 400))
    q = im.quantize(colors=k, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    total = im.size[0] * im.size[1]
    return [((pal[i * 3], pal[i * 3 + 1], pal[i * 3 + 2]), n / total) for n, i in sorted(q.getcolors(), reverse=True)]


def main(argv):
    args, files, i = {"tolerance": 10.0}, [], 1
    while i < len(argv):
        a = argv[i]
        if a in ("--brand", "--profile", "--out", "--tolerance"):
            args[a[2:]] = argv[i + 1]
            i += 2
        else:
            files.append(a)
            i += 1
    if "brand" not in args or not files:
        print(__doc__)
        return 2
    tol = float(args["tolerance"])
    brand_text = Path(args["brand"]).read_text(encoding="utf-8", errors="replace")
    brand = sorted(set(colors_in(brand_text)))
    prof = gauntlet_profile.load(args["profile"]) if args.get("profile") else {}
    banned_fonts = [str(f).lower() for f in (gauntlet_profile.get(prof, "bans.fonts") or []) if len(str(f).split()) <= 3]
    report = {"brand_colors": len(brand), "files": [], "off_palette": [], "banned_hits": [], "notes": []}
    if not brand:
        report["notes"].append("the brand sheet lists no colors; add the tokens as hex values so the palette can be diffed")

    def near_brand(c):
        return not brand or min(de(c, b) for b in brand) <= tol

    for f in files:
        p = Path(f)
        if not p.exists():
            report["notes"].append(f"missing: {f}")
            continue
        report["files"].append(f)
        if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            cols = image_colors(p)
            if cols is None:
                report["notes"].append(f"Pillow not installed; skipped image palette for {f}")
                continue
            for c, share in cols:
                if share >= 0.15 and is_beige(c):
                    report["banned_hits"].append({"file": f, "kind": "beige-surface", "color": "#%02x%02x%02x" % c, "share": round(share, 2)})
                if share >= 0.05 and not is_neutral(c) and not near_brand(c):
                    report["off_palette"].append({"file": f, "color": "#%02x%02x%02x" % c, "share": round(share, 2)})
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in BG.finditer(text):
            for c in colors_in(m.group(1)):
                if is_beige(c):
                    report["banned_hits"].append({"file": f, "kind": "beige-background", "color": "#%02x%02x%02x" % c, "css": m.group(0)[:80]})
        seen = set()
        for c in colors_in(text):
            if c in seen:
                continue
            seen.add(c)
            if not is_neutral(c) and not near_brand(c):
                report["off_palette"].append({"file": f, "color": "#%02x%02x%02x" % c})
        for m in FONT.finditer(text):
            fam = m.group(1).lower()
            for bf in banned_fonts:
                if bf in fam:
                    report["banned_hits"].append({"file": f, "kind": "banned-font", "font": bf, "css": m.group(0)[:80]})
    for k in ("off_palette", "banned_hits"):
        for h in report[k]:
            print(f"{k}: {json.dumps(h)}")
    for n in report["notes"]:
        print(f"note: {n}")
    print(f"brand-check: {len(report['off_palette'])} off-palette, {len(report['banned_hits'])} banned, {len(brand)} brand colors")
    if args.get("out"):
        Path(args["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(args["out"]).write_text(json.dumps(report, indent=2))
    return 1 if report["off_palette"] or report["banned_hits"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
