#!/usr/bin/env python3
"""Gate the orchestrator's own report: did the main session really look, and did the publish read back clean? (stdlib only)

Usage:
  report-check.py --self-test
  report-check.py RUN_DIR [--result RESULT.json] [--require-publish]
  report-check.py RUN_DIR --may-share AUDIENCE --ok-quote "<the owner's words>" [--url COPY_URL] [--text FILE]...
                           before ANY share or post to people other than the owner: exit 0 only when the owner
                           already has a read-back-clean copy (an audience "owner" entry in published.json with its
                           published_at) and the quote is the owner's OK for THAT copy (--url: the owner copy being
                           shared; needed when the owner has more than one) and THAT audience (owner_quote.share_check):
                           a yes and nothing else ("Yes", "Yes please", "lgtm, ship it") in answers.json to a card in
                           cards.json whose question is exactly "Share <url> with <audience>?" ("stakeholders" and
                           "the team" are one audience; a channel, the public or a person needs its own card), given
                           after that copy's own published_at and still the newest owner word: any owner message or
                           answer after it (before the share), other than another plain yes, means ask again. An owner chat message ("<url> looks good, share it") is the reason to put the card,
                           never the OK. Relayed words ("owner (via Sam)") are never the owner's. It also fails when
                           review/index.html changed after the owner's copy was read back.
                           In published.json, a stakeholder entry whose url is not the owner copy's records `copy`
                           (the owner copy url); its OK is checked against owner words before its published_at.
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
  - an entry for anyone other than the owner has no owner_ok, an owner_ok that is not the owner's yes to the card
    "Share <url> with <audience>?" for that entry's copy (`copy`, or its url) given after that copy's published_at
    and still the newest owner word before the entry's published_at (owner_quote.share_check), or no owner entry
    before it in published.json (the owner sees it first, then OKs it, then stakeholders);
  - a post has no text file, or any entry's text names a freeze or deadline with a weekday or date that
    disagrees with RUN/ground-truth/freeze.json (date-check.py events; #80).
  - RUN/orchestration.json is missing, or says mode "inline" without reason workflow_tool_absent or
    workflow_start_failed and its verbatim evidence (/gauntlet is the opt-in to workflows; size s never justifies
    inline), or says mode "workflow" with no RUN/workflow.js or RUN/skills.json;
  - a copy or comms run (tracks from orchestration.json, the result, or --track in ask.md) has no skills.json entry
    for role voice (voice_key, real samples, specific `changed`) or role humanize (specific `changed` and `proof`);
  - the run reached a preview (PASS, PASS_WITH_RESIDUALS, HELD, or any run with must_open images or drafts, BLOCKED
    included) and RUN/review/index.html is missing, is not a real page, shows no image while must_open is not
    empty, or points at an image that does not exist.
Prints {ok, must_open, opened, problems}. G11 (#32 "nobody looked"), G14 (#113).
"""
import hashlib
import importlib.util
import json
import re
import sys
import urllib.parse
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


INLINE_REASONS = {"workflow_tool_absent", "workflow_start_failed"}
COPY_TRACKS = {"copy", "comms"}
COPY_ROLES = ("voice", "humanize")
# statuses that stop before anything is drafted for the owner to look at: no review page is owed yet
PRE_PREVIEW = {"NEEDS_OWNER", "AWAITING_PICK", "AWAITING_COST_OK", "STEER"}


def _skill_proof():
    spec = importlib.util.spec_from_file_location("skill_proof", Path(__file__).resolve().parent / "skill-proof.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _words(s):
    return len({w.lower() for w in re.findall(r"[A-Za-z0-9]{2,}", str(s or ""))})


def orchestration_problems(run):
    """Gap 1: the run says how it was orchestrated. /gauntlet is the opt-in to workflows, so a run is inline only
    when the Workflow tool was absent or failed to start, with the evidence saved verbatim."""
    o = load(run / "orchestration.json", "_")
    if not isinstance(o, dict):
        return [f"no {run}/orchestration.json: record how the run was orchestrated (mode workflow, or inline with an allowed reason)"], {}
    mode = str(o.get("mode") or "").strip().lower()
    out = []
    if mode == "workflow":
        if not (run / "workflow.js").exists():
            out.append("orchestration.json says workflow but there is no workflow.js in the run folder (copy the template there and run that copy)")
        if not (run / "skills.json").exists():
            out.append("orchestration.json says workflow but there is no skills.json (the template's package step writes it from its skill log)")
    elif mode == "inline":
        reason = str(o.get("reason") or "").strip()
        if reason not in INLINE_REASONS:
            out.append(f"inline run with reason {reason!r}: /gauntlet is the opt-in to workflows, so only "
                       f"{sorted(INLINE_REASONS)} allow inline (size s, a small ask, speed or cost never do)")
        if not str(o.get("evidence") or "").strip():
            out.append("inline run with no evidence: save the ToolSearch result or the Workflow error verbatim as evidence")
    else:
        out.append(f"orchestration.json mode is {mode or 'missing'!r}; it must be \"workflow\" or \"inline\"")
    return out, o


def tracks_of(orch, result, run=None):
    """Tracks from orchestration.json, else the result, else the --track flags in the verbatim ask."""
    raw = orch.get("tracks") or orch.get("track") or (result.get("track") if isinstance(result, dict) else None) or []
    raw = raw if isinstance(raw, list) else re.split(r"[,\s]+", str(raw))
    out = {str(x).strip().lower() for x in raw if str(x).strip()}
    ask = run / "ask.md" if run else None
    if not out and ask and ask.exists():
        first = re.split(r"\n## ", ask.read_text(encoding="utf-8", errors="replace"), maxsplit=1)[0]
        for m in re.finditer(r"--track[ =]([A-Za-z,]+)", first):
            out |= {x.lower() for x in m.group(1).split(",") if x}
    return out


def copy_skill_problems(run, tracks):
    """Gap 2: a copy or comms run must carry voice (key + real samples) and humanize proof in skills.json."""
    if not tracks & COPY_TRACKS:
        return []
    sk = load(run / "skills.json", "skills")
    entries = [e for e in (sk if isinstance(sk, list) else []) if isinstance(e, dict)]
    sp = _skill_proof()
    started = run / ".started"
    since = started.stat().st_mtime if started.exists() else None
    out = []

    def artifact_ok(e):
        a = str(e.get("artifact") or "").strip()
        if not a or a.startswith(("http://", "https://")):
            return True
        f = norm(a, run)
        return f.exists() and (since is None or f.stat().st_mtime >= since)

    for role in COPY_ROLES:
        hits = [e for e in entries if str(e.get("role", "")).strip().lower() == role]
        if not hits:
            out.append(f"{'/'.join(sorted(tracks & COPY_TRACKS))} run with no {role} entry in skills.json: copy tracks must run the "
                       f"{role} skill (profile skills.{'voice' if role == 'voice' else 'humanize'}) and record its proof")
            continue
        if role == "voice":
            good = [e for e in hits if str(e.get("voice_key") or "").strip() and isinstance(e.get("samples"), list) and e["samples"]
                    and all(isinstance(s, dict) and len(str(s.get("source") or "").strip()) >= 8 for s in e["samples"])
                    and sp.specific(e.get("changed")) and artifact_ok(e)]
            if not good:
                out.append("voice entry in skills.json has no voice_key, no real samples [{source, register}], a vague `changed`, "
                           "or an artifact older than the run: run the voice skill with its key and real samples")
        else:
            good = [e for e in hits if sp.specific(e.get("changed")) and sp.specific(e.get("proof")) and artifact_ok(e)]
            if not good:
                out.append("humanize entry in skills.json has vague `changed`/`proof` or an artifact older than the run: "
                           "run the humanize skill on the final copy and record what it changed")
    return out


def review_page_problems(run, result, must):
    """Gap 3: every run that reaches a preview delivers review/index.html, BLOCKED ones included."""
    status = str(result.get("status") or "").strip().upper() if isinstance(result, dict) else ""
    if status in PRE_PREVIEW and not must:
        return []   # stopped before anything was shown; a pick sheet or directions with images still owes the page
    drafted = any((run / d).is_dir() and any((run / d).iterdir()) for d in ("drafts", "designs", "build"))
    reached = status in {"PASS", "PASS_WITH_RESIDUALS", "HELD"} or bool(must) or drafted \
        or bool(isinstance(result, dict) and (result.get("final") or result.get("review")))
    if not reached:
        return []
    index = run / "review" / "index.html"
    if not index.exists():
        return [f"the run reached a preview ({status or 'no status'}) but there is no {index}: build the review page "
                f"(references/deliverables.md), BLOCKED runs included"]
    html = index.read_text(encoding="utf-8", errors="replace")
    out = []
    if not re.search(r"<(html|body)\b", html, re.I) or _words(re.sub(r"<[^>]+>", " ", html)) < 20:
        out.append(f"{index} is not a real review page (no <html>/<body> or under 20 distinct words)")
    srcs = re.findall(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", html, re.I)
    if must and not srcs:
        out.append(f"{index} shows no images, but the run made {len(must)} the owner must see")
    for s in srcs:
        if s.startswith(("data:", "http://", "https://")):
            continue
        if not (index.parent / urllib.parse.unquote(urllib.parse.urlsplit(s).path)).exists():
            out.append(f"{index}: image {s} does not exist (relative to review/)")
    return out


def owner_refs(owner_entries):
    """What an owner OK for a share must name: the url of a copy the owner was sent (its link only when it has no
    url). A thread link is where the owner talks about many things, so it never stands for the copy."""
    return [str(e.get("url") or e.get("link")) for e in owner_entries if e.get("url") or e.get("link")]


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


def known_copies(run, entries):
    """Every copy url the run knows: published.json urls and copies (a link only when the entry has no url: a
    thread link is where people talk, not a copy), and card urls."""
    out = [str(e.get("url") or e.get("link")) for e in entries if e.get("url") or e.get("link")]
    out += [str(e.get("copy")) for e in entries if e.get("copy")]
    return out + [str(c.get("url")) for c in owner_quote.cards(run).values() if c.get("url")]


def pick_copy(owner_entries, want):
    """(refs, why): the ONE owner copy a share is about. `want` is the url being shared (or its owner copy); with no
    `want`, only a run with a single owner copy is unambiguous. An OK for one copy never approves another."""
    urls = owner_refs(owner_entries)
    if want:
        hit = [u for u in urls if owner_quote._has_ref(want, [u]) and owner_quote._has_ref(u, [want])]
        return (hit[:1], "") if hit else ([], f"{want} was never sent to the owner (no audience \"owner\" entry with that url)")
    if len(set(urls)) == 1:
        return urls[:1], ""
    if not urls:
        return [], "the owner entries have no url or link for the OK to name"
    return [], f"the owner has {len(set(urls))} copies; name the one being shared (--url, or `copy` on the published.json entry)"


def may_share(run, audience, quote, texts=(), url=None):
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
        if not owner_quote.parse_time(e.get("published_at"), bare_date=False):
            problems.append(f"{e.get('url', '?')}: the owner entry has no published_at (ISO time it went to the owner), so no OK can be shown to come after it")
    refs, pick_why = pick_copy(owner, url)
    mine = [e for e in owner if refs and owner_quote._has_ref(str(e.get("url") or e.get("link") or ""), refs)]
    times = [t for t in (owner_quote.parse_time(e.get("published_at"), bare_date=False) for e in mine) if t]
    last = max(times).isoformat() if times else None
    # the page the owner saw must still be the page that goes out: an edit after the owner's copy needs a republish
    index = run / "review" / "index.html"
    newest = max(mine, key=lambda e: owner_quote.parse_time(e.get("published_at"), bare_date=False) or owner_quote.parse_time("1970-01-01"), default=None)
    for e in ([newest] if newest else []):
        rb = e.get("readback")
        if e.get("kind") != "post" and rb and norm(rb, run).exists() and index.exists() and norm(rb, run).stat().st_mtime < index.stat().st_mtime:
            problems.append(f"{e.get('url', '?')}: review/index.html changed after the owner's copy was read back; publish it to the owner again and get a new OK")
    if not refs:
        ok, why = False, pick_why
    elif last:
        # the OK must name the ONE copy being shared and the audience (G14)
        ok, why = owner_quote.share_check(quote, run, after=last, refs=refs, audience=audience, copies=known_copies(run, entries))
    else:
        ok, why = False, "no owner entry with a published_at to come after"
    if not ok:
        problems.append(f"no owner OK to share with {audience}: {why}")
    problems += event_problems(run, texts)
    print(json.dumps({"ok": not problems, "audience": audience, "owner_entries": len(owner), "ok_quote": why if ok else "", "problems": problems, "review": REVIEW}, indent=2))
    return 0 if not problems else 1


def _self_test():
    """--may-share (G14): the OK is a yes to the card "Share <url> with <audience>?", given after THAT copy's
    published_at; any later owner word (before the share) decides; owner chat is never the OK itself."""
    import contextlib
    import io
    import os
    import tempfile
    url = "https://pages.example/a"
    q_team = f"Share {url} with the team?"
    hdr = "## follow-up | owner | 2026-12-01T{} | https://chat.example/t/1\n"
    card = lambda q, cid="c1", at="11:35:00": {"id": cid, "question": q, "url": url, "created_at": f"2026-12-01T{at}-06:00"}
    ans = lambda a, cid="c1", at="11:40:00": {"card": cid, "answer": a, "at": f"2026-12-01T{at}-06:00"}
    cases = [
        # (name, ask.md owner blocks, answers, cards, quote, audience, want)
        ("yes to the share card", "", [ans("Yes")], [card(q_team)], "yes", "stakeholders", True),
        ("yes please, ship it", "", [ans("Yes please, ship it")], [card(q_team)], "Yes please, ship it", "stakeholders", True),
        ("lgtm", "", [ans("lgtm")], [card(q_team)], "lgtm", "stakeholders", True),
        ("owner chat is not the OK", hdr.format("11:00:00-06:00") + f"{url} looks good, share it with the team\n", [], [],
         f"{url} looks good, share it with the team", "stakeholders", False),
        ("yes but later", "", [ans("Yes, but tomorrow")], [card(q_team)], "Yes, but tomorrow", "stakeholders", False),
        ("no", "", [ans("No")], [card(q_team)], "no", "stakeholders", False),
        ("card not about sharing", "", [ans("Yes")], [card(f"Drop the footer on {url}?")], "yes", "stakeholders", False),
        ("negated card", "", [ans("Yes")], [card(f"Do not share {url} with the team?")], "yes", "stakeholders", False),
        ("conditional card", "", [ans("Yes")], [card(f"Share {url} with the team once legal signs off?")], "yes", "stakeholders", False),
        ("card for Sam does not cover stakeholders", "", [ans("Yes")], [card(f"Share {url} with Sam?")], "yes", "stakeholders", False),
        ("card for the team does not cover public", "", [ans("Yes")], [card(q_team)], "yes", "public", False),
        ("card for public", "", [ans("Yes")], [card(f"Share {url} with public?")], "yes", "public", True),
        ("look-alike url", "", [ans("Yes")], [card(f"Share {url}-v2 with the team?") | {"url": url + "-v2"}], "yes", "stakeholders", False),
        ("later owner chat after the yes", hdr.format("11:50:00-06:00") + "hmm, hold\n", [ans("Yes")], [card(q_team)], "yes", "stakeholders", False),
        ("later stop with a doc link", hdr.format("11:50:00-06:00") + "don't share it yet, see https://docs.example/legal\n",
         [ans("Yes")], [card(q_team)], "yes", "stakeholders", False),
        ("Title Case relay", "", [ans("Yes") | {"who": "owner (Via Sam)"}], [card(q_team)], "yes", "stakeholders", False),
        ("later stop under a header with a loose time", "## follow-up | owner | Dec 1 11:50 CST | thread\nwait, do not share it yet\n",
         [ans("Yes")], [card(q_team)], "yes", "stakeholders", False),
        ("later bare-string answer", "", [ans("Yes"), "No, pull it"], [card(q_team)], "yes", "stakeholders", False),
        ("later answer on another copy's card", "", [ans("Yes"), ans("No, and pull the first one too", "cz", "11:50:00")],
         [card(q_team), {"id": "cz", "question": "Share https://pages.example/zzz with the team?", "url": "https://pages.example/zzz",
                         "created_at": "2026-12-01T09:00:00-06:00"}], "yes", "stakeholders", False),
        ("a stop in the same minute as the yes", "", [ans("Yes"), ans("Wait, do not share it yet")], [card(q_team)], "yes", "stakeholders", False),
        ("a later stop under another field name", "", [ans("Yes"), {"card": "c1", "response": "Actually no, hold off", "at": "2026-12-01T11:50:00-06:00"}],
         [card(q_team)], "yes", "stakeholders", False),
        ("a later plain yes takes nothing back", hdr.format("11:50:00-06:00") + "Yes\n", [ans("Yes")], [card(q_team)], "yes", "stakeholders", True),
        ("later feedback about another copy is a new owner word", hdr.format("11:50:00-06:00") + "https://pages.example/zzz needs a bigger hero\n",
         [ans("Yes")], [card(q_team), {"id": "cz", "question": "Share https://pages.example/zzz with the team?", "url": "https://pages.example/zzz",
                                       "created_at": "2026-12-01T09:00:00-06:00"}], "yes", "stakeholders", False),
        ("later answer to another card", "", [ans("Yes"), ans("No", "c7", "11:50:00")], [card(q_team), {"id": "c7", "question": "Cut the footer?"}],
         "yes", "stakeholders", False),
        ("relayed later stop counts", "## follow-up | owner (via Sam) | 2026-12-01T11:50:00-06:00 | thread\nwait\n", [ans("Yes")], [card(q_team)],
         "yes", "stakeholders", False),
        ("relayed yes is not the owner's", "", [ans("Yes") | {"who": "owner (via Sam)"}], [card(q_team)], "yes", "stakeholders", False),
        ("the yes copied into ask.md", "## answer | owner | 2026-12-01T11:41:00-06:00 | card c1\nYes\n", [ans("Yes")], [card(q_team)],
         "yes", "stakeholders", True),
        ("relay worded another way", "", [ans("Yes") | {"who": "owner (according to Sam)"}], [card(q_team)], "yes", "stakeholders", False),
        ("only who 'owner' is the owner", "", [ans("Yes") | {"who": "owner (Summary)"}], [card(q_team)], "yes", "stakeholders", False),
        ("a questioning yes", "", [ans("Yes?")], [card(q_team)], "Yes?", "stakeholders", False),
        ("a card for a url with another path case", "", [ans("Yes")], [card(f"Share {url.replace('/a', '/A')} with the team?") | {"url": url.replace('/a', '/A')}],
         "yes", "stakeholders", False),
        ("a yes at the publish time itself", "", [ans("Yes", at="10:00:00")], [card(q_team, at="09:59:00")], "yes", "stakeholders", False),
        ("a later stop stored as a list", "", [ans("Yes"), {"card": "c1", "reply": ["wait, hold off"], "at": "2026-12-01T11:50:00-06:00"}],
         [card(q_team)], "yes", "stakeholders", False),
        ("a second text field on the yes", "", [ans("Yes") | {"text": "Yes, but only after legal signs off"}], [card(q_team)], "yes", "stakeholders", False),
        ("a list of notes on the yes", "", [ans("Yes") | {"note": ["only after legal signs off"]}], [card(q_team)], "yes", "stakeholders", False),
        ("a condition in another field of the yes", "", [ans("Yes") | {"comment": "only after legal signs off"}], [card(q_team)], "yes", "stakeholders", False),
        ("a card whose link carries the copy in its query", "", [ans("Yes")],
         [card(f"Share https://pages.example/out?next={url} with the team?") | {"url": f"https://pages.example/out?next={url}"}], "yes", "stakeholders", False),
        ("a later yes to a footer card keeps the share yes", "", [ans("Yes"), ans("Yes", "cf", "11:45:00")],
         [card(q_team), card(f"Drop the footer on {url}?", "cf")], "yes", "stakeholders", True),
        ("later relayed no", "", [ans("Yes"), ans("No", "c1", "11:50:00") | {"who": "owner (via Sam)"}], [card(q_team)], "yes", "stakeholders", False),
        ("yes before the card existed", "", [ans("Yes", at="11:20:00")], [card(q_team)], "yes", "stakeholders", False),
        ("later hold on everything naming another copy", hdr.format("11:50:00-06:00")
         + "https://pages.example/zzz looks great but hold off on sharing anything for now\n", [ans("Yes")],
         [card(q_team), {"id": "cz", "question": "Share https://pages.example/zzz with the team?", "url": "https://pages.example/zzz",
                         "created_at": "2026-12-01T09:00:00-06:00"}], "yes", "stakeholders", False),
        ("later stop naming both copies", hdr.format("11:50:00-06:00") + f"https://pages.example/zzz and {url} are not ready, hold both\n",
         [ans("Yes")], [card(q_team), {"id": "cz", "question": "Share https://pages.example/zzz with the team?", "url": "https://pages.example/zzz",
                                       "created_at": "2026-12-01T09:00:00-06:00"}], "yes", "stakeholders", False),
        ("an undated owner block above the yes is not later", "## follow-up | owner | Dec 1 9:00 CST | thread\nmake the hero bigger\n\n"
         "## answer | owner | 2026-12-01T11:40:00-06:00 | card c1\nYes\n", [ans("Yes")], [card(q_team)], "yes", "stakeholders", True),
        ("an undated owner block below the yes is later", "## answer | owner | 2026-12-01T11:40:00-06:00 | card c1\nYes\n\n"
         "## follow-up | owner | Dec 1 noon | thread\nwait\n", [ans("Yes")], [card(q_team)], "yes", "stakeholders", False),
        ("an undated answer above the yes is not later", "", ["make it bigger", ans("Yes")], [card(q_team)], "yes", "stakeholders", True),
        ("a later stop under an ISO date with an unreadable time", "## follow-up | owner | 2026-12-01 12:30 CST | thread\nwait, do not share it yet\n",
         [ans("Yes")], [card(q_team)], "yes", "stakeholders", False),
        ("a later yes to another audience's card keeps this one", "", [ans("Yes"), ans("Yes", "c0", "11:45:00")],
         [card(q_team), card(f"Share {url} with Sam?", "c0")], "yes", "stakeholders", True),
        ("chat before the yes is fine", hdr.format("11:30:00-06:00") + "wait, not yet\n", [ans("Yes")], [card(q_team)], "yes", "stakeholders", True),
    ]
    bad = 0
    st = 1_796_135_400   # 2026-12-01T08:30:00-06:00

    def make(blocks, answers, cs, owners=((url, "10:00:00"),)):
        r = Path(tempfile.mkdtemp())
        (r / ".started").write_text("")
        os.utime(r / ".started", (st, st))
        (r / "review").mkdir()
        (r / "review" / "diff.json").write_text('{"ok": true}')
        (r / "review" / "published.json").write_text(json.dumps([{"url": u, "audience": "owner", "kind": "page",
            "published_at": f"2026-12-01T{t}-06:00", "diff_report": "review/diff.json", "readback": "review/diff.json"} for u, t in owners]))
        (r / "ask.md").write_text("Build the partner page.\n\n" + blocks)
        (r / "answers.json").write_text(json.dumps(answers))
        (r / "cards.json").write_text(json.dumps(cs))
        return r

    def run(r, quote, audience, **kw):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = may_share(r, audience, quote, **kw)
        return rc, buf.getvalue()

    for name, blocks, answers, cs, quote, audience, want in cases:
        rc, out = run(make(blocks, answers, cs), quote, audience)
        if (rc == 0) != want:
            bad += 1
            print(f"FAIL {name}: exit {rc}, want {'pass' if want else 'refuse'}\n{out[-600:]}")
    # copies: an OK for one copy never covers another; the OK follows THAT copy's published_at
    b = "https://pages.example/b"
    r = make("", [ans("Yes")], [card(q_team)], owners=((url, "10:00:00"), (b, "12:00:00")))
    for name, kw, want in [("yes for a, sharing a, b sent later", {"url": url}, True),
                           ("yes for a does not cover b", {"url": b}, False),
                           ("two copies and no --url", {}, False)]:
        rc, out = run(r, "yes", "stakeholders", **kw)
        if (rc == 0) != want:
            bad += 1
            print(f"FAIL {name}: exit {rc}\n{out[-400:]}")
    # a published_at with a day only is no time: a yes that day may predate the copy
    r = make("", [ans("Yes")], [card(q_team)], owners=((url, "10:00:00"),))
    pj = json.loads((r / "review" / "published.json").read_text())
    pj[0]["published_at"] = "2026-12-01"
    (r / "review" / "published.json").write_text(json.dumps(pj))
    rc, out = run(r, "yes", "stakeholders")
    if rc == 0:
        bad += 1
        print("FAIL a date-only published_at is not a time")
    # the page changed after the owner's copy was read back
    r = make("", [ans("Yes")], [card(q_team)])
    (r / "review" / "index.html").write_text("<p>edited</p>")
    os.utime(r / "review" / "diff.json", (st, st))
    rc, out = run(r, "yes", "stakeholders")
    if rc == 0:
        bad += 1
        print("FAIL a page edited after the owner's read-back")
    # a share already made is judged by owner words before it, never after
    r = make(hdr.format("12:30:00-06:00") + "wait, not yet\n", [ans("Yes")], [card(q_team)])
    ok, why = owner_quote.share_check("yes", r, after="2026-12-01T10:00:00-06:00", refs=[url], audience="stakeholders", until="2026-12-01T12:00:00-06:00")
    if not ok:
        bad += 1
        print(f"FAIL a later stop does not undo a share already made: {why}")
    ok, why = owner_quote.share_check("yes", r, after="2026-12-01T10:00:00-06:00", refs=[url], audience="stakeholders", until="2026-12-01T11:00:00-06:00")
    if ok:
        bad += 1
        print("FAIL a yes after the share was made does not count")
    bad += _self_test_shape()
    print("report-check self-test: ok" if not bad else f"report-check self-test: {bad} failure(s)")
    return 1 if bad else 0


def _self_test_shape():
    """Smoke-run gaps (2026-12-02): inline without an allowed reason, a copy track with no voice or humanize proof,
    and a run that reached a preview with no review page each fail the report gate; a clean run passes."""
    import contextlib
    import io
    import tempfile
    png = bytes.fromhex("89504e470d0a1a0a")
    prose = ("Recommendation: keep option A. The owner sees the new line beside the old one at desktop and phone width, "
             "with judge scores by round, findings, skills with proof and the one decision left to make.")
    page = f"<!doctype html><html><body><p>{prose}</p><img src=\"shots/after.png\"></body></html>"
    voice = {"role": "voice", "skill": "writing-style", "voice_key": "K", "samples": [{"source": "live site page /pricing", "register": "brand_page"}],
             "changed": "rewrote the 404 line in the live site register, cut two filler words", "proof": "stylometry within range of three samples"}
    human = {"role": "humanize", "skill": "humanizer", "changed": "removed one AI tell from the final 404 line and the review page",
             "proof": "flagged 'to find your way' as filler and cut it from the final line"}

    def make(orch, skills, status="BLOCKED", index=page, shots=True):
        r = Path(tempfile.mkdtemp())
        (r / ".started").write_text("")
        (r / "review" / "shots").mkdir(parents=True)
        (r / "drafts").mkdir()
        (r / "drafts" / "final.html").write_text("<p>x</p>")
        must = []
        if shots:
            f = r / "review" / "shots" / "after.png"
            f.write_bytes(png)
            must = [str(f)]
            (r / "review" / "opened.json").write_text(json.dumps([{"path": str(f), "sha256": sha(f), "note": "after shot shows the new line clearly", "ok": True}]))
        (r / "review" / "result.json").write_text(json.dumps({"status": status, "must_open": must}))
        if orch is not None:
            (r / "orchestration.json").write_text(json.dumps(orch))
            if orch.get("mode") == "workflow":
                (r / "workflow.js").write_text("export const meta = {}")
        if skills is not None:
            (r / "skills.json").write_text(json.dumps(skills))
        if index is not None:
            (r / "review" / "index.html").write_text(index)
        return r

    wf = {"mode": "workflow", "template": "copy-gauntlet.js", "tracks": ["copy"], "size": "s", "tool_check": "select:Workflow loaded"}
    cases = [
        ("clean workflow copy run", make(wf, [voice, human]), True, ""),
        ("no orchestration record", make(None, [voice, human]), False, "orchestration.json"),
        ("inline because size s", make({"mode": "inline", "reason": "size s", "evidence": "small ask so ran it inline", "tracks": ["copy"]}, [voice, human]),
         False, "only"),
        ("inline, tool absent with evidence", make({"mode": "inline", "reason": "workflow_tool_absent",
                                                   "evidence": "ToolSearch select:Workflow returned no matching tools", "tracks": ["copy"]}, [voice, human]), True, ""),
        ("inline, allowed reason but no evidence", make({"mode": "inline", "reason": "workflow_start_failed", "evidence": "", "tracks": ["copy"]}, [voice, human]),
         False, "evidence"),
        ("workflow mode with no workflow.js", None, False, "workflow.js"),
        ("copy run skipped voice and humanize (the smoke run)", make(wf, [{"role": "copy", "skill": "copywriting", "changed": "wrote the line", "proof": "x"}]),
         False, "no voice entry"),
        ("copy run with voice but no humanize", make(wf, [voice]), False, "no humanize entry"),
        ("voice with no samples", make(wf, [voice | {"samples": []}, human]), False, "real samples"),
        ("vague humanize proof", make(wf, [voice, human | {"proof": "ran it", "changed": "done"}]), False, "humanize entry"),
        ("build run needs no voice", make(wf | {"tracks": ["build"]}, []), True, ""),
        ("BLOCKED run with shots but no review page (the smoke run)", make(wf, [voice, human], index=None), False, "review page"),
        ("a percent-encoded image path that exists", make(wf, [voice, human], index=page.replace("after.png", "after%2Epng?v=1")), True, ""),
        ("review page pointing at a missing image", make(wf, [voice, human], index=page.replace("after.png", "gone.png")), False, "does not exist"),
        ("NEEDS_OWNER owes no review page", make(wf, [voice, human], status="NEEDS_OWNER", index=None, shots=False), True, ""),
        ("AWAITING_PICK with a sheet to look at owes the page", make(wf, [voice, human], status="AWAITING_PICK", index=None), False, "review page"),
        ("inline with a short verbatim error", make({"mode": "inline", "reason": "workflow_start_failed", "evidence": "Service unavailable",
                                                     "tracks": ["copy"]}, [voice, human]), True, ""),
    ]
    r = make(None, [])
    (r / "ask.md").write_text("## ask | owner | 2026-12-02T13:37:00-06:00 | /gauntlet\n--track copy --size s rewrite the line\n")
    cases.append(("no record: the copy track is read from ask.md", r, False, "no voice entry"))
    r = make(wf, [voice, human])
    (r / "workflow.js").unlink()
    cases[5] = (cases[5][0], r, False, "workflow.js")
    bad = 0
    for name, run, want, needle in cases:
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            rc = main(["report-check.py", str(run)])
        out = buf.getvalue()
        if (rc == 0) != want or (needle and needle not in out):
            bad += 1
            print(f"FAIL {name}: rc={rc} want_ok={want} needle={needle!r}\n{out[:600]}")
    return bad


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
        return may_share(run, opts.get("--may-share", "stakeholders"), opts.get("--ok-quote", ""), texts, url=opts.get("--url"))

    result = load(opts.get("--result", run / "review" / "result.json"), "result")
    if result is None:
        problems.append(f"no saved workflow result at {run}/review/result.json (save the whole result there first)")
        must = []
    else:
        must = [str(x) for x in (result.get("must_open") or [])] if isinstance(result, dict) else []
    index = run / "review" / "index.html"
    orch_problems, orch = orchestration_problems(run)
    problems += orch_problems
    problems += copy_skill_problems(run, tracks_of(orch, result, run))
    problems += review_page_problems(run, result, must)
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
    # only the newest entry for each url must be fresh against the review page; older ones are history
    latest = {}
    for x in entries:
        k, t = str(x.get("url")), owner_quote.parse_time(x.get("published_at"), bare_date=False)
        if k not in latest or (t and (owner_quote.parse_time(latest[k].get("published_at")) or t) <= t):
            latest[k] = x
    for e in entries:
        url = e.get("url", "?")
        aud = str(e.get("audience") or "").strip().lower()
        if not aud:
            problems.append(f"{url}: no audience (owner first; record who saw it)")
        elif aud in OWNER:
            owner_seen = True
            owner_seen_entries.append(e)
            t = owner_quote.parse_time(e.get("published_at"), bare_date=False)
            if not t:
                problems.append(f"{url}: owner entry has no published_at (the ISO time it went to the owner)")
            owner_at = max(owner_at, t) if (owner_at and t) else (t or owner_at)
        else:
            want = e.get("copy") or (e.get("url") if any(owner_quote._has_ref(e.get("url"), [u]) for u in owner_refs(owner_seen_entries)) else None)
            if want:
                refs, why = pick_copy(owner_seen_entries, want)
            else:
                refs, why = [], (f"its url is not a copy the owner was sent; record `copy` (the owner copy's url) so the OK can be "
                                 f"checked against the page the owner saw")
            # the OK comes after THAT copy's own published_at, not the newest of every copy
            mine = [t for x in owner_seen_entries if refs and owner_quote._has_ref(str(x.get("url") or x.get("link") or ""), refs)
                    for t in [owner_quote.parse_time(x.get("published_at"), bare_date=False)] if t]
            owner_at = max(mine) if mine else None
            if not owner_quote.parse_time(e.get("published_at"), bare_date=False):
                problems.append(f"{url}: shared with {aud} but the entry has no published_at (the ISO time it went out), so the OK cannot be shown to come first")
            if owner_at and refs:
                # only owner words before this share was made count: a later "no" cannot undo a share that was right
                ok, why = owner_quote.share_check(e.get("owner_ok"), run, after=owner_at.isoformat(), refs=refs, audience=aud,
                                                  copies=known_copies(run, entries), until=e.get("published_at"))
            elif owner_at:
                ok = False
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
        elif index.exists() and e is latest.get(str(e.get("url"))) and norm(rb, run).stat().st_mtime < index.stat().st_mtime:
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
