#!/usr/bin/env python3
"""Session hooks for gauntlet runs (stdlib only; tests: test_session_hooks.py).

  session_hooks.py stop                      Stop hook: the owner's session may not go idle while a run is open
  session_hooks.py brief                     PreToolUse Agent|Workflow: a brief for visible UI must run the design skills
  session_hooks.py open [--json]             list the open runs the Stop hook would name
  session_hooks.py acted RUN --by WHO --where WHERE   record who took a run and where it went (closes it)

A run is open when it finished (outcome.json or result.json) and nobody recorded acting on it (ACTED), or when it
stalled (no outcome or result, nothing written for `stalled_hours`). Runs older than `max_age_days` are history.
An outcome whose verdict is terminal (superseded, shipped, merged, ...) is closed without ACTED.

Profile keys (${GAUNTLET_PROFILE:-~/.config/gauntlet/profile.md}): paths.runs_root, and
  hooks:
    stop: true              # the Stop check (off: false)
    stop_max_blocks: 3      # forced continuations in a row while the open set does not change
    stop_cwds: []           # only sessions under these folders (empty: every session)
    max_age_days: 3
    stalled_hours: 6
    design_brief: false     # the brief check (on: true); it reads skills.intent, intent_evaluate and craft

Every check steps aside for subagents (agent_id), for workflow steps (CLAUDE_WORKFLOW_STEP, set by run-local.mjs) and
when todo-watch already watches the runs folder (its run_watch config), so one owner pushes on each run.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gauntlet_profile  # noqa: E402

DEFAULTS = {"stop": True, "stop_max_blocks": 3, "stop_cwds": [], "max_age_days": 3, "stalled_hours": 6,
            "design_brief": False}
TERMINAL = {"superseded", "shipped", "merged", "live", "done", "declined", "abandoned", "cancelled", "canceled"}
START = ("run.json", "args.json", "ask.md", "outcome.json", "result.json", "journal.jsonl", "calls.jsonl")


def profile():
    return gauntlet_profile.load(os.environ.get("GAUNTLET_PROFILE") or "~/.config/gauntlet/profile.md")


def settings(prof):
    hooks = prof.get("hooks") if isinstance(prof.get("hooks"), dict) else {}
    out = dict(DEFAULTS)
    out.update({k: v for k, v in hooks.items() if k in DEFAULTS and v is not None})
    paths = prof.get("paths") if isinstance(prof.get("paths"), dict) else {}
    if isinstance(out["stop_cwds"], str):
        out["stop_cwds"] = [out["stop_cwds"]]
    out["runs_root"] = Path(os.path.expanduser(str(paths.get("runs_root") or "~/gauntlet-runs")))
    return out


def is_step(data):
    """A subagent or a workflow step: never the owner's session."""
    return bool(data.get("agent_id") or os.environ.get("CLAUDE_WORKFLOW_STEP") or os.environ.get("GAUNTLET_RUN_DIR"))


def todo_watch_owns(root):
    """todo-watch's run_watch config names this runs folder: its Stop gate pushes on these runs, not this hook."""
    home = Path(os.path.expanduser(os.environ.get("TODO_WATCH_HOME") or "~/.claude/todo-watch"))
    try:
        rw = json.loads((home / "config.json").read_text()).get("run_watch") or {}
    except (OSError, ValueError, AttributeError):
        return False
    if not isinstance(rw, dict) or rw.get("enabled") is False:
        return False
    for d in rw.get("dirs") or []:
        p = d.get("path") if isinstance(d, dict) else d
        if isinstance(p, str) and p.strip() and os.path.realpath(os.path.expanduser(p.strip())) == os.path.realpath(root):
            return True
    return False


def _json(p):
    try:
        v = json.loads(p.read_text())
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def newest_mtime(run):
    try:
        return max((e.stat().st_mtime for e in os.scandir(run)), default=0.0)
    except OSError:
        return 0.0


def state_of(run, now, cfg):
    """(state, detail) for one run folder: state is 'finished' or 'stalled' when open, else None."""
    if (run / "ACTED").exists() or not any((run / f).exists() for f in START):
        return None, ""
    age_h = (now - newest_mtime(run)) / 3600
    if age_h > float(cfg["max_age_days"]) * 24:
        return None, ""
    out = _json(run / "outcome.json") if (run / "outcome.json").exists() else None
    res = _json(run / "result.json") if (run / "result.json").exists() else None
    if out is not None or res is not None:
        o = out or {}
        verdict = str(o.get("verdict") or "").strip().lower()
        if verdict in TERMINAL or o.get("superseded_by"):
            return None, ""
        status = o.get("verdict") or o.get("status") or (res or {}).get("status") or "?"
        return "finished", f"{status}, {age_h:.0f}h"
    if age_h >= float(cfg["stalled_hours"]):
        return "stalled", f"no result, quiet {age_h:.0f}h"
    return None, ""  # still running


def open_runs(cfg, now=None):
    now = time.time() if now is None else now
    root = cfg["runs_root"]
    if not root.is_dir():
        return []
    found = []
    for run in sorted(p for p in root.iterdir() if p.is_dir() and p.name[:1] not in "._"):
        st, detail = state_of(run, now, cfg)
        if st:
            found.append({"run": str(run), "name": run.name, "state": st, "detail": detail})
    return found


def _under(path, parents):
    path = os.path.realpath(os.path.expanduser(path or ""))
    for p in parents:
        p = os.path.realpath(os.path.expanduser(str(p)))
        if path == p or path.startswith(p.rstrip(os.sep) + os.sep):
            return True
    return False


def _state_file():
    return Path(os.path.expanduser(os.environ.get("GAUNTLET_STATE_DIR") or "~/.config/gauntlet")) / "stop-blocks.json"


def _count(sid, sig, chained):
    """(blocks in a row on this same open set, blocks in a row on any set), this one included.
    None when the count cannot be saved: a count that never grows must never keep blocking."""
    f = _state_file()
    try:
        seen = json.loads(f.read_text())
        seen = seen if isinstance(seen, dict) else {}
    except (OSError, ValueError):
        seen = {}
    prev = seen.get(sid) or {}
    n = prev.get("n", 0) + 1 if chained and prev.get("sig") == sig else 1
    total = prev.get("total", 0) + 1 if chained else 1
    cutoff = time.time() - 7 * 86400
    seen = {k: v for k, v in seen.items() if isinstance(v, dict) and v.get("at", 0) > cutoff}
    seen[sid] = {"sig": sig, "n": n, "total": total, "at": time.time()}
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(seen))
        tmp.replace(f)
    except OSError:
        return None
    return n, total


def stop(data, cfg):
    """The reason to keep the session working, or None."""
    if is_step(data) or not cfg["stop"] or os.environ.get("GAUNTLET_STOP_HOOK", "").lower() in ("0", "off", "false"):
        return None
    if cfg["stop_cwds"] and not _under(data.get("cwd") or os.getcwd(), cfg["stop_cwds"]):
        return None
    if todo_watch_owns(cfg["runs_root"]):
        return None
    runs = open_runs(cfg)
    if not runs:
        return None
    sig = hashlib.sha1("|".join(f"{r['name']}:{r['state']}" for r in runs).encode()).hexdigest()[:12]
    if not data.get("session_id"):
        return None  # no session to count against: never block without a cap
    counted = _count(str(data["session_id"]), sig, bool(data.get("stop_hook_active")))
    if counted is None:
        return None  # the count could not be saved, so the cap could not hold: fail open
    n, total = counted
    cap = int(cfg["stop_max_blocks"])
    if n > cap or total > cap * 3:
        return None  # several forced turns on one open set, or many while it keeps changing: the next prompt resets it
    here = Path(__file__).resolve()
    lines = [f"- {r['name']}: {r['state']} ({r['detail']})" for r in runs[:8]]
    more = f"\n- and {len(runs) - 8} more" if len(runs) > 8 else ""
    return ("Gauntlet runs are still open (" + f"{n} of {cfg['stop_max_blocks']}" + "):\n" + "\n".join(lines) + more + "\n"
            "Act on one now: fix its residuals and ship it, deliver its preview to the owner, or resume a stalled run. "
            "Then record it, which closes the run: "
            f"python3 {here} acted <run> --by <who> --where <PR or page URL | superseded:<run> | waiting:<person> | abandoned:<why>>. "
            "Recording without doing the work is not acting on it.")


# ------------------------------------------------------------------ brief check

AGENT_TOOLS = ("Agent", "Task")
EXEMPT_TYPES = re.compile(r"^(Explore|Plan|claude-code-guide|statusline-setup|web-fetch|intent:|impeccable)", re.I)
SKIP = re.compile(r"design-skip:", re.I)
NOT_UI = re.compile(r"\b(?:credit|debit|gift|task|todo[- ]?watch|sim|test)\s+cards?\b|\bcard[- ]testing\b|"
                    r"\bdesign\s+(?:doc|decision|review|choice)s?\b|\bpaginat\w*|\bpage\s+\d+\b|\bpage\s*size\b", re.I)
UI_PATH = re.compile(r"\.(?:tsx|jsx|vue|svelte|s?css)\b|\btemplates?/\S+\.html\b", re.I)
UI_NOUN = r"(?:pages?|screens?|components?|layouts?|modals?|dialogs?|cards?|banners?|dashboards?|forms?|buttons?|heros?|" \
          r"ui|ux|mock-?ups?|wireframes?|views?|landing|header|footer|nav(?:bar)?|sidebar|styles?|look)"
UI_VERB = r"(?:build|redesign|design|restyle|style|mock|lay\s*out|polish|wireframe|create|add|make|change|update|" \
          r"rework|refresh|improve|fix|move|show|render)"
UI_ACTION = re.compile(rf"\b{UI_VERB}\w*\b(?:\W+\w+){{0,6}}?\W+{UI_NOUN}\b", re.I)
EMAIL = re.compile(r"\bemails?\b|\bnewsletters?\b|\bklaviyo\b", re.I)
WEB_NOUN = re.compile(r"\b(?:pages?|screens?|dashboards?|components?|modals?|landing)\b", re.I)


def _named(text, skill, commands=""):
    """The brief tells the agent to run this skill: 'Skill <name>' or '<name> <command>'."""
    if not skill:
        return True
    s = re.escape(skill)
    short = re.escape(skill.split(":")[-1])
    pats = [rf"\bSkill\s+(?:{s}|{short})\b"]
    if commands:
        pats.append(rf"(?:{s}|\b{short})\s+(?:{commands})\b")
    return any(re.search(p, text, re.I) for p in pats)


def required(prof, text):
    """(label, ok) pairs for each design step the brief must name, built from the profile's skills."""
    sk = prof.get("skills") if isinstance(prof.get("skills"), dict) else {}
    intent, evaluate, craft = sk.get("intent"), sk.get("intent_evaluate"), sk.get("craft")
    if EMAIL.search(text) and not WEB_NOUN.search(text):
        email = sk.get("email")
        return [(f"Skill {email}", _named(text, email))] if email else []
    out = []
    if intent:
        ns = intent.split(":")[0] if ":" in intent else intent
        ctx = re.search(rf"{re.escape(intent)}\s+context|{re.escape(ns)}'?s?\s+context|INTENT-CONTEXT\.md", text, re.I)
        out.append((f"Skill {intent} context", bool(ctx)))
        out.append((f"Skill {ns}:organize or {ns}:wireframe before the build",
                    bool(re.search(rf"{re.escape(ns)}:(?:organize|wireframe)\b", text, re.I))))
    if evaluate:
        out.append((f"Skill {evaluate} after the build", _named(text, evaluate)))
    if craft:
        out.append((f"Skill {craft} <shape|critique|audit|polish> <target>",
                    _named(text, craft, "shape|craft|critique|audit|polish")))
    return out


def brief(data, prof, cfg):
    """The reason to block this Agent or Workflow call, or None."""
    if not cfg["design_brief"] or is_step(data):
        return None
    tool, inp = str(data.get("tool_name") or ""), data.get("tool_input") or {}
    if not isinstance(inp, dict):
        return None
    if tool in AGENT_TOOLS:
        if EXEMPT_TYPES.match(str(inp.get("subagent_type") or "")):
            return None
        text = f"{inp.get('description') or ''}\n{inp.get('prompt') or ''}"
    elif tool == "Workflow":
        if re.search(r"gauntlet", str(inp.get("scriptPath") or inp.get("script") or ""), re.I):
            return None  # gauntlet templates run scripts/design.md themselves
        text = json.dumps(inp)
    else:
        return None
    if SKIP.search(text):
        return None
    probe = NOT_UI.sub(" ", text)
    if not (UI_PATH.search(probe) or UI_ACTION.search(probe)):
        return None
    missing = [label for label, ok in required(prof, text) if not ok]
    if not missing:
        return None
    return ("Blocked: this brief changes something a person sees but does not tell the agent to run the design skills "
            "as real Skill calls. Missing: " + "; ".join(missing) + ". Name each Skill call in the brief and ask the "
            "agent to list the calls it made (naming a skill is not running it). For work no person sees, add "
            "'design-skip: <why>' to the brief.")


# ------------------------------------------------------------------ acted / open

def acted(a):
    run = Path(a.run).expanduser()
    if not run.is_dir():
        sys.exit(print(f"no run folder: {run}") or 1)
    where = a.where.strip()
    if where.startswith("superseded:") and not Path(where.split(":", 1)[1].strip()).expanduser().is_dir():
        sys.exit(print(f"superseded by a run that does not exist: {where}") or 1)
    at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    (run / "ACTED").write_text(f"{a.by.strip()} -> {where} ({at})\n")
    print(f"{run.name}: acted ({a.by.strip()} -> {where})")


def read_stdin():
    try:
        data = json.load(sys.stdin)
        return data if isinstance(data, dict) else {}
    except (ValueError, OSError):
        return {}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("stop")
    sub.add_parser("brief")
    s = sub.add_parser("open"); s.add_argument("--json", action="store_true")
    s = sub.add_parser("acted"); s.add_argument("run"); s.add_argument("--by", required=True); s.add_argument("--where", required=True)
    a = ap.parse_args()
    if a.cmd == "acted":
        return acted(a)
    try:
        prof = profile()
        cfg = settings(prof)
    except Exception as e:  # a broken profile never blocks the session
        print(f"gauntlet hooks: skipped ({type(e).__name__}: {e})", file=sys.stderr)
        return 0
    if a.cmd == "open":
        runs = open_runs(cfg)
        print(json.dumps(runs, indent=1) if a.json else "\n".join(f"{r['name']}: {r['state']} ({r['detail']})" for r in runs) or "no open runs")
        return 0
    if a.cmd not in ("stop", "brief"):
        return ap.print_help()
    data = read_stdin()
    try:
        reason = stop(data, cfg) if a.cmd == "stop" else brief(data, prof, cfg)
    except Exception as e:  # a bug here must never trap the session
        print(f"gauntlet hooks: skipped ({type(e).__name__}: {e})", file=sys.stderr)
        return 0
    if not reason:
        return 0
    if a.cmd == "stop":
        print(json.dumps({"decision": "block", "reason": reason}))
        return 0
    print(reason, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main() or 0)
