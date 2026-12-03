# gauntlet

`/gauntlet <ask>` runs any piece of work (a screen, an email, a feature, a plan, a dashboard, a piece of art) through one spine that keeps quality high and predictable:

1. **Intake**: save the verbatim ask, restate it, resolve ambiguity, extract constraints, read the history.
2. **Ground truth**: real screens, code, data, domain mechanic, every surface, brand, exemplars.
3. **Frame**: an intent brief with the 5-second question, states, word budget and touch-list.
4. **Diverge**: real-context options (3 directions, or a 12-up sheet for art).
5. **Judge**: a calibrated panel with the owner's rubric, a cold reader and an evidence lens.
6. **Converge**: build the winner plus grafts, measured polish.
7. **Gate loop**: read-only lenses, optional skeptic, one fixer per surface, re-gate; caps, plateau detection, and exit states `PASS`, `PASS_WITH_RESIDUALS` or `BLOCKED` with the exact residual list.
8. **Verify**: coverage, nothing lost, mock vs build, render lint, evidence, real use.
9. **Package**: one review page with annotated before/after, scores, findings, skills used and at most 3 decision cards.
10. **Ship and learn**: through live for builds, then the owner's feedback goes back into the rubric.

It is built from a retrospective of 113 real gauntlet runs. The short version of what it learned: first-look approvals come from real context plus the owner's own words used as hard constraints; most misses were intent, premise and scope misses, or findings that were found and then ignored; adversarial review pays off for correctness, security, money and numbers; for art, a sheet of many options beats rounds of refinement; refinement rounds plateau, and only new input moves them.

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

`python3 skills/gauntlet/scripts/setup.py --self-test` checks the registry schema, that every source is a public GitHub
repo, and the matching. `node skills/gauntlet/scripts/check-workflows.mjs` checks the templates, including the role
fallbacks.

## Configure

All personal and company specifics live outside the plugin:

1. Run `/gauntlet setup`, or copy `profile.example.md` to `~/.config/gauntlet/profile.md` (or set `GAUNTLET_PROFILE`).
2. Fill in the skill-role map, voice source, image models, review tools, deploy steps, delivery surfaces, bans, permissions, caps, people, the owner rubric, anti-exemplars and the calibration set.
3. Optionally add `.claude/gauntlet.md` in a project to override keys for that project.

The gauntlet also reads the project's `CLAUDE.md` files and the memory directory. Precedence: ask > project overlay > profile > plugin defaults.

## Use

```
/gauntlet redesign the account settings page so plan limits are obvious
/gauntlet --track copy --size s rewrite the welcome email, keep the gif
/gauntlet --track ui,build --stop-at live add a "last used" row to sign-in
/gauntlet --dry-run plan next quarter's onboarding experiments
/gauntlet verify-live https://example.com/pricing
/gauntlet feedback
/gauntlet learn
```

Flags: `--track`, `--size s|m|l`, `--stop-at mock|preview|merge|live`, `--dry-run`, `--no-ship`, `--variants N`, `--budget $`, `--resume`.

`/gauntlet` is the opt-in to multi-agent workflows: the command copies the matching template into the run folder and runs it with the Workflow tool at every size, recording the choice in `orchestration.json`. It runs the same phases inline with subagents only when the Workflow tool is absent or fails to start, and an inline run still owes every skill role and the review page (`report-check.py` checks all three). Smoke and test runs (`--quiet`, `--smoke`, `--test`, `GAUNTLET_NO_OPEN`, or any headless session) never open a page or send a preview. Headless runs (`claude -p "/gauntlet ..."`) need `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0`, or the session stops the background workflow 10 minutes after its last turn.

## Steering a running run

New owner notes go in while the run works, through the steering inbox:

```
python3 skills/gauntlet/scripts/steer.py <runDir> "<the owner's words, verbatim>"
```

The main session uses `steer.py`: not a message to workflow agents, and not a new run. The note takes effect at the next agent step, so the owner never waits for a round to end. Every agent reads `<runDir>/steer.md` first, files each new block into the round's `notes.json` and `brief.md` (marked steered) and records it in `steer-ack.jsonl`. Before packaging, `steer.py check` must show every block filed, acknowledged and applied, or the run gets one more fix pass and never delivers a PASS with a note open. A note that lands after packaging is caught by `steer.py check <runDir>`, which the main session runs before any report (resume if it exits 1). A resumed run picks up blocks added while it was stopped when it is passed a new `invocation`.

## Known residuals

The owner-OK and owner-date guards fail closed: anything they cannot parse counts as "not OK to share" or "date not
owner-set", so a gap there blocks work and asks for a card, never lets a share or an agent date through. These gaps
remain (tracked in issue #2):

- **Date spellings the finder does not read** pass `text-audit.py dates` unflagged: bare month/day forms outside the
  documented set ("Phase 2 - 12/18" with a hyphen, "Go-live 12/18", "Kickoff 12/18", "Phase 2 (12/18)", "The 12/18
  launch", "Monday 12/14", "Week of 12/14", "12/14 - 12/18"), and the second day in "Dec 8 or 9" and "Dec 8/9". A date
  followed by a clock time ("Feb 2 at 9am") is treated as a timestamp by design.
- **Strict refusals that need a card or a rewrite:** any owner message after the share yes (even "thanks!") means
  asking again; an owner date mentioned in chat after intake needs a date card ("Use <date> for <what>?"); a measured
  window must carry its year on each end ("Nov 1, 2026 to Nov 30, 2026"); a share to a channel, the public or a
  person needs its own card.

## Layout

```
gauntlet/
  .claude-plugin/plugin.json
  commands/gauntlet.md                  /gauntlet entry point, flags and /gauntlet setup
  hooks/hooks.json                      one-time SessionStart hint to run setup when there is no profile
  profile.example.md                    every profile key, neutral placeholders
  skills/basic-<role>/SKILL.md          short built-in basics used when a role has no skill
  skills/gauntlet/
    SKILL.md                            router: config, S0 intake, track/size/risk, spine, gates, audit
    registry.json                       public skills per role, with install commands and fallbacks
    references/
      ui-design.md  copy-email.md  feature-build.md  research-plan.md  dashboard-data.md  visual-art.md
      gates.md                          G0-G17, thresholds, judge lens prompts, calibration, schemas
      loops.md                          fix/re-gate loop, plateau, exit states, steering, concurrency
      deliverables.md                   review page, annotated shots, decision cards, previews
      failure-modes.md                  each logged failure and its guard
    workflows/
      design-gauntlet.js                ui, data, art
      copy-gauntlet.js                  copy, email, pages, announcements, comms
      build-gauntlet.js                 build, tool, app, pipeline, experiment, review, ops
      research-gauntlet.js              research, plans, strategy, analysis
    scripts/
      shoot.mjs                         captures at 1440 then 390, light and dark, with text, first screen, outline
      render-lint.mjs                   overflow, distorted or cropped images, split prices and dates, CSS, layout shift
      annotate.mjs                      burned-in numbered callouts; labeled side-by-sides
      cdp.mjs                           shared Chrome DevTools driver (Node 22, no npm packages)
      brand-check.py                    palette diff against the brand sheet, beige surfaces, banned fonts
      text-audit.py                     words | headings | protected (date-guard) | dates | kept-dates | screens | noise
                                        | snapshot | facts-baseline | facts-guard | lint
      date-check.py                     weekday+date pairs, freeze windows, freeze and deadline dates in copy and posts
      owner_quote.py                    an owner OK is an owner block or answer given after the item was proposed
      parity-check.py                   element-level parity with an approved reference; duplicate heroes
      publish-check.mjs                 share compliance; visual diff after a conversion or a publish read-back
      report-check.py                   the orchestrator's report gate: every PNG opened, read-back passed
      open-review.py                    opens the review page once for a real owner run; never for smoke, test or headless runs
      coverage.py                       G8 coverage table from scope.json and not-done lists
      constraints-check.py              every constraint met or changed with the owner's OK
      steer.py                          steering inbox: add an owner note mid-run; pending, fold, done, check
      spot-sample.py                    random plus known-bad samples that never repeat (G17)
      gauntlet_profile.py               reads the profile's YAML block without third-party packages
      setup.py                          maps installed skills to roles, writes the profile, plans and runs installs
      check-workflows.mjs               validate templates
      portability_scrub.py              personal/company terms in files and git history
```

## Workflow templates

Plain JavaScript Workflow scripts with an `export const meta` literal, pipelines by default, typed schemas (severity enum, no regex parsing), a judge panel, optional skeptic refute, and a bounded fix and re-gate loop (cap 3 for design, copy and plans, 4 for code; plateau detection with a reframe round; never more than 4). They return `status`, scores by round, ledger counts (found = fixed + refuted + deferred + open), residuals with evidence, decision cards and the review page path.

The orchestrator also writes `<run>/run-settings.json` (`goal`, `reading`, `audience`, `targets`, `exemplars`, the same values as the args): prompts point to it instead of embedding the run context, so the resume cache survives an edit. Shared args: `goal` (verbatim ask, required), `runDir` (required, never `/tmp`), `profile`, `track`, `size`, `risk`, `stopAt`, `noShip`, `targets`, `exemplars`, `skills` (role to skill map from the profile), `toolsDir`, `reading`, `maxRounds`, `calibrate`, `audience`, `answers`, `budgetUsd`, `costOk`, `voice`, `calibration`, `concurrency` (browsers, workflows, test suites per repo and in total), `channels`, `firstScreenWords`, `antiExemplars`, `bannedModels`, `deliverWithinMinutes`, `yieldTarget`, `feedback` (runs the feedback round), `postMetrics` (metrics posted to chat need the chart role). Track-specific args are documented at the top of each template.

Skill proof is mechanical: every step declares the skill roles it must run, its typed proof goes into a run-wide skill log that becomes `skills.json`, a missing role reruns the step, and any gap left blocks the run. Hard checks (exemplar side-by-sides, G3 brand measures, G5 readability measures, coverage, nothing-lost, render lint) are lens fields the gate checks in code, not prose. Results also carry `gaps`, `owner_pick`, `follow_through` and `must_open` (the PNGs the main session must open itself).

All four templates share one core block between the `gauntlet core v2 BEGIN/END` markers. Edit it in one template, copy it to the other three, then run:

```
node skills/gauntlet/scripts/check-workflows.mjs
```

It checks that each template parses (`node --check`, bare and wrapped the way the runtime runs it), that `meta` is a pure literal, that every phase used is declared, that no resume-breaking calls are used, that every `${TOOLS}/` helper a template names exists, and that the core block is identical everywhere.

## Portability

Nothing in this plugin names a person, company, channel, URL, user id or absolute home path. Before any push:

```
python3 skills/gauntlet/scripts/portability_scrub.py . --profile ~/.config/gauntlet/profile.md
```

The scrub reads `portability_terms` from the profile, so the owner's real names and terms are checked without ever being written into the plugin.

## License

MIT
