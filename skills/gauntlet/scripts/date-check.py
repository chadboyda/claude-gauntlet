#!/usr/bin/env python3
"""G13 date checks before anything ships (stdlib only).

Usage:
  date-check.py weekdays FILE... [--ref YYYY-MM-DD]
      Every place a weekday is written next to a date ("Friday Nov 27", "Fri, 11/27", "Nov 27 (Thursday)",
      "Thursday the 26th of November") must name the weekday that date really falls on. A date with no year
      takes the year that puts it nearest --ref (default: today). Exit 1 on any mismatch: the owner's statement
      and the calendar disagree, so ask the owner which one they meant before shipping on either.
  date-check.py freeze FREEZE.json --at ISO [--ref YYYY-MM-DD]
      FREEZE.json: a list (or {"windows": [...]}) of {start, end, quote?, source?, weekday_start?, weekday_end?}
      (ISO dates or date-times; a date-only end covers the whole day). Checks every window's stated weekdays
      and the weekday words in its quote against its dates, then whether --at falls inside a window.
      Prints {in_freeze, window, weekday_mismatches, problems}; exit 1 when --at is inside a freeze window or any
      weekday mismatches.
  date-check.py events FREEZE.json FILE... [--ref YYYY-MM-DD] [--out REPORT.json]
      Every deliverable and post that names a freeze or deadline event with a weekday or a date must agree with
      the windows in FREEZE.json (#80: the owner said the freeze is 11/20, a Friday; the posts said "the Thursday
      freeze" and "Before the freeze (Thu, Nov 19)"). A window's kind is "freeze" (default) or "deadline"; its
      keywords default to freeze words (freeze, code freeze, deploy freeze, no-deploy) or deadline words (deadline,
      due by, due on, cutoff). For each keyword, the nearest weekday or date in the same clause is checked: next to
      start words ("starts", "from", "before the", "on") it must be the window's start; next to end words ("ends",
      "until", "through", "after", "lifts") the end or the day after; next to "during" or "in" a day inside the
      window. Copy that names the last day before the event ("by Thu, Nov 19, the day before the freeze", "Thursday
      is the last day to ship before the freeze", or "by <date>" for a freeze) is checked against start - 1. A
      mention whose meaning is unclear (far from the keyword with no cue word, or "by" the start date itself) is
      listed under REVIEW and in "review" for a person to decide; it is not a mismatch and is never auto-corrected.
      Exit 1 on any mismatch; exit 2 when FREEZE.json is missing (write [] when there is no freeze or deadline).
  date-check.py --self-test
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december"]
WD = r"(?P<wd>Mon(?:day)?|Tue(?:s(?:day)?)?|Wed(?:nesday)?|Thu(?:r(?:s(?:day)?)?)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?)\.?"
MON = r"(?P<mon>Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
DAY = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?"
YEAR = r"(?:,?\s+(?P<year>\d{4}))?"
DATE_FORMS = [
    MON + r"\s+" + DAY + r"\b" + YEAR,                                     # Nov 27, 2026
    r"(?:the\s+)?" + DAY + r"(?:\s+of)?\s+" + MON + r"\b" + YEAR,          # 27 Nov / the 27th of November
    r"(?P<iso>\d{4}-\d{2}-\d{2})\b",                                        # 2026-11-27
    r"(?P<m>\d{1,2})/(?P<d>\d{1,2})(?:/(?P<y>\d{2,4}))?\b",                 # 11/27 or 11/27/2026
]
SEP = r",?\s+(?:the\s+)?"
PATTERNS = [re.compile(r"\b" + WD + SEP + f, re.I) for f in DATE_FORMS] + \
           [re.compile(r"\b" + f.replace("(?P<wd>", "(?P<wdx>") + r"\s*[,(]?\s*" + WD + r"\)?", re.I) for f in DATE_FORMS]


def _wd_index(word):
    w = word.lower().rstrip(".")
    return next(i for i, d in enumerate(DAYS) if d.startswith(w[:3]))


def _pick_year(m, d, ref):
    best = None
    for y in (ref.year - 1, ref.year, ref.year + 1):
        try:
            c = dt.date(y, m, d)
        except ValueError:
            continue
        if best is None or abs((c - ref).days) < abs((best - ref).days):
            best = c
    return best


def _date_of(g, ref):
    if g.get("iso"):
        return dt.date.fromisoformat(g["iso"])
    if g.get("m"):
        m, d = int(g["m"]), int(g["d"])
        y = g.get("y")
        if y:
            y = int(y) + (2000 if len(y) == 2 else 0)
            return dt.date(y, m, d)
        return _pick_year(m, d, ref)
    mon = g["mon"].lower().rstrip(".")
    m = next(i for i, n in enumerate(MONTHS) if n.startswith(mon[:3])) + 1
    d = int(g["day"])
    return dt.date(int(g["year"]), m, d) if g.get("year") else _pick_year(m, d, ref)


def find_pairs(text, ref):
    """[(matched text, stated weekday, actual weekday, date)] for every weekday written next to a date."""
    out, seen = [], set()
    for pat in PATTERNS:
        for mt in pat.finditer(text):
            g = {k: v for k, v in mt.groupdict().items() if v}
            if mt.start() in seen:
                continue
            try:
                date = _date_of(g, ref)
            except (ValueError, StopIteration):
                continue
            if not date:
                continue
            seen.add(mt.start())
            out.append((mt.group(0), DAYS[_wd_index(g["wd"])], DAYS[date.weekday()], date))
    return out


def cmd_weekdays(files, ref):
    bad = n = 0
    for f in files:
        text = " ".join(Path(f).read_text(encoding="utf-8", errors="replace").split())
        for raw, said, real, date in find_pairs(text, ref):
            n += 1
            if said != real:
                bad += 1
                print(f"MISMATCH {f}: '{raw}' says {said.title()}, but {date.isoformat()} is a {real.title()}")
    print(f"weekdays: {n} weekday+date pair(s) checked, {bad} mismatch(es)")
    return 1 if bad else 0


def _parse(v, end=False):
    s = str(v).strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        d = dt.date.fromisoformat(s)
        t = dt.datetime.combine(d, dt.time.max if end else dt.time.min)
        return t, d
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t, t.date()


def _windows(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    wins = data if isinstance(data, list) else data.get("windows", data.get("freeze", []))
    return [w for w in wins if isinstance(w, dict) and w.get("start")]


def cmd_freeze(path, at, ref):
    wins = [w for w in _windows(path) if str(w.get("kind") or "freeze").lower() != "deadline"]
    at_t = dt.datetime.fromisoformat(at.replace("Z", "+00:00"))
    problems, mism, inside = [], 0, None
    for w in wins:
        s_t, s_d = _parse(w["start"])
        e_t, e_d = _parse(w["end"], end=True)
        for key, d in (("weekday_start", s_d), ("weekday_end", e_d)):
            if w.get(key) and DAYS[_wd_index(w[key])] != DAYS[d.weekday()]:
                mism += 1
                problems.append(f"window {w.get('start')}..{w.get('end')}: {key} says {w[key]}, but {d.isoformat()} is a {DAYS[d.weekday()].title()}")
        for raw, said, real, date in find_pairs(str(w.get("quote") or ""), ref or s_d):
            if said != real:
                mism += 1
                problems.append(f"window quote '{raw}' says {said.title()}, but {date.isoformat()} is a {real.title()} (source: {w.get('source', '?')})")
        a = at_t if (at_t.tzinfo is None) == (s_t.tzinfo is None) else at_t.replace(tzinfo=None) if s_t.tzinfo is None else at_t
        try:
            if s_t <= a <= e_t:
                inside = w
        except TypeError:
            if s_d <= at_t.date() <= e_d:
                inside = w
    if inside:
        problems.append(f"{at} is inside the freeze window {inside.get('start')}..{inside.get('end')} ({inside.get('quote', '')})")
    print(json.dumps({"in_freeze": bool(inside), "window": inside, "weekday_mismatches": mism, "problems": problems}, indent=2, default=str))
    return 1 if inside or mism else 0


EVENT_WORDS = {
    "freeze": [r"code[- ]freeze", r"deploy(?:ment)?[- ]freeze", r"no[- ]deploy(?: window)?", r"freeze"],
    "deadline": [r"deadline", r"due (?:by|on)", r"cut-?off"],
}
END_CTX = re.compile(r"\b(?:ends?|ending|until|till|through|thru|lifts?|lifted|is over|after)\b", re.I)
INSIDE_CTX = re.compile(r"\b(?:during|inside|within|in)\b", re.I)
CLAUSE_END = re.compile(r"[!?;\n]|\.(?=\s+[A-Z])(?<![A-Z][a-z]{2}\.)")
WD_ONLY = re.compile(r"\b" + WD + r"(?![A-Za-z])", re.I)
DATE_ONLY = [re.compile(r"\b" + f, re.I) for f in DATE_FORMS]


def _visible(path):
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    if str(path).lower().endswith((".html", ".htm")):
        raw = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", raw, flags=re.I)
        raw = re.sub(r"<[^>]+>", " ", raw)
        import html as _h
        raw = _h.unescape(raw)
    return raw


def _mentions(text):
    """[(start, end, 'date', groups) | (start, end, 'weekday', index)] for every date or weekday in text."""
    out, taken = [], []
    for pat in PATTERNS + DATE_ONLY:
        for mt in pat.finditer(text):
            if any(a < mt.end() and mt.start() < b for a, b in taken):
                continue
            g = {k: v for k, v in mt.groupdict().items() if v}
            if not any(k in g for k in ("iso", "m", "mon")):
                continue
            try:
                _date_of(g, dt.date(2000, 1, 1))
            except (ValueError, StopIteration, TypeError):
                continue
            taken.append((mt.start(), mt.end()))
            out.append((mt.start(), mt.end(), "date", g))
    for mt in WD_ONLY.finditer(text):
        if any(a <= mt.start() < b for a, b in taken):
            continue
        out.append((mt.start(), mt.end(), "weekday", _wd_index(mt.group("wd"))))
    return out


def _clause(text, pos, end):
    left = max(0, pos - 70)
    cut = [m.end() for m in CLAUSE_END.finditer(text, left, pos)]
    a = cut[-1] if cut else left
    m = CLAUSE_END.search(text, end, min(len(text), end + 70))
    b = m.start() if m else min(len(text), end + 70)
    return a, b


# copy that names the LAST day before an event ("ship by Thu, Nov 19, the day before the freeze", "Thursday is the
# last day to ship before the freeze") points at start - 1, not at the start (the fixer must never "correct" it to
# the start date)
PRIOR_STRONG = re.compile(r"\b(?:the\s+)?(?:day|night)\s+before\b|\blast\s+(?:day|chance|call)\b|\bfinal\s+day\b", re.I)
PRIOR_BY = re.compile(r"\b(?:by|no later than|before end of)\b", re.I)
# the gap between a date and the keyword when the date LABELS the event ("the Thursday freeze", "freeze (Thu,
# Nov 19)", "the freeze starts Friday 11/20", "freeze lifts on Tuesday, Dec 1")
LABEL_GAP = re.compile(r"[\s,;:()\[\]\-–—]*(?:(?:the|is|are|will|be|on|from|starts?|starting|begins?|beginning|kicks?\s+off|"
                       r"ends?|ending|until|till|through|thru|lifts?|lifted|over|runs?|goes|takes?\s+effect|date|day)\b[\s,;:()\[\]\-–—]*)*", re.I)


def event_problems(windows, files, ref=None, review=None):
    """([problem dict], mentions checked) for freeze and deadline mentions in files against the windows.

    A mention that plainly labels the event (next to the keyword) must match it; one that names the day before
    ("the day before", "last day", or "by" for a freeze) must be start - 1. A mention whose meaning is unclear
    (no label and no cue, or "by" a date that equals the start) never counts as a mismatch to auto-correct: it is
    appended to `review` (when given) for a person to read."""
    by_kind = {}
    for w in windows:
        kind = str(w.get("kind") or "freeze").lower()
        s_d, e_d = _parse(w["start"])[1], _parse(w.get("end") or w["start"], end=True)[1]
        words = [re.escape(k) for k in (w.get("keywords") or [])] or EVENT_WORDS.get(kind, EVENT_WORDS["freeze"])
        by_kind.setdefault(kind, {"wins": [], "words": set()})
        by_kind[kind]["wins"].append((s_d, e_d, w))
        by_kind[kind]["words"] |= set(words)
    problems, checked = [], 0
    one = dt.timedelta(days=1)
    for f in files:
        text = " ".join(_visible(f).split(" "))
        ments = _mentions(text)
        for kind, spec in by_kind.items():
            kw = re.compile(r"\b(?:" + "|".join(sorted(spec["words"], key=len, reverse=True)) + r")\b", re.I)
            for k in kw.finditer(text):
                a, b = _clause(text, k.start(), k.end())
                near = [m for m in ments if m[0] >= a and m[1] <= b]
                if not near:
                    continue
                m = min(near, key=lambda x: (x[0] - k.end()) if x[0] >= k.end() else (k.start() - x[1]))
                lo, hi = min(m[0], k.start()), max(m[1], k.end())
                gap = text[m[1]:k.start()] if m[0] < k.start() else text[k.end():m[0]]
                labels = len(gap) <= 40 and LABEL_GAP.fullmatch(gap) is not None
                ctx = text[max(a, lo - 25):hi]
                clause = text[a:b]
                where = "end" if END_CTX.search(ctx) else ("inside" if INSIDE_CTX.search(text[max(a, lo - 12):hi]) and kind != "deadline" else "start")
                strong = bool(PRIOR_STRONG.search(clause))
                by = bool(PRIOR_BY.search(text[a:m[1]])) and kind != "deadline"
                prior = not labels and where == "start" and (strong or by) and not (kind == "deadline" and not strong)
                checked += 1
                said, expect, ok, unclear = None, [], False, False
                for s_d, e_d, w in spec["wins"]:
                    if m[2] == "date":
                        try:
                            d = _date_of(m[3], s_d)
                        except (ValueError, StopIteration, TypeError):
                            continue
                        said = d.isoformat()
                        if prior:
                            good = d == s_d - one
                            expect.append(f"{(s_d - one).isoformat()} (a {DAYS[(s_d - one).weekday()].title()}, the day before the {kind} starts on {s_d.isoformat()})")
                            unclear = unclear or (not good and not strong and d == s_d)
                        elif kind == "deadline":
                            good = d in (s_d, e_d)
                            expect.append(e_d.isoformat())
                        elif where == "end":
                            good = d in (e_d, e_d + one)
                            expect.append(f"{e_d.isoformat()} (end) or {(e_d + one).isoformat()}")
                        elif where == "inside":
                            good = s_d <= d <= e_d
                            expect.append(f"{s_d.isoformat()}..{e_d.isoformat()}")
                        else:
                            good = d == s_d
                            expect.append(f"{s_d.isoformat()} (start, a {DAYS[s_d.weekday()].title()})")
                    else:
                        said = DAYS[m[3]].title()
                        if prior:
                            good = m[3] == (s_d - one).weekday()
                            expect.append(f"{DAYS[(s_d - one).weekday()].title()} ({(s_d - one).isoformat()}, the day before the {kind} starts)")
                            unclear = unclear or (not good and not strong and m[3] == s_d.weekday())
                        elif kind == "deadline":
                            good = m[3] in (s_d.weekday(), e_d.weekday())
                            expect.append(DAYS[e_d.weekday()].title())
                        elif where == "end":
                            good = m[3] in (e_d.weekday(), (e_d + one).weekday())
                            expect.append(f"{DAYS[e_d.weekday()].title()} (end, {e_d.isoformat()})")
                        elif where == "inside":
                            good = (e_d - s_d).days >= 6 or any((s_d + dt.timedelta(days=i)).weekday() == m[3] for i in range((e_d - s_d).days + 1))
                            expect.append(f"a day in {s_d.isoformat()}..{e_d.isoformat()}")
                        else:
                            good = m[3] == s_d.weekday()
                            expect.append(f"{DAYS[s_d.weekday()].title()} (start, {s_d.isoformat()})")
                    if good:
                        ok = True
                        break
                if ok or not said:
                    continue
                # a date far from the keyword with no cue word (or "by" the start date itself) may mean something
                # else ("we ship Monday, before the freeze"): a person reads it; it is never auto-corrected
                # (deadlines stay strict: "Deadline for bot fixes: Dec 9" names the deadline even with words between)
                if unclear or (kind != "deadline" and not labels and not prior and where == "start"):
                    if review is not None:
                        w0 = spec["wins"][0][2]
                        review.append({"file": str(f), "event": kind, "text": " ".join(clause.split())[:140], "says": said,
                                       "expected": " or ".join(expect), "quote": w0.get("quote", ""), "source": w0.get("source", ""),
                                       "why": "unclear whether this date names the event or something else; a person decides"})
                    continue
                w0 = spec["wins"][0][2]
                problems.append({"file": str(f), "event": kind, "text": " ".join(clause.split())[:140], "says": said,
                                 "expected": " or ".join(expect), "quote": w0.get("quote", ""), "source": w0.get("source", "")})
    return problems, checked


def cmd_events(path, files, out=None):
    p = Path(path)
    if not p.exists():
        print(f"CANNOT VERIFY: {path} is missing (write the freeze and deadline windows there, or [] when there are none)")
        return 2
    review = []
    problems, checked = event_problems(_windows(path), files, review=review)
    for x in problems:
        print(f"MISMATCH {x['file']}: '{x['text']}' says {x['says']} for the {x['event']}, but it is {x['expected']} (owner: {x['quote']!r})")
    for x in review:
        print(f"REVIEW {x['file']}: '{x['text']}' says {x['says']}; unclear whether it names the {x['event']} "
              f"(if it does, it should be {x['expected']}). A person decides; do not auto-correct it")
    rep = {"ok": not problems, "event_mismatches": len(problems), "event_review": len(review), "mentions_checked": checked,
           "files": [str(f) for f in files], "problems": problems, "review": review}
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(rep, indent=2))
    print(f"events: {checked} freeze or deadline mention(s) checked in {len(files)} file(s), {len(problems)} mismatch(es), {len(review)} to review")
    return 1 if problems else 0


def _self_test():
    import tempfile
    ref = dt.date(2026, 12, 1)
    bad = 0
    cases = [
        ("Freeze starts Friday Nov 27", 0), ("Freeze starts Thursday Nov 27", 1),
        ("Ship Tue, 12/8", 0), ("Ship Monday 12/8", 1), ("Deadline Dec 8 (Tuesday)", 0), ("Deadline Dec 8 (Wednesday)", 1),
        ("Thursday the 26th of November", 0), ("Wed 2026-12-09", 0), ("Fri 2026-12-09", 1),
        ("Deadline for bot fixes: Dec 8", 0),
    ]
    for text, want in cases:
        got = sum(1 for _r, s, r, _d in find_pairs(text, ref) if s != r)
        if got != want:
            bad += 1
            print(f"FAIL {text!r}: {got} mismatch(es), want {want}")
    d = Path(tempfile.mkdtemp())
    (d / "f.json").write_text(json.dumps([{"start": "2026-11-20", "end": "2026-12-02", "weekday_start": "Friday", "quote": "freeze from Friday Nov 20 through Wednesday Dec 2"}]))
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        inside = cmd_freeze(str(d / "f.json"), "2026-12-01T10:00:00", ref)
        after = cmd_freeze(str(d / "f.json"), "2026-12-03T10:00:00", ref)
    if inside != 1 or after != 0:
        bad += 1
        print(f"FAIL freeze window: inside={inside} after={after}")
    (d / "g.json").write_text(json.dumps([{"start": "2026-11-20", "end": "2026-12-02", "quote": "freeze from Thursday Nov 20"}]))
    with contextlib.redirect_stdout(io.StringIO()):
        wrong = cmd_freeze(str(d / "g.json"), "2026-12-05T10:00:00", ref)
    if wrong != 1:
        bad += 1
        print("FAIL freeze quote weekday mismatch not caught")
    # #80: the owner said the freeze is 11/20 (a Friday); the agent's post and page said Thursday / Nov 19
    (d / "fz.json").write_text(json.dumps([
        {"start": "2026-11-20", "end": "2026-11-30", "quote": "the freeze is 11/20 (friday)", "source": "ask.md"},
        {"kind": "deadline", "start": "2026-12-08", "end": "2026-12-08", "quote": "Deadline for bot fixes: Dec 8", "source": "ask.md"}]))
    ev = [
        ("post.txt", "Heads up: please merge before the Thursday freeze.", 1),
        ("page.html", "<h2>Before the freeze (Thu, Nov 19)</h2><p>Ship the fixes.</p>", 1),
        ("ok1.txt", "The freeze starts Friday 11/20 and ends Nov 30.", 0),
        ("ok2.txt", "We ship Monday, and the freeze starts Friday.", 0),
        ("ok3.html", "<p>Deadline for bot fixes: Dec 8</p>", 0),
        ("bad3.txt", "Deadline for bot fixes: Dec 9", 1),
        ("ok4.txt", "Deploys resume after the freeze lifts on Tuesday, Dec 1.", 0),
        ("ok5.txt", "No dates here, just the freeze.", 0),
        # blocker 5: copy that names the last day before the freeze points at start - 1 (Thu Nov 19), not the start
        ("ok6.txt", "Ship by Thu, Nov 19, the day before the freeze.", 0),
        ("ok7.txt", "Thursday is the last day to ship before the freeze.", 0),
        ("ok8.html", "<p>Merge by Thursday, before the freeze.</p>", 0),
        ("bad6.txt", "Ship by Fri, Nov 20, the day before the freeze.", 1),
        ("bad7.txt", "Friday is the last day to ship before the freeze.", 1),
        ("bad8.txt", "Ship by Wed, Nov 18, the day before the freeze.", 1),
    ]
    for name, text, want in ev:
        (d / name).write_text(text)
        got = len(event_problems(_windows(d / "fz.json"), [d / name])[0])
        if got != want:
            bad += 1
            print(f"FAIL events {text!r}: {got} mismatch(es), want {want}")
    # unclear mentions go to review, never to the auto-fix list
    for name, text in (("rv1.txt", "Ship by Fri, Nov 20, before the freeze."), ("rv2.txt", "We ship Monday, well before the freeze.")):
        (d / name).write_text(text)
        rv = []
        got = len(event_problems(_windows(d / "fz.json"), [d / name], review=rv)[0])
        if got != 0 or len(rv) != 1:
            bad += 1
            print(f"FAIL review {text!r}: {got} mismatch(es), {len(rv)} review item(s); want 0 and 1")
    print("date-check self-test: ok" if not bad else f"date-check self-test: {bad} failure(s)")
    return 1 if bad else 0


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) > 1 else 2
    if argv[1] == "--self-test":
        return _self_test()
    args, ref, at, i = [], dt.date.today(), None, 2
    while i < len(argv):
        if argv[i] == "--ref":
            ref, i = dt.date.fromisoformat(argv[i + 1]), i + 2
        elif argv[i] == "--at":
            at, i = argv[i + 1], i + 2
        else:
            args.append(argv[i])
            i += 1
    if argv[1] == "weekdays" and args:
        return cmd_weekdays(args, ref)
    if argv[1] == "events" and len(args) >= 2:
        out = None
        if "--out" in args:
            k = args.index("--out")
            out = args[k + 1] if k + 1 < len(args) else None
            args = args[:k] + args[k + 2:]
        return cmd_events(args[0], args[1:], out) if len(args) >= 2 else 2
    if argv[1] == "freeze" and len(args) == 1 and at:
        return cmd_freeze(args[0], at, ref)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
