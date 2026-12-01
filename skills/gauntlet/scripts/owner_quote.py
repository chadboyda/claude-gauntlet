#!/usr/bin/env python3
"""Check that an "owner OK" quote is the owner's own words, given AFTER the thing it approves (stdlib only).

Where owner words live:
  ask.md        the verbatim ask first, then appended blocks, each opened by a header line
                    ## <kind> | <who> | <ISO time> [| <link or item id>]
                for example "## follow-up | owner | 2026-12-01T10:22:00-06:00 | <thread link>". Only blocks whose
                <who> is "owner" (or "owner (<name>)") count, and never a block of kind reading, restatement, plan,
                note or proposal. The text before the first header is the original ask: it asks FOR things, so it never
                counts as an OK. Stakeholder blocks, agent or orchestrator blocks and lines with no header never count.
                An owner block counts only when its time is at or after the run start (RUN/.started) and not in the
                future: a block stamped before the run or ahead of now is rejected.
  answers.json  the owner's answers to decision cards: [{card, answer, at}] (at = ISO time the answer came in; an
                answer with no time, or a time before the run start or in the future, never counts).
  cards.json    the decision cards the run made: [{id, question, created_at, items?, url?, refs?}] (created_at at or
                after the run start). A card proposes the items it lists, or a share it names in url / refs.

Proposals (the thing an OK approves) are read from the run's own files, never taken from the item's word:
  - an ask.md block "## proposal | <orchestrator or agent> | <ISO time> | <item id>" whose time equals the item's
    proposed_at (within 60 s), at or after the run start, that names the item id. The OK must be an owner block
    written AFTER it in ask.md (file order: ask.md is append-only, so a back-dated proposal appended later cannot
    reach an earlier owner line) with a time at or after it, or an owner answer whose `at` is at or after it;
  - a decision card in cards.json (the item's `card`, or a card whose created_at equals proposed_at and lists the
    item). The OK must then be the owner's answer TO THAT CARD, given at or after the card's created_at.
  proposed_at before the run start, or with no matching proposal, never passes.

References (a share, a phone-screen budget): with refs, the OK must point to what it approves. From ask.md, the quote
must be a WHOLE line or a whole sentence of an owner block (never a fragment of one), and that line or sentence names
one of the refs (the published page's url or link, or the budget), or the block's header link does. From answers.json,
it must be the whole answer (or a whole sentence of it) to a card in cards.json that names a ref. Either way it came at
or after `after` (the owner entry's published_at, or the run start).

Negations: an OK is a yes. A quote that starts with a negation, or has one before it in the same sentence ("Please don't
cut the CSV export" quoted as "cut the CSV export"), never passes; for a share or budget OK, a negation anywhere in the
quoted line or sentence fails too ("https://... is not ready, do not ship it"; also "wait", "stop", "without", "not yet").
"No problem" and "no worries" are not negations. When the owner's yes carries a "no", make a decision card for that share
and quote the owner's answer to it.

Matching ignores case, spacing, curly vs straight quotes and surrounding punctuation. A quote of three words or
fewer must equal a whole line or a whole answer ("yes" passes only as a full answer); a longer one may be part of a
line. A quote that also appears in the original ask never passes (the ask asking FOR the item is not an OK).

Usage:
  owner_quote.py --self-test
  owner_quote.py RUN_DIR "quote" --item ID [--after ISO] [--card ID]    an OK for a proposed item
  owner_quote.py RUN_DIR "quote" --after ISO --ref TEXT [--ref TEXT]... an OK that names what it approves
  exit 0 when the quote passes, 1 when not
"""
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "—": "-", "–": "-"})
HEADER = re.compile(r"^\s*#{1,6}\s*(?P<kind>[A-Za-z][\w -]*?)\s*\|\s*(?P<who>[^|]+?)\s*\|\s*(?P<at>\d{4}-\d{2}-\d{2}[^|\s]*)\s*(?:\|(?P<ref>.*))?$")
NOT_WORDS = {"reading", "restatement", "plan", "note", "notes", "summary", "log", "proposal"}
SKEW = dt.timedelta(minutes=5)      # clock skew allowed for "not in the future"
MATCH_WINDOW = dt.timedelta(seconds=60)


def norm(s):
    s = str(s or "").translate(_QUOTES).lower()
    s = re.sub(r"\s+", " ", s).strip()
    return s.strip(" \"'`.,;:!?()[]*_>-")


def parse_time(v):
    """An aware datetime from an ISO date or date-time (naive values are read as local time), or None."""
    if v is None or v == "":
        return None
    if isinstance(v, dt.datetime):
        t = v
    elif isinstance(v, (int, float)):
        t = dt.datetime.fromtimestamp(v)
    else:
        s = str(v).strip().replace("Z", "+00:00")
        try:
            t = dt.datetime.fromisoformat(s)
        except ValueError:
            try:
                t = dt.datetime.combine(dt.date.fromisoformat(s[:10]), dt.time.min)
            except ValueError:
                return None
    return t if t.tzinfo else t.astimezone()


def started_at(run_dir):
    """The run start as an aware datetime: the earliest of RUN/.started's mtime and birth time, or None."""
    p = Path(run_dir).expanduser() / ".started" if run_dir else None
    if not p or not p.exists():
        return None
    st = p.stat()
    ts = min([st.st_mtime] + ([st.st_birthtime] if getattr(st, "st_birthtime", None) else []))
    return dt.datetime.fromtimestamp(ts).astimezone()


def _now(now=None):
    return (parse_time(now) if now else dt.datetime.now().astimezone())


def is_owner(who):
    return bool(re.match(r"^\s*owner\b", str(who or ""), re.I))


def ask_blocks(ask_p):
    """(original ask text, [{idx, label, who, kind, at, ref, lines}]) from ask.md, in file order."""
    if not ask_p.exists():
        return "", []
    original, blocks, cur = [], [], None
    for i, line in enumerate(ask_p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        m = HEADER.match(line)
        if m:
            cur = {"idx": len(blocks), "label": f"{ask_p.name}:{i}", "who": m["who"].strip(), "kind": m["kind"].strip().lower(),
                   "at": parse_time(m["at"]), "ref": (m["ref"] or "").strip(), "lines": []}
            blocks.append(cur)
        elif cur is None:
            original.append(line)
        elif line.strip():
            cur["lines"].append((f"{ask_p.name}:{i}", line))
    return "\n".join(original), blocks


def _rows(path, keys):
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for k in keys:
            if isinstance(data.get(k), list):
                return data[k]
        return [data]
    return []


def _answers(ans_p):
    out = []
    for j, r in enumerate(_rows(ans_p, ("answers", "items")), 1):
        if not isinstance(r, dict):
            continue  # a bare string has no card and no time: it cannot be tied to what it approves
        if r.get("who") and not is_owner(r.get("who")):
            continue
        text = next((str(r[k]) for k in ("answer", "quote", "text", "ok_quote") if r.get(k)), "")
        if text:
            out.append({"label": f"{ans_p.name}#{j}", "card": str(r.get("card") or ""), "at": parse_time(r.get("at") or r.get("answered_at")), "text": text})
    return out


def cards(run):
    """{card id: card dict} from RUN/cards.json (or RUN/review/cards.json)."""
    out = {}
    for p in (run / "cards.json", run / "review" / "cards.json"):
        for c in _rows(p, ("cards", "items")):
            if isinstance(c, dict) and c.get("id"):
                out.setdefault(str(c["id"]), c)
    return out


def _match(q, text, short):
    t = norm(text)
    if not t:
        return False
    if short:
        bare = norm(re.sub(r"^[^:]{1,40}:\s*", "", str(text)))
        return q in (t, bare)
    return q in t


def _names(text, token):
    return bool(token) and re.search(r"(?<![\w-])" + re.escape(str(token)) + r"(?![\w-])", str(text or ""), re.I) is not None


def _has_ref(text, refs):
    t = str(text or "")
    for r in refs or []:
        if isinstance(r, re.Pattern):
            if r.search(t):
                return True
        elif r and len(norm(r)) >= 8 and norm(r) in norm(t):   # a short ref ("thread") names nothing
            return True
    return False


# a negation in the same sentence before (or, for a share or budget OK, anywhere in) the quoted words turns an OK
# into a refusal: "https://… is not ready, do not ship it" quoted as "do not ship it" (G14, blocker 3)
_NEG = (r"not|no(?!\s+(?:problem|worries|objections?|issues?|concerns?)\b)|never|don'?t|doesn'?t|isn'?t|aren'?t|wasn'?t|won'?t|"
        r"can'?t|cannot|shouldn'?t|mustn'?t|nope|nah|hold off|neither|nor")
NEGATION = re.compile(r"(?<![\w'])(?:" + _NEG + r")(?![\w'])", re.I)
# a share or budget OK is stricter: "wait", "stop" and "without" also turn it into a no
NEGATION_SHARE = re.compile(r"(?<![\w'])(?:" + _NEG + r"|wait|stop|without|not yet)(?![\w'])", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")


def _units(text):
    """The whole line and each of its sentences (split at . ! ? ; followed by a space, so urls stay whole)."""
    t = str(text or "")
    return [t] + [x for x in SENTENCE_END.split(t) if x.strip() and x.strip() != t.strip()]


def _whole_unit(q, text):
    """The line or sentence of text that the normalized quote q equals in full, or None."""
    return next((u for u in _units(text) if norm(u) == q), None)


def _negated(q, text, whole):
    """True when a negation precedes the quote in its sentence (or, with whole, appears anywhere in the quoted unit)."""
    for u in _units(text):
        nu = norm(u)
        if not nu or q not in nu:
            continue
        neg = NEGATION_SHARE if whole else NEGATION
        before = nu[:nu.index(q)]
        if neg.search(before) or neg.match(q) or (whole and neg.search(q)):
            return True
    neg = NEGATION_SHARE if whole else NEGATION
    return bool(neg.match(q) or (whole and neg.search(q)))


def _in_window(t, started, now):
    """None when t is usable, else why not."""
    if t is None:
        return "it has no time"
    if started is not None and t < started:
        return f"it is dated {t.isoformat()}, before the run started ({started.isoformat()})"
    if t > now + SKEW:
        return f"it is dated {t.isoformat()}, in the future"
    return None


def owner_words(run_dir, ask=None, answers=None, now=None):
    """Every piece of owner text a fact may quote: [(label, text, at, kind)] where kind is 'ask' (the original ask:
    the owner's own words, before the run), 'block' or 'answer' (both at or after the run start, not in the future)."""
    run = Path(run_dir).expanduser()
    ask_p = Path(ask).expanduser() if ask else run / "ask.md"
    ans_p = Path(answers).expanduser() if answers else run / "answers.json"
    started, nw = started_at(run), _now(now)
    original, blocks = ask_blocks(ask_p)
    out = [(f"{ask_p.name} (original ask)", l, None, "ask") for l in original.splitlines() if l.strip()]
    if started is None:
        return out
    for b in blocks:
        if is_owner(b["who"]) and b["kind"] not in NOT_WORDS and _in_window(b["at"], started, nw) is None:
            out += [(lab, l, b["at"], "block") for lab, l in b["lines"]]
    cs = cards(run)
    for a in _answers(ans_p):
        if _in_window(a["at"], started, nw) is None:
            q = str((cs.get(a["card"]) or {}).get("question") or "")
            out.append((a["label"], f"{a['text']} {q}".strip(), a["at"], "answer"))
    return out


def find_proposal(run, blocks, item, after_t, card, started, now):
    """(proposal, why). proposal = {kind: 'block'|'card', at, idx?, card?, label}."""
    if not item:
        return None, "no item id to match a proposal against"
    if started is None:
        return None, "the run has no .started marker, so no proposal can be shown to come after the run started"
    tried = []
    if after_t is not None:
        if after_t < started:
            return None, f"proposed_at {after_t.isoformat()} is before the run started ({started.isoformat()})"
        if after_t > now + SKEW:
            return None, f"proposed_at {after_t.isoformat()} is in the future"
        for b in blocks:
            if b["kind"] != "proposal" or is_owner(b["who"]) or b["at"] is None:
                continue
            if abs(b["at"] - after_t) > MATCH_WINDOW:
                continue
            if not (_names(b["ref"], item) or any(_names(l, item) for _x, l in b["lines"])):
                tried.append(f"{b['label']} does not name item {item}")
                continue
            why = _in_window(b["at"], started, now)
            if why:
                tried.append(f"{b['label']}: {why}")
                continue
            return {"kind": "block", "at": b["at"], "idx": b["idx"], "label": b["label"]}, ""
    cs = cards(run)
    for cid, c in cs.items():
        ct = parse_time(c.get("created_at"))
        listed = [str(x) for x in (c.get("items") or [])]
        mine = (card and cid == str(card)) or (str(item) in listed and after_t is not None and ct is not None and abs(ct - after_t) <= MATCH_WINDOW)
        if not mine:
            continue
        if listed and str(item) not in listed:
            tried.append(f"card {cid} does not list item {item}")
            continue
        why = _in_window(ct, started, now)
        if why:
            tried.append(f"card {cid}: {why}")
            continue
        return {"kind": "card", "at": ct, "card": cid, "label": f"cards.json card {cid}"}, ""
    if card and card not in cs:
        tried.append(f"card {card} is not in cards.json")
    what = f"proposed_at {after_t.isoformat()}" if after_t else f"card {card}" if card else "no proposed_at or card"
    return None, (f"no proposal matches {what} for item {item}: write it as a '## proposal | orchestrator | <time> | {item}' "
                  f"block in ask.md (or a card in cards.json) when it is put to the owner" + (f" ({'; '.join(tried)})" if tried else ""))


def check(quote, run_dir, ask=None, answers=None, after=None, card=None, item=None, refs=None, now=None, info=None):
    """(ok, why) for one ok_quote.

    item: the id of the proposed item (scope item, constraint, facts row) whose proposal is read from ask.md or
    cards.json; after: its proposed_at. refs: what the OK must name (urls, links, the budget) instead of a proposal;
    after: the time it must come after (published_at, or the run start). info: a dict that, on a pass, gets what
    matched ({kind: 'answer', answer} or {kind: 'block', block, unit})."""
    q = norm(quote)
    if not q:
        return False, "no ok_quote"
    run = Path(run_dir).expanduser()
    ask_p = Path(ask).expanduser() if ask else run / "ask.md"
    ans_p = Path(answers).expanduser() if answers else run / "answers.json"
    short = len(q.split()) <= 3
    nw = _now(now)
    started = started_at(run)
    original, blocks = ask_blocks(ask_p)
    owner_blocks = [b for b in blocks if is_owner(b["who"]) and b["kind"] not in NOT_WORDS]
    ans = _answers(ans_p)
    if not owner_blocks and not ans:
        return False, (f"no owner words to match against: {ask_p.name} has no '## <kind> | owner | <ISO time>' block "
                       f"and {ans_p.name} has no answers (the original ask, readings and stakeholder lines never count)")
    if any(_match(q, l, short) for l in original.splitlines()) or (not short and q in norm(original)):
        return False, f"ok_quote is the original ask in {ask_p.name}, which asked for the work; it is not an OK given after the item was proposed"
    if started is None:
        return False, f"{run}/.started is missing, so no owner OK can be shown to come after the run started"
    after_t = parse_time(after)
    if after is not None and after != "" and after_t is None:
        return False, f"time {after!r} is not an ISO date or time"

    # what the OK approves: a proposal read from the run's files, or the refs it must name
    prop = None
    if refs:
        if after_t is None:
            return False, "no time to come after (published_at, or the run start)"
        if after_t < started:
            after_t = started
    else:
        prop, why = find_proposal(run, blocks, item, after_t, card, started, nw)
        if not prop:
            return False, why
        after_t = prop["at"]

    cs = cards(run)
    seen = []
    for a in ans:
        if not _match(q, a["text"], short):
            continue
        if refs and not _whole_unit(q, a["text"]):
            seen.append(f"{a['label']} (the OK for a share or budget must quote the whole answer or a whole sentence of it)")
            continue
        if _negated(q, a["text"], bool(refs)):
            seen.append(f"{a['label']} (a negation in the same sentence: the owner said no)")
            continue
        bad = _in_window(a["at"], started, nw)
        if bad:
            seen.append(f"{a['label']} ({bad})")
            continue
        if prop and prop["kind"] == "card":
            if a["card"] != prop["card"]:
                seen.append(f"{a['label']} (an answer to card {a['card'] or '?'}, not to card {prop['card']} that proposed it)")
                continue
        if refs:
            c = cs.get(a["card"]) or {}
            if not _has_ref(json.dumps(c), refs):
                seen.append(f"{a['label']} (card {a['card'] or '?'} in cards.json does not name what it approves: {_refs_text(refs)})")
                continue
        if a["at"] < after_t:
            seen.append(f"{a['label']} (at {a['at'].isoformat()}, before {after_t.isoformat()})")
            continue
        if info is not None:
            info.update(kind="answer", answer=a)
        return True, f"matches {a['label']} (owner answer at {a['at'].isoformat()}, after {after_t.isoformat()})"
    for b in owner_blocks:
        if refs:
            # a share or budget OK is a whole line or sentence of the block, and that line names what it approves
            # (or the block's header link does); a fragment ("do not ship it") never passes
            unit = next(((lab, u) for lab, l in b["lines"] for u in [_whole_unit(q, l)] if u), None)
            if not unit:
                frag = next((lab for lab, l in b["lines"] if _match(q, l, short)), None)
                if frag:
                    seen.append(f"{frag} (the OK for a share or budget must quote a whole line or sentence, not a fragment of it)")
                continue
            hit, text = unit
            if _negated(q, text, True):
                seen.append(f"{hit} (it holds a negation: the owner said no, or not yet)")
                continue
            if not (_has_ref(text, refs) or _has_ref(b["ref"], refs)):
                seen.append(f"{hit} (that line does not name what it approves: {_refs_text(refs)}; neither does the block's header link)")
                continue
        else:
            hit = next((lab for lab, l in b["lines"] if _match(q, l, short)), None)
            if not hit and not short and q in norm(" ".join(l for _x, l in b["lines"])):
                hit = b["label"]
            if not hit:
                continue
            if any(_negated(q, l, False) for _x, l in b["lines"] if q in norm(l)):
                seen.append(f"{hit} (a negation comes before the quoted words in the same sentence: the owner said no)")
                continue
        bad = _in_window(b["at"], started, nw)
        if bad:
            seen.append(f"{hit} ({bad})")
            continue
        if prop and prop["kind"] == "card":
            if not (b["kind"] == "answer" and _names(b["ref"], prop["card"])):
                seen.append(f"{hit} (not the owner's answer to card {prop['card']} that proposed it)")
                continue
        if prop and prop["kind"] == "block" and b["idx"] <= prop["idx"]:
            seen.append(f"{hit} (it is above the proposal {prop['label']} in ask.md, so it was written before the proposal)")
            continue
        if b["at"] < after_t:
            seen.append(f"{hit} (at {b['at'].isoformat()}, before {after_t.isoformat()})")
            continue
        if info is not None:
            info.update(kind="block", block=b, unit=text if refs else None)
        return True, f"matches {hit} (owner {b['kind']} at {b['at'].isoformat()}, after {after_t.isoformat()})"
    if seen:
        return False, f"ok_quote matches owner words that cannot approve this: {'; '.join(seen)}"
    return False, (f"ok_quote is not the owner's words: no owner block of {ask_p.name} and no answer in {ans_p.name} "
                   f"matches \"{str(quote)[:80]}\" (the original ask, readings and stakeholder lines never count)")


# an OK to share must say to share it: "looks good" alone approves the work, not sending it to other people
SHARE_VERB = re.compile(r"(?<![\w'])(?:shar(?:e|es|ed|ing)|sen(?:d|ds|t|ding)|post(?:s|ed|ing)?|ship(?:s|ped|ping)?|"
                        r"go[\s-]+ahead|good to go)(?![\w'])", re.I)


def share_check(quote, run_dir, after, refs, ask=None, answers=None, now=None):
    """(ok, why) for an OK to share a copy with people other than the owner (G14). On top of check(quote, refs=...):
      - the whole owner block that holds the quote has no negation ("wait", "stop", "not yet", "do not ..."), nor
        does the whole answer;
      - a quote from an ask.md block says to share it (share, send, post, ship, go ahead); an answer passes only as
        the answer to a card made for that share (check() already requires the card to name the copy);
      - no LATER owner block or answer that names the same copy holds a negation: the newest owner word on that
        copy decides (quote the newer OK when the owner said yes again)."""
    info = {}
    ok, why = check(quote, run_dir, ask=ask, answers=answers, after=after, refs=refs, now=now, info=info)
    if not ok:
        return ok, why
    run = Path(run_dir).expanduser()
    ask_p = Path(ask).expanduser() if ask else run / "ask.md"
    ans_p = Path(answers).expanduser() if answers else run / "answers.json"
    _original, blocks = ask_blocks(ask_p)
    if info["kind"] == "block":
        b = info["block"]
        neg = next((l for _lab, l in b["lines"] if NEGATION_SHARE.search(norm(l))), None)
        if neg is not None:
            return False, (f"{b['label']}: the owner block that holds the quote also says {neg.strip()[:80]!r} (a negation, wait, stop "
                           f"or not yet): the owner did not clearly OK the share. Put a decision card for the share and quote the answer")
        if not SHARE_VERB.search(str(info.get("unit") or "")):
            return False, (f"{b['label']}: the quoted words approve the work but do not say to share it (no share, send, post, ship "
                           f"or go ahead): \"looks good\" is not an OK to share. Put a decision card for the share and quote the answer")
        t0, idx0 = b["at"], b["idx"]
    else:
        a = info["answer"]
        if NEGATION_SHARE.search(norm(a["text"])):
            return False, f"{a['label']}: the owner's answer holds a negation, wait, stop or not yet: it is not an OK to share"
        t0, idx0 = a["at"], None
    cs = cards(run)
    for b in blocks:
        if not is_owner(b["who"]) or b["kind"] in NOT_WORDS:
            continue
        later = (idx0 is not None and b["idx"] > idx0) or (b["at"] is not None and t0 is not None and b["at"] > t0)
        if not later:
            continue
        names = _has_ref(b["ref"], refs) or any(_has_ref(l, refs) for _x, l in b["lines"])
        neg = next((l for _x, l in b["lines"] if NEGATION_SHARE.search(norm(l))), None)
        if names and neg is not None:
            return False, (f"{b['label']}: a later owner block on {_refs_text(refs)} says {neg.strip()[:80]!r}; the newest owner word "
                           f"on that copy decides, and it is not a yes")
    for a in _answers(ans_p):
        if info["kind"] == "answer" and a["label"] == info["answer"]["label"]:
            continue
        if a["at"] is None or t0 is None or a["at"] <= t0:
            continue
        c = cs.get(a["card"]) or {}
        if (_has_ref(json.dumps(c), refs) or _has_ref(a["text"], refs)) and NEGATION_SHARE.search(norm(a["text"])):
            return False, (f"{a['label']}: a later owner answer on {_refs_text(refs)} says {a['text'][:80]!r}; the newest owner word "
                           f"on that copy decides, and it is not a yes")
    return True, why


def _refs_text(refs):
    return " or ".join(r.pattern if isinstance(r, re.Pattern) else str(r) for r in refs)


def _self_test():
    import tempfile
    d = Path(tempfile.mkdtemp())
    st = dt.datetime(2026, 12, 1, 8, 30, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
    (d / ".started").write_text("")
    os.utime(d / ".started", (st.timestamp(), st.timestamp()))
    now = "2026-12-01T13:00:00-06:00"
    (d / "ask.md").write_text(
        "Build the partner page with a CSV export button.\n"
        "Keep the weekly email digest.\n\n"
        "## follow-up | owner | 2026-12-01T08:00:00-06:00 | thread\n"
        "drop the banner tagline\n\n"
        "## follow-up | owner | 2026-12-01T09:00:00-06:00 | thread\n"
        "Also add a PDF export button to the partner page.\n\n"
        "## reading | orchestrator | 2026-12-01T09:05:00-06:00\n"
        "we will cut the weekly email digest for now\n\n"
        "## follow-up | stakeholder (Sam) | 2026-12-01T09:30:00-06:00 | thread\n"
        "> stakeholder (Sam): sure, cut it\n\n"
        "## proposal | orchestrator | 2026-12-01T09:45:00-06:00 | s1\n"
        "cut the CSV export (s1) for now?\n\n"
        "## follow-up | owner | 2026-12-01T10:00:00-06:00 | thread\n"
        "OK, cut the CSV export for now, we can add it later.\n\n"
        "## proposal | orchestrator | 2026-12-01T08:45:00-06:00 | s2\n"
        "back-dated proposal appended after the owner's 09:00 line\n\n"
        "## follow-up | owner | 2026-12-01T12:30:00-06:00 | https://pages.example/a\n"
        "the pricing table on the other page looks good, ship it\n"
        "https://pages.example/a looks good, share it with the team\n\n"
        "## follow-up | owner | 2030-01-01T09:00:00-06:00 | thread\n"
        "from the future: cut everything\n\n"
        "## follow-up | owner | 2026-12-01T12:40:00-06:00 | thread\n"
        "make the hero image bigger please\n"
        "fine, 12 phone screens is OK for this page\n\n"
        "## proposal | orchestrator | 2026-12-01T12:41:00-06:00 | s3\n"
        "cut the CSV export (s3)?\n\n"
        "## follow-up | owner | 2026-12-01T12:42:00-06:00 | thread\n"
        "Please don't cut the CSV export, we need it.\n"
        "No problem, remove the footer link though.\n\n"
        "## follow-up | owner | 2026-12-01T12:50:00-06:00 | thread\n"
        "https://pages.example/a is not ready, do not ship it\n"
        "https://pages.example/a is ready. Share it with the team!\n")
    (d / "answers.json").write_text(json.dumps([
        {"card": "c1", "answer": "Yes", "at": "2026-12-01T11:00:00-06:00"},
        {"card": "c2", "answer": "Drop the weekly email; keep the daily one.", "at": "2026-12-01T11:05:00-06:00"},
        {"card": "c3", "answer": "Approved", "at": "2026-12-01T11:10:00-06:00"},
        {"card": "c4", "answer": "No", "at": "2026-12-01T11:25:00-06:00"},
        {"card": "c5", "answer": "No, not yet", "at": "2026-12-01T11:35:00-06:00"}]))
    (d / "cards.json").write_text(json.dumps([
        {"id": "c1", "question": "Cut the CSV export?", "items": ["s1"], "created_at": "2026-12-01T10:30:00-06:00"},
        {"id": "c2", "question": "Drop the weekly email?", "items": ["k1"], "created_at": "2026-12-01T10:40:00-06:00"},
        {"id": "c3", "question": "Share https://pages.example/b with the team?", "url": "https://pages.example/b", "created_at": "2026-12-01T11:00:00-06:00"},
        {"id": "c4", "question": "Cut the weekly email?", "items": ["s4"], "created_at": "2026-12-01T11:20:00-06:00"},
        {"id": "c5", "question": "Share https://pages.example/c with the team?", "url": "https://pages.example/c", "created_at": "2026-12-01T11:30:00-06:00"}]))
    P, B = "2026-12-01T09:45:00-06:00", "2026-12-01T08:45:00-06:00"
    cases = [
        # (quote, after, card, item, refs, want)
        ("Build the partner page with a CSV export button", P, None, "s1", None, False),   # the ask itself
        ("we will cut the weekly email digest for now", P, None, "s1", None, False),       # an orchestrator reading
        ("sure, cut it", P, None, "s1", None, False),                                      # a stakeholder line
        ("cut the CSV export for now", P, None, "s1", None, True),                         # owner OK after the proposal
        ("“cut the csv export   for now”", P, None, "s1", None, True),
        ("cut the CSV export for now", P, None, "s9", None, False),                        # the proposal is for s1, not s9
        ("cut the CSV export for now", "2026-12-01T09:50:00-06:00", None, "s1", None, False),  # no proposal at that time
        ("cut the CSV export for now", None, None, "s1", None, False),                     # no proposed_at and no card
        ("drop the banner tagline", P, None, "s1", None, False),                           # owner words before the run
        # #3: proposed_at backdated, or a back-dated proposal block appended later
        ("Also add a PDF export button to the partner page", "2026-12-01T08:00:00-06:00", None, "s2", None, False),
        ("Also add a PDF export button to the partner page", B, None, "s2", None, False),
        ("from the future: cut everything", P, None, "s1", None, False),                   # owner block in the future
        # decision cards: only the answer to the card that proposed the item
        ("yes", None, "c1", "s1", None, True),
        ("yes", None, "c1", "s7", None, False),                                            # c1 does not list s7
        ("yes", None, "c9", "s1", None, False),                                            # no such card
        ("drop the weekly email", None, "c2", "k1", None, True),
        ("drop the weekly email", None, "c1", "s1", None, False),                          # an answer to another card
        ("the owner agreed to cut it", P, None, "s1", None, False),
        ("", P, None, "s1", None, False),
        # #4: an OK for a share must name what it approves
        ("looks good, ship it", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/zzz"], False),
        ("https://pages.example/a looks good, share it with the team", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], True),
        ("the pricing table on the other page looks good, ship it", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], True),
        ("approved", "2026-12-01T11:00:00-06:00", None, None, ["https://pages.example/b"], True),
        ("approved", "2026-12-01T11:00:00-06:00", None, None, ["https://pages.example/a"], False),
        ("looks good, share it with the team", "2026-12-01T13:00:00-06:00", None, None, ["https://pages.example/a"], False),  # before the share
        # screens: the OK names the budget
        ("make the hero image bigger please", None, None, None, [re.compile(r"\b26\b[^.\n]{0,30}screen", re.I)], False),
        ("fine, 12 phone screens is OK for this page", None, None, None, [re.compile(r"\b12\b[^.\n]{0,30}screen", re.I)], False),  # no after
        ("fine, 12 phone screens is OK for this page", st.isoformat(), None, None, [re.compile(r"\b12\b[^.\n]{0,30}screen", re.I)], True),
        # blocker 3: a share OK is a whole line or sentence, and never a negated one
        ("do not ship it", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], False),
        ("https://pages.example/a is not ready, do not ship it", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], False),
        ("is not ready, do not ship it", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], False),
        ("looks good, share it with the team", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], False),  # a fragment
        ("https://pages.example/a is ready", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], True),       # a whole sentence naming the url
        ("Share it with the team!", "2026-12-01T12:00:00-06:00", None, None, ["https://pages.example/a"], False),  # sentence does not name the url
        ("no, not yet", "2026-12-01T11:00:00-06:00", None, None, ["https://pages.example/c"], False),             # a card answer that says no
        # negations on item OKs
        ("cut the CSV export", "2026-12-01T12:41:00-06:00", None, "s3", None, False),       # "Please don't cut the CSV export"
        ("remove the footer link though", "2026-12-01T12:41:00-06:00", None, "s3", None, True),  # "No problem, ..." is not a no
        ("no", None, "c4", "s4", None, False),                                             # the answer "No" is a refusal
    ]
    bad = 0
    for q, after, card, item, refs, want in cases:
        ok, why = check(q, d, after=after, card=card, item=item, refs=refs, now=now)
        if ok != want:
            bad += 1
            print(f"FAIL {q!r} after={after} card={card} item={item}: got {ok} ({why})")
    e = Path(tempfile.mkdtemp())
    ok, why = check("cut the CSV export", e, after=P, item="s1", now=now)
    if ok or "no owner words" not in why:
        bad += 1
        print(f"FAIL empty run dir: {ok} {why}")
    (e / "ask.md").write_text((d / "ask.md").read_text())
    ok, why = check("cut the CSV export for now", e, after=P, item="s1", now=now)
    if ok or ".started" not in why:
        bad += 1
        print(f"FAIL no .started: {ok} {why}")
    print("owner_quote self-test: ok" if not bad else f"owner_quote self-test: {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--self-test":
        sys.exit(_self_test())
    if len(sys.argv) >= 3:
        args, opts, refs, i = sys.argv[1:], {}, [], 0
        pos = []
        while i < len(args):
            if args[i] in ("--after", "--card", "--item", "--ref") and i + 1 < len(args):
                if args[i] == "--ref":
                    refs.append(args[i + 1])
                else:
                    opts[args[i]] = args[i + 1]
                i += 2
            else:
                pos.append(args[i])
                i += 1
        if len(pos) == 2:
            ok, why = check(pos[1], pos[0], after=opts.get("--after"), card=opts.get("--card"), item=opts.get("--item"), refs=refs or None)
            print(("ok   " if ok else "FAIL ") + why)
            sys.exit(0 if ok else 1)
    print(__doc__)
    sys.exit(2)
