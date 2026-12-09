---
description: Run the gauntlet on an ask with a small template; decide, review, fix and report
argument-hint: <ask> [--template small|ui|build|ship|copy|art] [--stop-at preview|pr|merge|live] [--budget $] [--resume] [--dry-run] | steer <note> | setup
---

Run the gauntlet on the request below.

Raw arguments: $ARGUMENTS

1. Load the `gauntlet` skill with the Skill tool and follow it.
2. Parse the arguments:
   - `setup`: run the skill's section 6 and stop.
   - `steer <note>`: add the note verbatim to the most recent running run with `steer.py` and stop.
   - Otherwise split the flags from the ask. `--template` forces the template (else pick it from the ask, skill section 1). `--stop-at` sets `stopAt`. `--budget` sets the spend cap (`run.py init --cap`). `--resume` relaunches the most recent run for this ask with `resumeFromRunId` and the same args. `--dry-run` prints the template, the args and the agent estimate, and starts nothing.
   - An empty ask means the most recent request in this conversation the owner asked to gauntlet; quote it back.
3. Run it (skill section 2), then report (skill section 4). Do not ask the owner anything before or during the run; the only stops are the hard stops in skill section 3.
