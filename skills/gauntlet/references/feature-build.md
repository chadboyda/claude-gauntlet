# Track: build (feature build through live) and its variants

Template: `workflows/build-gauntlet.js`. Default stop point: `live` ("don't stop at merge-ready, stop at live"). Strict risk stops at `preview` before merge unless the profile's sign-off map says the owner already approved. Variants at the end: tool, app, pipeline, experiment, review, ops.

## S0 Scope

- Write `scope.json` from every agreed decision and every mock callout, one testable line each, each with its source quote.
- Plan in phases, each with a `done_when`. Agents never estimate calendar dates. Owner-set and external dates (a freeze, a launch, someone's deadline) stay and are enforced.
- Answer before building: rollout, existing vs new users, lockout, throttling, abuse, conversion impact, kill switch, rollback.

## S1 Ground truth

- Map the code and reuse what exists. DRY means reusing code and components, never moving users to a new place.
- Never re-create business logic inside a new feature; call the existing path.
- Check migration numbers against open PRs. Check whether it already exists or was already fixed.
- Surface inventory into `scope.json`.

## S2 Frame and spec

- Frame first (the template's `frame:intent` step, `intent` role required): `brief.md` with the goal in the owner's words, the touch-list, protected content (approved, praised and owner-set items), the constraints, the premise checklist, phases with `done_when` and no agent-estimated dates, and for pipelines and experiments the decision bar. The verify loop's nothing-lost lens diffs every deliverable against it.
- Spec → adversarial spec critique in parallel (security, money and abuse, domain history, premise; experiments add the design reviewer) → final spec. The spec loop fixes for at least 3 rounds. It stops at spec only for a true owner-only call: a finding of blocking severity a fixer marks as an owner decision, that no standing source settles (rules, answers, the ledger, the owner's quoted words in ask.md, the targeted tickets, the profile, CLAUDE.md files and the memory dirs), and that is irreversible or spends money, changes a price, messages customers or weakens privacy or security. Then it always stops with a decision card. A settled item is applied with its quote (a `## settled` block in ask.md); a reversible item with a clear pick is taken (a `## taken` block) and shown on the review page as a non-blocking owner question. After an owner answer, a finding no answer caused (a fresh lens on unchanged text) is marked no_new_cause: it is settled from the answers when they cover it and otherwise taken unless its pick is hard, so an answer does not bring back soft questions; a hard call no source settles still blocks (a lower one rides into the build with its options); findings the run can fix that are still open at the cap go into the build as spec checks, which the builder meets and the code gate verifies. For auth, payment and fraud work, write the threat model in parallel with the design.
- UI parts run the ui track first or build from the approved mock. When the build changes UI and there is NO approved mock, the template designs it in place and runs the ui track's gates itself: before shots, brand sheet, signature elements and exemplars (`truth:ui`), copy and voice on every new UI string in the UI pass, measured polish in the UI pass exactly as the design track's converge step (the measure skill's grid and type audit with off-scale counts before and after driven to 0, renders and render-lint at 1440, 430, 390 and 360 for aspect ratio and crop, all recorded in `designs/final/meta.json` and checked with `context-check.py --measured`), then a `ui` gate loop with the owner-rubric lens, a cold reader, craft against the captured exemplars, brand-g3 (`brand-check.py`, so the beige and warm-paper ban runs), real context (`context-check.py`), a measured-polish lens (`context-check.py --measured`: phone widths, off-scale count, render-lint hits), readability (including agent dates) and, at size m and l, intent and copy lenses. An untrusted owner proxy holds the merge for the owner's OK on the screens.

## S5 Build

- One builder per repo, in a worktree under the profile's `ship.worktree_root`, tests first.
- Feature flag only when asked; otherwise the feature is on once live verify passes.
- Follow each repo's own CLAUDE.md for commits, hooks and branches; never skip pre-commit hooks.

## S6 Code gate (G7)

1. `simplify` on the diff, fixes applied.
2. Parallel read-only lenses: correctness (including the cross-repo contract), tests and silent failures, security on any new attack surface, a domain lens (statistics, money or fraud), design on real renders when there is UI, evidence.
3. Skeptic refute pass on new findings.
4. One fixer per repo applies every confirmed finding.
5. Re-gate (cap 4, plateau rule).
6. One real review (profile `review.tools`) on the final commit; its findings enter the verify loop.

## S7 Verify

- G8 coverage table; G9 mock vs build when an approved mock exists.
- G10 nothing lost and G6 facts on every build: headings and protected facts across the changed pages, the spec, the PR bodies and changed docs (the template's own deliverable diff, not only the review page).
- Plan dates: `scripts/text-audit.py dates --facts facts.json` on the brief, spec, scope, PR bodies and decision text; an agent-estimated date is a finding, replaced by its phase and `done_when`.
- Real end-to-end on staging with the final code, covering every experiment arm and edge state. Read the infra status source first.
- Measure in real conditions first (third-party scripts loaded); blocked runs are diagnostics only.
- Config-driven features replay the exact prod config and must fire (G12).
- Agents never merge before their own gate reports GO.

## S9 Ship (unless `--no-ship` or the stop point says otherwise)

- G13 pre-ship: deadline triggers, environment claim, no overlapping deploys, freeze and hours rules from the profile. The freeze window and the owner's weekday+date statements are checked with `scripts/date-check.py` (`freeze --at <now>` and `weekdays`), not by reading.
- Feedback rounds on a delivered build go all the way to live: apply, re-gate (correctness, one real review on the final commit, design, nothing lost, render), then the same pre-ship checks, deploy, live verify, error watch and flags as the main run. By default each owner-requested fix ships as it lands, one note at a time (`shipEachFix: false` batches them; strict risk batches and waits for the owner's OK).
- Merge only when a deploy slot is ready. Read CI and the review result as separate steps.
- Deploy with the profile's `ship.deploy` steps, then G12 live verify per surface. Watch errors for the profile's duration (`watchMinutes`, longer for strict).
- Flip approved flags yourself once live.
- Tell the requester in their thread with annotated shots. Close tasks with evidence.
- None of these three is self-graded: the live verifier returns `error_watch` {source, query, from, to, new_errors}, `flags_on` (read back) and `requester_told` (the message link), and an independent watch auditor re-queries the error source for that window, reads each flag back and opens the message. A short window, a new error, an approved flag not confirmed on or an untold requester gets one fix-forward round, then `live_with_defect`.
- Requested fixes that are green ship at once; never end with "say ship it". When the owner is waiting on fixes, ship each as it lands.
- A visible defect many users see: switch the feature off, fix, verify, switch on.
- Real bugs found along the way get their own PR and a report. Anything that newly tightens or blocks behavior is a question first.
- Each promised handoff becomes a tracked task whose `done_when` is the message link.

## Variants

The guards below are enforced in `build-gauntlet.js` as measured lenses or typed checks, not only listed here: app `app-session` (`replay_only`, `noise_lines` from `text-audit.py noise`, `name_checks_unreconciled`); tool `hooks` (`hooks_without_fp_test`, `hook_tests_failing`); pipeline `prove:decision-bar` before the smoke run (results must meet the bar on n >= min_n) and `prove:precision` (every auto-apply rule enabled at ship needs precision >= `precisionTarget`, default 0.9, on a labeled sample of 10 or more); experiment `experiment-design` at spec (`arms_not_agreed`, `unanswerable_design` against `maxTestWeeks` at real traffic) and `experiment-rollout` at verify (`arms_not_checked_100_0`, `real_split_not_set`, `check_period_unarchived`).

### tool (plugins, skills, internal tools)
- Before every push: `scripts/portability_scrub.py` on files and git history, the plugin validator, and the profile's `plugin_review` skill.
- Hooks get precise triggers and a false-positive test.
- Dogfood one real case on the installed build in the same run; a replay does not count.
- Lane and state names get a plain-language pass.

### app (native app, desktop app, browser extension)
- Done means a real end-to-end run on the installed build: a real call, a real install, a real reload.
- Every report names which build ran.
- After a rename, reconcile every check that compares names.
- Live-session noise budget: one line per meaningful event, no bare punctuation lines, no "nothing to add" replies, one wrap-up.
- Test the install path, including extension ID changes.

### pipeline (LLM pipelines, automations, evals)
- Ground truth comes from the trusted expert labelers the profile names, never from general staff decisions.
- The replay calls the real code path, not a copy of the rules.
- Tested equals shipped: diff the config, rubric and inputs between the evaluated run and the production path before claiming results carry over.
- Proof ladder: a known-issues ledger with a $0 proof per issue → a smoke run → one batch. State the measured cost first.
- Set the decision bar before running. Yield target: at least 80% of items get a passing output. Report cost per unit and total.
- Auto-apply rules get a precision check on a sample before they turn on.

### experiment (A/B tests)
- Check each arm against the owner's words before activation: quote the request and diff it against the admin readout.
- Never build an arm nobody agreed to; show it first.
- Each arm runs 100/0 on a real page, then the real split. Archive the check period.
- Never use a multi-arm design that cannot answer the question.
- Arm screenshots are real captures with labeled sources; never fake a missing "before".

### review (someone else's PRs)
- Post the review straight to the code host with inline comments, without asking.
- Rebuild the PRs to repo standards: tests, simplify, review, annotated shots.
- Grep for earlier approvals before asking again. Never change copy a teammate wrote.

### ops (backfills, prod writes, third-party systems)
- G16 applies: read-only until approval, backup and rollback, dry run → real run → recount, one item at a time, writes inside the approved scope, no probe calls on prod keys, event and skip logs checked before calling anything broken.
- Paid batches: a sample including known-bad cases, then rule fixes, then rolling batches with spot checks (G17).
