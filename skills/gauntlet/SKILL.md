---
name: gauntlet
description: This skill should be used when the user asks to "run the gauntlet", "/gauntlet", "gauntlet this", "give it the full treatment", "judge it, fix it and ship it", or wants a design, copy, build, ship or art task done to the owner's bar with real context, a few judged options, a bounded review and fix loop and a short report.
version: 0.7.0
---

# Gauntlet

Small workflow templates, shaped like the hand-written runs that got first-look approvals: real context, the owner's own words as the bar, 3 directions and judges where taste matters, 2-4 review lenses, a bounded fix loop, and a short report. A run decides and reports; it does not stop to ask.

## 1. Pick the template

| Template | Use for | Agents | Shaped like |
|---|---|---|---|
| `small.js` | one line of copy, one bug, one tweak | 2-5, minutes | a single scoped agent plus one check |
| `ui.js` | a screen, a redesign, a dashboard | 12-20 | a notification feed, 2FA screens, an empty-cart screen, an admin page |
| `build.js` | a feature, a filter, an endpoint | 6-15 | a dashboard filter with a data check |
| `ship.js` | finish, merge and verify a change that exists | 5-12 | a reviewed feature taken live |
| `copy.js` | emails, page copy, announcements | 12-18 | partner thank-you emails |
| `art.js` | key art, share images, illustrations | 7-10 | a 12-up image sheet |

Pick by the ask, not by a size flag. When in doubt between `small` and a bigger one, pick `small`: it is cheap to rerun bigger. A visible change is never only a copy change: every template runs the design step (`scripts/design.md`) for anything a person sees, and a reworked layout or hierarchy goes to `ui.js`. Two tracks (design then build): run `ui.js` to a preview, then `build.js` with the approved comp named in the ask.

## 2. Run it

`S=${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts`, `W=${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/workflows`. Profile: `${GAUNTLET_PROFILE:-~/.config/gauntlet/profile.md}`; read only its `skills`, `paths.runs_root`, `risk.strict`, `stop_at`, `spend` and `concurrency` keys here. The intake agent reads the rest.

1. **Run folder:** `python3 $S/run.py init <runs_root>/<YYYY-MM-DD>-<slug> --template <t> --ask "<the owner's words, verbatim>" [--cap <usd>] [--stop-at <s>]`.
2. **Args** (stable: never put times, counters or notes in them, or a resume cannot reuse finished steps):
   `{run, tools: "$S", skills: <profile skills>, sources: [<memory dir>, <decision ledger>, <ticket or thread links>, <files the ask names>], stopAt, strictAreas: <profile risk.strict>}`; optional `lenses`, `maxRounds`, `directions` (ui), `variants` and `bannedModels` (art). For `small.js` add `brief`: 1-3 lines you already know (repo, file, the exact change), so no intake is needed, and `risk: {strict: false}` when the change may merge (unknown risk counts as strict).
3. **Start:** the Workflow tool (load it with ToolSearch `select:Workflow` if deferred) with `scriptPath: "$W/<t>.js"` and the args. Typing `/gauntlet` is the opt-in. At most 4 gauntlet runs at once (profile `concurrency.workflows`, default 4). No Workflow tool: `node $S/run-local.mjs $W/<t>.js --args <run>/args.json --journal <run>/journal.jsonl --out <run>/result.json` runs each step as a headless `claude -p`.
4. **While it runs:** an owner note goes in with `python3 $S/steer.py <run> "<their words, verbatim>"`. The next agent step reads it. Never message workflow agents, never edit the template, never restart a run to add a note.
5. **Crash, kill or usage limit:** relaunch with the same `scriptPath`, the same args and `resumeFromRunId`. Finished steps come back from cache.
6. **Finish:** save the result to `<run>/result.json`, then `python3 $S/run.py finish <run> --result <run>/result.json --wf <runId>`. It writes `outcome.json` with the state, the finding counts, elapsed time, tokens and spend, and exits 1 when the report does not add up; fix that before reporting. The run stays open (the Stop hook names it) until `python3 $S/session_hooks.py acted <run> --by <who> --where <PR, page URL, superseded:<run>, waiting:<person> or abandoned:<why>>` records who took it.

## 3. What a run decides, and where it stops

- **Decide and report.** Every step settles calls from the owner's written words (ask, memory, ledger, tickets, quoted messages) or takes the reversible pick, and logs notable ones with `run.py call`. The report lists at most 3, in plain words with no IDs: what I decided, why, how to undo it.
- **Hard stops only:** moving money, writing prod data, sending to customers, weakening security or privacy, merging a strict-risk change, paid spend over the cap. The step skips that action, lists it under `held`, and the run finishes everything else. No mid-run decision cards, no default timers.
- **Exit states:** `PASS`; `PASS_WITH_RESIDUALS` (the fix cap was hit, a step failed twice, or an owner fact or note is still open: the list says which); `BLOCKED` only when there is no deliverable at all. A run never dead-stops.
- **Stop point** (`stopAt`): `preview`, `pr`, `merge` or `live`. Defaults: small and build `pr`, ui, copy and art `preview`, ship `live`. A strict-risk change (or one whose risk is unknown, such as after a failed intake) stops at a merge-ready PR and holds the merge for the owner's yes; so do open critical or high findings. Paid steps run `run.py spend --estimate` first and log their real cost after. `live` means seen live, not deploy green.

## 4. Report to the owner

At most 10 lines: the state and the recommendation; the deliverable on the profile's delivery surface (a review page or published page, never a bare folder or `.md` path); agents, tokens and elapsed time from `outcome.json`; residuals and held items; "Calls I made" (at most 3). Annotated screenshots for anything visible.

## 5. Rules the templates keep

Each is one line in the shared core (`scripts/core.js`, synced into every template) or one check in `run.py`; none is a phase.

- One intake agent reads the big context and writes a brief of at most 800 characters, `context.md` (at most 10 KB) and `facts.json` (owner facts and dates that must survive). Other steps get a 1.4 KB base prompt plus the brief.
- 2-4 review lenses per ask; security and money only when the ask touches auth, user data, payments, prices, refunds or payouts. Taste lenses judge with the owner's quoted words and named exemplars.
- 3 directions and 2 judges for UI and copy; one direction when the ask already names the design.
- Findings use an enum severity and add up: found = fixed + refuted + deferred + open. Lows are listed, not fixed.
- A null or failed agent gets one retry, then the run goes on and reports the gap.
- Mechanical steps (exemplar capture, the report) run at `effort: 'low'`. No default skeptic and no reruns to prove a skill ran.
- Anything a person sees runs `scripts/design.md` as real Skill calls: intent context, the craft skill's own setup, `shape` before code, then `critique`, `audit` and `polish` last. The taste lens is critique plus audit. A run with no `skills` map logs that every role uses its stand-in.
- Prompts never change per call, so a resume reuses every finished step; owner notes arrive through `steer.md`.

## 6. Setup

`/gauntlet setup` maps installed skills to roles (`python3 $S/setup.py write`) and offers to install recommended public skills; it never installs without a yes. An unmapped role falls back to this plugin's `gauntlet:basic-<role>` skill or a Claude Code built-in. Screenshot helpers for agents: `node $S/shoot.mjs` and `node $S/annotate.mjs` (callouts burned in).

Checks: `node $S/check-workflows.mjs` (templates, helpers, and mock runs of every rule above).
