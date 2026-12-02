#!/usr/bin/env python3
"""Open the run's review page for the owner: at most once, and never for a quiet run (stdlib only).

Usage:
  open-review.py --self-test
  open-review.py RUN_DIR [--profile P] [--page PATH] [--dry-run]

The ONLY way a gauntlet run opens anything on the owner's screen. Workflow agents never open pages, files or
tabs (no `open`, `xdg-open`, `osascript`, `start`); milestone previews are written to RUN/previews/ and listed.

It does NOT open (exit 0, prints {"opened": false, "reason": ...}) when:
  - GAUNTLET_NO_OPEN is set to anything but "", "0" or "false";
  - the session is headless (`claude -p` or the SDK: CLAUDE_CODE_ENTRYPOINT starts with "sdk");
  - the run is quiet: RUN/orchestration.json has quiet, smoke or test true, or the verbatim ask (the first
    block of RUN/ask.md) carries --quiet, --smoke or --test;
  - the page was already opened once (RUN/review/owner-open.json exists);
  - the page does not exist (exit 1).
Otherwise it runs the profile's delivery.open_command ("<file>" is replaced by the page; default `open <file>` on
macOS, `xdg-open <file>` elsewhere) and records {page, at, command} in RUN/review/owner-open.json.
"""
import datetime
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gauntlet_profile  # noqa: E402

QUIET_FLAGS = re.compile(r"(^|\s)--(quiet|smoke|test)\b")


def quiet_reason(run, env):
    v = str(env.get("GAUNTLET_NO_OPEN", "")).strip().lower()
    if v not in ("", "0", "false", "no"):
        return "GAUNTLET_NO_OPEN is set"
    if str(env.get("CLAUDE_CODE_ENTRYPOINT", "")).lower().startswith("sdk"):
        return "headless session (claude -p or the SDK): nobody is at the screen"
    o = run / "orchestration.json"
    if o.exists():
        try:
            d = json.loads(o.read_text(encoding="utf-8"))
        except ValueError:
            d = {}
        if isinstance(d, dict) and any(d.get(k) is True for k in ("quiet", "smoke", "test")):
            return "quiet run (orchestration.json)"
    ask = run / "ask.md"
    if ask.exists():
        first = re.split(r"\n## ", ask.read_text(encoding="utf-8", errors="replace"), maxsplit=1)[0]
        if QUIET_FLAGS.search(first):
            return "quiet run (--quiet, --smoke or --test in the ask)"
    if (run / "review" / "owner-open.json").exists():
        return "already opened once for the owner"
    return ""


def command_for(page, profile):
    cmd = ""
    if profile:
        try:
            cmd = str(gauntlet_profile.get(gauntlet_profile.load(profile), "delivery.open_command") or "")
        except Exception:  # noqa: BLE001 - a broken profile falls back to the plain opener
            cmd = ""
    if "<file>" not in cmd:
        cmd = ("open" if sys.platform == "darwin" else "xdg-open") + " <file>"
    return [part.replace("<file>", str(page)) for part in shlex.split(cmd)]


def decide(run, page, env, profile=None):
    if not page.exists():
        return {"opened": False, "reason": f"no review page at {page}"}, None
    why = quiet_reason(run, env)
    if why:
        return {"opened": False, "reason": why}, None
    return {"opened": True, "page": str(page)}, command_for(page, profile)


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) >= 2 else 2
    if argv[1] == "--self-test":
        return _self_test()
    run = Path(argv[1]).expanduser().resolve()
    opts = {argv[i]: argv[i + 1] for i in range(2, len(argv) - 1) if argv[i].startswith("--")}
    page = Path(opts.get("--page", run / "review" / "index.html")).expanduser().resolve()
    res, cmd = decide(run, page, os.environ, opts.get("--profile"))
    if cmd:
        res["command"] = cmd
    if cmd and "--dry-run" not in argv:
        try:
            rc = subprocess.run(cmd, check=False).returncode
        except OSError as ex:
            rc = f"{type(ex).__name__}: {ex}"
        if rc != 0:
            # leave no record, so a fixed opener can try again
            res = {"opened": False, "reason": f"the opener failed ({rc})", "command": cmd}
            print(json.dumps(res))
            return 1
        (run / "review" / "owner-open.json").write_text(json.dumps(
            {"page": str(page), "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "command": cmd}, indent=2))
    print(json.dumps(res))
    return 1 if (not res["opened"] and res["reason"].startswith("no review page")) else 0


def _self_test():
    import tempfile
    bad = 0

    def make(orch=None, ask="## ask | owner | 2026-12-02T13:37:00-06:00 | /gauntlet\n--track copy rewrite the line\n", opened=False, page=True):
        r = Path(tempfile.mkdtemp())
        (r / "review").mkdir()
        if page:
            (r / "review" / "index.html").write_text("<html><body>review</body></html>")
        if orch is not None:
            (r / "orchestration.json").write_text(json.dumps(orch))
        (r / "ask.md").write_text(ask)
        if opened:
            (r / "review" / "owner-open.json").write_text("{}")
        return r

    owner = {"CLAUDE_CODE_ENTRYPOINT": "cli"}
    cases = [
        ("a real owner run opens once", make(), owner, True),
        ("GAUNTLET_NO_OPEN", make(), owner | {"GAUNTLET_NO_OPEN": "1"}, False),
        ("GAUNTLET_NO_OPEN=0 still opens", make(), owner | {"GAUNTLET_NO_OPEN": "0"}, True),
        ("headless claude -p", make(), {"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}, False),
        ("SDK session", make(), {"CLAUDE_CODE_ENTRYPOINT": "sdk-ts"}, False),
        ("quiet in orchestration.json", make({"mode": "workflow", "quiet": True}), owner, False),
        ("smoke in orchestration.json", make({"mode": "workflow", "smoke": True}), owner, False),
        ("--smoke in the ask", make(ask="## ask | owner | t | x\n--track copy --smoke rewrite it\n"), owner, False),
        ("--test in the ask", make(ask="## ask | owner | t | x\n--test --track copy rewrite it\n"), owner, False),
        ("a later block mentioning --smoke does not make it quiet",
         make(ask="## ask | owner | t | x\nrewrite it\n\n## reading | orchestrator | t | -\nnot a --smoke\n\n## note | o | t | -\n--smoke\n"), owner, True),
        ("already opened once", make(opened=True), owner, False),
        ("no page", make(page=False), owner, False),
    ]
    for name, run, env, want in cases:
        res, cmd = decide(run, run / "review" / "index.html", env)
        if res["opened"] != want or (want and not cmd):
            bad += 1
            print(f"FAIL {name}: {res}")
    # a failing opener leaves no record, so the run can try again
    import contextlib
    import io
    r = make()
    (r / "p.md").write_text("```yaml\ndelivery:\n  open_command: \"false <file>\"\n```\n")
    with contextlib.redirect_stdout(io.StringIO()):
        old = os.environ.get("CLAUDE_CODE_ENTRYPOINT"), os.environ.get("GAUNTLET_NO_OPEN")
        os.environ["CLAUDE_CODE_ENTRYPOINT"] = "cli"
        os.environ.pop("GAUNTLET_NO_OPEN", None)
        try:
            rc = main(["open-review.py", str(r), "--profile", str(r / "p.md")])
        finally:
            for k, v in zip(("CLAUDE_CODE_ENTRYPOINT", "GAUNTLET_NO_OPEN"), old):
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    if rc != 1 or (r / "review" / "owner-open.json").exists():
        bad += 1
        print(f"FAIL a failed opener must not record an open (rc={rc})")
    cmd = command_for(Path("/x/review/index.html"), None)
    if cmd[-1] != "/x/review/index.html":
        bad += 1
        print(f"FAIL default command: {cmd}")
    print("open-review self-test: ok" if not bad else f"open-review self-test: {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
