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
                                                  exit 2 on a first call with no .started, or once review/, designs/ or drafts/ exist. Append-only: a later
                                                  call adds only rows a yes to a date card sets (card + quote),
                                                  measured rows with their evidence, or intake-backup rows, and never changes or drops a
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
  text-audit.py lint FILE... [--profile P] [--audience A | --settings RUN-SETTINGS.json] [--comms] [--terms-file F] [--facts FACTS.json] [--list-terms]
                                                  internal notes, version talk, job times, fear words,
                                                  unrequested hedges, competitor assumptions, "Top N"
                                                  mismatches, plus the profile's bans.copy_terms,
                                                  brand.vocabulary.never and brand.culture_terms (scoped
                                                  to --audience), and comms.bans with --comms (G5, G15);
                                                  with --facts, every unsourced calendar date is a hit too;
                                                  --settings reads the audience from the run's run-settings.json
                                                  (so templates never embed it in a prompt)
  text-audit.py dates --facts FACTS.json [--backup DIR]... FILE...
                                                  calendar dates that are not sourced: agent-estimated dates
                                                  (#84, #110). A facts.json row counts only when it is in the
                                                  intake baseline, or a yes to a date card \"Use <date> for
                                                  <what>?\" sets it (card + quote), or it is a measured row
                                                  whose evidence holds its dates with their years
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
        if y is not None and y < 100:
            y += 2000   # "12/8/26" is 2026, never a year-less date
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
    re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + MONTH_RE + r")\b\.?(?:,?\s+(\d{4}))?"),
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b(?![T\d:])"),
    re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})\b"),
    re.compile(r"(?i)\b(?:on|by|until|before|after|due|from|through|ships?|launch(?:es)?|eta|deadline|starts?|ends?)\s+(\d{1,2})/(\d{1,2})\b(?!/)"),
]
CLOCK_AFTER = re.compile(r"^,?\s*(?:at\s+)?\d{1,2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?\b|^\s*T?\d{2}:\d{2}", re.I)


# bare m/d in the forms the owner writes: after a date word with optional ":" or a dash ("ETA: 12/18", "Target 12/18",
# "Phase 2 — 12/18", "The freeze is 11/20"), before a weekday in brackets ("11/20 (Friday)"), or leading a line ("12/18: ...")
_MD = r"(?<![\d/])((?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01]))(?![\d/])"
DATE_PATTERNS.append(re.compile(r"(?i)\b(?:eta|target|date|freeze(?:\s+is)?|due|deadline|launch(?:es)?|ships?|starts?|ends?|on|by|until|before|after)"
                                r"\s*[:—–-]?\s*" + _MD))
DATE_PATTERNS.append(re.compile(r"[—–:]\s*" + _MD))
DATE_PATTERNS.append(re.compile(_MD + r"(?=\s*\((?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?\))", re.I))
DATE_PATTERNS.append(re.compile(r"(?m)^\s*" + _MD + r"(?=\s*:)"))
DATE_PATTERNS.append(re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\s+of\s+(" + MONTH_RE + r")\b\.?(?:,?\s+(\d{4}))?"))   # "2nd of February"
DATE_PATTERNS.append(re.compile(r"\b(" + MONTH_RE + r")\s+the\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4}))?"))   # "December the 8th"
_MONTH_TOKEN = re.compile(r"(?i)\b" + MONTH_RE + r"\b")
# the end of a range written with one month: "Dec 8-15", "Dec 8 – 15", "Dec 8 through 22"
_LIST_DAYS = re.compile(r"(?:\s*,\s*\d{1,2}(?:st|nd|rd|th)?\b)*\s*,?\s*(?:and|&)\s*(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\b"
                        r"(?!\s*(?:/|:|\d|%|" + MONTH_RE + r")|\s+[A-Za-z]+s\b|\s+(?:people|more|others|of|new|extra|other)\b)", re.I)
_RANGE_END = re.compile(r"\s*(?:-|–|—|to|through|thru|until|till)\s*(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b(?!\s*(?:/|:|\d|" + MONTH_RE + r"))", re.I)


def _norm_months(text):
    """Month names in any case read as dates ("FEB 2", "december 22"), except a lowercase "may" ("we may 2x it")."""
    return _MONTH_TOKEN.sub(lambda m: m.group(0) if m.group(0) == "may" else m.group(0)[:1].upper() + m.group(0)[1:].lower(), str(text))


def find_dates(text):
    """[(matched text, [variants], start)] for every calendar date in text that is not a timestamp: month names in
    any case, "2nd of February", and the end day of a one-month range ("Dec 8-15" also yields Dec 15)."""
    text = _norm_months(text)
    out = []
    for pat in DATE_PATTERNS:
        for m in pat.finditer(text):
            tail = text[m.end():m.end() + 14]
            if CLOCK_AFTER.match(tail) and re.match(r"^,?\s*(?:at\s+)?\d{1,2}(?::\d{2}|\s*[ap]\.?m)", tail, re.I):
                continue
            raw = m.group(0)
            core = re.sub(r"(?i)^(?:on|by|until|before|after|due|from|through|ships?|launch(?:es)?|eta|deadline|starts?|ends?)\s+", "", raw)
            mdm = re.fullmatch(r"(?is).*?((?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\d|3[01]))", core.strip()) if "/" in core and not re.search(r"\d/\d+/\d", core) else None
            if mdm:
                core = mdm.group(1)
            core = re.sub(r"(?i)(\d)(?:st|nd|rd|th)\s+of\s+", r"\1 ", core)
            core = re.sub(r"(?i)\s+the\s+", " ", core)
            core = re.sub(r"(?i)^(\d{1,2})(?:st|nd|rd|th)\s+", r"\1 ", core)
            out.append((raw, _date_variants(core), m.start()))
            if pat is DATE_PATTERNS[0]:
                pos = m.end()
                lst = _LIST_DAYS.match(text, pos)
                if lst:
                    # "Dec 8, 15 and 22", "Dec 8 and 15", "Dec 8 & 15"; a trailing year ("Dec 8 and 15, 2027") belongs to every day
                    yr = re.match(r",?\s+(\d{4})\b", text[lst.end():])
                    y = f" {yr.group(1)}" if yr else ""
                    if y:
                        out[-1] = (out[-1][0], _date_variants(f"{m.group(1)} {m.group(2)}{y}"), out[-1][2])
                    for dm in re.finditer(r"\d{1,2}", lst.group(0)):
                        out.append((dm.group(0), _date_variants(f"{m.group(1)} {dm.group(0)}{y}"), pos + dm.start()))
                else:
                    r = _RANGE_END.match(text, pos)
                    if r:
                        yr = re.match(r",?\s+(\d{4})\b", text[r.end():])
                        y = f" {yr.group(1)}" if yr else ""
                        if y:   # "Dec 8-15, 2027": the year belongs to both days
                            out[-1] = (out[-1][0], _date_variants(f"{m.group(1)} {m.group(2)}{y}"), out[-1][2])
                        out.append((r.group(0).strip(), _date_variants(f"{m.group(1)} {r.group(1)}{y}"), r.start(1)))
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


_MONTH_ANY = re.compile(r"(?i)\b" + MONTH_RE + r"\b")


def _cap_months(text):
    """text with month names capitalized, so owner words typed in lowercase ("launch is dec 8") are read as dates."""
    return _MONTH_ANY.sub(lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), str(text or ""))


def _quoted_date_groups(text):
    """The calendar dates in the quoted words, one set of spellings each (month names in any case)."""
    v = _cap_months(text)
    out = {frozenset(vs) for _raw, vs, _s in find_dates(v)}
    if not out and _date_variants(v):
        out.add(frozenset(_date_variants(v)))
    return out


def _ymd(text):
    """(year or None, month, day) when text is exactly one date ("Dec 8", "7/8", "2026-12-08", "8th December",
    "Dec 8, 2026"), else None."""
    t = re.sub(r"(?i)(\d)(?:st|nd|rd|th)\b", r"\1", _norm_months(str(text or "")).strip().rstrip(",."))
    t = re.sub(r"(?i)\s+of\s+|\s+the\s+", " ", t)
    hits = find_dates(t)
    whole = re.fullmatch(r"\d{1,2}/\d{1,2}(?:/\d{2,4})?", t) or (len(hits) == 1 and hits[0][0].strip(" ,.") == t.strip(" ,."))
    vs = _date_variants(t) if whole else []
    if not vs:
        return None
    iso = next((v for v in vs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)), None)
    md = next(v for v in vs if re.fullmatch(r"\d{2}/\d{2}", v))
    return (int(iso[:4]) if iso else None, int(md[:2]), int(md[3:]))


def _date_card_ok(r, run, groups):
    """(ok, why) for a row set by a date card: `card` names a card in cards.json whose question is exactly
    "Use <one date> for <what>?" (one date, no link, nothing that moves, compares, drops or doubts it), the row's
    value is that one date, and the owner answered the card with a yes and nothing else after it was made and at or
    after the run start (owner_quote.is_yes). The row's `quote` is that yes."""
    cid = str(r.get("card"))
    c = owner_quote.cards(Path(run)).get(cid)
    if not c:
        return False, f"its card {cid!r} is not in cards.json"
    q = str(c.get("question") or "")
    # the card must be exactly "Use <one date> for <what>?": one date, no link, and nothing in <what> that moves,
    # compares, drops or doubts a date ("instead of Feb 2", "from Feb 2 to Dec 8", "Is Dec 8 unrealistic?")
    m = re.fullmatch(r"\s*use\s+(.+?)\s+for\s+(.+?)\s*\?\s*", _cap_months(q), re.I)
    slot = _ymd(m.group(1)) if m else None
    shape = (m is not None and slot is not None and not owner_quote.LINK.search(q) and not find_dates(m.group(2))
             and not re.search(r"\d{1,2}/\d{1,2}|\d{4}-\d{2}", m.group(2))
             and not re.search(r"(?i)\b(?:or|and|instead|rather|than|from|to|until|not|no|never|drop|move|push|delay|replace|"
                               r"cancel|skip|unless|if|maybe|too|wrong|unrealistic)\b", m.group(2)))
    if not shape:
        return False, (f"card {cid} asks {q[:80]!r}, not \"Use <one date> for <what>?\" (one date, no choice, move or doubt): "
                       f"a yes to it sets no date. Put one card per date in that exact shape")
    val = _ymd(str(r.get("value") or r.get("claim") or ""))
    if len(groups) != 1 or val is None or val != slot:
        return False, (f"card {cid} ({q[:80]!r}) sets one date; the row's value must be exactly that date, with the card's year "
                       f"when it has one and none when it has none")
    started = owner_quote.started_at(Path(run))
    nw = owner_quote._now(None)
    made = owner_quote.parse_time(c.get("created_at"))
    ans = Path(run) / "answers.json"
    yes = None
    for a in owner_quote._answers(ans):
        if a["card"] != cid or started is None or owner_quote._in_window(a["at"], started, nw) is not None:
            continue
        if made is None or a["at"] < made:
            continue   # a yes dated before its card existed answers nothing
        if owner_quote.is_yes(a["text"]) and not a.get("extra"):
            yes = a if yes is None or a["at"] > yes["at"] else yes
    if yes is None:
        return False, f"no owner yes (and nothing else) to card {cid} in answers.json after it was made and at or after the run start"
    # the newest owner word on the card decides: a later (or same-minute) answer that is not a yes takes it back
    for a in owner_quote._answers(ans, loose=True):
        if a["card"] == cid and a["label"] != yes["label"] and (a["at"] is None or a["at"] >= yes["at"]) and (not owner_quote.is_yes(a["text"]) or a.get("extra")):
            return False, f"the owner answered card {cid} again after the yes ({a['text'][:60]!r}); the newest answer decides"
    if owner_quote.norm(r.get("quote")) != owner_quote.norm(yes["text"]):
        return False, f"the row's quote {str(r.get('quote'))[:40]!r} is not the owner's answer {yes['text'][:40]!r} to card {cid}"
    return True, f"the owner said {yes['text']!r} to card {cid} ({q[:80]!r})"


def _owner_backed(r, run, dates=None):
    """(ok, why) for an owner (or stakeholder) date row added after intake: it is set by a DATE CARD. cards.json
    holds a card ("Use Dec 8 for the launch?") whose question holds every date of the value and offers no choice,
    and the owner answered it with a yes and nothing else (owner_quote.is_yes) after the card was made and after
    the run start. The row names it with `card` (its quote is that yes); a row that quotes a plain yes without
    `card` is refused (name the card).

    Free-text owner sentences never set a date after intake: "Dec 8 is unrealistic", "Launch is probably Dec 8",
    "Launch is Dec 8. Scratch that." or "Launch is Dec 8, not Feb 16" cannot be told apart from a plain date
    reliably, so the orchestrator turns any date the owner mentions into a date card (F14/F21, #110). Dates in the
    original ask are recorded at intake (facts-baseline), which is where they count."""
    groups = _value_date_groups(r)
    if not groups:
        return False, "its value holds no calendar date"
    if r.get("card"):
        if not owner_quote.is_yes(str(r.get("quote") or "")):
            return False, "a date-card row records quote: the owner's yes to that card"
        return _date_card_ok(r, run, groups)
    return False, ("a date added after intake needs a date card: put the card \"Use <date> for <what>?\" in cards.json, and once "
                   "the owner answers yes add the row with card: <its id> and quote: the owner's yes (free-text owner lines never "
                   "set a date after intake; dates in the original ask are recorded at intake)")


MEASURED_DIRS = ("data", "evidence")
MEASURED_EXT = (".csv", ".tsv", ".json", ".jsonl", ".txt", ".sql", ".log")


def _measured_ok(r, facts_path):
    """(ok, why) for a set_by measured row added after intake: its `evidence` is a file inside the run folder (a
    query result, a data export) that holds every date of its value. A measured date is a data window ("Nov 1 to
    Nov 30"), never a plan or deadline date."""
    groups = _value_date_groups(r)
    if not groups:
        return False, "its value holds no calendar date"
    ev = str(r.get("evidence") or "")
    if not ev:
        return False, "a measured row needs `evidence`: the path of the query result or data file in the run folder that holds its dates"
    if not str(r.get("query") or "").strip():
        return False, "a measured row needs `query`: the query or command that produced its evidence file"
    run = Path(_run_dir(facts_path)).resolve()
    f = Path(ev).expanduser()
    f = (f if f.is_absolute() else run / f).resolve()
    if not f.is_file() or not any((run / d) in f.parents for d in MEASURED_DIRS):
        return False, (f"its evidence {ev!r} is not a file under {run}/data/ or {run}/evidence/ (query results and data exports only; "
                       f"never ask.md, the brief, a draft, a post or a deliverable)")
    if f.suffix.lower() not in MEASURED_EXT:
        return False, f"its evidence {ev!r} is not a data file ({', '.join(MEASURED_EXT)})"
    # a measured date is a day the data covers: it carries its year in the evidence and is not in the future (an
    # agent's "Phase 2 ships Feb 2 (my estimate)" in a data/ file is a plan, never a measurement)
    import datetime as _dt
    today = _dt.date.today()
    full = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b|\b(" + MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b")

    def days(text, need_year):
        out = []
        for raw, vs, _st in find_dates(text):
            iso = next((v for v in vs if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)), None)
            if iso:
                try:
                    out.append(_dt.date.fromisoformat(iso))
                except ValueError:
                    pass
        if out or need_year:
            return out
        for m in full.finditer(_cap_months(text)):
            try:
                if m.group(1):
                    out.append(_dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))))
                elif m.group(6):
                    out.append(_dt.datetime.strptime(f"{m.group(4)[:3]} {m.group(5)} {m.group(6)}", "%b %d %Y").date())
                elif not need_year:
                    d = _dt.datetime.strptime(f"{m.group(4)[:3]} {m.group(5)} {today.year}", "%b %d %Y").date()
                    out.append(d if d <= today else d.replace(year=today.year - 1))   # the most recent past one
            except ValueError:
                continue
        return out

    want = sorted(set(days(str(r.get("value") or r.get("claim") or ""), need_year=True)))
    groups_all = _value_date_groups(r)
    if not want or len(want) < len(groups_all) or not all(any(re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) for v in g) for g in groups_all):
        return False, "write a measured value as dates with their year (2026-11-01, or Nov 1, 2026), so each day is matched exactly"
    try:
        have = set(days(read(str(f))[0], need_year=True))
    except (OSError, UnicodeDecodeError, ValueError) as ex:
        return False, f"its evidence {ev!r} could not be read ({ex.__class__.__name__}); restore it and run again"
    future = [d for d in want if d > today]
    if future:
        return False, f"{', '.join(map(str, future))} is in the future: a measured date is a day the data covers, never a plan"
    missing = [d for d in want if d not in have]
    if missing:
        return False, (f"its evidence {ev!r} does not hold {', '.join(map(str, missing))} with its year "
                       f"(write the window's bounds as plain dates with the year, such as 2026-11-01)")
    return True, f"measured: evidence {ev!r} holds {r.get('value')!r} as past dates"


def _row_ok(r, facts_path, run):
    """(ok, why) for a facts.json row added after intake: an intake-manifest backup (existing_page), measured
    evidence (measured), or the owner's or stakeholder's own words (_owner_backed)."""
    sb = str(r.get("set_by") or "").lower()
    if sb == "existing_page":
        return _existing_page_ok(r, facts_path)
    if sb == "measured":
        return _measured_ok(r, facts_path)
    return _owner_backed(r, run)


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
      - it was added later and a yes to a date card sets it (_owner_backed), or it is a measured row with its evidence (_measured_ok).
    A row an agent added by hand after intake ("owner said so") never counts."""
    rows = _facts_rows(facts_path)
    if rows is None:
        print(f"note: facts file {facts_path} not found: every calendar date counts as unsourced")
        return set()
    run = _run_dir(facts_path)
    bp = _baseline_path(facts_path)
    base = _baseline_rows(bp) if bp.exists() else []
    if not bp.exists() and not quiet:
        print(f"note: no intake baseline at {bp}: only date-card and measured rows count")
    ok = set()
    for b in base:
        sb = str(b.get("set_by") or "").lower()
        if (b.get("card") or b.get("evidence")) and not _row_ok(b, facts_path, run)[0]:
            continue   # a date-card or measured row re-checks now: the newest answer to its card still decides
        if sb == "measured":
            ok |= {v for v in _value_dates(b) if re.search(r"\d{4}", v)}
        elif sb != "existing_page":
            ok |= _value_dates(b)
    for r in rows:
        dates = _value_dates(r)
        if not dates:
            continue
        if str(r.get("set_by") or "").lower() == "existing_page":
            good, why = _existing_page_ok(r, facts_path)
        elif _in_baseline(r, base) and not (r.get("card") or r.get("evidence")) and not any(
                (b.get("card") or b.get("evidence")) and str(b.get("id")) == str(r.get("id")) for b in base):
            good, why = True, "in the intake baseline"
        else:
            good, why = _row_ok(r, facts_path, run)
        if good:
            # a measured day is a day in the data, with its year: "Dec 8" alone in a deliverable could be next
            # year's launch, so only spellings that carry the year count for it
            ok |= {v for v in dates if re.search(r"\d{4}", v)} if str(r.get("set_by") or "").lower() == "measured" else dates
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
            iso = next((v for v in variants if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)), None)
            if iso and iso not in ok and any(re.fullmatch(r"\d{4}-" + re.escape(iso[5:]), v) for v in ok):
                # "Dec 8, 2027" when only Dec 8, 2026 is sourced: the year-less spelling must not let another year through
                hits.append((f, raw, flat[max(0, start - 50):start + len(raw) + 30]))
            elif not set(variants) & ok:
                hits.append((f, raw, flat[max(0, start - 50):start + len(raw) + 30]))
    return hits


def cmd_dates(files, facts_path, backups=()):
    hits = date_hits(files, facts_path, backups)
    for f, raw, ctx in hits:
        print(f"{f}: unsourced date '{raw}' (agent-estimated? replace it with the phase and its done_when. If the owner set it, "
              f"never delete it: put a date card (\"Use <date> for <what>?\") and add the row with card: <its id> and quote: the owner's yes. Never add an owner date "
              f"to facts.json without the owner's words. A measured data window counts as a set_by measured row with its query and an "
              f"evidence data file under the run's data/ or evidence/ folder holding its past dates): …{ctx}…")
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
    ya, yb = {v for v in va if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)}, {v for v in vb if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v)}
    if ya or yb or re.search(r"\d{4}", na + " " + nb):
        # a year in either value: the same calendar day only ("2026-12-08" is not "2027-12-08", "12/8/26" is not "12/8/27")
        return bool(ya and yb and ya == yb)
    return bool(va and vb and va & vb)


def cmd_facts_baseline(facts_path, baseline=None):
    """At intake: record every facts.json row in facts.baseline.json (protected ones are guarded by facts-guard; all
    of them count as sourced dates). The first call records them all. Later calls are append-only and add only rows
    that a yes to a date card sets, measured rows with their evidence, or intake-backup rows (never a free-text quote; dates in the
    original ask are recorded by the first call), so a row an agent added by hand never joins the baseline. Prints the row count and sha256 that the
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
    late = [d for d in ("review", "designs", "drafts") if (Path(run) / d).exists()]
    if first and late:
        # the first call trusts every row, so it belongs to intake, before any agent wrote anything: a first
        # baseline taken after work started would make rows an agent added count as intake facts
        print(f"CANNOT BASELINE: this is the first facts-baseline call but the run already has {', '.join(late)}/ (work has started). "
              f"The intake baseline is recorded at S0, before any agent runs; restart intake in a new run folder")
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
        if not first and (_value_dates(r) or str(r.get("set_by") or "").lower() == "existing_page"):
            good, why = _row_ok(r, facts_path, run)
            if not good:
                refused += 1
                print(f"NOT ADDED: row {rid} ({val!r}) came after intake and {why}")
                continue
        old.append({"id": rid, "value": r.get("value"), "claim": r.get("claim"), "set_by": r.get("set_by"), "source": r.get("source"),
                    "quote": r.get("quote"), "ok_quote": r.get("ok_quote"), "evidence": r.get("evidence"), "query": r.get("query"), "card": r.get("card"), "protected": _is_protected(r), "backup_manifest": r.get("backup_manifest"), "baselined_at": now})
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
        # every row past the intake count joined later: it must still pass the post-intake rule now. This also
        # catches a baseline deleted and made again over an EMPTY intake (0 rows: the prefix check proves nothing)
        run = _run_dir(facts_path)
        live = {str(x.get("id")): x for x in (_facts_rows(facts_path) or [])}
        for b in allrows[k:]:
            if not (_value_dates(b) or str(b.get("set_by") or "").lower() == "existing_page"):
                continue
            lv = live.get(str(b.get("id"))) or {}
            if lv.get("status") in ("changed_with_ok", "removed_with_ok") and owner_quote.check(
                    lv.get("ok_quote"), run, after=lv.get("proposed_at"), card=lv.get("card"), item=lv.get("id"))[0]:
                continue   # retired or replaced with the owner's verified OK
            good, why = _row_ok(b, facts_path, run)
            if not good:
                tamper.append(f"baseline row {b.get('id')} ({b.get('value') or b.get('claim')!r}) joined after intake but {why}")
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
    facts.write_text(json.dumps([{"id": "o1", "value": "Dec 8", "set_by": "owner", "source": "Launch is Dec 8"}]))   # intake row
    rc, out = quiet(cmd_snapshot, [str(page)], str(r / "backup"), str(facts))
    expect("snapshot before intake", rc == 0, out)
    rc, out = quiet(cmd_facts_baseline, str(facts))
    expect("first facts-baseline", rc == 0 and "intake manifest: 1 trusted" in out, out)
    # a later file time on the backup does not void it (sha256 pins the content)
    bk = Path(_intake_entries(str(facts))[0]["backup"])
    os.utime(bk, None)
    kept = _dates_in(intake_backups(str(facts), quiet=True))
    expect("intake backup survives a newer mtime", any("jan 15" in vs for vs in kept), str(kept))
    # blocker 1: "Dec 8 to Feb 2" quoting "Launch is Dec 8" never counts; after intake only a date card sets a date
    rows = json.loads(facts.read_text())
    os.chmod(facts, 0o644)
    facts.write_text(json.dumps(rows + [
        {"id": "d2", "value": "Dec 8 to Feb 2", "set_by": "owner", "source": "Launch is Dec 8"},
        {"id": "d3", "value": "Dec 8", "set_by": "owner", "source": "Launch is Dec 8"}]))
    ok, why = _owner_backed({"value": "Dec 8 to Feb 2", "source": "Launch is Dec 8"}, r)
    expect("owner_backed refuses a value date the quote lacks", not ok, why)
    ok, why = _owner_backed({"value": "Dec 8", "source": "Launch is Dec 8"}, r)
    expect("free text after intake does not set even a quoted date", not ok, why)
    ok, why = _owner_backed({"value": "12/8 and Feb 2", "quote": "Launch is Dec 8"}, r)
    expect("owner_backed refuses a second date in another spelling", not ok, why)
    ok, why = _owner_backed({"value": "Dec 8 to Feb 2", "source": "Redo the partner page. Launch is Dec 8. Phase 2 ships Feb 2"}, r)
    expect("owner_backed refuses a quote padded with the missing date", not ok, why)
    deliver = r / "out.html"
    deliver.write_text("<p>Launch Dec 8. Phase 2 ships Feb 2. Webinar Jan 15.</p>")
    rc, out = quiet(cmd_dates, [str(deliver)], str(facts))
    expect("dates flags Feb 2 only", rc == 1 and "unsourced date 'Feb 2'" in out and "'Dec 8'" not in out and "'Jan 15'" not in out, out)
    rc, out = quiet(cmd_facts_baseline, str(facts))
    expect("facts-baseline refuses d2 and d3", rc == 1 and "NOT ADDED: row d2" in out and "NOT ADDED: row d3" in out, out)
    # gate round 2: word boundaries, negated dates, card questions, stakeholder and measured rows
    import datetime as _dt
    at = (_dt.datetime.now().astimezone() + _dt.timedelta(seconds=2)).isoformat(timespec="seconds")
    with open(r / "ask.md", "a") as fh:
        fh.write(f"\n## follow-up | owner | {at} | thread\nLaunch is Dec 15, not Feb 16.\nDon't launch Jan 9.\nMar 9 won't work.\n"
                 f"Could we launch Apr 2?\nShip it no later than May 5.\nlaunch is dec 15, not feb 16.\nlaunch is dec 20.\nNo deploys Nov 27 to Nov 30.\n"
                 f"We are not launching Dec. 9.\nDon't ship before Jul 8.\nMove launch from Sep 8 to Sep 15.\nLaunch is Oct 8 or Oct 15.\nFeb 3 is too late for phase 2.\n"
                 f"\n## follow-up | stakeholder (partner lead) | {at} | thread\nOur webinar is on Mar 3.\n")
    made = (_dt.datetime.now().astimezone() - _dt.timedelta(seconds=1)).isoformat(timespec="seconds")
    (r / "cards.json").write_text(json.dumps([dict(c, created_at=c.get("created_at", made)) for c in [{"id": "c1", "question": "Move phase 2 to Feb 2?"}, {"id": "c2", "question": "Keep the Apr 7 promo?"},
                                                  {"id": "c3", "question": "Keep Jun 1, or move launch to Jun 2?"},
                                                  {"id": "c4", "question": "Use Jul 8 for the launch?"},
                                                  {"id": "c5", "question": "Use Jul 9 for the pricing change?"},
                                                  {"id": "c6", "question": "Use Oct 3 for the webinar?", "created_at": "2099-01-01T00:00:00+00:00"},
                                                  {"id": "c7", "question": "Use Nov 4 for the promo?"},
                                                  {"id": "c8", "question": "Use Jan 12 for launch and Jan 13 for phase 2?"},
                                                  {"id": "c9", "question": "Is Jan 14 unrealistic for the launch?"},
                                                  {"id": "c10", "question": "Use Jan 16 for the launch instead of Jan 20?"},
                                                  {"id": "c11", "question": "Use Jan 18 for phase 2?"},
                                                  {"id": "c12", "question": "Use Jan 22 or later for the launch?"},
                                                  {"id": "c13", "question": "Use Jan 24 for the webinar?"},
                                                  {"id": "c14", "question": "Use 7/30 for the launch?"},
                                                  {"id": "c15", "question": "Use Mar 4, 2026 for the launch?"}]]))
    (r / "answers.json").write_text(json.dumps([{"card": "c1", "answer": "No", "at": at}, {"card": "c2", "answer": "Yes", "at": at},
                                                {"card": "c3", "answer": "Sure", "at": at}, {"card": "c4", "answer": "Yes please", "at": at},
                                                {"card": "c5", "answer": "Yes", "at": at}, {"card": "c6", "answer": "Yes", "at": at},
                                                {"card": "c7", "answer": "Yes", "at": at, "who": "owner (via Sam)"},
                                                {"card": "c8", "answer": "Yes", "at": at}, {"card": "c9", "answer": "Yes", "at": at},
                                                {"card": "c10", "answer": "Yes", "at": at}, {"card": "c11", "answer": "Yes", "at": at},
                                                {"card": "c11", "response": "No, scratch that", "at": at}, {"card": "c12", "answer": "Yes", "at": at},
                                                {"card": "c13", "answer": "Yes", "at": at},
                                                {"card": "c13", "answer": "No, keep Feb 2", "at": at[:10] + " 23:59 CST"},
                                                {"card": "c14", "answer": "Yes", "at": at}, {"card": "c15", "answer": "Yes", "at": at}]))
    for name, row, want in [
        ("free text after intake never sets a date", {"value": "Dec 20", "quote": "launch is dec 20"}, False),
        ("a taken-back date", {"value": "Feb 16", "quote": "Launch is Dec 15, not Feb 16"}, False),
        ("No to a card question", {"value": "Feb 2", "quote": "phase 2 to Feb 2"}, False),
        ("date card by id with the owner's yes", {"value": "Jul 8", "card": "c4", "quote": "Yes please"}, True),
        ("a yes without its card id", {"value": "Jul 8", "quote": "Yes"}, False),
        ("a row quoting another answer than the owner gave", {"value": "Jul 8", "card": "c4", "quote": "Approved"}, False),
        ("a numeric date card", {"value": "7/30", "card": "c14", "quote": "Yes"}, True),
        ("a dated card does not cover another year", {"value": "2027-03-04", "card": "c15", "quote": "Yes"}, False),
        ("date card whose wording says change", {"value": "Jul 9", "card": "c5", "quote": "Yes"}, True),
        ("a card not in the date-card shape", {"value": "Apr 7", "card": "c2", "quote": "Yes"}, False),
        ("date card with a choice", {"value": "Jun 2", "card": "c3", "quote": "Sure"}, False),
        ("date card answered no", {"value": "Feb 2", "card": "c1", "quote": "No"}, False),
        ("a yes before its card existed", {"value": "Oct 3", "card": "c6", "quote": "Yes"}, False),
        ("a relayed yes", {"value": "Nov 4", "card": "c7", "quote": "Yes"}, False),
        ("value date the card lacks", {"value": "Jul 8 to Sep 1", "card": "c4", "quote": "Yes"}, False),
        ("a date card answered yes then no", {"value": "Jan 18", "card": "c11", "quote": "Yes"}, False),
        ("two dates on one card", {"value": "Jan 12", "card": "c8", "quote": "Yes"}, False),
        ("a doubting card", {"value": "Jan 14", "card": "c9", "quote": "Yes"}, False),
        ("a card that moves a date", {"value": "Jan 16", "card": "c10", "quote": "Yes"}, False),
        ("a hedged date part", {"value": "Jan 22", "card": "c12", "quote": "Yes"}, False),
        ("a no stamped with an unreadable time", {"value": "Jan 24", "card": "c13", "quote": "Yes"}, False),
    ]:
        ok, why = _owner_backed(row, r)
        expect(name, ok == want, why)
    (r / "plan.md").write_text("Phase 2 ships Feb 2.")
    (r / "data").mkdir()
    (r / "data" / "orders.csv").write_text("window,orders\n2020-11-01 to 2020-11-30,412\n")
    (r / "data" / "plan.txt").write_text(f"Phase 2 ships Feb 2, {_dt.date.today().year + 1} (my estimate)\n")
    for name, row, want in [
        ("measured with evidence", {"value": "Nov 1, 2020 to Nov 30, 2020", "set_by": "measured", "evidence": "data/orders.csv", "query": "orders by month"}, True),
        ("measured without evidence", {"value": "Nov 1 to Nov 30", "set_by": "measured", "query": "orders by month"}, False),
        ("measured without a query", {"value": "Nov 1 to Nov 30", "set_by": "measured", "evidence": "data/orders.csv"}, False),
        ("measured evidence lacks a date", {"value": "2020-11-01 to 2020-12-31", "set_by": "measured", "evidence": "data/orders.csv", "query": "q"}, False),
        ("measured evidence is a plan in the run", {"value": "Feb 2", "set_by": "measured", "evidence": "plan.md", "query": "q"}, False),
        ("measured future date in a data file", {"value": f"Feb 2, {_dt.date.today().year + 1}", "set_by": "measured", "evidence": "data/plan.txt", "query": "cat plan"}, False),
        ("measured value matches the year exactly", {"value": "2021-11-01", "set_by": "measured", "evidence": "data/orders.csv", "query": "q"}, False),
        ("measured full-year window", {"value": "2020-11-01 to 2020-11-30", "set_by": "measured", "evidence": "data/orders.csv", "query": "q"}, True),
        ("measured evidence outside the run", {"value": "2020-11-01", "set_by": "measured", "evidence": "/etc/hosts", "query": "q"}, False),
        ("measured value without a year", {"value": "Nov 1", "set_by": "measured", "evidence": "data/orders.csv", "query": "q"}, False),
    ]:
        ok, why = _measured_ok(row, str(facts))
        expect(name, ok == want, why)
    # facts-guard: a baseline deleted and made again over an EMPTY intake is caught
    e = Path(tempfile.mkdtemp())
    (e / ".started").write_text("")
    (e / "ask.md").write_text("Redo the partner page. Launch is Dec 8.\n")
    ef = e / "facts.json"
    ef.write_text("[]")
    rc, out = quiet(cmd_facts_baseline, str(ef))
    sha = re.search(r"baseline_sha256: (\w+)", out).group(1)
    ef.write_text(json.dumps([{"id": "d2", "value": "Dec 8 to Feb 2", "set_by": "owner", "source": "Launch is Dec 8"}]))
    for f in (e / "facts.baseline.json", e / "facts.intake-manifest.json"):
        os.chmod(f, 0o644)
        f.unlink()
    quiet(cmd_facts_baseline, str(ef))
    rc, out = quiet(cmd_facts_guard, str(ef), None, "0", sha)
    expect("facts-guard catches a remade empty baseline", rc == 1 and "baseline row d2" in out, out)
    # spellings the date finder must read
    for txt, want in [("Ship Dec 8-15.", "dec 15"), ("Ship Dec 8 – 15.", "dec 15"), ("Dec 8 through 22", "dec 22"), ("the 2nd of February", "feb 2"),
                      ("FEB 2", "feb 2"), ("DECEMBER 22", "dec 22")]:
        got = {v for _r, vs, _s in find_dates(txt) for v in vs}
        expect(f"find_dates reads {txt!r}", want in got, str(sorted(got)))
    expect("lowercase may is not a date", not find_dates("we may 2x it"), str(find_dates("we may 2x it")))
    expect("a count after a date is not a date", not [h for h in find_dates("on Feb 2 and 3 engineers will attend") if "feb 3" in h[1]],
           str(find_dates("on Feb 2 and 3 engineers will attend")))
    expect("a score is not a date", not find_dates("we scored 5/10 on the survey"), str(find_dates("we scored 5/10 on the survey")))
    expect("a dated card with an undated row", not _date_card_ok({"value": "Mar 4", "card": "c15", "quote": "Yes"}, r, _value_date_groups({"value": "Mar 4"}))[0], "")
    expect("a hedged ISO slot", _ymd("2026-12-08 or later") is None, str(_ymd("2026-12-08 or later")))
    got = [vs for _r, vs, _s in find_dates("Dec 8 and 15, 2027")]
    expect("a list's trailing year applies to every day", all("2027-12-08" in v or "2027-12-15" in v for v in got) and len(got) == 2, str(got))
    expect("a measured endpoint without its year is refused",
           not _measured_ok({"value": "Nov 1, 2020 and Nov 1, 2020 to Nov 30", "set_by": "measured", "evidence": "data/orders.csv", "query": "q"}, str(facts))[0], "")
    expect("a 2-digit year is a year", "2026-12-08" in _date_variants("12/8/26") and not _same_value("12/8/26", "12/8/27"), str(_date_variants("12/8/26")))
    expect("same value keeps its year", not _same_value("2026-12-08", "2027-12-08") and _same_value("Dec 8", "12/8"), "")
    for txt, want in [("The freeze is 11/20 (Friday).", "nov 20"), ("ETA: 12/18", "dec 18"), ("Target 12/18", "dec 18"),
                      ("Phase 2 — 12/18", "dec 18"), ("12/18: phase 2 ships", "dec 18"), ("Dec 8-15, 2027", "2027-12-08"),
                      ("ships 8th December", "dec 8"), ("December the 8th", "dec 8"), ("2nd February", "feb 2"), ("February the 2nd", "feb 2"),
                      ("Dec 8 and 15", "dec 15"), ("Dec 8, 15 and 22", "dec 22"), ("Dec 8, 15 and 22", "dec 15"), ("Dec 8 & 15", "dec 15"),
                      ("Dec 8 through the 15th", "dec 15")]:
        got = {v for _r, vs, _s in find_dates(txt) for v in vs}
        expect(f"find_dates reads {txt!r}", want in got, str(sorted(got)))
    # a year-bearing sourced date does not let another year through
    y = Path(tempfile.mkdtemp())
    (y / ".started").write_text("")
    (y / "facts.json").write_text(json.dumps([{"id": "o1", "value": "2026-12-08", "set_by": "owner", "source": "ask"}]))
    quiet(cmd_facts_baseline, str(y / "facts.json"))
    (y / "out.html").write_text("<p>Launch Dec 8, 2027. Kickoff Dec 8, 2026.</p>")
    rc, out = quiet(cmd_dates, [str(y / "out.html")], str(y / "facts.json"))
    expect("another year of a sourced date is flagged", rc == 1 and "2027" in out and out.count("unsourced date '") == 1, out)
    # a first baseline taken after work started is refused
    g = Path(tempfile.mkdtemp())
    (g / ".started").write_text("")
    (g / "review").mkdir()
    (g / "facts.json").write_text(json.dumps([{"id": "d1", "value": "Jan 15", "set_by": "owner", "source": "owner said so"}]))
    rc, out = quiet(cmd_facts_baseline, str(g / "facts.json"))
    expect("late first baseline refused", rc == 2 and "CANNOT BASELINE" in out, out)
    # a backup whose content changed after intake no longer counts
    os.chmod(bk, 0o644)
    bk.write_text("<p>Webinar Mar 3.</p>")
    expect("changed intake backup refused", not intake_backups(str(facts), quiet=True))
    # every subcommand answers -h/--help with its own usage and exit 0, never a traceback (smoke run: lint --help crashed)
    import contextlib
    import io
    for sub in ("words", "headings", "protected", "date-guard", "snapshot", "kept-dates", "facts-baseline", "facts-guard",
                "lint", "dates", "screens", "noise", "brief-limits"):
        for flag in ("--help", "-h"):
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    rc = main(["text-audit.py", sub, flag])
            except Exception as ex:  # noqa: BLE001
                rc = f"raised {type(ex).__name__}: {ex}"
            expect(f"{sub} {flag} prints its usage", rc == 0 and f"text-audit.py {sub}" in buf.getvalue())
    print("text-audit self-test: ok" if not bad else f"text-audit self-test: {bad} failure(s)")
    return 1 if bad else 0


def sub_help(cmd):
    """The usage block for one subcommand (its lines in __doc__), or the whole usage when cmd is unknown."""
    lines, out, on = __doc__.splitlines(), [], False
    for ln in lines:
        if ln.startswith("  text-audit.py "):
            on = ln.split()[1] == cmd
        elif on and ln.strip() and not ln.startswith("  "):
            on = False
        if on:
            out.append(ln)
    return "Usage:\n" + "\n".join(out) if out else __doc__


def main(argv):
    if len(argv) < 2 or argv[1] in {"-h", "--help"}:
        print(__doc__)
        return 0
    cmd, rest = argv[1], argv[2:]
    if cmd == "--self-test":
        return _self_test()
    if "-h" in rest or "--help" in rest:
        print(sub_help(cmd))
        return 0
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
            if a == "--settings" and i + 1 < len(rest):
                try:
                    aud = json.loads(Path(rest[i + 1]).expanduser().read_text(encoding="utf-8")).get("audience")
                except (OSError, ValueError, AttributeError) as e:
                    print(f"CANNOT READ SETTINGS: {rest[i + 1]} ({e})")
                    return 2
                if aud and not opts["audience"]:
                    opts["audience"] = str(aud)
                i += 2
            elif a in ("--terms-file", "--profile", "--audience", "--facts"):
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
