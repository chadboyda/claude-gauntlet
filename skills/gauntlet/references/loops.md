# Fix and re-gate loop rules

The loop turns findings into a verified result or an exact list of what is left. It lives inside the run's script (or the inline run's plan), never in a follow-up workflow.

## 1. Round order

1. **Lenses** run read-only and in parallel. Each lens re-checks its own earlier findings on the artifact itself (opens the PNG, loads the page, runs the code) and sets `prior_checks`. New findings must cite evidence: file and line, a PNG path, a log line, or a quote.
2. **Skeptic** (optional; on by default for code, off for taste): tries to refute each new finding against the artifact or code. Refuted findings close as `refuted` with the reason. No observed run shows this step improving a taste result, so do not rely on it there.
3. **Fixers**: one fixer per repo or surface, never two on one branch. Each fixes every confirmed finding assigned to it (severity sets the order), re-renders, opens every PNG, appends to `ledger.json`, and reports `fixed`, `disputed` (with evidence) and `needs_owner` (with options). Fixers receive `constraints.json` and the protected content.
4. **Re-gate**: the next round's lenses verify each `fixed` or `disputed` item on the artifact. Confirmed → `fixed` or `refuted`; not confirmed → back to `open`.

## 2. Caps and plateau

- Caps: 3 rounds for design, copy and plans; 4 for code. Never more than 4.
- Size s: 1 fix round, then one re-gate.
- A round is **flat** when the minimum score is below the bar and rose by less than 0.25, or the count of open blocking findings is above zero and did not fall.
- After one flat round, the next fix round is a **REFRAME**: bring new input (real data, a new lens, first principles, the recipient's real numbers, an exemplar not yet used) and restructure the weakest parts instead of patching. A layout restructure alone has not lifted a plateau; new input has.
- After two flat rounds, stop.
- Stop early when every remaining blocker needs an owner decision.
- A hard check (a required field or a named measure) keeps one finding id across rounds. A measure that two fix rounds in a row left unmoved (same value or worse; any move resets the count) is **stuck**: it goes to the owner as a deferred finding, still blocking `PASS`, and gets a decision card instead of another fix round and full re-judge. A measure that moved but still fails stays open. A check that passes again is closed by the check itself, never by a judge's say-so; if it fails again later, it starts over with fresh fix rounds.

```js
// per round
const scoreFlat = minScore < bar && (minScore - best) < 0.25
const blockFlat = blocking > 0 && blocking >= lastBlocking
const flat = round > 1 && (scoreFlat || blockFlat)
flatCount = flat ? flatCount + 1 : 0
mode = flatCount >= 1 ? 'REFRAME' : 'FIX'
// stop on PASS, at the cap, after 2 flat rounds, or when only owner-decision blockers remain
```

## 3. Exit states

| State | Meaning | What the owner gets |
|---|---|---|
| `PASS` | every lens met the bar, zero open findings | the package |
| `PASS_WITH_RESIDUALS` | bar met, only non-blocking findings open (for the risk class) | the package plus the residual list |
| `BLOCKED` | bar not met or blocking findings open at the stop | the exact residual list with evidence, scores by round, and a recommended decision per residual as decision cards |

- Never return "failed" before the loop has run, and never return "failed" without the residual list.
- Never report "clean" unless fixed + refuted + deferred = found and zero are open.
- A real high finding held open at the cap is a correct `BLOCKED`, not a broken gate.
- Pauses, not exits: `NEEDS_OWNER` (intake ambiguity, or a domain gate that could not confirm the mechanic), `AWAITING_PICK` (art sheet, or an advisory panel), `AWAITING_COST_OK` (a paid step's measured cost needs the owner's OK), `STEER` (material new input in a watched channel), `HELD` (build: waiting on a slot or freeze, or the owner's OK for an ops real run).
- A lens's required fields and hard measures are part of the gate: a missing or failed one becomes a high finding in the ledger, so it is fixed and re-checked like any other.
- Process gaps (a skill without proof after a rerun, a missing deadline trigger, an unapplied owner answer, an untracked decision card or handoff, a failed self-audit) turn `PASS` and `PASS_WITH_RESIDUALS` into `BLOCKED`.
- Pre-ship checks in the build template get their own fix loop: fixable failures (red CI, unresolved threads, bot comments, a missing review) go to a fixer and the checks re-run, up to three times; a failure that remains is `BLOCKED`, a wait (slot, freeze, teammate deploy) is `HELD` with a tracked re-run.

## 4. Resolution rules

- Fix the wording and keep the feature.
- No scope cut without the owner's OK.
- Never delete sourced facts or owner-set dates. This binds the orchestrator and fixers, not only auditors.
- A gate that can only reject needs a yield target: at least 80% of items pass. The templates enforce it: `yieldGate` runs `scripts/yield-check.py` on the batch manifest (pipelines, and any design `batchManifest`), runs one fix round on the rule or input behind the rejects (never loosening a ban), and records a blocking gap when the yield is still short.
- A compliance finding gets the least intrusive compliant design (for example, a disclosure one click away where the rules allow it), checked by a visual judge. The templates enforce it: lenses tag such findings `kind: "compliance"`, every fixer prompt carries the rule, and once one is fixed the `compliance-visual` lens joins every later round with `intrusive_fixes` 0.
- Act on every finding. A "not done" list blocks the merge.
- Over-correction is a failure too: change only the criticized aspect; protected content stays.

## 5. Judges between rounds

- Judges read `ask.md`, `constraints.json` and the ledger every round. No blind rounds: a panel that cannot see the ask drifts while its scores rise.
- Judges check earlier findings on the artifact, not in the notes.
- Agents' self-projected scores never count; a judge rescores.
- Pass file paths, not truncated dumps. If context must be shortened, say what was dropped.

## 6. Mid-run steering

- A new owner note goes in with `scripts/steer.py <runDir> "<note>"` (verbatim). Every agent reads `steer.md` at its start, so the note takes effect at the next step; the steer gate before packaging confirms every block was filed, acknowledged and applied.
- When the steps themselves must change, append the instruction to `ask.md`, edit the persisted script in the run folder while the run is stopped, and re-invoke with resume; finished phases come back from the cache.
- Never message running agents or workflow agents. A message to a busy agent is lost or starts a duplicate.
- Watch the requester's thread and artifact comments during the run; fold new input into `ask.md`, and pass owner notes in with `steer.py`.

## 7. Restart and kill hygiene

- When a direction is rejected or a run restarts, stop the old workflows and agents at once and confirm nothing stale still writes to the worktree.
- Reconcile duplicate outputs from overlapping versions.
- One worktree per gauntlet; one fixer per worktree.

## 8. Concurrency and budget (profile `concurrency` and `spend`)

- Headless browsers: the profile cap (a sensible default is about 6). Perf traces one at a time. The templates enforce this in code: browser-heavy fan-outs (ground truth, judges, gate and verify lenses, calibration) run through a limiter at half the browser cap, after a cheap load check; a busy machine drops them to one at a time.
- Concurrent workflows: the profile cap (default 3). Test suites: one per repo.
- Check machine load before launching more.
- State the measured cost before any paid step, stay within the caps, report the cost afterwards.
- When a spend limit stops a run, resume from the persisted script with the cache.
- No uncapped self-critique loops: tie any loop to new output and cap its count.

## 9. Hygiene in every brief

- Unique temp paths (`mktemp` or a label).
- Slow commands in the background; agents wait in the foreground (timeout 600 s or less) and never end a turn while a job they started runs. An agent whose last line says "still waiting" is stalled: resume it.
- Re-check a surprising finding with one isolated run before escalating it.
- Shell rules from the profile (for example: absolute paths, one command per call, no blocking patterns).

## 10. Orchestrator self-audit before any report

- Output files exist on disk; every PNG was opened.
- An agent is actually running before anything is called "in progress".
- Skipped steps are sent back, not passed on.
- "Not done" lists are read.
- Agent-built "needs you" lists are checked against the ledger.
- Fixed + refuted + deferred + open = found.
