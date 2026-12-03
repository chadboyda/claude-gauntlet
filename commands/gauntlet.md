---
description: Run the gauntlet on an ask: route, judge, gate, verify, deliver
argument-hint: <ask> | setup [--track ui|data|art|copy|comms|build|tool|app|pipeline|experiment|review|ops|plan] [--size s|m|l] [--stop-at mock|preview|merge|live] [--dry-run] [--no-ship] [--quiet|--smoke|--test] [--variants N] [--budget $] [--resume] | verify-live <url...> | coverage-audit | feedback | learn
---

Run the gauntlet on the request below.

Raw arguments: $ARGUMENTS

## 1. Load the skill first

Invoke the `gauntlet` skill (from this plugin) with the Skill tool before doing anything else, and follow it exactly. The workflow templates write the run's `skills.json` themselves; never write its entries by hand.

## 2. Parse the arguments

- If the first word is `setup`, run section 2b in full (it asks before installing anything) and stop there.
- If the first word is `verify-live`, `coverage-audit`, `feedback` or `learn`, run that sub-mode from the skill (section 11) with the remaining words as its input, and stop there. For `feedback`, split the owner's notes verbatim into `feedback: [{note}]` and re-invoke the last run's `workflow.js` with the same `runDir` (skill section 10).
- Otherwise split the flags from the ask text:
  - `--track <t>` (repeatable or comma-separated): force the track(s). Without it, classify from the ask (skill section 4).
  - `--size s|m|l`: force the size tier. Without it, detect it.
  - `--stop-at mock|preview|merge|live`: force the stop point. Without it, use the defaults (live for builds, preview for design, copy and plans; strict risk stops at preview before merge).
  - `--no-ship`: never merge, deploy, send or post; stop at merge-ready or preview.
  - `--quiet` (also `--smoke`, `--test`): a smoke or test run. Nothing opens on the owner's screen and no milestone preview is written, sent or opened; pass `quiet: true` in the Workflow args and record `"quiet": true` in `orchestration.json`. The run is also quiet when `GAUNTLET_NO_OPEN` is set or the session is headless (`claude -p` or the SDK: `CLAUDE_CODE_ENTRYPOINT` starts with `sdk`); check with `echo "$GAUNTLET_NO_OPEN $CLAUDE_CODE_ENTRYPOINT"` at intake.
  - `--dry-run`: print the plan only (skill section 5). Start no agents and write no files.
  - `--variants N`: number of options in Diverge (12 is the art default). Pass it as `variants` in the Workflow args.
  - `--budget $`: spend cap for paid steps. Pass it as `budgetUsd` in the Workflow args. Paid steps inside the cap run after their measured cost is logged; anything over it (or any paid step without a cap) stops with `AWAITING_COST_OK` until the owner OKs the stated cost.
  - `--resume`: find the most recent run folder for this ask under the profile's runs root and resume its `workflow.js` with `resumeFromRunId` (or continue the inline phases from `ledger.json`).
- If the ask text is empty, use the most recent request in this conversation that the owner asked to gauntlet, and quote it back in the restatement.

## 2b. Setup (`/gauntlet setup`, and by itself on the first run)

`S=${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/setup.py`. Run `python3 $S status --json` first. Setup runs when the first word is `setup`, or when `profile_exists` is false (the first run: do it here, inline, then go on with the ask). Otherwise skip this section. With `--dry-run`, never write: run `python3 $S plan` instead of `write`, show its readiness lines in the plan, and ask nothing.

1. `python3 $S write`: it matches the installed skills to the gauntlet roles (the registry `${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/registry.json`, then name and description), writes the skill map into the profile (a minimal profile when there is none; an existing profile keeps every other key) and prints the readiness list. Show the owner its first line and the basics line, not the whole table.
2. Ask about installs only when the plan lists recommended skills and either this is `/gauntlet setup` or `status` shows no recorded `choice`. Never ask in a quiet or headless run (`--quiet`, `GAUNTLET_NO_OPEN`, `claude -p`): say in one line which roles use built-in basics and that `/gauntlet setup` can install the rest, and go on. Otherwise ask with the AskUserQuestion tool (load it with ToolSearch `select:AskUserQuestion` if it is deferred), one question: "<n> roles use built-in basics. Install the recommended public skills for them?" with the options "Install all recommended (Recommended)", "Let me pick" and "Skip, use built-in basics", each with a one-line description naming the plugins (from the plan).
3. Record the answer with `python3 $S choice all|pick|skip` so a later run never asks again (only `/gauntlet setup` asks again).
   - All: `python3 $S install --yes`.
   - Pick: a second AskUserQuestion with `multiSelect: true`, one option per plan entry (label: the plugin or skill name; description: the roles it fills and its source URL), then `python3 $S install --yes --only <picked names, comma-separated>`.
   - Skip: install nothing.
   Never run `install` (or any `claude plugin` command) without that yes.
4. After an install, run `python3 $S write` again so the profile maps the new skills. A plugin installed from inside a session does not load until the owner types `/reload-plugins` (`/reload-skills` for a skill folder); no tool call can load it. So when the install came from a first run with an ask, stop here and tell the owner in two lines: what was installed, then "Type /reload-plugins, then send `/gauntlet <the ask, verbatim>` again to run it with them." For `/gauntlet setup`, tell them the same reload step and stop.
5. A role with no skill is never a blocker: the templates run the plugin's basic skill (`gauntlet:basic-<role>`) or the Claude Code built-in for it, and skip an unmapped optional role. The result's `roles` list says which.

## 3. Run

1. Load the configuration (skill section 1): `${GAUNTLET_PROFILE:-~/.config/gauntlet/profile.md}`, the project overlay `.claude/gauntlet.md` if present, the project's CLAUDE.md files and the memory directory.
2. Do S0 intake yourself (skill section 3), including the six-line plan to the owner.
3. If `--dry-run`: print the plan with the exact Workflow `args` JSON and stop.
4. Otherwise run the matching template from `${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/workflows/` with the Workflow tool (copy it into the run folder as `workflow.js` first). Typing `/gauntlet` IS the owner's opt-in to multi-agent workflows: no ultracode flag or other opt-in is needed, and every size (s included) runs through the template. The Workflow tool is often deferred: load it with ToolSearch `select:Workflow` before deciding it is missing. Before the first Workflow call, write `<run>/orchestration.json`: `{"mode": "workflow", "template": "<template file>", "tracks": [<tracks>], "size": "<s|m|l>", "tool_check": "<what ToolSearch returned>", "at": "<ISO time>"}`. Run inline only when ToolSearch returns no Workflow tool (`"reason": "workflow_tool_absent"`) or the Workflow call itself fails to start (`"reason": "workflow_start_failed"`); then write `{"mode": "inline", "reason": ..., "evidence": "<the ToolSearch result or the error, verbatim>", "tracks": [...], "size": ...}`, say so in the six-line plan and in the report, and still run every phase, skill role and the S8 review page (skill section 6, "Inline runs"). No other reason (size s, a small ask, speed, cost) allows inline; `report-check.py` fails any other reason. The workflow runs in the background: wait for its completion notice before the self-audit and report, and never end the turn with only "it is running" while the session can wait. In a headless `claude -p` session, background work is stopped 10 minutes after the last turn unless `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` is set; if it is not set, say in the plan that the run may be cut off and how to rerun with it. Pass `toolsDir: "${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts"`, the profile's skill-role map as `skills`, its `voice`, `calibration` and `concurrency` keys as the args of the same names, `anti_exemplars.items` as `antiExemplars`, `art.banned_models` as `bannedModels`, `delivery.deliver_within_minutes` as `deliverWithinMinutes`, `ship.watch_minutes` as `watchMinutes` (build: `strict` for the strict class, else `default`), `readability.phone_screens_max` as `phoneScreensMax`, `budgetUsd` from `--budget` (or the profile's `spend.per_run_usd`), `postMetrics: true` when the run will post numbers to chat (they go out as a chart through the profile's `chart_post` skill), the reader as `audience`, and the requester's thread and artifact links as `channels`. When the Workflow tool is absent or fails to start, run the same phases inline with subagents.
5. For more than one track, chain them: design or copy first to an approved preview, then build with that preview as `approvedMock`.
6. Act on the returned `status` exactly as the skill says (`NEEDS_OWNER`, `AWAITING_PICK`, `AWAITING_COST_OK`, `STEER`, `HELD`, `PASS`, `PASS_WITH_RESIDUALS`, `BLOCKED`). Owner answers to decision cards go back in as `answers` (`{card, answer, at, stage}`, with `stage` copied from the card so a resume replays every step before it from cache), each card answer is appended to `ask.md` as a `## answer | owner | <its at> | card <id>` block, and each other owner message as a `## follow-up | owner | <ISO time> | <link>` block.
7. Run the self-audit (skill section 9) yourself before any report:
   - save the whole result to `<run>/review/result.json`;
   - Read every PNG in `must_open` at full size and append `{path, sha256, note, ok}` for each to `<run>/review/opened.json`;
   - run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/report-check.py <run>` and report nothing until it exits 0 (it also fails a run with no `orchestration.json` or an inline run without an allowed reason, a copy or comms run with no voice and humanize proof in `skills.json`, and a run that reached a preview with no `review/index.html`);
   - spot-check any batch output with `spot-sample.py`;
   - treat any entry left in `gaps` as `BLOCKED` (the template's audit already re-ran the steps whose skill proof failed; what remains needs a fix and a resume).
8. Publishing (G14): after publishing any page, read it back (for a claude.ai Artifact: the read action, with `paths` for its files, into `<run>/review/readback/`), run `node ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/publish-check.mjs diff --before <run>/review/index.html --after <read-back page> --out <run>/review/readback-diff.json`, record `{url, readback, diff_report, audience: "owner", published_at}` in `<run>/review/published.json`, and share the link only after `report-check.py <run> --require-publish` exits 0. Before sharing or posting to anyone else, run `report-check.py <run> --may-share <audience> --url <the owner copy's url> --ok-quote "<owner's words>" --text <the text going out>`: the OK is a yes to the card "Share <url> with <audience>?" (cards.json `{id, question, url, created_at}`; the answer in answers.json is a yes and nothing else, such as "Yes" or "Yes please"), given after that copy's `published_at` with no owner word after it other than another plain yes; an owner chat message is the reason to put the card, never the OK. Record `copy` on a stakeholder entry whose url differs from the owner copy's. Any image converted to another format gets `publish-check.mjs diff --before <original> --after <converted>` first.

8b. Opening the review page: never run `open`, `xdg-open` or `osascript` yourself, and never tell an agent to. The only opener is `python3 ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/open-review.py <run> --profile <profile>`, run once after `report-check.py` exits 0. It opens nothing for a quiet run (smoke, test, `GAUNTLET_NO_OPEN`, headless) and nothing a second time; then give the absolute path instead.

## 4. Report

- Lead with one line: the state (`PASS`, `PASS_WITH_RESIDUALS`, `BLOCKED`, held for a pick or an answer) and the recommendation.
- Then the deliverable on the profile's delivery surface (review page, published page or decision pack), never a `.md` path or a folder. A published page is linked only after its read-back passed.
- Then the roles that ran a built-in basic or a Claude Code built-in, and the optional roles skipped (from the result's `roles`), with one line on `/gauntlet setup` when any used a basic.
- Then the skills invoked with their proof (from `skills.json`), the gate scores by round, residuals with evidence, and the cost.
- Use absolute paths and the owner's time zone. Keep it short; the review page carries the detail.
