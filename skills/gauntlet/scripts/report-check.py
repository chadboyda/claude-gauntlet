#!/usr/bin/env python3
"""Gate the orchestrator's own report: did the main session really look, and did the publish read back clean? (stdlib only)

Usage:
  report-check.py --self-test
  report-check.py RUN_DIR [--result RESULT.json] [--require-publish]
  report-check.py RUN_DIR --may-share stakeholders --ok-quote "<the owner's words>" [--text FILE]...
                           before ANY share or post to people other than the owner: exit 0 only when the owner
                           already has a read-back-clean copy (an audience "owner" entry in published.json with its
                           published_at) and the quote is the owner's OK given AFTER that published_at: an owner
                           follow-up block in ask.md or an owner answer in answers.json (owner_quote.py) that
                           names what it approves: a WHOLE line or sentence of an owner block that names the owner
                           copy's url or link (or whose block header link does), with no negation in it ("... is not
                           ready, do not ship it" never passes, and neither does the fragment "do not ship it"), or
                           the whole answer to a card in cards.json whose url or refs name that copy. On top
                           (owner_quote.share_check): the WHOLE owner block holding the quote has no negation, wait,
                           stop or not yet (nor does the whole answer); a quote from a block says to share it (share,
                           send, post, ship, go ahead: "looks good" alone is not an OK to share); and no LATER owner
                           block or answer naming that copy holds a negation (the newest owner word on it decides).
                           The original ask, readings and stakeholder lines never count (G14: owner first, then the
                           OK, then stakeholders). --text: the post or page text about to go out; its freeze and
                           deadline mentions are checked against the run's freeze.json (date-check.py events)

Reads:
  RUN/review/result.json   the workflow result, saved verbatim by the orchestrator (its must_open list), or --result
  RUN/review/opened.json   what the orchestrator opened: a list (or {"opened": [...]}) of
                           {path, sha256, note, ok} appended after reading each PNG at full size
  RUN/review/published.json  optional (required with --require-publish): a list (or {"published": [...]}) of
                           {url, readback, diff_report, audience, published_at, owner_ok?, kind?, text?} for every
                           page published or post made (G14). audience is "owner" or who else saw it
                           ("stakeholders", "channel", "public", a name); published_at is the ISO time it went out;
                           kind is "page" (default) or "post" (a chat or thread post); text is the visible text
                           that went out (required for a post)

Fails (exit 1) when:
  - must_open is missing or empty while the run produced images (RUN/review/index.html references PNGs);
  - a must_open PNG does not exist, has no opened entry, or changed after it was opened (sha256 differs);
  - an opened entry has a vague note (fewer than 5 distinct words) or ok is not true (an image judged bad goes
    back as a finding, then is opened again after the fix);
  - a published entry has no read-back file, no diff report, a diff report that is not ok, or a read-back older
    than the review page (published before the last change);
  - RUN/review/publish-compliance.json exists and is not ok;
  - a published entry has no audience;
  - an owner entry has no published_at;
  - an entry for anyone other than the owner has no owner_ok, an owner_ok that is not an owner follow-up or owner
    answer given after the latest owner entry before it that names that entry's url or link (owner_quote.py), or
    no owner entry before it in
    published.json (the owner sees it first, then OKs it, then stakeholders);
  - a post has no text file, or any entry's text names a freeze or deadline with a weekday or date that
    disagrees with RUN/ground-truth/freeze.json (date-check.py events; #80).
Prints {ok, must_open, opened, problems}. G11 (#32 "nobody looked"), G14 (#113).
"""
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True   # never leave __pycache__ (with this machine's paths) inside the plugin
sys.path.insert(0, str(Path(__file__).resolve().parent))
import owner_quote  # noqa: E402

REVIEW = []   # unclear freeze/deadline mentions (date-check.py events "review"): reported for a person, not failed
OWNER = {"owner", "owner-only", "owner_only", "self", "me"}


def _date_check():
    spec = importlib.util.spec_from_file_location("date_check", Path(__file__).resolve().parent / "date-check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def freeze_file(run):
    for p in (run / "ground-truth" / "freeze.json", run / "freeze.json"):
        if p.exists():
            return p
    return None


def event_problems(run, texts):
    """Freeze and deadline mentions in the given text files that disagree with the run's freeze.json (#80)."""
    texts = [t for t in texts if t]
    if not texts:
        return []
    fz = freeze_file(run)
    if not fz:
        return [f"no {run}/ground-truth/freeze.json to check freeze and deadline mentions against (write [] when there are none)"]
    dc = _date_check()
    out = []
    for t in texts:
        p = norm(t, run)
        if not p.exists():
            out.append(f"text file does not exist: {t}")
            continue
        rv = []
        probs, _n = dc.event_problems(dc._windows(fz), [p], review=rv)
        REVIEW.extend(f"{x['file']}: '{x['text']}' says {x['says']}; unclear whether it names the {x['event']} (if it does: {x['expected']}). A person decides; never auto-correct it" for x in rv)
        out += [f"{x['file']}: '{x['text']}' says {x['says']} for the {x['event']}, but it is {x['expected']} (owner: {x['quote']!r})" for x in probs]
    return out


def owner_refs(owner_entries):
    """What an owner OK for a share must name: the url or link of a copy the owner was sent."""
    return [str(e[k]) for e in owner_entries for k in ("url", "link") if e.get(k)]


def load(path, key):
    p = Path(path)
    if not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(data, dict) and key in data:
        return data[key]
    return data


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(p, run):
    q = Path(str(p)).expanduser()
    return (q if q.is_absolute() else run / q).resolve()


def may_share(run, audience, quote, texts=()):
    """Gate a share or post to anyone other than the owner (G14: owner first, then the owner's OK, then stakeholders)."""
    problems = []
    pub = load(run / "review" / "published.json", "published")
    entries = pub if isinstance(pub, list) else ([pub] if isinstance(pub, dict) else [])
    owner = [e for e in entries if str(e.get("audience") or "").strip().lower() in OWNER]
    if not owner:
        problems.append("the owner has not been sent this yet (no audience \"owner\" entry in review/published.json)")
    for e in owner:
        rep = load(norm(e["diff_report"], run), "_") if e.get("diff_report") else None
        if e.get("kind") != "post" and not (isinstance(rep, dict) and rep.get("ok") is True):
            problems.append(f"{e.get('url', '?')}: the owner's copy has no passing read-back diff")
        if not owner_quote.parse_time(e.get("published_at")):
            problems.append(f"{e.get('url', '?')}: the owner entry has no published_at (ISO time it went to the owner), so no OK can be shown to come after it")
    times = [t for t in (owner_quote.parse_time(e.get("published_at")) for e in owner) if t]
    last = max(times).isoformat() if times else None
    refs = owner_refs(owner)
    if last and not refs:
        ok, why = False, "the owner entries have no url or link for the OK to name"
    elif last:
        # the OK must name what it approves: the owner copy's url or link in the same owner block, or an answer to
        # a card in cards.json made for that share (blocker: "the pricing table on the other page looks good")
        ok, why = owner_quote.share_check(quote, run, after=last, refs=refs)
    else:
        ok, why = False, "no owner entry with a published_at to come after"
    if not ok:
        problems.append(f"no owner OK to share with {audience}: {why}")
    problems += event_problems(run, texts)
    print(json.dumps({"ok": not problems, "audience": audience, "owner_entries": len(owner), "ok_quote": why if ok else "", "problems": problems, "review": REVIEW}, indent=2))
    return 0 if not problems else 1


def _self_test():
    """--may-share (G14): later owner words on the same copy decide; the whole owner block is read for a negation;
    a block quote must say to share it, a card answer made for that share needs no verb."""
    import contextlib
    import io
    import os
    import tempfile
    url = "https://pages.example/a"
    ok_line = f"{url} looks good, share it with the team"
    hdr = "## follow-up | owner | 2026-12-01T{} | thread\n"
    cases = [
        # (name, ask.md owner blocks, answers, cards, quote, want)
        ("clean OK", hdr.format("11:00:00-06:00") + ok_line + "\n", [], [], ok_line, True),
        ("later block says wait", hdr.format("11:00:00-06:00") + ok_line + "\n\n" + hdr.format("11:30:00-06:00")
         + f"{url}: wait, not yet, I found a typo\n", [], [], ok_line, False),
        ("later yes after a wait: quote the newest", hdr.format("11:00:00-06:00") + f"{url}: wait, not yet\n\n"
         + hdr.format("11:30:00-06:00") + ok_line + "\n", [], [], ok_line, True),
        ("later block on another page", hdr.format("11:00:00-06:00") + ok_line + "\n\n" + hdr.format("11:30:00-06:00")
         + "https://pages.example/zzz is not ready\n", [], [], ok_line, True),
        ("later answer says hold off", hdr.format("11:00:00-06:00") + ok_line + "\n",
         [{"card": "c1", "answer": "Hold off for now", "at": "2026-12-01T11:40:00-06:00"}],
         [{"id": "c1", "question": f"Share {url} with the team?", "url": url, "created_at": "2026-12-01T11:35:00-06:00"}], ok_line, False),
        ("negation elsewhere in the block", hdr.format("11:00:00-06:00") + ok_line + "\nActually do not send it until legal signs off.\n",
         [], [], ok_line, False),
        ("looks good alone", hdr.format("11:00:00-06:00") + f"{url} looks good\n", [], [], f"{url} looks good", False),
        ("card answer made for the share", "",
         [{"card": "c1", "answer": "Approved", "at": "2026-12-01T11:40:00-06:00"}],
         [{"id": "c1", "question": f"Share {url} with the team?", "url": url, "created_at": "2026-12-01T11:35:00-06:00"}], "approved", True),
        ("card answer that says not yet", "",
         [{"card": "c1", "answer": "Approved, but not yet", "at": "2026-12-01T11:40:00-06:00"}],
         [{"id": "c1", "question": f"Share {url} with the team?", "url": url, "created_at": "2026-12-01T11:35:00-06:00"}],
         "approved, but not yet", False),
    ]
    bad = 0
    st = 1_796_135_400   # 2026-12-01T08:30:00-06:00
    for name, blocks, answers, cs, quote, want in cases:
        r = Path(tempfile.mkdtemp())
        (r / ".started").write_text("")
        os.utime(r / ".started", (st, st))
        (r / "review").mkdir()
        (r / "review" / "diff.json").write_text('{"ok": true}')
        (r / "review" / "published.json").write_text(json.dumps([{"url": url, "audience": "owner", "kind": "page",
            "published_at": "2026-12-01T10:00:00-06:00", "diff_report": "review/diff.json", "readback": "review/diff.json"}]))
        (r / "ask.md").write_text("Build the partner page.\n\n" + blocks)
        (r / "answers.json").write_text(json.dumps(answers))
        (r / "cards.json").write_text(json.dumps(cs))
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = may_share(r, "stakeholders", quote)
        if (rc == 0) != want:
            bad += 1
            print(f"FAIL {name}: exit {rc}, want {'pass' if want else 'refuse'}\n{buf.getvalue()[-600:]}")
    print("report-check self-test: ok" if not bad else f"report-check self-test: {bad} failure(s)")
    return 1 if bad else 0


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    if argv[1] == "--self-test":
        return _self_test()
    run = Path(argv[1]).expanduser().resolve()
    opts = {argv[i]: argv[i + 1] for i in range(2, len(argv) - 1) if argv[i].startswith("--") and not argv[i + 1].startswith("--")}
    require_publish = "--require-publish" in argv
    problems = []
    if "--may-share" in argv:
        texts = [argv[i + 1] for i in range(2, len(argv) - 1) if argv[i] == "--text"]
        return may_share(run, opts.get("--may-share", "stakeholders"), opts.get("--ok-quote", ""), texts)

    result = load(opts.get("--result", run / "review" / "result.json"), "result")
    if result is None:
        problems.append(f"no saved workflow result at {run}/review/result.json (save the whole result there first)")
        must = []
    else:
        must = [str(x) for x in (result.get("must_open") or [])] if isinstance(result, dict) else []
    index = run / "review" / "index.html"
    if not must and index.exists() and re.search(r"\.png\b", index.read_text(encoding="utf-8", errors="replace"), re.I):
        problems.append("must_open is empty but the review page shows PNGs: the package step did not list its final images")

    opened_raw = load(run / "review" / "opened.json", "opened") or []
    opened = {}
    for e in opened_raw if isinstance(opened_raw, list) else []:
        if isinstance(e, dict) and e.get("path"):
            opened[str(norm(e["path"], run))] = e  # a later entry for the same path wins (re-opened after a fix)

    for m in must:
        p = norm(m, run)
        if not p.exists():
            problems.append(f"must_open file does not exist: {m}")
            continue
        e = opened.get(str(p))
        if not e:
            problems.append(f"not opened by the orchestrator: {m}")
            continue
        if str(e.get("sha256", "")).lower() != sha(p):
            problems.append(f"changed since it was opened (or wrong sha256): {m}")
        note = str(e.get("note", ""))
        if len({w.lower() for w in re.findall(r"[A-Za-z0-9]{2,}", note)}) < 5:
            problems.append(f"vague note for {m}: {note[:60]!r}")
        if e.get("ok") is not True:
            problems.append(f"judged not ok when opened (fix it, re-shoot, open again): {m} ({note[:80]})")

    pc = load(run / "review" / "publish-compliance.json", "_")
    if isinstance(pc, dict) and pc.get("ok") is False:
        problems.append(f"share compliance failed: {len(pc.get('problems', []))} problem(s) in review/publish-compliance.json")

    pub = load(run / "review" / "published.json", "published")
    if pub is None and require_publish:
        problems.append("nothing recorded in review/published.json (publish, read back, run the diff, record it)")
    entries = pub if isinstance(pub, list) else ([pub] if isinstance(pub, dict) else [])
    owner_seen, owner_at, owner_seen_entries = False, None, []
    for e in entries:
        url = e.get("url", "?")
        aud = str(e.get("audience") or "").strip().lower()
        if not aud:
            problems.append(f"{url}: no audience (owner first; record who saw it)")
        elif aud in OWNER:
            owner_seen = True
            owner_seen_entries.append(e)
            t = owner_quote.parse_time(e.get("published_at"))
            if not t:
                problems.append(f"{url}: owner entry has no published_at (the ISO time it went to the owner)")
            owner_at = max(owner_at, t) if (owner_at and t) else (t or owner_at)
        else:
            refs = owner_refs(owner_seen_entries)
            if owner_at and refs:
                ok, why = owner_quote.share_check(e.get("owner_ok"), run, after=owner_at.isoformat(), refs=refs)
            elif owner_at:
                ok, why = False, "the owner entries have no url or link for the OK to name"
            else:
                ok, why = False, "no owner entry with a published_at before it"
            if not ok:
                problems.append(f"{url}: shared with {aud} without the owner's OK given after the owner saw it ({why})")
            if not owner_seen:
                problems.append(f"{url}: shared with {aud} before the owner saw it (no owner entry earlier in published.json)")
        if e.get("kind") == "post" and not e.get("text"):
            problems.append(f"{url}: a post with no text file (save what was posted and record it as text)")
        problems += [f"{url}: {p}" for p in event_problems(run, [e.get("text")])]
        if e.get("kind") == "post" and not e.get("readback"):
            continue  # a chat post has no page to read back; its audience and owner OK still count
        rb = e.get("readback")
        if not rb or not norm(rb, run).exists():
            problems.append(f"{url}: no read-back file")
        elif index.exists() and norm(rb, run).stat().st_mtime < index.stat().st_mtime:
            problems.append(f"{url}: read back before the review page last changed; publish and read back again")
        rep = load(norm(e["diff_report"], run), "_") if e.get("diff_report") else None
        if not isinstance(rep, dict):
            problems.append(f"{url}: no read-back diff report (node publish-check.mjs diff --before <local> --after <read-back>)")
        elif rep.get("ok") is not True:
            problems.append(f"{url}: the read-back differs from the local page: {[r.get('problems') for r in rep.get('results', [])]}")

    report = {"ok": not problems, "must_open": len(must), "opened": len(opened), "problems": problems, "review": REVIEW}
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
