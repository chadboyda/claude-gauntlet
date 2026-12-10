#!/usr/bin/env python3
"""Stdin fixtures for session_hooks.py: the Stop check and the brief check, false positives and false negatives."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOOK = HERE / "session_hooks.py"
PROFILE = """```yaml
skills:
  intent: "intent:intent"
  intent_evaluate: "intent:evaluate"
  craft: "impeccable"
  email: "marketing-skills:emails"
paths:
  runs_root: "{root}"
hooks:
  design_brief: true
  stalled_hours: 6
```
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.root = t / "runs"
        self.root.mkdir()
        self.prof = t / "profile.md"
        self.prof.write_text(PROFILE.format(root=self.root))
        self.env = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_WORKFLOW_STEP", "GAUNTLET_RUN_DIR", "GAUNTLET_STOP_HOOK")}
        self.env.update(GAUNTLET_PROFILE=str(self.prof), GAUNTLET_STATE_DIR=str(t / "state"), TODO_WATCH_HOME=str(t / "tw"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, cmd, payload, **env):
        e = dict(self.env, **env)
        p = subprocess.run([sys.executable, "-I", str(HOOK), cmd], input=payload if isinstance(payload, str) else json.dumps(payload),
                           capture_output=True, text=True, env=e, timeout=20)
        return p.returncode, p.stdout, p.stderr

    def make_run(self, name, files, age_h=0.0):
        run = self.root / name
        run.mkdir()
        for f, body in files.items():
            (run / f).write_text(body if isinstance(body, str) else json.dumps(body))
        t = time.time() - age_h * 3600
        for p in [*run.iterdir()]:
            os.utime(p, (t, t))
        return run


class StopHook(Base):
    def blocked(self, payload=None, **env):
        rc, out, err = self.run_hook("stop", payload if payload is not None else {"session_id": "s1", "cwd": "/x"}, **env)
        self.assertEqual(rc, 0, err)
        return json.loads(out)["reason"] if out.strip() else None

    def test_outcome_only_run_is_open(self):
        # the Dec 10 miss: Workflow-tool runs keep only outcome.json, the old hook looked for result.json
        self.make_run("2026-12-08-sponsored", {"args.json": {}, "outcome.json": {"verdict": "awaiting_owner"}}, age_h=24)
        reason = self.blocked()
        self.assertIn("2026-12-08-sponsored: finished (awaiting_owner", reason)
        self.assertIn("to the owner", reason)

    def test_result_json_run_is_open(self):
        self.make_run("r-result", {"run.json": {}, "result.json": {"status": "PASS_WITH_RESIDUALS"}}, age_h=2)
        self.assertIn("r-result: finished (PASS_WITH_RESIDUALS", self.blocked())

    def test_stalled_run_is_open_and_running_run_is_not(self):
        self.make_run("r-stalled", {"run.json": {}, "calls.jsonl": ""}, age_h=12)
        self.make_run("r-running", {"run.json": {}, "journal.jsonl": ""}, age_h=1)
        reason = self.blocked()
        self.assertIn("r-stalled: stalled", reason)
        self.assertNotIn("r-running", reason)

    def test_acted_terminal_and_old_runs_are_closed(self):
        self.make_run("r-acted", {"outcome.json": {"status": "PASS"}, "ACTED": "x"}, age_h=1)
        self.make_run("r-super", {"outcome.json": {"verdict": "superseded"}}, age_h=1)
        self.make_run("r-old", {"outcome.json": {"status": "PASS"}}, age_h=24 * 4)
        self.assertIsNone(self.blocked())

    def test_steps_and_subagents_never_blocked(self):
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        self.assertIsNone(self.blocked({"session_id": "s", "agent_id": "a1"}))
        self.assertIsNone(self.blocked(CLAUDE_WORKFLOW_STEP="1"))
        self.assertIsNone(self.blocked(GAUNTLET_RUN_DIR=str(self.root / "r")))

    def test_reblocks_up_to_the_cap_then_lets_go(self):
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        p = {"session_id": "s9", "cwd": "/x"}
        self.assertIn("(1 of 3)", self.blocked(p))
        chained = dict(p, stop_hook_active=True)
        self.assertIn("(2 of 3)", self.blocked(chained))  # the old hook let go here
        self.assertIn("(3 of 3)", self.blocked(chained))
        self.assertIsNone(self.blocked(chained))
        self.assertIn("(1 of 3)", self.blocked(p))  # a new prompt starts a new chain

    def test_progress_resets_the_count(self):
        self.make_run("a", {"outcome.json": {"status": "PASS"}}, age_h=1)
        b = self.make_run("b", {"outcome.json": {"status": "PASS"}}, age_h=1)
        p = {"session_id": "s2", "stop_hook_active": True}
        self.blocked(dict(p, stop_hook_active=False))
        self.blocked(p)
        (b / "ACTED").write_text("me -> https://example.test/pr/1\n")
        self.assertIn("(1 of 3)", self.blocked(p))

    def test_unsaveable_count_fails_open(self):
        # a count that cannot be written never grows, so it must not block at all
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        bad = Path(self.env["GAUNTLET_STATE_DIR"])
        bad.parent.mkdir(parents=True, exist_ok=True)
        bad.write_text("not a folder")
        self.assertIsNone(self.blocked({"session_id": "s", "stop_hook_active": True}))

    def test_changing_open_set_still_hits_the_hard_cap(self):
        p = {"session_id": "s3", "stop_hook_active": True}
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        self.blocked(dict(p, stop_hook_active=False))
        got = []
        for i in range(12):  # a new run lands before every forced turn
            self.make_run(f"r{i}", {"outcome.json": {"status": "PASS"}}, age_h=1)
            got.append(self.blocked(p))
        self.assertIsNone(got[-1])
        self.assertLessEqual(sum(r is not None for r in got), 8)

    def test_missing_session_id_never_blocks(self):
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        self.assertIsNone(self.blocked({"cwd": "/x"}))

    def test_stop_cwds_as_a_string(self):
        self.prof.write_text(self.prof.read_text().replace("hooks:\n", "hooks:\n  stop_cwds: \"/only/here\"\n"))
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        self.assertIsNone(self.blocked({"session_id": "s", "cwd": "/elsewhere"}))
        self.assertIsNotNone(self.blocked({"session_id": "s", "cwd": "/only/here/repo"}))

    def test_todo_watch_run_watch_takes_over(self):
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        tw = Path(self.env["TODO_WATCH_HOME"])
        tw.mkdir()
        (tw / "config.json").write_text(json.dumps({"run_watch": {"dirs": [{"path": str(self.root)}]}}))
        self.assertIsNone(self.blocked())

    def test_stop_cwds_limits_sessions(self):
        self.prof.write_text(self.prof.read_text().replace("hooks:\n", "hooks:\n  stop_cwds: [\"/only/here\"]\n"))
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        self.assertIsNone(self.blocked({"session_id": "s", "cwd": "/elsewhere"}))
        self.assertIsNotNone(self.blocked({"session_id": "s", "cwd": "/only/here/repo"}))

    def test_bad_stdin_never_traps(self):
        self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        rc, out, _ = self.run_hook("stop", "")
        self.assertEqual(rc, 0)  # empty stdin still checks (no session id), never crashes

    def test_acted_command(self):
        run = self.make_run("r", {"outcome.json": {"status": "PASS"}}, age_h=1)
        p = subprocess.run([sys.executable, str(HOOK), "acted", str(run), "--by", "agent x", "--where", "superseded:/nope"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 1)
        p = subprocess.run([sys.executable, str(HOOK), "acted", str(run), "--by", "agent x", "--where", "https://example.test/pr/2"],
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue((run / "ACTED").read_text().startswith("agent x -> https://example.test/pr/2"))
        self.assertIsNone(self.blocked())


class BriefHook(Base):
    def rc(self, prompt, tool="Agent", sub="general-purpose", **env):
        inp = {"description": "x", "prompt": prompt, "subagent_type": sub} if tool == "Agent" else prompt
        return self.run_hook("brief", {"tool_name": tool, "tool_input": inp, "session_id": "s"}, **env)[0]

    def test_backend_briefs_pass(self):
        for p in ["Stop the card-testing bots on checkout: add a fraud rule for stolen credit cards.",
                  "Fix the todo-watch daemon so a closed task card stops nagging. Python only.",
                  "Fix pagination: page 2 API bug in the deals endpoint.",
                  "Write the design doc for the payout retry.",
                  "Fix the Celery retry in the payout task."]:
            self.assertEqual(self.rc(p), 0, p)

    def test_ui_brief_without_skills_blocks(self):
        self.assertEqual(self.rc("Redesign the deal page hero so the price reads first."), 2)
        self.assertEqual(self.rc("Fix the spacing in src/components/Cart.tsx"), 2)

    def test_ui_brief_with_skills_passes(self):
        p = ("Redesign the deal page hero. Run Skill intent:intent context, then Skill intent:organize, then Skill impeccable "
             "shape hero; build; then impeccable critique hero and Skill intent:evaluate.")
        self.assertEqual(self.rc(p), 0)

    def test_email_brief_needs_only_the_email_skill(self):
        self.assertEqual(self.rc("Fix the email template HTML for the deal-end email."), 0)  # no UI action on a page
        self.assertEqual(self.rc("Redesign the deal-end email layout in the email tool."), 2)
        self.assertEqual(self.rc("Redesign the deal-end email layout in the email tool. Run Skill marketing-skills:emails."), 0)

    def test_skip_exempt_and_steps(self):
        self.assertEqual(self.rc("Redesign the deal page. design-skip: backend copy only"), 0)
        self.assertEqual(self.rc("Redesign the deal page.", sub="Explore"), 0)
        self.assertEqual(self.rc("Redesign the deal page.", CLAUDE_WORKFLOW_STEP="1"), 0)
        self.assertEqual(self.rc({"scriptPath": "/p/gauntlet/workflows/ui.js", "args": {"ask": "redesign the page"}}, tool="Workflow"), 0)
        self.assertEqual(self.rc({"scriptPath": "/w/x.js", "args": {"ask": "redesign the page"}}, tool="Workflow"), 2)

    def test_off_by_default_and_bad_stdin(self):
        self.prof.write_text(self.prof.read_text().replace("design_brief: true", "design_brief: false"))
        self.assertEqual(self.rc("Redesign the deal page hero."), 0)
        self.assertEqual(self.run_hook("brief", "not json")[0], 0)
        self.assertEqual(self.run_hook("brief", "")[0], 0)


if __name__ == "__main__":
    unittest.main()
