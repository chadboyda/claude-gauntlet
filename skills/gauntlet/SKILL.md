---
name: gauntlet
description: This skill should be used when the user asks to "run the gauntlet", "run the full gauntlet", "full gauntlet", "full skill + process gauntlet", "ultracode gauntlet", "/gauntlet", "gauntlet this", "give it the full treatment", "use all the standard skills", "judge it, fix it and ship it", or wants a design, copy, build, research, dashboard or art task done to the highest bar with real context, divergent options, a judge panel, adversarial review, a bounded fix and re-gate loop, real-use verification and a reviewable package.
version: 0.2.0
---

# Gauntlet

The gauntlet is one spine for doing work at the owner's bar: lock the intent, ground the work in the real thing, explore options, judge them against the owner's own words, fix and re-gate until the bar is met or the remaining blockers are listed, verify in real use, and deliver something the owner can review in one look.

Three lessons drive every rule here:
- First-look accepts come from **real context** (real pages, data, brand) plus the **owner's own words used as hard constraints**. Structure alone does not get there.
- Most failures are **intent, premise and scope misses** that a check existed for but did not carry the original ask, or **findings that were found and then ignored**.
- Adversarial review pays off for correctness, security, money and numbers. For taste it only works when the judge holds the owner's words, the real page and the original ask.

## 1. Load the configuration first

Resolve these before anything else. Later sources override earlier ones; the ask overrides all of them.

1. Plugin defaults: this skill and `references/`.
2. Owner profile: `${GAUNTLET_PROFILE:-~/.config/gauntlet/profile.md}`. Read it in full. It maps skill roles to installed skills, and names the voice source, image models, review tools, deploy steps, delivery surfaces, bans, rubric, calibration set, permissions, caps and people.
3. Project overlay, if present: `.claude/gauntlet.md` in the repo or workspace root.
4. The project's `CLAUDE.md` files and the memory directory (decisions ledger, standing rules).

If no profile exists, say so in one line and run setup first (`/gauntlet` command, section 2b): it writes a profile with the installed skills mapped to roles and asks once before installing the recommended public skills from `registry.json`. A role the profile leaves empty runs the plugin's basic skill (`gauntlet:basic-<role>`) or the Claude Code built-in for it; an unmapped optional role is skipped. Neither ever blocks a run; the report lists them. Never invent owner preferences; a missing key means "ask once or use the neutral default".

## 2. Non-negotiables

- Save the verbatim ask before any agent starts; every judge and fixer reads it every round.
- Every named skill runs through the Skill tool and leaves skill-specific proof in `skills.json`. Running a skill is not passing its gate. In the templates this is mechanical: each step declares the skill roles it must run, its typed `skills_invoked` entries go into the run's skill log (written verbatim to `skills.json`), a missing role or missing proof gets one proof repair (the missing skills run on the step's own output; the work is not rebuilt), and a gap that survives the repair makes the run `BLOCKED`. Never write `skills.json` entries by hand.
- Build and judge in real context: the real page DOM, real components, real data, real output.
- Findings use a typed severity enum. No regex on free text. Every finding ends fixed, refuted with evidence, or deferred to the owner; "clean" requires fixed + refuted + deferred = found.
- The fix loop lives inside the run's script, with caps, plateau detection and exit states `PASS`, `PASS_WITH_RESIDUALS`, `BLOCKED`. Never hand back a bare "failed".
- No silent scope cuts, no deleted owner-set facts, no added enforcement, hedging or new rules without asking.
- Nothing reaches the owner before its gate passes, except a labeled PREVIEW of gated pieces.
- Deliverables are never a `.md` path or a folder: use the delivery surfaces in the profile (review page, artifact, decision pack, team doc).
- Done means live and verified in real use for anything that ships.

## 3. S0 intake (the orchestrator does this itself, before any agent)

0. Stop stale runs first. List running workflows and agents for this ask or surface (the task list, agent list and workflow runs), stop every one from an earlier version or a rejected direction, and confirm nothing stale still writes to the worktree or run folder. One gauntlet per worktree.
1. Create the run folder `<paths.runs_root>/<YYYY-MM-DD>-<slug>/` (never `/tmp`) and create `<run>/.started` in it right away (`touch <run>/.started`; never touch, recreate or delete it later: every owner-OK, backup and skill-proof check dates itself against it, and inline runs need it as much as the templates). Save the verbatim ask to `ask.md`, then append every later message as its own block headed `## <kind> | <who> | <ISO time with offset> | <link>`, where `<who>` is `owner`, `stakeholder (<name>)` or `orchestrator` (append-only). Only owner blocks and `answers.json` count as an owner OK, and only when given after the item they approve was proposed (`scripts/owner_quote.py`); the original ask, your readings and stakeholder lines never do. When you put a cut or change to the owner, append `## proposal | orchestrator | <ISO time now> | <item id>` with the proposal and set the item's `proposed_at` to that time (or make a decision card: `cards.json` gets `{id, question, items, url?, created_at}`). The script reads the proposal itself: a `proposed_at` with no proposal block, one before `.started`, an owner line above the proposal in `ask.md`, or an owner block dated before `.started` or in the future never passes. An OK to share follows G14 (`references/gates.md`): it is always a yes to the card "Share <url> with <audience>?" (cards.json `{id, question, url, created_at}`; the answer in answers.json is a yes and nothing else, such as "Yes" or "Yes please"), given after that copy's `published_at`; an owner chat message such as "<url> looks good, share it" is the reason to put the card, never the OK itself. `report-check.py --may-share <audience> --url <copy> --ok-quote "<the answer>"` checks it, and the newest owner word decides: any owner message or answer after the yes, other than another plain yes, means ask again.
   Write `<run>/facts.json` now (`[]` when there are no facts) and record the intake baseline below on EVERY run, before any agent starts: the first `facts-baseline` call trusts every row, so it is refused once `review/`, `designs/` or `drafts/` exist. If the work redoes an existing page or file, back it up first, before any agent starts: `python3 ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/text-audit.py snapshot <files> --out <run>/backup --facts <run>/facts.json` (add `--base <base branch>` for files in a git repo; never pass a `--run` other than the folder holding `facts.json`, which snapshot refuses). Then run `text-audit.py facts-baseline <run>/facts.json` (the templates' intake does it; inline runs do it here) and keep the `baseline_rows`, `baseline_sha256`, `intake_manifest_rows`, `intake_manifest_sha256` and `started_at` lines it prints, outside the run folder (in your own notes or the workflow's memory). Its first call copies the trusted backups into `<run>/facts.intake-manifest.json`: from then on only those backups count as the owner's dates, `snapshot --facts` is refused (file times and git refs can be set by the run: `touch -t` on a page, `rm` and `touch .started`, a commit then `--base HEAD`), and `dates`, `kept-dates` and `lint` re-check each intake backup every time. Before delivery, run `text-audit.py facts-guard <run>/facts.json --expect-rows N --expect-sha SHA --expect-manifest-rows M --expect-manifest-sha MSHA --expect-started ISO` with the kept values: it fails when the baseline, the intake manifest or the run start changed. Never add a date row to `facts.json` by hand: a row added after the intake baseline counts only when it is the owner's yes to a date card: `cards.json` holds `{id, question: "Use <date> for <what>?", created_at}` (one date per card, no "or"), the owner (an answer with no `who` or `who: "owner"`) answered it with a yes and nothing else after it was made, the newest answer to that card is still a yes, and the row records `card: <id>`, `quote: <that yes, word for word>` and a value that is exactly the card's date. Free-text owner lines never set a date after intake ("Dec 8 is unrealistic", "probably Dec 8", "Launch is Dec 8. Scratch that." cannot be told apart reliably), so turn any date the owner mentions mid-run into a date card, or it is a `measured` row (below). When `dates` flags a date the owner did set, never delete it: put the date card.
2. Restate the ask in two lines or fewer: object · the decision or outcome it serves · audience · surface(s) · goal in the owner's words · stop point · deadline.
3. Apply the ambiguity rule. Ask one line now only when two readings would build different things, or the source material implies a different object than the literal words. Otherwise proceed and log the reading in `ask.md` as a `## reading | orchestrator | <time>` block (it is never an owner OK).
4. Extract `constraints[]` into `constraints.json`: format instructions, references to copy exactly, stop points, limits ("don't ship", "don't move"), things to keep, things forbidden. Each item carries its verbatim quote.
5. Classify track(s), size and risk class (section 4).
6. Tell the owner, in six lines or fewer: the restated ask, tracks and size, the steps with the skill each runs, the stop point, and what they will see and when. If the ask came from someone else's thread, acknowledge the requester the way the profile says.
7. Register the run as a tracked task with a `done_when` in the tracker the profile names. If the ask has a date, create the T-3h trigger and the T-90 go/no-go now (the templates' intake does this too and records a gap when it cannot).
8. Watch the stakeholder channels for the whole run: the requester's thread and the comments on any artifact you share. Set a watch (a Monitor or a scheduled check) that appends new messages to `ask.md`, and pass the links as `channels`; the templates also check them before judging and before packaging and stop with `STEER` on material input.

The history pass (rules, agreed scope, protected facts, prior rejections, decided items, overlapping asks) runs as the first agent of every template; inline runs start a read-only subagent for it.

## 4. Classify: track, size, risk, stop point

| Track | Signals in the ask | Reference | Template |
|---|---|---|---|
| ui | screen, page, flow, mock, redesign, component, admin UI | `references/ui-design.md` | `workflows/design-gauntlet.js` |
| data | dashboard, metrics page, report view, chart | `references/dashboard-data.md` | `workflows/design-gauntlet.js` (track `data`) |
| art | illustration, badge, hero art, social card, brand visuals | `references/visual-art.md` | `workflows/design-gauntlet.js` (track `art`) |
| copy | email, landing or comparison page copy, announcement | `references/copy-email.md` | `workflows/copy-gauntlet.js` |
| comms | a post, DM, team doc or reply made as the owner | `references/copy-email.md` (comms) | `workflows/copy-gauntlet.js` (track `comms`, size s) |
| build | feature, fix, backend change, anything that merges | `references/feature-build.md` | `workflows/build-gauntlet.js` |
| tool, app, pipeline, experiment, review, ops | plugin, desktop app or extension, LLM pipeline, A/B setup, someone else's PR, backfill or third-party change | `references/feature-build.md` (variants) | `workflows/build-gauntlet.js` (set `track`) |
| plan | research, plan, strategy, analysis, "why did X happen" | `references/research-plan.md` | `workflows/research-gauntlet.js` |

More than one track is normal. Chain them: design (or copy) runs first and stops at an approved preview; the build run then uses the approved mock as its mock-vs-build reference.

**Size** (detected, overridable with `--size`):

| Tier | Use when | Diverge | Judge | Loop |
|---|---|---|---|---|
| s | one surface, existing components, a concrete note | 1-2 options | owner-rubric lens + one cold reader | 1 fix round, then one re-gate |
| m | one feature on 1-2 surfaces | 3 directions (12-up sheet for art) | full panel | caps in `references/loops.md` |
| l | several surfaces or repos, strategy, campaigns | 3 directions or 12-up plus a research triad | full panel + domain lens | caps |

Size up when a second surface appears, the strict risk class applies, or the owner says "full gauntlet". Never skippable at any size: annotated screenshots for anything visual; simplify plus one real review for any code; real-use verify for builds.

**Risk class**: `strict` when the work touches any class the profile lists (by default checkout, payments, refunds, auth and security, live email sends, prod data writes). Strict blocks on medium findings everywhere and always stops at `preview` before merge unless the profile's sign-off map says otherwise.

**Stop point** defaults: `live` for builds, `preview` for design, copy and plans, `preview` whenever the owner says "show me first". `--stop-at` and `--no-ship` override.

## 5. `--dry-run`

Do S0 steps 2-6 read-only and print the plan: restatement, reading chosen (or the one ambiguity question), tracks, size, risk, stop point, each phase with the skill each runs (resolved through the profile), gates that apply, the template and the exact `args` JSON, the run folder that would be created, and what the owner sees when. Start no agents and write no files.

## 6. Run it

**Default: the Workflow tool.** Invoking `/gauntlet` (or asking to gauntlet something) is the owner's opt-in to multi-agent workflows; no ultracode flag or other opt-in is needed, and every size runs through the template (size s only shrinks what the template does: 2 drafts, the owner lens plus one cold reader, one fix round).
1. Load the Workflow tool with ToolSearch `select:Workflow` (it is often deferred, so a name missing from the first tool list does not mean it is absent), then load the `workflow-authoring` skill.
2. Copy the matching template from `${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/workflows/` into the run folder as `workflow.js`, so steering edits stay with the run. Then name the copy after the run: in its `meta` literal, set `name` to `<track>: <run slug>` (for example `design: appsumo-live`) and start `description` with a plain 3-8 word summary of the ask, so the owner can tell runs apart in /workflows and task lists (2026-12-03: four runs all showed the same template name). Keep `meta` a pure literal, and rename only before the first call: a renamed copy does not change any prompt, so the resume cache is unaffected. Write `<run>/orchestration.json`: `{"mode": "workflow", "template": "<file>", "tracks": [...], "size": "<s|m|l>", "tool_check": "<what ToolSearch returned>", "at": "<ISO time>"}`. Write `<run>/run-settings.json` as `{"goal", "reading", "audience", "targets", "exemplars"}` with exactly the values you pass in `args` (empty string or list when unset). Prompts point to this file instead of embedding the run context, so the resume cache survives. Intake reads it back (a missing file or a different goal stops the run), and the last agent call of every invocation compares the file with `args` again (any difference is a high gap). Pass `invocation` (the call's ISO time) in `args` on every call, first or resume, so that closing check runs fresh instead of replaying.
3. Call the Workflow tool with `scriptPath` set to that copy and `args`:

```json
{
  "goal": "<verbatim ask>",
  "runDir": "<absolute run folder>",
  "profile": "<resolved profile path>",
  "track": "ui",
  "size": "m",
  "risk": "normal",
  "stopAt": "preview",
  "noShip": false,
  "targets": ["<urls, routes or paths>"],
  "exemplars": ["<named exemplars or capture paths>"],
  "skills": { "intent": "<skill>", "craft": "<skill>", "...": "resolved from profile.skills" },
  "toolsDir": "${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts",
  "reading": "<owner-confirmed reading, only after an ambiguity question>",
  "audience": "<who reads the output; scopes culture terms in lint>",
  "voice": { "key": "<profile voice.key>", "samples_max": 3, "must_run": ["<profile voice.must_run>"] },
  "calibration": { "accepted": [{ "label": "", "path": "" }], "rejected": [{ "label": "", "path": "" }] },
  "concurrency": { "headless_browsers": 6 },
  "channels": ["<requester thread link>", "<shared artifact link>"],
  "antiExemplars": [{ "label": "", "path": "<profile anti_exemplars.items>" }],
  "bannedModels": ["<profile art.banned_models>"],
  "deliverWithinMinutes": 15,
  "yieldTarget": 0.8,
  "budgetUsd": null,
  "postMetrics": false,
  "watchMinutes": 30,
  "answers": [{ "card": "<decision card id>", "answer": "<owner's words>", "at": "<ISO time the answer came in>", "stage": "<the card's stage>" }],
  "phoneScreensMax": 8
}
```

Template-specific args (repos, approved mock, angles, readers, pick) are documented at the top of each template.

`phoneScreensMax` is the profile's `readability.phone_screens_max` (default 8): the most phone screens a brief may budget, raised only after the owner's quoted OK. `voice`, `calibration` and `concurrency` come straight from the profile keys of the same names (`concurrency` carries `headless_browsers`, `workflows`, `test_suites_per_repo` and `test_suites_total`; the templates cap browser fan-outs, workflow load and per-repo test suites with them). `antiExemplars` is `anti_exemplars.items`, `bannedModels` is `art.banned_models`, `deliverWithinMinutes` is `delivery.deliver_within_minutes`, `watchMinutes` is `ship.watch_minutes` (`strict` for the strict class, else `default`; build only). `postMetrics` is true whenever the run will post numbers to chat: it adds the `chart_post` role (the templates also detect it from the intake surfaces and, for posts, from the final text). `costOk` is never in the first call. `feedback` is only for `/gauntlet feedback` (section 10).

4. Read the result. Act on its `status`:
   - `NEEDS_OWNER`: ask the one-line question (or send the decision cards the domain gate produced), append a card's answer to `ask.md` as a `## answer | owner | <its at> | card <id>` block (a reply to a one-line question with no card goes in as a `## follow-up | owner | <ISO time> | <link>` block), re-invoke with `reading` or `answers` (each answer with its `at`).
   - `AWAITING_PICK`: show the numbered art sheet, or the directions when the owner proxy was not trusted (`reason` says why), take the pick, re-invoke with `resumeFromRunId` and `pick`.
   - `AWAITING_COST_OK`: tell the owner the measured cost the result gives (step, units, total). On OK, re-invoke with `resumeFromRunId` and `costOk: ["<step>"]`. Never pass `costOk` before the owner has seen the number.
   - `STEER`: new owner or stakeholder input changes the work. It is already in `ask.md`; a plain owner note goes in with `steer.py` instead (see "Steering a running run"); edit `workflow.js` if the steps change and re-invoke with `resumeFromRunId`.
   - `HELD` (build): waiting on a deploy slot, the freeze calendar, the owner's OK for an ops real run, or (strict risk class) the owner's OK on the annotated preview. The run already sent the owner a PREVIEW, built a "Ship it?" decision card and registered a tracked resume task. Re-invoke with `resumeFromRunId` and `ownerApproved: true` on the owner's OK, with `opsApproved: true` after a yes to the dry-run counts, or at `wait_until` for a slot. A strict hold never reports `PASS`.
   - `PASS` / `PASS_WITH_RESIDUALS`: run the self-audit (section 9), then deliver. `owner_pick` set means the proxy was not trusted: present it for the owner's approval, never as a pass.
   - `BLOCKED`: deliver the residual list with evidence, the process `gaps` and the decision cards the run produced. A real high finding held open at the cap is a correct `BLOCKED`, not a broken gate. The build track stops at `spec` only for an owner-only call no written source settles that is irreversible or touches money, prices, customer messages or privacy and security, and then always with a card (settled items carry their quote; reversible picks come back as non-blocking `owner_questions`; after an answer, a finding no answer caused is settled from the answers or taken unless it is hard); spec findings the run can fix are carried into the build as spec checks that the code gate verifies.
   - Owner answers to any decision card go back in as `answers` (with `resumeFromRunId` when the run should continue). Copy each card's `stage` into its answer and keep earlier answers with theirs: the template applies an answer only at its stage (for example `spec`: just before the spec gate), so a resume replays every step before that stage from cache instead of re-running the whole run. An answer with no stage, or a stage the template does not know, applies at intake and the resume re-runs everything. The step that applies answers records a gap if one is not applied.
   - Copy the current template into the run folder before a resume, so the run uses the fixed steps.
   - **Keep the resume cache.** A resume replays the longest unchanged prefix of agent calls. Prompts carry the hard rules and point to `<run>/run-settings.json` for the run context (goal, reading, audience, targets, exemplars), so an edit there reaches the steps that have not run yet and replays the rest; keep `args` and the file in step. Never fold answers, feedback or new notes into the goal or reading (answers go in `answers` with their card's `stage`; new owner input goes in `ask.md`), and copy a new template only when its steps must change: a changed template line still re-runs every step after it (2026-12-02: answers pasted into the goal and one added exemplar re-ran 118 of 118 cached steps). To redo a finished step with new settings, steer: edit `workflow.js` so that step's prompt changes.
   - A `/gauntlet feedback` round re-uses the run's saved `<run>/intake.json` (written by the first intake) instead of a second history pass; with no saved intake it runs the full intake. Answers to cards stamped `feedback` apply at the start of the next feedback round, and answers stamped `stop` (blocking residuals, the owner-approval card) apply just before the main gate on every track. A stage that does not run in this mode hands its answers on: a feedback round applies every staged answer at its start, and a full run applies `feedback` answers with `stop`. The audit records any answer still never applied as a high gap.
   - The step that applies answers also settles every constraint the answered card names (its `items` in `cards.json`, or `card` on the constraint) and proves it with `constraints-check.py --answered-only`; a constraint left open is a high gap.

**Steering a running run.**

When the owner adds a note while a run is going, pass it in with `steer.py`, word for word:

```
python3 ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/steer.py <runDir> "<the owner's words, verbatim>"
```

- It appends a `## steer | owner | <ISO time with offset>` block to `<runDir>/steer.md` (append-only) and mirrors it into `ask.md` (once intake has created it). Use `-` as the note to read it from stdin; `--who "stakeholder (<name>)"` files a stakeholder's words.
- The note takes effect at the next agent step, so the owner never waits for a round to end. Every agent prompt the templates build starts with one steering preamble: read `steer.md`, file each block that agent has not acknowledged into the current round's `notes.json` (next id, verbatim quote, `steer` set to the block time) with its touch items in `brief.md` marked steered, record the acknowledgement in `steer-ack.jsonl`, then apply it (`steer.py done`) or judge against it. The feedback auditor counts steered touch items as in scope.
- Before packaging, the steer gate runs `steer.py check`: every block must be filed, acknowledged and applied. An open block gets one fix pass; a block still open after that is a high gap, so the run never delivers a PASS with a note unaddressed. Run `steer.py check <runDir>` yourself before any report too; if it exits 1, resume.
- Use `steer.py`, never a message to workflow agents (a message to a busy agent is lost or starts a duplicate), never a new run, and never hand edits to `brief.md` or `notes.json`.
- Resume: the preamble is the same text on every call, so a resumed run still replays its cache. Pass a new `invocation` on every resume: the steer gate's prompt carries it, so the gate runs live, files and applies any block added while the run was stopped, and the steps after it re-run. Without a new `invocation`, an unchanged resume replays everything from cache and sees no new block. Only new runs and runs resumed from an updated template have the inbox: never swap a running run's `workflow.js`.
- When the steps themselves must change (a new phase, not a new note), append the instruction to `ask.md`, edit `workflow.js` in the run folder while the run is stopped, and re-invoke with `resumeFromRunId`.

**Nothing opens on the owner's screen except through `scripts/open-review.py`.** Agents and the orchestrator never run `open`, `xdg-open` or `osascript`. Previews and the review page are files; after `report-check.py` exits 0, the orchestrator runs `open-review.py <run> --profile <profile>` once. A quiet run (`--quiet`, `--smoke` or `--test`, `GAUNTLET_NO_OPEN`, or a headless `claude -p` / SDK session) passes `quiet: true` to the template: the milestone preview step is skipped (nothing written, sent or opened), and `open-review.py` opens nothing.

**Inline runs** (only when ToolSearch returns no Workflow tool, or the Workflow call fails to start): write `<run>/orchestration.json` as `{"mode": "inline", "reason": "workflow_tool_absent" | "workflow_start_failed", "evidence": "<the ToolSearch result or the error, verbatim>", "tracks": [...], "size": "..."}` and tell the owner in the plan and the report. No other reason counts (size s, a small ask, speed or cost do not); `report-check.py` fails it. Then run the same phases inline with subagents. Use one subagent per independent unit (directions, lenses, repos), read-only lenses in parallel, one fixer per repo or surface, and the same schemas, caps, plateau rule and exit states from `references/loops.md`. Keep `ledger.json` current in the run folder after every round. Inline runs owe everything a template does:
- every skill role the track's template requires (copy and comms: `voice` with its key and real samples, then `humanize`, on every final line and on the review page's prose; see `references/copy-email.md`). Each subagent that runs a skill returns `skills_invoked` entries in the template's typed shape (`role`, `skill`, `changed`, `proof`, `artifact`; voice adds `voice_key`, `samples [{source, register}]`, `steps_run`); save those returned entries verbatim to `<run>/skills.json`, never entries you write from memory;
- S8 Package: the self-contained `<run>/review/index.html` from `references/deliverables.md` for every run that reaches a preview, BLOCKED ones included (before/after, scores by round, findings, skills with proof, gaps, decision cards).
`report-check.py` checks all three: the orchestration record, voice and humanize proof on copy and comms runs, and the review page.

## 7. The spine

| Step | What happens | Detail |
|---|---|---|
| S0 Intake | ask.md, restatement, ambiguity, constraints, history pass, registration | section 3 |
| S1 Ground truth | real screens 1440 then 390, code map, domain mechanic, already-exists check, data inventory, surface inventory, brand sheet, exemplars and anti-exemplars | track file |
| S2 Frame | `brief.md` via the intent skill: job, 5-second question, states, word budget, touch-list, protected content, premise answers, threat model for auth/payment/fraud, decision bar for experiments | track file |
| S3 Diverge | options by size; each runs the track's skill chain in real context | track file |
| S4 Judge | panel with owner-rubric lens, cold reader, evidence/premise lens (+ domain for m/l); calibrated taste panels; tally, winner, grafts; within 0.5 on taste → decision card with a default | `references/gates.md` |
| S5 Converge | build winner + grafts, sibling states, real data, measured polish | track file |
| S6 Gate loop | read-only lenses → optional skeptic → one fixer per surface → re-gate; caps, plateau, exit states | `references/loops.md` |
| S7 Verify | evidence, coverage, mock vs build, nothing lost, render lint, real-use, spot-check | `references/gates.md` |
| S8 Package | review page, annotated before/after, scores, findings, skills, coverage, max 3 decision cards | `references/deliverables.md` |
| S9 Ship | pre-ship coordination, merge when a slot is ready, deploy, live verify, flags, tell the requester, follow through on decisions and handoffs | `references/feature-build.md` |
| S10 Learn | owner's verbatim feedback into the rubric, decisions into the ledger, `outcome.json` | section 10 |

## 8. Gates at a glance

Severity enum: `critical | high | medium | low`. Design gates block on critical and high; code gates on critical, high and medium; strict risk on medium everywhere. Fixers fix all confirmed findings; severity only sets the order. Full pass conditions, thresholds and judge prompts are in `references/gates.md`.

| Gate | Applies to | Pass in one line |
|---|---|---|
| G0 Intent lock and premise | all | ask.md verbatim, premise checklist sourced, every constraint met or changed with OK |
| G1 Skill evidence | all | each required skill in `skills.json` with what it changed and skill-specific proof; a failed proof re-runs its step, a missing role gets a remedy step, then one re-check |
| G2 Real context and domain model | ui, data, pages, experiment | built on the real thing, domain lens passed before any mock |
| G3 Brand, bans, anti-exemplars | ui, art, data, pages | token diff, signature elements kept, zero ban hits, unlike the nearest anti-exemplar |
| G4 Judge panel | all but art picks | design every lens >= 8.0, owner lens >= 8.5, beats exemplars and today; copy every judge >= 9, excitement >= 8, far_better; plan goal fidelity >= 9 |
| G5 Readability | human-facing output | word budget, 5-second answer on first screen, proof beside every number, copy-lint 0, no agent-estimated dates (`text-audit.py dates`), cold readers pass |
| G6 Evidence | all | every number and attribution sourced, negative claims tested fairly, protected facts kept |
| G7 Code | build, review, tool | simplify then one real review on the final commit, 0 confirmed critical/high/medium, green = checks + approved + 0 unresolved |
| G8 Coverage | build, redesigns | every scope item and surface built and verified or cut with OK |
| G9 Mock vs build | builds, copy and emails with an approved reference or cloned template | every element match / intentional (sourced) / missing (`parity-check.py elements` for copy); missing blocks merge and flags |
| G10 Touch-scope, nothing lost | redesigns, section redos, fixes | only touch-list changed, heading and item counts match, protected content present |
| G11 Screenshot hygiene, render lint | anything with images | 1440 then 390, burned-in viewer-only callouts, looks like prod, lint clean, every PNG opened by the orchestrator (`report-check.py`) |
| G12 Real-use verify | anything shipped | proof per surface type (page loaded in prod, real send, real post, installed build, guard fires on live config); web adds an error watch for the profile's minutes, approved flags read back on and the requester told, each re-checked by an independent auditor |
| G13 Pre-ship coordination | anything that ships | deadline triggers, env claim, no overlapping deploys, freeze and hours rules |
| G14 Publish | all | owner first, then stakeholders; `publish-check.mjs compliance` before, read-back plus `publish-check.mjs diff` after publishing and after any format conversion, `report-check.py --require-publish` at 0 before sharing |
| G15 Comms | posts made as the owner | ban-list grep 0, says only what the owner said |
| G16 Ops | third-party and prod writes | read-only until OK, backup, dry run, one at a time, recount |
| G17 Spot-check | batch output | orchestrator samples random + known-bad items until a fresh sample is clean |

## 9. Orchestrator self-audit before any report

These steps are yours, the main session. A subagent's audit does not replace them, and the report waits until `report-check.py` exits 0.

1. **Save the result.** Write the workflow's whole return value to `<run>/review/result.json`. `report-check.py` reads `must_open` from it.
2. **Look at every image yourself (G11).** Read every PNG in `must_open` (and every image the review page shows) at full size with the Read tool. After each one, append to `<run>/review/opened.json`: `{ "path": "<absolute path>", "sha256": "<shasum -a 256 of that file>", "note": "<what you saw, five or more plain words>", "ok": true }`. Anything stretched, squeezed, cut off, beige, off-brand, fake-looking or carrying process words in a callout gets `"ok": false` and goes back as a finding (fix, re-shoot, open again, append a new entry), never into the report.
3. **Run the report gate.** `python3 ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/report-check.py <run>`. It fails on any `must_open` PNG with no opened entry, a file that changed after you opened it, a vague note, an image you judged not ok, a failed share-compliance report, or a published page whose read-back did not pass (step 6). Nothing goes to the owner until it exits 0.
4. **Spot-check batch output yourself (G17).** For any batch (generated cards or images, closures, triage, backfills, pipeline outputs; the result's `spot_check` or `ladder` names the manifest), run `python3 ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/spot-sample.py <manifest> --n 12 --seed "<run>#<k>" --known-bad <file> --exclude <seen.json> --record <seen.json>` and open every sampled item. Fix the rule behind any miss, then draw a fresh sample; stop only when a fresh random sample is clean. Report the sample sizes and the misses fixed.
5. **Read `gaps` and `audit`.** The template's audit already ran a G1 fix round: it re-ran every step whose skill proof failed on disk, ran a remedy step for any required role with no proof, rebuilt the package and checked again (`audit.g1` lists what it re-ran). A gap that is still there (a skill with no proof after that round, a missing trigger, an unapplied answer, a failed self-audit) means `BLOCKED`. Fix the step and re-invoke with `resumeFromRunId`; never write proof by hand.
6. **Publish, then read it back (G14).** When the deliverable goes out as a published page (an Artifact, a shared page):
   - before publishing, `review/publish-compliance.json` must say ok (the package step ran `scripts/publish-check.mjs compliance`: PNG, WebP or GIF images only; fonts only from the allowed hosts), and every image converted to another format has a passing `scripts/publish-check.mjs diff --before <original> --after <converted>` report in `review/conversions/`;
   - after publishing, read the page back (for a claude.ai Artifact: the read action for the page, and `paths` for every published file, into `<run>/review/readback/`), then run `node ${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts/publish-check.mjs diff --before <run>/review/index.html --after <run>/review/readback/<page> --out <run>/review/readback-diff.json`. It fails on blanked regions (lost rings, icons, charts), broken or missing images, fewer SVG elements, height drift or pixel drift;
   - record `[{ "url": "<published link>", "readback": "<read-back page path>", "diff_report": "<run>/review/readback-diff.json", "audience": "owner", "published_at": "<ISO time with offset>", "link": "<the message or thread link where the owner got it>" }]` in `<run>/review/published.json` and run `report-check.py <run> --require-publish` again. Share the link only when it exits 0. A failed read-back is fixed at the source and published again (#113: a conversion blanked the background rings and 8 icons).

Then check, and send work back instead of passing it on:
- every output file named in the result exists on disk;
- an agent is actually running before anything is called "in progress";
- agents' self-projected scores are replaced by a real rescore;
- skipped steps are sent back ("couldn't reproduce, so no screenshots" is not an answer);
- "not done" lists are read and block the merge;
- agent-built "needs you" lists are checked against the ledger so nothing decided is asked again;
- `skills.json` answers "did you run X?", never memory;
- protected facts are still present in every deliverable (`scripts/text-audit.py protected`) and no protected row was deleted or changed without the owner's OK (`scripts/text-audit.py facts-guard <run>/facts.json` against the intake baseline), internal notes are absent (`scripts/text-audit.py lint`), and no calendar date is agent-estimated (`scripts/text-audit.py dates --facts <run>/facts.json <files>`: every date must be owner-set, stakeholder-set or measured in `facts.json`, or in a backup recorded in the intake manifest; a row added after intake counts only when it is the owner's yes to a date card: `cards.json` holds `{id, question: "Use <date> for <what>?", created_at}` (one date per card, no "or"), the owner (`who: "owner"`) answered it with a yes and nothing else after it was made, the newest answer to that card is still a yes, and the row records `card: <id>`, `quote: <that yes, word for word>` and a value that is exactly the card's date. Free-text owner lines never set a date after intake ("Dec 8 is unrealistic", "probably Dec 8", "Launch is Dec 8. Scratch that." cannot be told apart reliably), so turn any date the owner mentions mid-run into a date card, or, for `set_by: measured` (a data window, never a plan date), when it records its `query` and its `evidence` data file under `<run>/data/` or `<run>/evidence/` holds every date, written with its year, as a past date (a deliverable must also write a measured date with its year); plans use phases with `done_when`). A date that was in the owner's page before the run is never deleted: the S0 snapshot records it as a protected fact and `kept-dates` fails when it is gone. Never snapshot a page after intake to make a date pass: `snapshot --facts` is refused once `facts.baseline.json` exists, and only the intake manifest's backups count, because a later backup would turn the run's own dates into owner facts; `facts-guard --expect-manifest-rows/--expect-manifest-sha/--expect-started` fails when the intake manifest or `.started` changed;
- freeze and deadline dates in every deliverable and post match the owner's (`scripts/date-check.py events <run>/ground-truth/freeze.json <files>` and `weekdays <files>`; #80).

## 10. After delivery

- **Feedback rounds** (`/gauntlet feedback <notes>`): re-invoke the run's own `workflow.js` (same `runDir`, a fresh run, not a resume) with `feedback: [{ "note": "<owner's words, verbatim>" }, ...]`, one entry per note. The template's feedback mode then: restates each note in `feedback/round-N/notes.json` with the exact aspects it criticizes and a touch-list of only those aspects; backs up the deliverable first; applies every note in one batched pass; re-shoots every affected image; writes `feedback/round-N/diff.html` (one before/after per note with its quote); and re-gates with the feedback auditor (`notes_unaddressed`, `changes_outside_touch`, `notes_without_diff` all 0), nothing-lost (headings, protected facts, constraints), render lint and the track's own judges (design: owner, craft, cold reader, readability, brand, real context; copy: owner, recipient, readability; plan: goal fidelity, owner, evidence, cold reader; build: correctness, one real review on the final commit, and design). Send the owner `diff.html` first. A build's feedback round does not stop at the diff: after the re-gate passes, each fix goes through the same pre-ship checks (with the freeze and weekday check), deploy, live verify, error watch and flags as the main run. By default each owner-requested fix ships as it lands (one note at a time; `shipEachFix: false` batches them; strict risk batches and waits for the owner's OK); a blocked or held fix stops the round and the remaining notes are listed in `notes_pending`.
- **Publishing after the owner's OK**: every publish (a new page, a republish after a feedback round, a stakeholder copy) repeats section 9 step 6: compliance before, read-back and `publish-check.mjs diff` after, a `published.json` entry with its `audience`, and `report-check.py --require-publish` at exit 0 before the link goes out. The owner always gets it first: before any share or post to anyone else, save the text that goes out under `<run>/review/posts/` and run `report-check.py <run> --may-share <audience> --url <the owner copy's url> --ok-quote "<owner's words>" --text <that file>`; it must exit 0 (an owner entry with a clean read-back and a `published_at`, the OK quoted word for word: a yes to the card "Share <url> with <audience>?" (cards.json `{id, question, url, created_at}`; the answer in answers.json is a yes and nothing else, such as "Yes" or "Yes please"), given after that copy's `published_at` with no owner message or answer after it other than another plain yes, and freeze and deadline dates in the text that match `freeze.json`). The original ask is never the OK: it was written before the owner saw anything (#69). The stakeholder entry then records that `owner_ok`, its `published_at`, its `text` and, when its url is not the owner copy's, `copy` (the owner copy's url). Any format conversion (SVG to PNG, PNG to WebP, a re-encoded screenshot) gets its own `publish-check.mjs diff --before <original> --after <converted>` first.
- **Previews and delivery time**: the templates send the owner a labeled `PREVIEW: <milestone>` at S4 winner, S6 PASS and S9 live, with gated pieces only (results list them in `previews`). A feedback round also sends `PREVIEW: feedback fixes` as soon as its safety lenses are fully clean in a re-gate round (every note addressed with a before/after; nothing lost, including backup dates and constraints; render lint clean), while the taste judges keep checking. Follow-through registers a delivery deadline at `deliverWithinMinutes` after the run ends; deliver before it fires.
- **Follow-through**: the templates' follow-through step registers, in the tracker, a nudge for every open decision card (it applies the card's default at its deadline and records the verdict), a task for every promised handoff (`done_when` is the message link), and the S10 learn task; a missing registration is a process gap. When the owner answers, re-invoke with `answers`; the run applies each answer everywhere it touches, logs it and closes the card.
- **Learn** (`/gauntlet learn`): save the owner's verbatim reaction quotes to the rubric named in the profile, decisions to the ledger, new rules to memory, and write `outcome.json` (verdict, sentiment quote, iterations, cost, caught by gates, caught only by the owner).

## 11. Sub-modes

- `/gauntlet verify-live <url...>`: G12 on its own, per surface type, with screenshots as proof.
- `/gauntlet coverage-audit`: compare recent annotated designs and agreed scope against what shipped; build a coverage table and propose the missing work.
- `/gauntlet feedback <notes>`: one batched feedback round on the last run, run by the template's feedback mode (section 10).
- `/gauntlet learn`: S10 on its own.

## Additional resources

### Reference files
- **`references/gates.md`**: G0-G17 in full, thresholds, judge lens prompts, calibration, schemas.
- **`references/loops.md`**: fix and re-gate loop, plateau and reframe, exit states, resolution rules, steering, concurrency, hygiene.
- **`references/deliverables.md`**: review page, annotated screenshots, before/after, decision cards, previews, live verify table, reporting.
- **`references/failure-modes.md`**: each logged failure mode and the guard that prevents it.
- Track files: **`ui-design.md`**, **`copy-email.md`**, **`feature-build.md`**, **`research-plan.md`**, **`dashboard-data.md`**, **`visual-art.md`**.

### Workflow templates (`workflows/`)
- **`design-gauntlet.js`**: ui, data and art (12-up sheet, then narrowing after the pick).
- **`copy-gauntlet.js`**: copy, email, pages, announcements, comms.
- **`build-gauntlet.js`**: build and its variants through live.
- **`research-gauntlet.js`**: research, plans, strategy, analysis.

All four share one core block (schemas, lenses, gate loop, package, audit). `scripts/check-workflows.mjs` checks that they parse, that `meta` is a pure literal, that phases match, and that the core blocks are identical.

### Scripts (`scripts/`)
Deterministic checks the templates call; agents run them instead of eyeballing.
- **`shoot.mjs`**: standard captures (1440 then 390, light and dark) with visible text, first-screen text, heading outline and render metadata per capture, including the phone-screen count (widths of 430 or less use a phone-height viewport) (G11, G5, G10). Node 22 and Chrome; no npm packages.
- **`render-lint.mjs`**: horizontal scroll, off-screen elements, clipped text, broken, distorted or over-cropped images, prices and dates split across lines, CSS that does not parse, layout shift; `--pngs` flags images too tall to send (G11).
- **`annotate.mjs`**: burns numbered viewer-only callouts into a screenshot (rejects process words) and builds labeled side-by-sides (G11, G3, G4).
- **`brand-check.py`**: palette diff against the brand sheet, beige or warm-paper surfaces, banned fonts (G3).
- **`text-audit.py`**: `words`, `headings` (exit 2 when nothing can be compared), `protected` / `date-guard` (also checks baseline rows deleted from `facts.json`), `dates --facts` (agent-estimated dates: a calendar date passes only through a `facts.json` row in the intake baseline, a row set by a yes to a date card ("Use <date> for <what>?", with `card` and `quote`), a measured row with its query and evidence, or a backup in the intake manifest re-checked now; a row added by hand never counts; timestamps pass), `kept-dates` (every date in the trusted backup is still in the deliverable unless the owner's quoted OK changed it), `screens` (phone screens at 390 from `shoot.mjs` meta against the brief's `Phone screens: N`, with the budget capped at today's count and the profile ceiling unless the owner OKs more in words that name the budget), `brief-limits` (the brief's `Word budget: N`, `Phone screens: N` and `Off-palette colors allowed: N` lines, read by script so the gate never takes a lens's own limit), `noise` (live-session noise budget for apps), `snapshot` (backup before a redo; trusted only from the base branch with `--base` or of a file unchanged since the run start; `--facts` records a trusted page's dates as protected facts and refuses the rest, a `--run` that is not the folder of `facts.json`, a run past intake with no `.started`, and any `--facts` once `facts.baseline.json` exists), `facts-baseline` and `facts-guard` (the intake baseline of `facts.json` rows and the intake manifest of trusted backups, each with its row count and sha256, and the run start, all kept by the orchestrator; a protected row lost or changed without the owner's OK fails, and so does a baseline that shrank or was rewritten, an intake manifest that changed, or a `.started` whose time changed: `facts-guard --expect-rows N --expect-sha SHA --expect-manifest-rows M --expect-manifest-sha MSHA --expect-started ISO`), `lint` with the profile's banned terms, culture terms per `--audience`, `--comms` bans and `--facts` dates (G5, G6, G10, G15).
- **`parity-check.py`**: `elements <reference> <build>`: element-level parity with an approved reference or cloned template (structure, style declarations, image and button counts; text changes are free; intentional differences need a source); `heroes <pages...>`: the same hero on more than one page (G9, G0 reference constraints).
- **`publish-check.mjs`**: `compliance <page.html>` (image formats and font hosts) and `diff --before --after` (pixel drift, blanked regions, broken images, lost SVGs) for format conversions and publish read-backs (G14).
- **`open-review.py`**: the only way a run opens its review page on the owner's screen: once, and never for a quiet run (smoke, test, `GAUNTLET_NO_OPEN`, headless).
- **`report-check.py`**: the orchestrator's own report gate: every `must_open` PNG opened (sha256 match, specific note, ok), share compliance, a passing read-back for every published page, and owner first (every entry has an `audience`; an owner entry has a `published_at`; a non-owner share needs an earlier owner entry and an `owner_ok` the owner gave after it; a post needs its `text`, and every text's freeze and deadline dates must match `freeze.json`); `--may-share` gates a stakeholder share or post before it happens (G11, G14).
- **`owner_quote.py`**: the shared check that an "owner OK" quote is the owner's own words, given after the item was proposed: it must match an owner block of `ask.md` (`## <kind> | owner | <ISO time>`) or an owner answer in `answers.json`, dated after the item's `proposed_at` (or answering the card that proposed it); the original ask, readings and stakeholder lines never count (used by coverage, constraints, kept dates, facts guard, screens and report checks).
- **`date-check.py`**: G13: `weekdays` (every weekday written next to a date names the right weekday), `freeze --at` (inside a freeze window, and the window's stated weekdays match its dates) and `events` (every freeze or deadline mention in a deliverable or post names the owner's weekday and date from `freeze.json`); every track's readability lens and self-audit run `events` and `weekdays`, the build's pre-ship step runs all three and holds on a freeze, and `report-check.py` runs `events` on post text.
- **`coverage.py`**: the G8 coverage table from `scope.json` plus builders' not-done lists; a `cut_with_ok` passes only with the owner's OK given after its `proposed_at` (`owner_quote.py`).
- **`constraints-check.py`**: every constraint met with evidence or changed with the owner's quoted OK given after its `proposed_at` (`owner_quote.py`); a `reference` constraint is met only with a passing `parity-check.py elements` report (G0, G10).
- **`spot-sample.py`**: reproducible random plus known-bad samples that never repeat (G17).
- **`skill-proof.py`**: G1 on disk: each skill artifact exists and is newer than the run start (`.started`); proof text is specific.
- **`context-check.py`**: G2: each design `meta.json` says it was rendered in the real page with its surrounding content, real data, measured added height, 1440 first. `--measured` adds the measured-polish checks (phone widths 360, 390 and 430 rendered, off-scale count driven to 0, a clean render-lint report) that the design track's converge step and a build's UI pass both run.
- **`live-coverage.py`**: G12: every `scope.json` surface loaded live at every width, signed in where needed, with the served version matching the merged build on a cache-bypassing request.
- **`provenance-check.py`**: every generated image under `art/` logged with model, provider and cost; `banned_model_hits` 0.
- **`yield-check.py`**: share of batch items with a passing output against the yield target (default 80%).
- **`check-workflows.mjs`**: validate templates (parse, pure `meta`, phases, identical core block, helpers exist).
- **`steer.py`**: the steering inbox: `steer.py <runDir> "<note>"` appends an owner block to `steer.md`; agents use `pending`, `fold` and `done`; `check` exits 1 while any block is not filed, acknowledged and applied.
- **`portability_scrub.py`**: grep files and git history for personal or company terms before any push of a plugin or skill.

### Configuration
- **`${CLAUDE_PLUGIN_ROOT}/profile.example.md`**: every profile key with neutral placeholders.
