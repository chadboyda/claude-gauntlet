#!/usr/bin/env python3
"""Portability scrub: find personal or company data in a plugin or skill before it is pushed.

Usage:
  portability_scrub.py DIR [--terms a,b,c] [--terms-file F] [--profile P] [--no-history]

Always checks for: absolute home paths, email addresses, chat-style user/channel ids, in every file including
binary ones (a .pyc carries the absolute path it was compiled from), and flags any __pycache__ or .pyc file.
Also checks every term from --terms, --terms-file, and the profile's `portability_terms: [...]` line
(default profile: $GAUNTLET_PROFILE or ~/.config/gauntlet/profile.md).
When DIR is a git repo, the full history (`git log -p --all`) is scanned too.
Exit code 1 on any hit.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

CORE = {
    "home path": r"/(?:Users|home)/[A-Za-z0-9._-]+",
    "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    "chat id": r"\b[UCDGW](?=[A-Z0-9]*\d)[A-Z0-9]{8,11}\b",
}
SKIP_DIRS = {".git", "node_modules"}   # __pycache__ is scanned: .pyc files carry the absolute paths they were built from
BUILD_ARTIFACTS = re.compile(r"(?:^|/)(?:__pycache__|\.pytest_cache)(?:/|$)|\.py[co]$")
ALLOW = {"noreply@anthropic.com"}


def terms_from(args):
    terms, profile = [], os.environ.get("GAUNTLET_PROFILE", "~/.config/gauntlet/profile.md")
    i = 0
    while i < len(args):
        if args[i] == "--terms":
            terms += [t.strip() for t in args[i + 1].split(",") if t.strip()]
            i += 2
        elif args[i] == "--terms-file":
            terms += [t.strip() for t in Path(args[i + 1]).read_text().splitlines() if t.strip() and not t.startswith("#")]
            i += 2
        elif args[i] == "--profile":
            profile = args[i + 1]
            i += 2
        else:
            i += 1
    p = Path(profile).expanduser()
    if p.exists():
        m = re.search(r"^\s*portability_terms:\s*\[(.*?)\]", p.read_text(encoding="utf-8"), re.M | re.S)
        if m:
            terms += [t.strip().strip("\"'") for t in m.group(1).split(",") if t.strip().strip("\"'")]
    return sorted(set(terms), key=str.lower)


def scan_text(label, text, terms, out):
    for name, pat in CORE.items():
        for m in re.finditer(pat, text):
            if m.group(0) in ALLOW:
                continue
            out.append(f"{label}: {name}: {m.group(0)}")
    for t in terms:
        for m in re.finditer(r"(?<![A-Za-z0-9])" + re.escape(t) + r"(?![A-Za-z0-9])", text, re.I):
            line = text.count("\n", 0, m.start()) + 1
            out.append(f"{label}:{line}: term '{t}'")


def main(argv):
    if len(argv) < 2 or argv[1] in {"-h", "--help"}:
        print(__doc__)
        return 0
    root = Path(argv[1]).resolve()
    terms = terms_from(argv[2:])
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            p = Path(dirpath) / fn
            rel = str(p.relative_to(root))
            if BUILD_ARTIFACTS.search(rel):
                hits.append(f"{rel}: build artifact (bytecode cache; delete it, the plugin ships source only)")
            try:
                data = p.read_bytes()
            except OSError:
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("latin-1")   # binary files (.pyc, images) still carry plain-text paths and names
            scan_text(rel, text, terms, hits)
    if "--no-history" not in argv and (root / ".git").exists():
        log = subprocess.run(["git", "-C", str(root), "log", "-p", "--all"], capture_output=True, text=True).stdout
        scan_text("git-history", log, terms, hits)
    for h in hits:
        print(h)
    print(f"portability scrub: {len(terms)} term(s) checked, {len(hits)} hit(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
