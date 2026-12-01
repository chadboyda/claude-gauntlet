#!/usr/bin/env python3
"""Deterministic text checks for gauntlet gates (stdlib only).

Usage:
  text-audit.py --self-test                       run the built-in checks
  text-audit.py words FILE...                     visible words per file (G5 word budgets)
  text-audit.py headings BEFORE AFTER             heading and list-item counts; missing headings (G10).
                                                  Exit 2 when neither file yields a heading (use .html or
                                                  shoot.mjs *.outline.json, not a bare .txt)
  text-audit.py protected FACTS.json FILE...      every protected fact appears in the deliverables (G6, G10);
  text-audit.py date-guard FACTS.json FILE...     a fact is protected unless it says protected: false and
                                                  was not set by the owner or a stakeholder; dates match in
                                                  any common spelling ("Dec 8", "December 8", "12/8", ISO)
  text-audit.py snapshot FILE... --out DIR [--facts FACTS.json] [--base REF] [--run RUN_DIR]
                                                  back up deliverable sources before a redo, with an
                                                  .outline.json per file and a manifest (G10). A backup is
                                                  TRUSTED as the owner's page only when it shows the page as it
                                                  was before this run: --base REF takes each file from that git
                                                  ref (the base branch), and otherwise a file counts only if it
                                                  has not changed since the run started (its mtime is not after
                                                  RUN/.started). With --facts, the dates of trusted files are
                                                  added to facts.json as protected rows (set_by "existing_page");
                                                  a file changed after the run started is backed up but its
                                                  dates are REFUSED (exit 1), so an agent's own dates can never
                                                  be laundered into owner facts. Refused too: a --run that is
                                                  not the folder holding facts.json, a run past intake
                                                  (facts.baseline.json exists) with no .started, and ANY
                                                  --facts once facts.baseline.json exists (intake is over: file
                                                  times and git refs can be set by the run, so only the intake
                                                  manifest counts). Backups go to the folder's manifest.json,
                                                  appended, never overwriting an earlier backup file
  text-audit.py kept-dates FILE... [--backup DIR]... [--facts FACTS.json]
                                                  nothing lost for dates (G10): every calendar date in a trusted
                                                  backup is still in the deliverables, unless a facts.json row
                                                  for it says changed_with_ok with an ok_quote the owner gave
                                                  after proposed_at (owner_quote.py). Backup dirs default to
                                                  <facts dir>/backup and <facts dir>/feedback/*/backup; only
                                                  backups taken before the run changed the page count
  text-audit.py facts-baseline FACTS.json [--out BASELINE.json]
                                                  at intake: record every facts.json row in <facts dir>/
                                                  facts.baseline.json and print baseline_rows and
                                                  baseline_sha256 (the orchestrator keeps both). The first call
                                                  also copies every backup entry trusted at that moment into
                                                  facts.intake-manifest.json (read-only): the INTAKE manifest,
                                                  the only backups that count as the owner's page from then on.
                                                  Every call prints intake_manifest_rows, intake_manifest_sha256
                                                  and started_at (the run start) for the orchestrator to keep;
                                                  exit 2 on a first call with no .started. Append-only: a later
                                                  call adds only rows whose quote is part of the owner's own
                                                  words and holds EVERY date of the row's value (never a source that pads
                                                  an owner line with more text), and never changes or drops a
                                                  recorded row
  text-audit.py facts-guard FACTS.json [--baseline BASELINE.json] [--expect-rows N --expect-sha SHA]
                      [--expect-manifest-rows N --expect-manifest-sha SHA] [--expect-started ISO]
                                                  G6 and G10 (#111): every baseline row is still in facts.json
                                                  with the same value and still protected, unless the row says
                                                  status changed_with_ok (new value) or a row with its id says
                                                  removed_with_ok, with an ok_quote the owner gave after the
                                                  row's proposed_at (owner_quote.py). Exit 2 with no baseline.
                                                  --expect-rows/--expect-sha: the intake count and sha256; exit 1
                                                  when the baseline shrank or its first N rows changed (#7: rm
                                                  facts.baseline.json, then facts-baseline again);
                                                  --expect-manifest-rows/-sha: exit 1 when the intake manifest
                                                  changed or is gone; --expect-started: exit 1 when RUN/.started
                                                  no longer gives the run start intake recorded (touch -t, or rm
                                                  and touch again)
  text-audit.py lint FILE... [--profile P] [--audience A] [--comms] [--terms-file F] [--facts FACTS.json] [--list-terms]
                                                  internal notes, version talk, job times, fear words,
                                                  unrequested hedges, competitor assumptions, "Top N"
                                                  mismatches, plus the profile's bans.copy_terms,
                                                  brand.vocabulary.never and brand.culture_terms (scoped
                                                  to --audience), and comms.bans with --comms (G5, G15);
                                                  with --facts, every unsourced calendar date is a hit too
  text-audit.py dates --facts FACTS.json [--backup DIR]... FILE...
                                                  calendar dates that are not sourced: agent-estimated dates
                                                  (#84, #110). A facts.json row counts only when it is in the
                                                  intake baseline, or its quote is part of the owner's own
                                                  words (an owner block or answer at or after .started, or the
                                                  original ask) and holds EVERY date of the row's value
                                                  ("Dec 8 to Feb 2" quoting "Launch is Dec 8" never
                                                  counts); never other dates in its claim or source. An
                                                  existing_page row counts only while an INTAKE manifest entry
                                                  (facts.intake-manifest.json), re-checked now, holds the date.
                                                  A row added by hand ("owner said so") never counts. Timestamps
                                                  (a date with a clock time) and ISO date-times are logs, not
                                                  estimates, and pass. A date in an intake-manifest backup of the
                                                  page passes too; any other backup (--backup DIR, or one taken
                                                  after intake) is ignored, whatever its file times say
  text-audit.py screens META.json... (--budget N | --brief brief.md) [--width 390] [--before DIR|META]...
                      [--profile P] [--max N] [--ok-quote Q]
                                                  G5 phone-screen budget: the page height in phone screens
                                                  at --width (default 390), from shoot.mjs *.meta.json
                                                  (screens, or height / viewport_height). The budget is
                                                  --budget N or the brief's "Phone screens: N" line; a brief
                                                  with no such line exits 2 (the budget was never set). The
                                                  budget itself is capped (#98): at most the ceiling (--max, else
                                                  the profile's readability.phone_screens_max, else 8) and at
                                                  most today's count (the --before metas at that width), unless
                                                  the owner OKed a higher one after the run started (--ok-quote,
                                                  or 'owner OK: "<words>"' on the brief's budget line). The OK must
                                                  name the budget ("26 phone screens is fine"). A budget
                                                  over its cap fails (exit 1)
  text-audit.py brief-limits brief.md [--out F]    the limits the brief sets, read by script for the gate (F5):
                                                  "Word budget: N", "Phone screens: N", "Off-palette colors
                                                  allowed: N" (default 0), "Pages checked: N"; JSON out;
                                                  exit 2 when the word budget or phone screens are missing
  text-audit.py noise LOG...                      live-session noise (#65): bare punctuation lines,
                                                  "nothing to add" style replies, more than one wrap-up

FILE may be .html, .md, .txt or a shoot.mjs .outline.json. Exit code 1 when a check fails.
"""
import hashlib
import html
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True   # never leave __pycache__ (with this machine's paths) inside the plugin
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gauntlet_profile  # noqa: E402
import owner_quote  # noqa: E402


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__()
        self.parts, self.headings, self.items, self._skip, self._h = [], [], 0, 0, None

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if re.fullmatch(r"h[1-6]", tag):
            self._h = []
        if tag == "li":
            self.items += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if re.fullmatch(r"h[1-6]", tag) and self._h is not None:
            self.headings.append(" ".join("".join(self._h).split()))
            self._h = None

    def handle_data(self, data):
        if self._skip:
            return
        self.parts.append(data)
        if self._h is not None:
            self._h.append(data)


def read(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    if path.endswith(".outline.json"):
        o = json.loads(raw)
        return o.get("text", ""), [h["text"] if isinstance(h, dict) else str(h) for h in o.get("headings", [])], int(o.get("items", 0))
    if path.endswith((".html", ".htm")):
        p = _Text()
        p.feed(raw)
        return " ".join(p.parts), p.headings, p.items
    heads = [m.group(2).strip() for m in re.finditer(r"^(#{1,6})\s+(.+)$", raw, re.M)]
    items = len(re.findall(r"^\s*(?:[-*+]|\d+\.)\s+", raw, re.M))
    return raw, heads, items


def words(text):
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.,%$/-]*", html.unescape(text)))


def cmd_words(files):
    for f in files:
        print(f"{words(read(f)[0]):>7}  {f}")
    return 0


def cmd_headings(before, after):
    tb, hb, ib = read(before)
    ta, ha, ia = read(after)
    print(f"headings: {len(hb)} -> {len(ha)}   list items: {ib} -> {ia}   words: {words(tb)} -> {words(ta)}")
    if not hb and not ha:
        print("CANNOT VERIFY: no headings found in either file. Compare the .html sources or shoot.mjs "
              "*.outline.json files instead of saved .txt text.")
        return 2
    missing = [h for h in hb if h not in ha]
    for h in missing:
        print(f"MISSING heading: {h}")
    if ia < ib:
        print(f"FEWER list items: {ib} -> {ia}")
    return 1 if missing or ia < ib else 0


MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]


def _date_variants(val):
    """All common spellings of a date value, or [] when it is not a date."""
    v = str(val).strip().lower().replace(",", "")
    y = m = d = None
    if mm := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[t ].*)?", v):
        y, m, d = int(mm[1]), int(mm[2]), int(mm[3])
    elif mm := re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", v):
        m, d, y = int(mm[1]), int(mm[2]), (int(mm[3]) if mm[3] else None)
    else:
        mm = re.fullmatch(r"([a-z]+)\.? (\d{1,2})(?:st|nd|rd|th)?(?: (\d{4}))?", v) or re.fullmatch(r"(\d{1,2}) ([a-z]+)\.?(?: (\d{4}))?", v)
        if mm:
            a, b = mm[1], mm[2]
            name, day = (a, b) if a.isalpha() else (b, a)
            hit = [i for i, n in enumerate(MONTHS) if n.startswith(name[:3])]
            if hit:
                m, d, y = hit[0] + 1, int(day), (int(mm[3]) if mm[3] else None)
    if not m or not d or not (1 <= m <= 12 and 1 <= d <= 31):
        return []
    full, short = MONTHS[m - 1], MONTHS[m - 1][:3]
    out = {f"{full} {d}", f"{short} {d}", f"{short}. {d}", f"{d} {full}", f"{d} {short}", f"{m}/{d}", f"{m:02d}/{d:02d}",
           f"{full} {d}th", f"{short} {d}th"}
    if y:
        out |= {f"{y}-{m:02d}-{d:02d}", f"{m}/{d}/{y}", f"{m:02d}/{d:02d}/{y}"}
    if m == 9:
        out |= {f"sept {d}", f"sept. {d}"}
    return sorted(out)


def _is_protected(row):
    if not isinstance(row, dict):
        return False
    if row.get("set_by") in ("owner", "stakeholder"):
        return True
    return row.get("protected") is not False


def cmd_protected(facts_path, files):
    facts = json.loads(Path(facts_path).read_text(encoding="utf-8"))
    rows = facts if isinstance(facts, list) else facts.get("facts", facts.get("items", []))
    # a baseline row whose facts.json row was deleted (or changed) without the owner's OK is still checked (#111)
    lost = [b for b, _why in guard_problems(facts_path)[0]]
    if lost:
        print(f"note: {len(lost)} protected row(s) from the intake baseline are gone or changed in facts.json without the owner's OK; their baseline values are checked too")
    rows = list(rows) + [dict(b, protected=True) for b in lost]
    text = " ".join(read(f)[0] for f in files)
    norm = lambda s: re.sub(r"\s+", " ", str(s).replace(",", "")).strip().lower()
    hay = norm(text)
    bad = checked = 0
    for r in rows:
        if not _is_protected(r):
            continue
        val = r.get("value") or r.get("claim")
        if not val:
            continue
        checked += 1
        variants = [norm(val)] + _date_variants(val)
        if not any(v and re.search(r"(?<![a-z0-9])" + re.escape(v) + r"(?![a-z0-9])", hay) for v in variants):
            bad += 1
            print(f"MISSING protected fact {r.get('id', '?')}: {val}  ({r.get('claim', '')}; set by {r.get('set_by', 'unknown')})")
    print(f"protected facts: {checked} checked, ok" if not bad else f"protected facts missing: {bad} of {checked}")
    return 1 if bad else 0


MONTH_RE = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
            r"Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
# capitalized month names only ("may 5x" is not a date); a clock time right after the date marks a timestamp
DATE_PATTERNS = [
    re.compile(r"\b(" + MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4}))?"),
    re.compile(r"\b(\d{1,2})\s+(" + MONTH_RE + r")\b\.?(?:,?\s+(\d{4}))?"),
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b(?![T\d:])"),
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b"),
    re.compile(r"(?i)\b(?:on|by|until|before|after|due|from|through|ships?|launch(?:es)?|eta|deadline|starts?|ends?)\s+(\d{1,2})/(\d{1,2})\b(?!/)"),
]
CLOCK_AFTER = re.compile(r"^,?\s*(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?\b|^\s*T?\d{2}:\d{2}", re.I)


def find_dates(text):
    """[(matched text, [variants], start)] for every calendar date in text that is not a timestamp."""
    out = []
    for pat in DATE_PATTERNS:
        for m in pat.finditer(text):
            tail = text[m.end():m.end() + 14]
            if CLOCK_AFTER.match(tail) and re.match(r"^,?\s*(?:at\s+)?\d{1,2}(?::\d{2}|\s*[ap]\.?m)", tail, re.I):
                continue
            raw = m.group(0)
            core = re.sub(r"(?i)^(?:on|by|until|before|after|due|from|through|ships?|launch(?:es)?|eta|deadline|starts?|ends?)\s+", "", raw)
            out.append((raw, _date_variants(core), m.start()))
    return [d for d in out if d[1]]


def _facts_rows(facts_path):
    p = Path(facts_path).expanduser() if facts_path else None
    if not p or not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("facts", data.get("items", []))
    return [r for r in rows if isinstance(r, dict)]


def _row_dates(r, fields=("value", "claim", "source")):
    out = set()
    for field in fields:
        v = str(r.get(field) or "")
        out |= set(_date_variants(v))
        for _raw, variants, _s in find_dates(v):
            out |= set(variants)
    return out


def _in_baseline(r, base):
    """True when facts.json row r is a row intake recorded in the baseline (same id and value, or same value)."""
    val = r.get("value") or r.get("claim")
    for b in base:
        if str(b.get("id")) == str(r.get("id")) and _same_value(b.get("value") or b.get("claim"), val):
            return True
    return False


def _value_dates(r):
    """The date variants of a row's own value (its claim only when the value holds no date). Never its source or
    other fields: a source padded with extra text ("<owner line>. Phase 2 ships Feb 2") must not bring dates in."""
    out = _row_dates(r, ("value",))
    return out or _row_dates(r, ("claim",))


def _date_groups(text):
    """One frozenset of spellings per calendar date in text (the whole text too when it is a bare date)."""
    v = str(text or "")
    groups = {frozenset(vs) for _raw, vs, _s in find_dates(v)}
    whole = _date_variants(v)
    if whole:
        groups.add(frozenset(whole))
    return groups


def _date_name(group):
    """A readable spelling of one date ("feb 2") from its set of spellings."""
    return min(group, key=lambda x: (not re.fullmatch(r"[a-z]{3} \d+", x), len(x)))


def _value_date_groups(r):
    """The calendar dates of a row's own value (its claim only when the value holds none), one set of spellings each."""
    return _date_groups(r.get("value")) or _date_groups(r.get("claim"))


def _owner_backed(r, run, dates=None):
    """(ok, why): the row quotes the owner's own words (the original ask, an owner block or an owner answer given
    at or after the run start, not in the future) and the quoted words hold EVERY date of the row's value.

    The quote must be a substring of the owner's words (quote in owner text), never the reverse: a source that
    contains a whole owner line plus the agent's own text ("Redo the page. Launch is Dec 8. Phase 2 ships Feb 2")
    is not a quote (F14/F21, #110). Every date in the row's value must appear in the quoted words: a value that adds
    a date to the owner's ("Dec 8 to Feb 2" quoting "Launch is Dec 8") does not count at all, so the extra date can
    never ride in on the owner's one."""
    groups = _value_date_groups(r)
    if not groups:
        return False, "its value holds no calendar date"
    words = owner_quote.owner_words(run)
    texts = [(label, owner_quote.norm(text)) for label, text, _at, _kind in words]
    ask = [owner_quote.norm(t) for _l, t, _a, kind in words if kind == "ask"]
    if ask:
        texts.append(("the original ask", owner_quote.norm(" ".join(ask))))
    tried = []
    for k in ("quote", "ok_quote", "source"):
        c = str(r.get(k) or "")
        q = owner_quote.norm(c)
        if len(q.split()) < 2:
            continue
        held = {v for g in _date_groups(c) for v in g}
        missing = [g for g in groups if not g & held]
        if missing:
            names = ", ".join(sorted(_date_name(g) for g in missing))
            tried.append(f"its {k} does not hold every date of the value {r.get('value')!r} (missing: {names})")
            continue
        hit = next((label for label, t in texts if t and q in t), None)
        if hit:
            return True, f"its {k} quotes the owner's words in {hit}, which hold {r.get('value')!r}"
        tried.append(f"its {k} is not part of any owner line (a quote must be the owner's words, not a line padded with more text)")
    return False, ("its quote/source is not the owner's own words holding every date of its value (an ask.md owner block or answer at or "
                   "after the run start, or the original ask)" + (f": {'; '.join(tried)}" if tried else ""))


def _existing_page_ok(r, facts_path):
    """(ok, why) for a set_by existing_page row: an entry of the INTAKE manifest (facts.intake-manifest.json, written
    once by the first facts-baseline call), re-checked now, holds its date. Backups taken later never count: their
    trust rests on file times and git refs the run itself can set (touch -t, rm + touch .started, --base HEAD)."""
    dates = _value_dates(r)
    if not dates:
        return False, "its value holds no calendar date"
    for f, _why in intake_backups(facts_path, quiet=True):
        if dates & {v for _raw, vs, _s in find_dates(" ".join(read(str(f))[0].split())) for v in vs}:
            return True, f"in intake backup {f}"
    return False, "no backup in the intake manifest (re-checked now) holds this date"


def allowed_dates(facts_path, quiet=False):
    """Variants of every date the run may show as sourced. A facts.json row counts only when:
      - it is an existing_page row and an intake-manifest backup, re-checked now, holds its date; or
      - it is in the intake baseline (facts.baseline.json, written by facts-baseline at intake); or
      - it was added later, its quote is part of the owner's own words and holds every date of the row's value (_owner_backed).
    A row an agent added by hand after intake ("owner said so") never counts."""
    rows = _facts_rows(facts_path)
    if rows is None:
        print(f"note: facts file {facts_path} not found: every calendar date counts as unsourced")
        return set()
    run = _run_dir(facts_path)
    bp = _baseline_path(facts_path)
    base = _baseline_rows(bp) if bp.exists() else []
    if not bp.exists() and not quiet:
        print(f"note: no intake baseline at {bp}: only rows that quote the owner's own words count")
    ok = set()
    for b in base:
        if b.get("set_by") != "existing_page":
            ok |= _value_dates(b)
    for r in rows:
        dates = _value_dates(r)
        if not dates:
            continue
        if r.get("set_by") == "existing_page":
            good, why = _existing_page_ok(r, facts_path)
        elif _in_baseline(r, base):
            good, why = True, "in the intake baseline"
        else:
            good, why = _owner_backed(r, run)
        if good:
            ok |= dates
        elif not quiet and not (dates <= ok):
            print(f"note: facts.json row {r.get('id', '?')} ({r.get('value')!r}, set_by {r.get('set_by') or '?'}) does not count: {why}")
    return ok


BACKUP_TEXT = (".html", ".htm", ".md", ".txt", ".outline.json")


def backup_dirs(facts_path, extra=()):
    """The backups of the deliverable taken before this run changed it: <facts dir>/backup,
    <facts dir>/feedback/*/backup and any explicit --backup dirs."""
    out = [Path(d).expanduser() for d in extra]
    if facts_path:
        run = Path(facts_path).expanduser().resolve().parent
        out += [run / "backup", *sorted(run.glob("feedback/*/backup"))]
    seen, res = set(), []
    for d in out:
        if d.is_dir() and d.resolve() not in seen:
            seen.add(d.resolve())
            res.append(d)
    return res


def started_at(run):
    """The run start (the earliest of RUN/.started's mtime and birth time), or None when the marker does not exist."""
    t = owner_quote.started_at(run) if run else None
    return t.timestamp() if t else None


def _iso(ts):
    import datetime as _dt
    return _dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="microseconds") if ts else None


def _git(args, cwd):
    import subprocess
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def _git_base(path, ref):
    """(content bytes, repo root, path in repo) of a file at git ref, or (None, root, rel) when it is not there."""
    src = Path(path).expanduser().resolve()
    root = _git(["rev-parse", "--show-toplevel"], src.parent)
    if not root:
        return None, None, None
    root = root.decode().strip()
    rel = str(src.relative_to(Path(root).resolve()))
    return _git(["show", f"{ref}:{rel}"], root), root, rel


def entry_trusted(entry, backup_file, started, check_time=True):
    """(trusted, why) for one manifest entry, re-checked now rather than taken from the manifest's own word.
    check_time=False (intake-manifest entries): the sha256 recorded at intake already pins the content, so the
    backup's file time is not re-checked (a later touch or copy must not void a backup intake trusted)."""
    if not backup_file.exists():
        return False, "backup file is missing"
    data = backup_file.read_bytes()
    if hashlib.sha256(data).hexdigest() != entry.get("sha256"):
        return False, "backup file changed after the snapshot (sha256 differs)"
    origin = str(entry.get("origin") or "worktree")
    if origin.startswith("git:"):
        if not entry.get("repo") or not entry.get("rel"):
            return False, "git backup without repo and path"
        # the commit the ref named at snapshot time, so a ref that moves later (a branch, HEAD) does not void it
        ref = str(entry.get("commit") or origin[4:])
        base = _git(["show", f"{ref}:{entry['rel']}"], entry["repo"])
        if base is None or hashlib.sha256(base).hexdigest() != entry.get("sha256"):
            return False, f"does not match {ref}:{entry['rel']} any more"
        return True, f"taken from {origin[4:]}" + (f" ({ref[:12]})" if entry.get("commit") else "")
    if not check_time:
        return True, "in the intake manifest, content unchanged (sha256)"
    if started is None:
        return False, "the run has no .started marker, so nothing shows the backup predates the run"
    mt = backup_file.stat().st_mtime   # snapshot copies with copy2, so this is the source's mtime when it was backed up
    if mt > started:
        return False, f"the page was last changed at {_iso(mt)}, after the run started at {_iso(started)}"
    return True, "unchanged since before the run started"


def trusted_backups(dirs, run, quiet=False):
    """[(backup file, why)] for backed-up deliverables that show the page as it was before this run."""
    started = started_at(run)
    out = []
    say = (lambda *_a: None) if quiet else print
    for d in dirs:
        man = d / "manifest.json"
        if not man.exists():
            say(f"note: {d} has no manifest.json; its dates are not trusted as the owner's")
            continue
        try:
            entries = json.loads(man.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            say(f"note: {man} does not parse; its dates are not trusted")
            continue
        for e in entries if isinstance(entries, list) else entries.get("files", []):
            b = Path(str(e.get("backup", "")))
            b = b if b.is_absolute() else d / b.name
            if not b.name.lower().endswith(BACKUP_TEXT):
                continue
            ok, why = entry_trusted(e, b, started)
            if ok:
                out.append((b, why))
            else:
                say(f"note: backup {b.name} is not trusted as the owner's page ({why}); its dates count as unsourced")
    return out


INTAKE_MANIFEST = "facts.intake-manifest.json"


def _intake_manifest_path(facts_path):
    return Path(facts_path).expanduser().resolve().parent / INTAKE_MANIFEST


def _intake_entries(facts_path):
    """The intake manifest's entries, or None when there is none (or it does not parse)."""
    p = _intake_manifest_path(facts_path) if facts_path else None
    if not p or not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return [e for e in (data if isinstance(data, list) else data.get("entries", [])) if isinstance(e, dict)]


def _record_intake_manifest(facts_path, run):
    """At the first facts-baseline call (intake, before any agent changed a page): copy every backup entry that is
    trusted right now into facts.intake-manifest.json (read-only). Later, only these entries count as the owner's page."""
    import os
    started = started_at(run)
    entries = []
    for d in backup_dirs(facts_path):
        man = d / "manifest.json"
        try:
            rows = json.loads(man.read_text(encoding="utf-8")) if man.exists() else []
        except json.JSONDecodeError:
            rows = []
        for e in rows if isinstance(rows, list) else rows.get("files", []):
            if not isinstance(e, dict):
                continue
            b = Path(str(e.get("backup", "")))
            b = (b if b.is_absolute() else d / b.name).resolve()
            ok, _why = entry_trusted(e, b, started)
            if ok:
                entries.append({k: e.get(k) for k in ("source", "sha256", "origin", "commit", "repo", "rel", "taken_at") if e.get(k) is not None} | {"backup": str(b)})
    p = _intake_manifest_path(facts_path)
    p.write_text(json.dumps(entries, indent=2))
    os.chmod(p, 0o444)
    return entries


def intake_backups(facts_path, quiet=False):
    """[(backup file, why)] for intake-manifest entries that still re-check as trusted now: the backup's sha256 (and,
    for a git backup, the commit). The file time is not re-checked: the sha256 recorded at intake pins the content."""
    entries = _intake_entries(facts_path)
    say = (lambda *_a: None) if quiet else print
    if entries is None:
        say(f"note: no intake manifest ({_intake_manifest_path(facts_path) if facts_path else INTAKE_MANIFEST}): no backup counts as the owner's page")
        return []
    out = []
    for e in entries:
        b = Path(str(e.get("backup", "")))
        if not b.name.lower().endswith(BACKUP_TEXT):
            continue
        ok, why = entry_trusted(e, b, None, check_time=False)
        if ok:
            out.append((b, why))
        else:
            say(f"note: intake backup {b.name} no longer re-checks ({why}); its dates count as unsourced")
    return out


def _dates_in(files_why):
    found = {}
    for f, _why in files_why:
        flat = " ".join(read(str(f))[0].split())
        for raw, variants, _s in find_dates(flat):
            found.setdefault(frozenset(variants), (raw, str(f)))
    return found


def backup_dates(dirs, run=None):
    """{frozenset(variants): (raw, file)} for every calendar date in TRUSTED backups of the deliverables."""
    found = {}
    for f, _why in trusted_backups(dirs, run):
        flat = " ".join(read(str(f))[0].split())
        for raw, variants, _s in find_dates(flat):
            found.setdefault(frozenset(variants), (raw, str(f)))
    return found


def _run_dir(facts_path):
    return Path(facts_path).expanduser().resolve().parent if facts_path else None


def date_hits(files, facts_path, backups=()):
    ok = allowed_dates(facts_path)
    if backups:
        print("note: --backup dirs are not used to pass dates; only the intake manifest's backups count as the owner's page")
    kept = _dates_in(intake_backups(facts_path)) if facts_path else {}
    for vs in kept:
        ok |= set(vs)
    if kept:
        print(f"note: {len(kept)} date(s) in an intake backup of the page count as the owner's ({', '.join(sorted({r for r, _ in kept.values()})[:8])})")
    hits = []
    for f in files:
        flat = " ".join(read(f)[0].split())
        for raw, variants, start in find_dates(flat):
            if not set(variants) & ok:
                hits.append((f, raw, flat[max(0, start - 50):start + len(raw) + 30]))
    return hits


def cmd_dates(files, facts_path, backups=()):
    hits = date_hits(files, facts_path, backups)
    for f, raw, ctx in hits:
        print(f"{f}: unsourced date '{raw}' (agent-estimated? replace it with the phase and its done_when. If the owner set it, "
              f"report it as a finding quoting the owner's words; never add a date to facts.json yourself): …{ctx}…")
    print("dates: 0 unsourced" if not hits else f"dates: {len(hits)} unsourced date(s)")
    return 1 if hits else 0


BUDGET_LINE = re.compile(r"(?im)^[\s>*_-]*(?:phone[- ]screens?|screens? at 390|phone[- ]screen budget)\b[^:=\n]*[:=]\s*\**\s*(\d+)(?P<rest>[^\n]*)")
OWNER_OK = re.compile(r"(?i)owner(?:'s)?\s+ok\s*[:=]?\s*[\"“](?P<q>[^\"”]+)[\"”]")
DEFAULT_SCREENS_MAX = 8


def _metas(paths, width):
    out = []
    for p in paths:
        q = Path(p).expanduser()
        for f in (sorted(q.glob("*.meta.json")) if q.is_dir() else [q]):
            if not f.exists():
                continue
            m = json.loads(f.read_text(encoding="utf-8"))
            if int(m.get("width", 0)) != int(width):
                continue
            vh = m.get("viewport_height") or (844 if int(width) <= 430 else 900)
            out.append((int(m.get("screens") or -(-int(m.get("height", 0)) // int(vh))), m.get("url", str(f))))
    return out


def cmd_screens(metas, budget=None, brief=None, width=390, before=(), profile=None, cap=None, ok_quote=None):
    if budget is None and brief:
        m = BUDGET_LINE.search(Path(brief).expanduser().read_text(encoding="utf-8", errors="replace"))
        if not m:
            print(f"CANNOT VERIFY: {brief} has no phone-screen budget line (write \"Phone screens: N\" in the brief)")
            return 2
        budget = int(m.group(1))
        q = OWNER_OK.search(m.group("rest") or "")
        ok_quote = ok_quote or (q.group("q") if q else None)
    if budget is None:
        print("CANNOT VERIFY: pass --budget N or --brief brief.md")
        return 2
    # the budget is capped: the profile ceiling (or the plugin default) and today's count (#98: a 26-screen page
    # passed because the brief said "Phone screens: 26")
    data = gauntlet_profile.load(profile) if profile else {}
    ceiling = cap if cap is not None else gauntlet_profile.get(data, "readability.phone_screens_max")
    ceiling = int(ceiling) if ceiling not in (None, "") else DEFAULT_SCREENS_MAX
    today_pages = _metas(before, width)
    today = max((n for n, _u in today_pages), default=None)
    allowed = min(ceiling, today) if today is not None else ceiling
    bad = 0
    if today is None:
        print(f"note: no --before captures at {width}px, so today's count is unknown; the ceiling ({ceiling}) caps the budget")
    if budget > allowed:
        run = Path(brief).expanduser().resolve().parent if brief else None
        st = started_at(run)
        # the OK must name the budget it approves ("26 phone screens is fine"), not any owner line after the start
        names_budget = re.compile(rf"(?<!\d){budget}(?!\d)[^.\n]{{0,30}}screen|screens?\b[^.\n]{{0,30}}(?<!\d){budget}(?!\d)", re.I)
        good, why = (owner_quote.check(ok_quote, run, after=_iso(st), refs=[names_budget]) if (ok_quote and run and st) else
                     (False, "no owner OK quoted (add owner OK: \"<their words>\" to the budget line, or --ok-quote)" if not ok_quote else "no run folder with a .started marker to date the OK against"))
        if good:
            print(f"budget {budget} is over its cap of {allowed} (ceiling {ceiling}{f', today {today}' if today is not None else ''}), with the owner's OK ({why})")
        else:
            bad += 1
            print(f"OVER BUDGET CAP: the brief's budget of {budget} phone screen(s) is more than {allowed} "
                  f"(ceiling {ceiling}{f', today {today}' if today is not None else ''}) and has no valid owner OK: {why}")
    checked = 0
    for n, url in _metas(metas, width):
        checked += 1
        over = n > budget
        bad += over
        print(f"{'OVER' if over else 'ok  '} {n} screen(s) at {width}px (budget {budget}): {url}")
    if not checked:
        print(f"CANNOT VERIFY: no meta.json at width {width} (shoot the final pages with shoot.mjs --widths 1440,{width})")
        return 2
    print(f"phone screens: {checked} page(s), {bad} problem(s) (budget {budget}, cap {allowed})")
    return 1 if bad else 0


def cmd_kept_dates(files, facts_path=None, backups=()):
    dirs = backup_dirs(facts_path, backups)
    if not dirs:
        print("CANNOT VERIFY: no backup dir (pass --backup DIR, or --facts <run>/facts.json with <run>/backup/)")
        return 2
    run = _run_dir(facts_path)
    if not trusted_backups(dirs, run):
        print("CANNOT VERIFY: no trusted backup (take it with snapshot --base <base branch>, or before the page changes)")
        return 2
    kept = backup_dates(dirs, run)
    for vs, v in _dates_in(intake_backups(facts_path, quiet=True) if facts_path else []).items():
        kept.setdefault(vs, v)
    hay = set()
    for f in files:
        for _raw, variants, _s in find_dates(" ".join(read(f)[0].split())):
            hay |= set(variants)
    rows = _facts_rows(facts_path) or []
    missing = 0
    for vs, (raw, src) in sorted(kept.items(), key=lambda kv: kv[1]):
        if set(vs) & hay:
            continue
        ok_row = next((r for r in rows if r.get("status") == "changed_with_ok" and set(vs) & set(
            _date_variants(r.get("value")) + [v for _x, vv, _y in find_dates(str(r.get("value") or "")) for v in vv])), None)
        if ok_row and run:
            good, why = owner_quote.check(ok_row.get("ok_quote"), run, after=ok_row.get("proposed_at"), card=ok_row.get("card"), item=ok_row.get("id"))
            if good:
                print(f"changed with the owner's OK: '{raw}' ({why})")
                continue
            print(f"MISSING date '{raw}' from {src}: its change has no matching owner OK ({why})")
        else:
            print(f"MISSING date '{raw}' from {src}: it was in the page before this run and is gone (owner-set dates stay)")
        missing += 1
    print(f"kept dates: {len(kept)} in the trusted backup, all present" if not missing else f"kept dates: {missing} of {len(kept)} missing")
    return 1 if missing else 0


BRIEF_LIMITS = {
    # measure: (line pattern in brief.md, default when the line is missing; None = the brief must set it; "optional")
    "words_total": (r"(?:total\s+)?word[- ]budget(?:\s*\(total\))?|words? total|total words", None),
    "phone_screens": (r"phone[- ]screens?|phone[- ]screen budget|screens? at 390", None),
    "off_palette": (r"(?:allowed\s+)?off[- ]palette(?:\s+colou?rs?)?(?:\s+allowed)?", 0),
    "pages_checked": (r"pages?(?:\s+to)?\s+check(?:ed)?", "optional"),
}


def cmd_brief_limits(brief, out=None):
    """The limits brief.md sets, read by a script (F5: a lens reported its own limit, words_total 2400/2400).
    Lines look like "Word budget: 900", "Phone screens: 6", "Off-palette colors allowed: 1". Prints JSON
    {limits: {name: number}, missing: [names the brief never set]} and exits 2 when a required one is missing."""
    p = Path(brief).expanduser()
    if not p.exists():
        print(json.dumps({"limits": {}, "missing": list(BRIEF_LIMITS), "error": f"{brief} does not exist"}))
        return 2
    text = p.read_text(encoding="utf-8", errors="replace")
    limits, missing = {}, []
    for name, (pat, default) in BRIEF_LIMITS.items():
        m = re.search(r"(?im)^[\s>*_-]*(?:" + pat + r")\b[^:=\n]*[:=]\s*\**\s*(\d[\d,]*)", text)
        if m:
            limits[name] = int(m.group(1).replace(",", ""))
        elif default == "optional":
            continue
        elif default is not None:
            limits[name] = default
        else:
            missing.append(name)
    rep = {"limits": limits, "missing": missing, "brief": str(p)}
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep))
    return 2 if missing else 0


NOISE_BARE = re.compile(r"^\W{1,6}$")
NOISE_EMPTY_REPLY = re.compile(r"(?i)^\W*(?:nothing (?:new |more )?to add|no (?:new )?(?:updates?|changes?|input)|nothing new|n/?a|no comment|same as (?:before|above)|still listening)\W*$")
NOISE_WRAP = re.compile(r"(?i)^\W*(?:wrap[- ]?up|summary|recap|final summary|in summary)\b")


def cmd_noise(files):
    bad = 0
    for f in files:
        lines = [l.rstrip() for l in Path(f).read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        bare = [l for l in lines if NOISE_BARE.match(l.strip())]
        empty = [l for l in lines if NOISE_EMPTY_REPLY.match(l.strip())]
        wraps = [l for l in lines if NOISE_WRAP.match(l.strip())]
        extra_wraps = max(0, len(wraps) - 1)
        n = len(bare) + len(empty) + extra_wraps
        bad += n
        print(f"{f}: {len(lines)} lines; bare punctuation {len(bare)}, empty replies {len(empty)}, wrap-ups {len(wraps)} (1 allowed)")
        for l in (bare + empty)[:10]:
            print(f"  noise: {l[:80]!r}")
    print("noise: 0" if not bad else f"noise: {bad} line(s)")
    return 1 if bad else 0


def _add_backup_dates_to_facts(facts_path, files, manifest):
    """Every calendar date in a trusted pre-run backup becomes a protected facts.json row. The row names its
    manifest: dates, kept-dates and lint count it only while that backup still re-checks as trusted."""
    p = Path(facts_path).expanduser()
    data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    rows = data if isinstance(data, list) else data.setdefault("facts", data.get("items", []))
    have = allowed_dates(str(p), quiet=True) if p.exists() else set()
    n = 0
    for f, label in files:
        flat = " ".join(read(str(f))[0].split())
        for raw, variants, start in find_dates(flat):
            if set(variants) & have:
                continue
            have |= set(variants)
            n += 1
            rows.append({"id": f"existing-date-{len(rows) + 1}", "claim": "date already in the page before this run: …" + flat[max(0, start - 60):start + len(raw) + 20] + "…",
                         "value": raw, "source": f"backup of {label}", "set_by": "existing_page", "protected": True,
                         "backup_manifest": str(Path(manifest).resolve())})
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2))
    print(f"facts: {n} date(s) from the pre-run page added to {p} as protected")


def _find_run(out, facts=None, run=None):
    if run:
        return Path(run).expanduser().resolve()
    if facts:
        return Path(facts).expanduser().resolve().parent
    for d in [Path(out).expanduser().resolve(), *Path(out).expanduser().resolve().parents]:
        if (d / ".started").exists() or (d / "ask.md").exists():
            return d
    return None


def cmd_snapshot(files, out, facts=None, base=None, run=None):
    import datetime as _dt
    # the run that judges these dates is the folder holding facts.json; another --run (one with no .started) would
    # make a mid-run snapshot look pre-run (blocker: --run other)
    if facts and run and Path(run).expanduser().resolve() != Path(facts).expanduser().resolve().parent:
        print(f"REFUSED: --run {run} is not the folder that holds {facts} ({Path(facts).expanduser().resolve().parent}); "
              f"a backup is judged against the run of its facts.json")
        return 1
    run_dir = _find_run(out, facts, run)
    started = started_at(run_dir)
    # blocker (F33): once intake has baselined facts.json, no backup becomes an owner fact. A worktree backup's trust
    # rests on file times the run can set (touch -t on the page, rm + touch .started) and a git one on refs it can
    # move (commit, then --base HEAD); only the intake manifest counts. A backup without --facts is still fine.
    if facts and _baseline_path(facts).exists():
        print(f"REFUSED: {_baseline_path(facts)} exists, so intake is over and snapshot --facts can no longer add owner dates "
              f"(only backups recorded in {_intake_manifest_path(facts)} at intake count). Back up without --facts; a date "
              f"on the page that intake did not record is reported as a finding, never added to facts.json")
        return 1
    if not base and started is None and run_dir is not None:
        past = [n for n in ("facts.baseline.json", "skills.json", "review") if (run_dir / n).exists()]
        if past:
            print(f"REFUSED: {run_dir}/.started is missing but the run is past intake ({', '.join(past)} exist), so nothing "
                  f"shows this page is from before the run. Take the backup from the base branch (--base <ref>)")
            return 1
    dest = Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    manifest, trusted, refused = [], [], []
    for i, f in enumerate(files):
        src = Path(f)
        target = dest / src.name
        n = 0
        while target.exists():
            n += 1
            target = dest / f"{n}-{src.name}"
        entry = {"source": str(src.resolve()), "backup": str(target), "taken_at": now, "started_at": _iso(started)}
        if base:
            content, root, rel = _git_base(src, base)
            if root is None:
                print(f"MISSING: {f} is not in a git work tree, so it cannot be taken from {base}")
                return 1
            if content is None:
                print(f"new at {base}: {f} (not in the base branch; nothing from before the run to keep)")
                continue
            target.write_bytes(content)
            commit = (_git(["rev-parse", "--verify", f"{base}^{{commit}}"], root) or b"").decode().strip() or None
            entry.update({"origin": f"git:{base}", "commit": commit, "repo": root, "rel": rel, "sha256": hashlib.sha256(content).hexdigest()})
        else:
            if not src.exists():
                print(f"MISSING source: {f}")
                return 1
            shutil.copy2(src, target)
            entry.update({"origin": "worktree", "src_mtime": _iso(src.stat().st_mtime), "sha256": hashlib.sha256(src.read_bytes()).hexdigest()})
        ok, why = entry_trusted(entry, target, started) if (base or started is not None) else (run_dir is not None, "taken before the run started" if run_dir else "no run folder known (pass --facts or --run)")
        entry.update({"trusted": ok, "why": why})
        if target.name.lower().endswith(BACKUP_TEXT):
            text, heads, items = read(str(target))
            if not target.name.endswith(".outline.json"):
                outline = Path(str(target) + ".outline.json")
                outline.write_text(json.dumps({"source": str(src), "headings": heads, "items": items, "words": words(text), "text": text}, indent=2))
                entry["outline"] = str(outline)
            entry.update({"headings": len(heads), "items": items, "words": words(text)})
            (trusted if ok else refused).append((target, str(src), why))
        manifest.append(entry)
        print(f"backed up {src} -> {target} ({'trusted: ' if ok else 'NOT trusted: '}{why})")
    prev = []
    if (dest / "manifest.json").exists():
        try:
            prev = json.loads((dest / "manifest.json").read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prev = []
    keep = [e for e in (prev if isinstance(prev, list) else []) if isinstance(e, dict) and e.get("backup") not in {m["backup"] for m in manifest}]
    (dest / "manifest.json").write_text(json.dumps(keep + manifest, indent=2))   # append: an earlier backup's entry stays
    if facts:
        if trusted:
            _add_backup_dates_to_facts(facts, [(t, label) for t, label, _w in trusted], dest / "manifest.json")
        for t, label, why in refused:
            print(f"REFUSED: dates in {label} were not added to facts.json ({why}). A date the run wrote is never an owner fact; "
                  f"take the backup from the base branch (--base <ref>) or before the page changes")
        if refused:
            return 1
    return 0


# ---- facts baseline (#111: an owner date deleted together with its facts.json row; F14/F21: a date row added by hand) ----
def _baseline_path(facts_path, baseline=None):
    return Path(baseline).expanduser() if baseline else Path(facts_path).expanduser().resolve().parent / "facts.baseline.json"


def _baseline_rows(bp):
    data = json.loads(Path(bp).read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("rows", [])
    return [r for r in rows if isinstance(r, dict)]


def _rows_sha(rows):
    """sha256 of the rows as canonical JSON: the fingerprint the orchestrator keeps from intake."""
    return hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _same_value(a, b):
    na = re.sub(r"\s+", " ", str(a or "").replace(",", "")).strip().lower()
    nb = re.sub(r"\s+", " ", str(b or "").replace(",", "")).strip().lower()
    if na == nb:
        return True
    va, vb = set(_date_variants(a)), set(_date_variants(b))
    return bool(va and vb and va & vb)


def cmd_facts_baseline(facts_path, baseline=None):
    """At intake: record every facts.json row in facts.baseline.json (protected ones are guarded by facts-guard; all
    of them count as sourced dates). The first call records them all. Later calls are append-only and add only rows
    that quote the owner's own words holding every date of their value (an owner block or answer at or after the run start, or the
    original ask), so a row an agent added by hand never joins the baseline. Prints the row count and sha256 that the
    orchestrator keeps (INTAKE baseline_rows, baseline_sha256)."""
    import datetime as _dt
    import os
    rows = _facts_rows(facts_path)
    if rows is None:
        print(f"CANNOT BASELINE: {facts_path} does not exist (write facts.json at intake first; [] when there are none)")
        return 2
    bp = _baseline_path(facts_path, baseline)
    first = not bp.exists()
    old = [] if first else _baseline_rows(bp)
    run = _run_dir(facts_path)
    if first and started_at(run) is None:
        print(f"CANNOT BASELINE: {run}/.started is missing (create it before intake; the orchestrator keeps its time)")
        return 2
    have = {str(b.get("id")) for b in old}
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    added = refused = 0
    for r in rows:
        val = r.get("value") or r.get("claim")
        if not val:
            continue
        rid = str(r.get("id") or f"row-{hashlib.sha256(str(val).encode()).hexdigest()[:10]}")
        if rid in have:
            b = next(x for x in old if str(x.get("id")) == rid)
            if not _same_value(b.get("value") or b.get("claim"), val):
                print(f"note: facts.json row {rid} now says {r.get('value')!r}; the baseline keeps {b.get('value')!r} (facts-guard checks the change)")
            continue
        if not first and r.get("set_by") != "existing_page":
            dates = _value_dates(r)
            good, why = _owner_backed(r, run) if dates else (False, "")
            if dates and not good:
                refused += 1
                print(f"NOT ADDED: row {rid} ({val!r}) came after intake and {why}")
                continue
        if not first and r.get("set_by") == "existing_page":
            good, why = _existing_page_ok(r, facts_path)
            if not good:
                refused += 1
                print(f"NOT ADDED: row {rid} ({val!r}): {why}")
                continue
        old.append({"id": rid, "value": r.get("value"), "claim": r.get("claim"), "set_by": r.get("set_by"), "source": r.get("source"),
                    "quote": r.get("quote"), "protected": _is_protected(r), "backup_manifest": r.get("backup_manifest"), "baselined_at": now})
        have.add(rid)
        added += 1
    if bp.exists():
        os.chmod(bp, 0o644)
    bp.write_text(json.dumps(old, indent=2))
    os.chmod(bp, 0o444)
    if first:
        ents = _record_intake_manifest(facts_path, run)
        print(f"intake manifest: {len(ents)} trusted backup entr{'y' if len(ents) == 1 else 'ies'} recorded in {_intake_manifest_path(facts_path)} "
              f"(read-only; only these count as the owner's page from now on)")
    print(f"facts baseline: {added} row(s) added, {refused} refused, {len(old)} in {bp} (append-only, read-only)")
    print(f"baseline_rows: {len(old)}")
    print(f"baseline_sha256: {_rows_sha(old)}")
    _print_anchors(facts_path, run)
    return 1 if refused else 0


def _print_anchors(facts_path, run):
    """The intake manifest's row count and sha256, and the run start, as the orchestrator keeps them (INTAKE)."""
    ents = _intake_entries(facts_path)
    print(f"intake_manifest_rows: {len(ents) if ents is not None else 'none'}")
    print(f"intake_manifest_sha256: {_rows_sha(ents) if ents is not None else 'none'}")
    st = started_at(run)
    print(f"started_at: {_iso(st) if st is not None else 'none'}")
    return ents, st


def guard_problems(facts_path, baseline=None):
    """([(baseline row, why)], baseline rows checked) for protected rows deleted or changed without the owner's OK."""
    bp = _baseline_path(facts_path, baseline)
    if not bp.exists():
        return [], None
    base = [b for b in _baseline_rows(bp) if b.get("protected", True) is not False or b.get("set_by") in ("owner", "stakeholder")]
    rows = _facts_rows(facts_path) or []
    run = _run_dir(facts_path)
    bad = []
    for b in base:
        rid, bval = str(b.get("id")), b.get("value") or b.get("claim")
        cur = [r for r in rows if str(r.get("id")) == rid] or [r for r in rows if _same_value(r.get("value") or r.get("claim"), bval)]
        live = [r for r in cur if r.get("status") != "removed_with_ok"]
        same = [r for r in live if _same_value(r.get("value") or r.get("claim"), bval)]
        if same and all(_is_protected(r) for r in same):
            continue
        okrow = next((r for r in cur if r.get("status") in ("changed_with_ok", "removed_with_ok")), None)
        if okrow:
            good, why = owner_quote.check(okrow.get("ok_quote"), run, after=okrow.get("proposed_at"), card=okrow.get("card"), item=okrow.get("id"))
            if good:
                continue
            bad.append((b, f"{okrow.get('status')} without a valid owner OK ({why})"))
        elif same:
            bad.append((b, "it is no longer marked protected"))
        elif live:
            bad.append((b, f"its value changed to {(live[0].get('value') or live[0].get('claim'))!r} with no changed_with_ok row"))
        else:
            bad.append((b, "the row was deleted (keep it, or mark it removed_with_ok with the owner's quoted OK)"))
    return bad, len(base)


def cmd_facts_guard(facts_path, baseline=None, expect_rows=None, expect_sha=None, expect_mrows=None, expect_msha=None, expect_started=None):
    if _facts_rows(facts_path) is None:
        print(f"MISSING: {facts_path} does not exist")
        return 1
    bp = _baseline_path(facts_path, baseline)
    bad, n = guard_problems(facts_path, baseline)
    if n is None:
        print(f"CANNOT VERIFY: no protected-facts baseline at {bp} (intake runs facts-baseline)")
        return 2
    tamper = []
    allrows = _baseline_rows(bp)
    print(f"baseline_rows: {len(allrows)}")
    if expect_rows is not None:
        k = int(expect_rows)
        prefix = _rows_sha(allrows[:k]) if len(allrows) >= k else None
        print(f"baseline_prefix_sha256: {prefix or 'none (baseline shrank)'}")
        if len(allrows) < k:
            tamper.append(f"the baseline has {len(allrows)} row(s), fewer than the {k} intake recorded (it was removed or rewritten)")
        elif expect_sha and prefix != expect_sha:
            tamper.append(f"the first {k} baseline row(s) no longer match the intake fingerprint {expect_sha[:12]}… (got {prefix[:12]}…): the baseline was rewritten")
    ents, st = _print_anchors(facts_path, _run_dir(facts_path))
    if expect_mrows is not None or expect_msha is not None:
        if ents is None:
            tamper.append(f"the intake manifest {_intake_manifest_path(facts_path)} is gone")
        else:
            if expect_mrows is not None and len(ents) != int(expect_mrows):
                tamper.append(f"the intake manifest has {len(ents)} entr(ies), not the {expect_mrows} intake recorded")
            if expect_msha and _rows_sha(ents) != expect_msha:
                tamper.append(f"the intake manifest no longer matches its intake fingerprint {expect_msha[:12]}… (got {_rows_sha(ents)[:12]}…)")
    if expect_started is not None:
        want = owner_quote.parse_time(expect_started)
        if st is None:
            tamper.append(f"{_run_dir(facts_path)}/.started is gone (intake recorded {expect_started})")
        elif want is None or abs(st - want.timestamp()) > 0.001:
            tamper.append(f"{_run_dir(facts_path)}/.started now says {_iso(st)}, not the {expect_started} intake recorded (it was touched, or removed and made again)")
    for t in tamper:
        print(f"TAMPERED baseline: {t}")
    for b, why in bad:
        print(f"LOST protected fact {b.get('id')}: {b.get('value') or b.get('claim')!r} (set by {b.get('set_by') or 'unknown'}): {why}")
    if not bad and not tamper:
        print(f"facts guard: {n} protected baseline row(s), all kept")
    else:
        print(f"facts guard: {len(bad)} of {n} protected row(s) lost or changed without the owner's OK{', baseline tampered' if tamper else ''}")
    return 1 if (bad or tamper) else 0


CORE_PATTERNS = {
    "internal note": r"\b(?:TODO|FIXME|internal note|note to self|draft v\d|status:|owner:|updated \d|last updated|per (?:the )?ledger|as discussed)\b",
    "version talk": r"\b(?:v\d+(?:\.\d+)?|version \d+|previous version|unchanged from|was:|now:)\b",
    "internal job time": r"\b(?:cron|runs at|nightly job|at \d{1,2}(?::\d{2})?\s?(?:am|pm)\s?(?:UTC|CT|CST|CDT|ET|PT)?)\b",
    "fear word": r"\b(?:leaked password|hackers?|attackers?|breach(?:ed)?|stolen|compromised)\b",
    "unrequested hedge": r"\b(?:legal (?:needs to|must) approve|consult (?:a|your) lawyer|not legal advice|subject to approval|we cannot guarantee)\b",
    "competitor assumption": r"\b(?:keep (?:using|running) \w+|switch(?:ing)? from \w+ to)\b",
}


SCOPE = re.compile(r"^(.*?)\s*\((?:for|in|to|when)\s+([^)]*)\)\s*$", re.I)
NEVER_QUOTED = re.compile(r"never\s+[\"'‘“]([^\"'’”]+)[\"'’”]", re.I)
EMOJI = "[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in ((0x1F300, 0x1FAFF), (0x2600, 0x27BF), (0x1F1E6, 0x1F1FF))) + "]"


def _as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def load_terms(terms_file, profile, audience=None, comms=False):
    """Return [(label, regex, scope)] where scope is None (always) or the audience words the term is banned for."""
    terms = []
    if terms_file:
        for t in Path(terms_file).read_text(encoding="utf-8").splitlines():
            if t.strip() and not t.startswith("#"):
                terms.append((t.strip(), None))
    data = gauntlet_profile.load(profile) if profile else {}
    for t in _as_list(gauntlet_profile.get(data, "bans.copy_terms")):
        terms.append((str(t), None))
    for t in _as_list(gauntlet_profile.get(data, "brand.vocabulary.never")):
        m = SCOPE.match(str(t))
        terms.append((m[1], m[2]) if m else (str(t), None))
    for who, rule in (gauntlet_profile.get(data, "brand.culture_terms") or {}).items():
        for q in NEVER_QUOTED.findall(str(rule)):
            terms.append((q, str(who)))
    out, seen = [], set()
    for t, scope in terms:
        t = t.strip().strip("\"'")
        if not t or (t.lower(), (scope or "").lower()) in seen:
            continue
        seen.add((t.lower(), (scope or "").lower()))
        # "Team-mates" also matches "Team-mate", "Teammates", "team mates"
        pat = re.escape(t).replace(r"\-", "[- ]?").replace(r"\ ", r"\s+")
        if t[-1:].lower() == "s":
            pat = pat[:-1] + "s?"
        out.append((t, r"(?<![A-Za-z])" + pat + r"(?![A-Za-z])", scope))
    if comms:
        for b in _as_list(gauntlet_profile.get(data, "comms.bans")):
            b = str(b).strip()
            if b.lower() in ("emoji", "emojis"):
                out.append(("emoji", EMOJI, None))
            elif "pr number" in b.lower():
                out.append(("PR number", r"\bPR\s?#?\d+|(?<![A-Za-z])#\d{3,}\b", None))
            elif len(b.split()) <= 3:
                out.append((b, r"(?<![A-Za-z'])" + re.escape(b).replace(r"\ ", r"\s+").replace("'", "['’]") + r"(?![A-Za-z])", None))
            else:
                print(f"(manual check, not grep-able: comms ban '{b}')")
    return out


def _applies(scope, audience):
    if not scope:
        return True, ""
    if not audience:
        return True, " (scoped to " + scope + "; no --audience given, so it counts)"
    words = {w.rstrip("s") for w in re.findall(r"[a-z]+", scope.lower())}
    aud = {w.rstrip("s") for w in re.findall(r"[a-z]+", audience.lower())}
    return bool(words & aud), ""


def cmd_lint(files, terms_file=None, profile=None, audience=None, comms=False, list_terms=False, facts=None):
    terms = load_terms(terms_file, profile, audience, comms)
    if list_terms:
        for label, _, scope in terms:
            ok, _n = _applies(scope, audience)
            print(f"{'ON ' if ok else 'off'}  {label}{'  [for ' + scope + ']' if scope else ''}")
        return 0
    hits = 0
    for f in files:
        text, heads, _ = read(f)
        flat = " ".join(text.split())
        for label, pat in CORE_PATTERNS.items():
            for m in re.finditer(pat, flat, re.I):
                hits += 1
                print(f"{f}: {label}: …{flat[max(0, m.start() - 40):m.end() + 40]}…")
        for label, pat, scope in terms:
            ok, note = _applies(scope, audience)
            if not ok:
                continue
            for m in re.finditer(pat, flat, 0 if label == "emoji" else re.I):
                hits += 1
                print(f"{f}: banned term '{label}'{note}: …{flat[max(0, m.start() - 40):m.end() + 40]}…")
        for h in heads:
            m = re.search(r"\btop\s+(\d+)\b", h, re.I)
            if m:
                after = flat.split(h, 1)[-1][:4000]
                nums = [int(n) for n in re.findall(r"(?:^|\s)#?(\d{1,3})[.)]?\s", after)[:3]]
                if nums and nums[0] != 1:
                    hits += 1
                    print(f"{f}: heading '{h}' does not start its list at 1 (starts at {nums[0]})")
    if facts:
        for f, raw, ctx in date_hits(files, facts):
            hits += 1
            print(f"{f}: unsourced date '{raw}' (not in facts.json; agent-estimated dates are banned): …{ctx}…")
    if not profile:
        print("note: no --profile given, so the owner's banned terms were not checked")
    print("lint: 0 hits" if not hits else f"lint: {hits} hit(s)")
    return 1 if hits else 0


def _opts(rest, names):
    """(positional files, {option: [values]}) for options that take one value each (repeatable)."""
    files, o, i = [], {}, 0
    while i < len(rest):
        if rest[i] in names and i + 1 < len(rest):
            o.setdefault(rest[i], []).append(rest[i + 1])
            i += 2
        else:
            files.append(rest[i])
            i += 1
    return files, o


def _self_test():
    """Blocker 1 (#110 follow-up): a row value with a date the owner's quote does not hold never counts; intake
    backups re-check by sha256 only (a later file time does not void them, a content change does)."""
    import contextlib
    import io
    import os
    import tempfile
    bad = 0

    def quiet(fn, *a):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = fn(*a)
        return rc, buf.getvalue()

    def expect(name, cond, detail=""):
        nonlocal bad
        if not cond:
            bad += 1
            print(f"FAIL {name}: {detail[-400:]}")

    r = Path(tempfile.mkdtemp())
    facts, page = r / "facts.json", r / "page.html"
    page.write_text("<p>Webinar Jan 15.</p>")
    old = 1_700_000_000   # 2023: well before the run started
    os.utime(page, (old, old))
    (r / ".started").write_text("")
    (r / "ask.md").write_text("Redo the partner page. Launch is Dec 8.\n")
    facts.write_text("[]")
    rc, out = quiet(cmd_snapshot, [str(page)], str(r / "backup"), str(facts))
    expect("snapshot before intake", rc == 0, out)
    rc, out = quiet(cmd_facts_baseline, str(facts))
    expect("first facts-baseline", rc == 0 and "intake manifest: 1 trusted" in out, out)
    # a later file time on the backup does not void it (sha256 pins the content)
    bk = Path(_intake_entries(str(facts))[0]["backup"])
    os.utime(bk, None)
    kept = _dates_in(intake_backups(str(facts), quiet=True))
    expect("intake backup survives a newer mtime", any("jan 15" in vs for vs in kept), str(kept))
    # blocker 1: "Dec 8 to Feb 2" quoting "Launch is Dec 8" never counts; "Dec 8" alone does
    rows = json.loads(facts.read_text())
    os.chmod(facts, 0o644)
    facts.write_text(json.dumps(rows + [
        {"id": "d2", "value": "Dec 8 to Feb 2", "set_by": "owner", "source": "Launch is Dec 8"},
        {"id": "d3", "value": "Dec 8", "set_by": "owner", "source": "Launch is Dec 8"}]))
    ok, why = _owner_backed({"value": "Dec 8 to Feb 2", "source": "Launch is Dec 8"}, r)
    expect("owner_backed refuses a value date the quote lacks", not ok and "feb 2" in why, why)
    ok, why = _owner_backed({"value": "Dec 8", "source": "Launch is Dec 8"}, r)
    expect("owner_backed keeps a value date the quote holds", ok, why)
    deliver = r / "out.html"
    deliver.write_text("<p>Launch Dec 8. Phase 2 ships Feb 2. Webinar Jan 15.</p>")
    rc, out = quiet(cmd_dates, [str(deliver)], str(facts))
    expect("dates flags Feb 2 only", rc == 1 and "unsourced date 'Feb 2'" in out and "'Dec 8'" not in out and "'Jan 15'" not in out, out)
    rc, out = quiet(cmd_facts_baseline, str(facts))
    expect("facts-baseline refuses d2, adds d3", rc == 1 and "NOT ADDED: row d2" in out and "NOT ADDED: row d3" not in out, out)
    # a backup whose content changed after intake no longer counts
    os.chmod(bk, 0o644)
    bk.write_text("<p>Webinar Mar 3.</p>")
    expect("changed intake backup refused", not intake_backups(str(facts), quiet=True))
    print("text-audit self-test: ok" if not bad else f"text-audit self-test: {bad} failure(s)")
    return 1 if bad else 0


def main(argv):
    if len(argv) < 2 or argv[1] in {"-h", "--help"}:
        print(__doc__)
        return 0
    cmd, rest = argv[1], argv[2:]
    if cmd == "--self-test":
        return _self_test()
    if cmd == "words" and rest:
        return cmd_words(rest)
    if cmd == "headings" and len(rest) == 2:
        return cmd_headings(*rest)
    if cmd in ("protected", "date-guard") and len(rest) >= 2:
        return cmd_protected(rest[0], rest[1:])
    if cmd == "snapshot" and "--out" in rest:
        files, o = _opts(rest, ("--out", "--facts", "--base", "--run"))
        return cmd_snapshot(files, o["--out"][-1], (o.get("--facts") or [None])[-1], (o.get("--base") or [None])[-1], (o.get("--run") or [None])[-1])
    if cmd == "facts-baseline" and rest:
        files, o = _opts(rest, ("--out",))
        return cmd_facts_baseline(files[0], (o.get("--out") or [None])[-1]) if len(files) == 1 else 2
    if cmd == "facts-guard" and rest:
        files, o = _opts(rest, ("--baseline", "--expect-rows", "--expect-sha", "--expect-manifest-rows", "--expect-manifest-sha", "--expect-started"))
        g = lambda k: (o.get(k) or [None])[-1]
        return cmd_facts_guard(files[0], g("--baseline"), g("--expect-rows"), g("--expect-sha"), g("--expect-manifest-rows"),
                               g("--expect-manifest-sha"), g("--expect-started")) if len(files) == 1 else 2
    if cmd == "dates" and "--facts" in rest:
        files, o = _opts(rest, ("--facts", "--backup"))
        return cmd_dates(files, o["--facts"][-1], o.get("--backup", [])) if files else 2
    if cmd == "kept-dates" and rest:
        files, o = _opts(rest, ("--facts", "--backup"))
        return cmd_kept_dates(files, (o.get("--facts") or [None])[-1], o.get("--backup", [])) if files else 2
    if cmd == "screens" and rest:
        files, o = _opts(rest, ("--budget", "--brief", "--width", "--before", "--profile", "--max", "--ok-quote"))
        return cmd_screens(files, int(o["--budget"][-1]) if "--budget" in o else None, (o.get("--brief") or [None])[-1],
                           int((o.get("--width") or [390])[-1]), o.get("--before", []), (o.get("--profile") or [None])[-1],
                           int(o["--max"][-1]) if "--max" in o else None, (o.get("--ok-quote") or [None])[-1]) if files else 2
    if cmd == "noise" and rest:
        return cmd_noise(rest)
    if cmd == "brief-limits" and rest:
        files, o = _opts(rest, ("--out",))
        return cmd_brief_limits(files[0], (o.get("--out") or [None])[-1]) if len(files) == 1 else 2
    if cmd == "lint" and rest:
        files, opts, i = [], {"terms_file": None, "profile": None, "audience": None, "comms": False, "list_terms": False, "facts": None}, 0
        while i < len(rest):
            a = rest[i]
            if a in ("--terms-file", "--profile", "--audience", "--facts"):
                opts[a[2:].replace("-", "_")], i = rest[i + 1], i + 2
            elif a in ("--comms", "--list-terms"):
                opts[a[2:].replace("-", "_")], i = True, i + 1
            else:
                files.append(a)
                i += 1
        if not files and not opts["list_terms"]:
            print(__doc__)
            return 2
        return cmd_lint(files, **opts)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
