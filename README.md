# gauntlet

`/gauntlet <ask>` runs a piece of work (a screen, an email, a feature, a ship, a piece of art, or one small fix) through a
small workflow template shaped like the hand-written runs that got first-look approvals: real context, the owner's own
words as the bar, 3 directions and judges where taste matters, 2-4 review lenses, a bounded fix loop, and a short report.

A run **decides and reports**. It settles calls from the owner's written words or takes the reversible pick, and lists at
most 3 of them at the end. It stops only before moving money, writing prod data, sending to customers, weakening
security or privacy, merging a strict-risk change, or paid spend over the cap, and even then it finishes everything
else and lists the held item. It ends `PASS`, `PASS_WITH_RESIDUALS` (with the list) or `BLOCKED` (no deliverable).

| Template | Use for | Agents |
|---|---|---|
| `small.js` | one line of copy, one bug, one tweak | 2-5, minutes |
| `ui.js` | a screen, a redesign, a dashboard | 12-20 |
| `build.js` | a feature, a filter, an endpoint | 6-15 |
| `ship.js` | review, fix, merge and verify a change that exists | 5-12 |
| `copy.js` | emails, page copy, announcements | 12-18 |
| `art.js` | key art, share images, illustrations | 7-10 |

Each template is 12-15 KB, including the shared core (`skills/gauntlet/scripts/core.js`, synced into every template).

## Install

```
claude plugin marketplace add <owner>/<repo-of-this-plugin>
claude plugin install gauntlet@<marketplace-name>
```

Or load it for one session with `claude --plugin-dir <path-to>/gauntlet`.

Then run `/gauntlet setup` (or just run `/gauntlet <ask>`: the first run does setup by itself). Setup finds the skills you
already have, maps them to the gauntlet's roles, writes `~/.config/gauntlet/profile.md`, shows how many roles are
covered, and asks once whether to install the recommended public skills for the rest. It never installs without a yes.
A plugin installed mid-session loads after `/reload-plugins`.

Every role works out of the box. A role with no skill runs the plugin's own short basic skill (`gauntlet:basic-<role>`)
or a Claude Code built-in, with the same proof checks; optional roles are skipped until you map them. The report lists
which roles ran a basic.

### Skill registry

`skills/gauntlet/registry.json` lists, per role, the public skill that fills it and its exact install commands. Plugins
install with `claude plugin marketplace add <owner/repo>` then `claude plugin install <plugin>@<marketplace>`.

| Role | Recommended public skill | Source | Without it |
|---|---|---|---|
| `intent` | `intent:intent` | [ghaida/intent](https://github.com/ghaida/intent) | `gauntlet:basic-intent` (basic) |
| `intent_evaluate` | `intent:evaluate` | [ghaida/intent](https://github.com/ghaida/intent) | `gauntlet:basic-intent-evaluate` (basic) |
| `inclusion` | `intent:include` | [ghaida/intent](https://github.com/ghaida/intent) | `gauntlet:basic-inclusion` (basic) |
| `craft` | `impeccable` | [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | `gauntlet:basic-craft` (basic) |
| `polish` | `make-interfaces-feel-better` | [jakubkrehel/make-interfaces-feel-better](https://github.com/jakubkrehel/make-interfaces-feel-better) | `gauntlet:basic-polish` (basic) |
| `measure` | none | - | `gauntlet:basic-measure` (basic) |
| `copy` | `marketing-skills:copywriting` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | `gauntlet:basic-copy` (basic) |
| `cro` | `marketing-skills:cro` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | `gauntlet:basic-cro` (basic) |
| `copy_edit` | `marketing-skills:copy-editing` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | `gauntlet:basic-copy-edit` (basic) |
| `email` | `marketing-skills:emails` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | `gauntlet:basic-email` (basic) |
| `voice` | none | - | `gauntlet:basic-voice` (basic) |
| `humanize` | none | - | `gauntlet:basic-humanize` (basic) |
| `diverge` | none | - | `gauntlet:basic-diverge` (basic) |
| `dataviz` | none | - | `dataviz` (Claude Code built-in) |
| `chart_post` (optional) | none | - | skipped (optional) |
| `decisions` | none | - | `gauntlet:basic-decisions` (basic) |
| `simplify` | none | - | `simplify` (Claude Code built-in) |
| `review` | `pr-review-toolkit:review-pr` | [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) | `code-review` (Claude Code built-in) |
| `plugin_review` (optional) | `plugin-dev:skill-development` | [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) | skipped (optional) |
| `workflow_authoring` | none | - | `workflow-authoring` (Claude Code built-in) |
| `design_system` (optional) | none | - | skipped (optional) |
| `brand_voice` (optional) | none | - | skipped (optional) |
| `market_research` (optional) | `marketing-skills:competitors` | [coreyhaines31/marketingskills](https://github.com/coreyhaines31/marketingskills) | skipped (optional) |

## Use

```
/gauntlet rewrite the 404 line so a lost visitor knows what to do next
/gauntlet --template ui redesign the account settings page so plan limits are obvious
/gauntlet --template build --stop-at pr add an owner filter to the stats page
/gauntlet steer make the header bigger
```

Flags: `--template`, `--stop-at preview|pr|merge|live`, `--budget $`, `--resume`, `--dry-run`. A note sent while a run
works goes in with `steer.py <run> "<words>"`: the next agent step reads it, the prompt never changes, so a resume still
reuses every finished step. Without the Workflow tool, `scripts/run-local.mjs` runs a template with one headless
`claude -p` per step and prints agents, tokens, cost and wall time.

## Helpers (under 20 KB together)

- `scripts/run.py`: the run folder (`ask.md`, `run.json`, `facts.json`, `calls.jsonl`, `spend.jsonl`, `outcome.json`),
  the spend cap, the protected owner facts and dates check, and `finish` (state, found = fixed + refuted + deferred +
  open, at most 3 calls, agents, tokens, active and wall time).
- `scripts/steer.py`: owner notes into a running run; `open` lists notes no step applied.
- `scripts/core.js`: the shared prompt (about 1.4 KB plus an 800-character brief), the lens catalog, typed findings,
  one retry per failed agent, the bounded fix loop, the stop point and the owned ship step with a live check.

## Session hooks

`scripts/session_hooks.py` (wired in `hooks/hooks.json`; tests: `test_session_hooks.py`):

- **Stop:** the owner's session may not end a turn while a run under `paths.runs_root` is open. Open means finished
  (`outcome.json` or `result.json`) with no `ACTED`, or stalled (no outcome, nothing written for `hooks.stalled_hours`).
  It blocks again while the open set does not change, up to `hooks.stop_max_blocks` turns in a row (and 3x that
  while the set keeps changing), then lets go until the next prompt. If its count cannot be saved, it does not block. `session_hooks.py acted <run> --by <who> --where <PR or page URL | superseded:<run> |
  waiting:<person> | abandoned:<why>>` closes a run. `session_hooks.py open` lists what it would name.
- **Brief (opt-in, `hooks.design_brief: true`):** an Agent or Workflow brief that changes something a person sees must
  name the profile's design skills (`skills.intent` context and organize/wireframe, `skills.intent_evaluate`,
  `skills.craft` with a command); an email brief needs only `skills.email`. `design-skip: <why>` skips it.
- Both step aside for subagents, for workflow steps (`run-local.mjs` sets `CLAUDE_WORKFLOW_STEP=1` and
  `GAUNTLET_RUN_DIR` on every `claude -p` step) and, for Stop, when todo-watch's `run_watch` config already watches
  the runs folder. `GAUNTLET_STOP_HOOK=off` turns the Stop check off for one shell.

`node skills/gauntlet/scripts/check-workflows.mjs [--sync]` checks every template (pure meta, parses, no resume-breaking
calls, phases declared, same core, 5-16 KB) and runs each one under a mock runtime: small asks take 2-4 agents, a
failed agent gets one retry and never aborts the run, the fix cap ends with residuals, findings add up, a resume reuses
every finished step, strict risk holds the merge, and security and money lenses run only when the ask touches them.

## What each past failure maps to

F-numbers are from the Oct-Nov retrospective; the last 9 rows are the run classes from the Dec 8 audit.

One line in a prompt or one check in code, never a new phase. `core` = `scripts/core.js`.

| Failure | Covered by |
|---|---|
| F1 wrong object | core `intake`: "Name the object (surface, repo, reader) and the decision it serves" |
| F2 wrong premise | every step reads `ask.md`; `intent` lens: "does it do the job the ask names, in the owner's words?" |
| F3 skills claimed, not run | lens prompts name the skill; BASE: "Use named skills via the Skill tool" (no proof reruns) |
| F4 ends "failed" or at the cap | core `gate`: "the cap ends with residuals, never a dead stop"; `result` states |
| F5 silent "clean" | `FIND` severity enum; `run.py finish` found = fixed + refuted + deferred + open |
| F6 scope cut silently | `intent` lens: "Check each must-keep item and done_when"; `facts.json` keep + `facts-check` |
| F7 overreach, invented defaults | `small`: "touch nothing else"; BASE: "invent no dates"; every call logged with its undo |
| F8 build drifts from the comp | `ui` build: "as drawn"; review: "compare with out/final" |
| F9 mocks out of context | `ui` directions: "real styles, tokens, assets and copy (no blank canvas)" |
| F10 slop art | `art`: judges hold past rejections; banned models; "no generic AI look" |
| F11 unreadable output | report: at most 8 lines, at most 3 calls, plain words, no IDs; annotated shots |
| F12 over-correction | `ui` current: "what must stay (visual language, liked parts)"; owner facts kept |
| F13 not verified live | `SHIP.live`: "check it live ... Deploy green is not done" |
| F14 unverified facts | `correctness` lens: "cross-check one number against the real source"; calls carry `--why` |
| F15 ship step dropped | owned `ship` step in `build` and `ship`; `stopAt` |
| F16 orchestration hygiene | BASE: unique `out/<step>/`, background plus Monitor; at most 4 runs; never message agents |
| F17 asking instead of acting | BASE: "Decide, never ask" |
| F18 stakeholder output not ready | hard stop on customer sends; report goes to the owner only |
| F19 reject-only gates | `FIND` requires `fix`; fixer may fix, refute or defer, never just refuse |
| F20 merged before its gate | `SHIP`: merge only after CI green and every thread answered; strict risk stops at a PR |
| F21 answers not applied, padded dates | no cards; `steer.py ack`/`open`; `facts-check` flags invented dates |
| F22 tested is not shipped | `correctness` lens checks the real source; `SHIP.live` checks the shipped thing |
| F23 interim output shown early | one report at the end; no milestone previews |
| F24 stale or duplicate runs | `intake`: "Find what exists (PRs, branches, past runs) so no done work is redone"; resume, never restart |
| F25 explicit instructions overridden | BASE: steer notes "win"; reviewers: "an unfollowed note is a high finding" |
| F26 a surface left out | `ui` current: every state; `build` scout: "every place the change must be wired" |
| F27 decisions left open | report: at most 3 calls with undo; `held` list; `outcome.json` |
| Killed to add a note (13 of 20 old kills) | `steer.py`: a note reaches the next step; no stop, edit and relaunch |
| BLOCKED at the cap (12 gauntlet runs) | `gate` ends with residuals; `result` gives BLOCKED only with no deliverable |
| Stopped for the owner (121 cards, 5 spec stops) | BASE: "Decide, never ask"; hard stops become `held`, the rest of the run finishes |
| Errored agents, null results | `step`: one retry, then a reported gap; `parallel` results are null-safe |
| Stalled behind a stop or a timer | no cards, no timers; long commands in the background with Monitor |
| Resume cache misses (384 steps) | prompts carry no times, answers or notes; same `scriptPath` and args on resume; never copy a new template mid-run |
| Usage-limit refusals | refused steps are gaps, not reruns; resume with `resumeFromRunId` once the limit lifts |
| G1 skill-proof reruns (65 agents) | removed: no proof reruns |
| Crash or restart | resume on the same script reuses every finished step (checked in `check-workflows.mjs`) |

## Portability

Nothing in this plugin names a person, company, channel, URL, user id or absolute home path. Before any push:

```
python3 skills/gauntlet/scripts/portability_scrub.py . --profile ~/.config/gauntlet/profile.md
```

The scrub reads `portability_terms` from the profile, so the owner's real names and terms are checked without ever being written into the plugin.

## License

MIT
