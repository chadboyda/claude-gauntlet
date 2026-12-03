# Gates, rubrics, thresholds and judge prompts

Every gate has a pass condition, the evidence file that proves it, and the tracks it applies to. A gate passes on evidence, never on an agent's say-so.

## Severity enum and blocking

`critical | high | medium | low` (schema enum, never free text).

| Gate kind | Blocks on |
|---|---|
| Design, copy, plan | critical, high |
| Code | critical, high, medium |
| Strict risk class (any track) | critical, high, medium |

- Fixers fix **all** confirmed findings. Severity only sets the order.
- A finding is closed only as `fixed` (re-checked on the artifact by a judge), `refuted` (with evidence), or `deferred` (needs an owner decision, listed as a residual).
- "Clean" requires fixed + refuted + deferred = found, with zero open.

## G0 Intent lock and premise (all tracks)

Pass when:
- `ask.md` holds the verbatim ask and every follow-up, and the restatement was sent.
- The premise checklist is answered with sources:
  - object
  - the decision it serves
  - surface and audience
  - goal, in the owner's words
  - trigger and mechanism (how it works today)
  - value metric
  - "Does this remove the human from the loop, or only reshape their work?"
  - already exists or already fixed?
- Every deliverable maps to the ask and the goal.
- Nothing was added that the ambiguity rule forbids: enforcement or blocking, new rules, legal or ethics hedging, a new required step, removing a capability from an audience, a change to a promise made to customers.
- At the end, each item in `constraints.json` is `met` or `changed_with_ok`.

Evidence: `ask.md`, `constraints.json`, `ledger.json`.

## G1 Skill evidence (all)

Every skill a phase requires appears in `skills.json` with what it changed and proof specific to the skill role:

| Skill role (profile key) | Required proof |
|---|---|
| `voice` | voice key or profile used, sample sources and count, AI-tell check result |
| `craft` | critique scores and the issues it raised |
| `measure` | off-scale counts before and after |
| `intent` | the brief it produced (path) |
| `copy`, `cro`, `copy_edit`, `email` | the replacement copy |
| `review` | findings count on the final commit |
| `simplify` | the changes it applied |
| `decisions` | the decision pack location |
| `diverge` | the sheet or option list it produced |

- One lens owns each shared measure in a gate: readability owns words, first-screen words and phone screens; brand-g3 owns palette and banned fonts or tropes; render-lint owns text lint; nothing-lost owns the heading diff. When the owner lens is in the gate, the other lenses do not re-run those tools or report those numbers; they cite the owner's last result. A lens keeps a measure when its owner is not in that gate (readability keeps lint_hits in the design gate, which has no render-lint), and ownership applies only among the lenses that judge the gate's shared deliverable: a lens on another target (the build's plan-dates lens on PR bodies and plan docs) keeps its own. An owner lens always reports what it owns (render-lint reports lint_hits).
- A missing skill or missing proof reruns the phase. In the templates this is mechanical: `step()` checks each declared role's typed proof fields (for example `voice` needs `voice_key`, samples in the right register within the cap, and every `voice.must_run` step in `steps_run`; `measure` needs `count_before` and `count_after`; `review` needs a `findings` count), repairs the proof once, and records a high process gap if proof is still missing. The repair runs on the step's own output: it invokes only the skills with missing proof on the work already made and returns the same result with full proof; it never rebuilds the work (a step that returned nothing is re-run whole). Any high gap makes the run `BLOCKED`.
- Optional roles (`brand_voice`, `design_system`, `chart_post`, `market_research`, `plugin_review`) count only when the profile maps them; then they are required like any other.
- Running a skill is not a pass: a skill counts only when its output passes a critic with blocking criteria.
- Answer "did you run X?" from `skills.json`.
- Proof must name the work, and the work must exist: `step()` rejects generic `changed` or `proof` text ("ran the skill", "applied fixes", fewer than five distinct words) and artifact values that are not an absolute file path or URL. The self-audit then runs `scripts/skill-proof.py` on `skills.json`: every artifact path must exist and be newer than `RUN/.started` (created at intake), or the run gets a blocking gap.

## G2 Real context and domain model (ui, data, pages, experiment)

- Built on the real page or real components, with real data. Proposed fields are marked as proposed.
- Desktop 1440 first, then 390. Added height measured. Sibling states present.
- The domain-model lens passed before any mock: the mechanic as it works today, with sources (code, threads, merged work).

- In the design template the domain-model gate is a real gate: the domain and goal-fidelity lenses judge `ground-truth/domain.md` and the brief's premise before Diverge, with one fix round; if it stays `BLOCKED` the run stops with `NEEDS_OWNER` and decision cards instead of mocking on an unconfirmed mechanic.

- Real context is measured, not asserted. Each direction and the final design write `meta.json` with `rendered_in`, `surrounding` (the real elements around the change, such as the buy box), `added_height_px`, `data_source` and `widths`; `scripts/context-check.py` checks them. Before judging, every option passes the `real-context` check (one rebuild round; an option still out of context is dropped from the panel), and the `real-context` lens runs in the gate loop with measures `rendered_in_real_page`, `surrounding_missing` 0, `added_height_measured`, `real_data` and `desktop_first`, after opening the PNGs to confirm the meta.

Evidence: `designs/*/meta.json`, `review/context.json`, `brief.md`, `ground-truth/domain.md`.

## G3 Brand, bans and anti-exemplars (ui, art, data, pages)

- Token and palette diff against the brand sheet; type scale check.
- Yes/no list of the existing UI's signature elements kept, shown side by side, today vs new.
- Zero ban hits: core bans plus profile bans.
- Side-by-side with the nearest anti-exemplar shows the result is not like it.

**Core bans** (always on): beige, cream or "warm paper" backgrounds; the generic AI-dashboard look; clip-art (floating speech bubbles, plus signs, 3D blobs on flat neon); CSS-only or vector-only hero or share art; tired tropes (retro desktop OS, punk, bootleg tour, mixtape, sunburst-and-laurel badges); a one-off event style where an everyday brand look is needed; an isolated component on a gray page sized like a hero; an indexed "100 = first value" hero chart; every page sharing the same hero.

The `brand-g3` lens produces all three artifacts and the gate checks them mechanically: `token_diff` (from `scripts/brand-check.py`), `side_by_side` (signature elements, today vs new) and `anti_side_by_side` (nearest anti-exemplar, picked from the real captures passed as `args.antiExemplars` from the profile's `anti_exemplars.items`) must exist, and the measures `off_palette`, `banned_hits` and `signature_lost` must be 0. It runs at every size, so beige cannot pass at size s. With no captures in the profile, `anti_side_by_side` is not required and the run logs that the comparison was skipped; the lens never draws or invents an anti-exemplar.

Evidence: `ledger.json`, `review/g3/`.

## G4 Judge panel (all except art picks)

| Kind | Pass |
|---|---|
| Design | every lens >= 8.0, owner-rubric lens >= 8.5, `beats_exemplars` and `beats_today` true, each backed by a side-by-side image and the dimension it wins on |
| Copy | every judge >= 9, excitement >= 8, `far_better` true for every judge |
| Plan | goal fidelity >= 9 against `ask.md`, evidence lens with no blocking findings |
| Code | no score bar; zero blocking findings |

**Exemplar proof**: the craft lens must return `beats_exemplars: true`, `beats_today: true`, `wins_on` and a `side_by_side` image path; a missing or false value is a high finding, never a pass. The craft lens runs at every size.

**Calibration** (taste and brand panels): before their scores count, the owner-rubric and craft lenses score the calibration set from the profile (`calibration.accepted` and `calibration.rejected`, each with a file path). The script, not the agent, decides: the lens must have scored at least 2 accepted and 2 rejected files that exist, and every accepted score must beat every rejected score. Otherwise its scores are advisory and the owner picks: the design template stops at Judge with `AWAITING_PICK`, and later gates still hold the advisory owner lens to its bar, cap the result at `PASS_WITH_RESIDUALS` and add an owner-approval decision card. A missing calibration set is treated the same way, so it can never pass unnoticed.

**Ties**: if the top two options are within 0.5 on a taste call, make a decision card with the recommended pick and a default that applies after the profile's decision timer.

Evidence: `panel.json`.

## G5 Readability (all human-facing output)

Hard measures (blocking):
- Word budget met, with before/after counts (`scripts/text-audit.py words`).
- Phone-screen count within the brief's budget, measured: the brief carries the line `Phone screens: N`, `scripts/shoot.mjs` records `screens` (page height over a phone-height viewport) at 390, and `scripts/text-audit.py screens <390 meta.json> --brief brief.md --before <run>/shots/before --profile <profile>` exits 0 (exit 2 when the brief never set the budget, which fails). The budget itself is capped (#98: a 26-screen page passed with "Phone screens: 26"): at most today's count and at most the profile's `readability.phone_screens_max` (default 8). A higher budget needs the owner's OK given after the run started, in words that name the budget ("26 phone screens is fine"), quoted on the budget line as `owner OK: "<their words>"`; the template's gate also rejects a reported limit over `phoneScreensMax`. The gate reads the brief's limits itself (`scripts/text-audit.py brief-limits`: `Word budget: N`, `Phone screens: N`, `Off-palette colors allowed: N`, default 0); a lens's own reported limit never counts, `signature_lost` is always limit 0, and a self-audit is clean only when it lists no problems (F5).
- The first screen answers the 5-second question (dashboards: 120 words or fewer on the first screen).
- A plain "how we know" line beside every number: compared to what, which source, which dates, how many.
- Any new page type or term has a one-line plain explanation of how it relates to the existing ones.
- Plans use phases with `done_when`; no agent-estimated dates; owner-set dates stay. A date already in the owner's page before the run is the owner's, but only a backup taken at intake proves it: `snapshot --base <base branch> --facts` (taken from git) or `snapshot --facts` of a file unchanged since `<run>/.started`, run before `facts-baseline`. The first `facts-baseline` call copies those backups into `facts.intake-manifest.json` (read-only); intake returns its row count and sha256 and the run start (`started_at`), and the facts check re-checks all three with `facts-guard --expect-manifest-rows/--expect-manifest-sha/--expect-started` (F33: `touch -t` on a page, `rm` and `touch .started`). After that, `snapshot --facts` is refused, and `dates`, `kept-dates` and `lint` count only intake-manifest backups that re-check now (sha256, and the git ref or the file time against the run start); any other backup or `--backup` dir passes no date. `dates` counts a `facts.json` row only when it is in the intake baseline, it is the owner's yes to a date card: `cards.json` holds `{id, question: "Use <date> for <what>?", created_at}` (one date per card, no "or"), the owner (an answer with no `who` or `who: "owner"`) answered it with a yes and nothing else after it was made, the newest answer to that card is still a yes, and the row records `card: <id>`, `quote: <that yes, word for word>` and a value that is exactly the card's date. Free-text owner lines never set a date after intake ("Dec 8 is unrealistic", "probably Dec 8", "Launch is Dec 8. Scratch that." cannot be told apart reliably), so turn any date the owner mentions mid-run into a date card or (an `existing_page` row) an intake backup holds the date: a `measured` row (a data window) counts only with its `query` and an `evidence` data file under `<run>/data/` or `<run>/evidence/` that holds every date, written with its year, as a past date (a deliverable writes a measured date with its year too); any other row added by hand ("owner said so") never passes, and nobody adds a date to `facts.json` to make it pass. A lens never snapshots to make a flagged date pass: it cannot tell an owner date from an agent date, so it reports the date as a finding.
- Freeze and deadline dates in every deliverable and post match the owner's (`scripts/date-check.py events <run>/ground-truth/freeze.json <files>`, written at intake for every track): next to start words the weekday or date must be the window's start, next to end words its end (#80: "the Thursday freeze" and "Before the freeze (Thu, Nov 19)" when the owner said 11/20, a Friday). Copy that names the last day before a freeze ("ship by Thu, Nov 19, the day before the freeze", "Thursday is the last day to ship before the freeze") is checked against start - 1, so correct copy passes; a mention whose meaning is unclear is listed as REVIEW for a person and is never auto-corrected, and a fixer changes a MISMATCH to exactly the `expected` value in `review/date-events.json`. The readability lens reports `event_date_mismatches` (limit 0) and the self-audit runs it again.
- `scripts/text-audit.py lint --profile <profile> --audience <reader>` returns 0 hits (internal notes, version talk, internal job times, fear words, unrequested hedges, competitor-assumption phrasing, configured banned terms, numbered headings that do not match their lists).

The `readability` lens runs in the design, data, copy and plan gates and must report the measures `words_total`, `first_screen_words` (120 on dashboards), `phone_screens`, `lint_hits`, `numbers_without_proof`, `agent_dates` and `event_date_mismatches`, using the text that `scripts/shoot.mjs` saves beside every render. The template judges every hard measure from its value and limit, never from the lens's own `ok`: fixed limits (0 by default, the first-screen cap, minimums of 1 for yes/no measures) are set in the template, a measure whose limit comes from the brief fails when the limit is missing, and a lens marking `agent_dates: 2` as ok still fails.

Then three cold readers from the real audience. Each passes only if the key question is answered, there are 0 unclear words, and they did not hunt for anything. Cold readers are necessary but not sufficient: they have let long pages and jargon through, so the hard measures come first.

Evidence: `cold.json`, counts.

## G6 Evidence (all)

- Every number and claim traced in `facts.json`. Vendor facts checked live, including add-on toggles, with the source URL.
- Every decision or quote credited to a person cites its source message. Anything without a source is labeled "unverified" or removed. Never call an agent's spec "what we agreed".
- Customer-behavior claims need data.
- Negative and limitation claims ("no data", "X doesn't help") list the sources tried, pass a fair test (only the subset with the data, several mappings, a control), and give honest estimates with n and coverage.
- Forecasts are net of churn, use gross profit, subtract discount cost, and never treat correlation as cause.
- Denominators match the question; numbers agree across pages.
- Owner-set dates and decisions are protected. No agent, auditor or fixer removes them; an auditor that cannot source one flags it for the owner (`scripts/text-audit.py protected facts.json <deliverable>`).

Evidence: `facts.json`.

## G7 Code (build, review, tool)

- The simplify skill runs first on the diff. Then one real review on the final commit (the profile's `review.tools`, any one counts). A hand-written checklist is not a review.
- Findings use the enum, with 0 confirmed critical, high or medium open.
- Green means checks pass, the review is approved, and 0 threads are unresolved. Read CI and the review in separate steps (watch commands can exit 0 on failure).
- Address and resolve every bot comment; never dismiss one.
- Run any local review before pushing, time-boxed per the profile; one push per round.
- One branch and one PR per repo per batch.
- Merge only after the building agent hands back; check the branch head against the merged head. Agents never merge before their own gate reports GO.
- Data migrations get a real migrate on a fresh database; new runtimes get a smoke run on the real images; migration numbers are checked against open PRs.
- No duplicated business logic (call the existing path). No invisible caps or truncation; anything that must stop fails loudly. Guardrails judge only text the model wrote.

Evidence: `ledger.json`, review output.

## G8 Coverage (build, redesigns)

Every `scope.json` item and every surface in the surface inventory is built and verified, or its cut has the owner's OK (quoted). Any "not done" item blocks the merge.

Evidence: coverage table in `review/index.html`.

## G9 Mock vs build (builds with an approved design or reference)

- Every element is marked `match`, `intentional` (with a source for the later decision), or `missing`. Missing blocks the merge and blocks turning flags on.
- Approval of parts (the art) is not approval of the build.
- A named designer's work is built as drawn, with no ethics or UX edits of the agent's own.
- New visuals the owner has not seen go on their own PR and wait for a yes. Fixes that make the build match an approved mock ship under that approval.

The `mock-vs-build` lens (shared core, design and build templates) requires `side_by_side`: one labeled image per width made with `scripts/annotate.mjs --sbs <mock> <build> --labels "Approved mock|Built"` under `review/g9/`. The gate fails the lens when the field is empty or is not a `.png` path, and it reports `missing_elements` and `unsourced_differences` (both 0).

Evidence: side-by-side shots.

## G10 Touch-scope and nothing lost (redesigns, section redos, fixes, polish)

- Only touch-list items changed.
- Heading and item counts match the backup (`scripts/text-audit.py headings before after`).
- All protected content still present (anything approved or praised).
- Every date in the trusted pre-run backup is still present (`scripts/text-audit.py kept-dates --facts <run>/facts.json <deliverables>`), unless a `facts.json` row says `changed_with_ok` with an `ok_quote` the owner gave after its `proposed_at`. The nothing-lost lens reports it as `missing_backup_dates`.
- No protected fact row is lost (#111): intake writes `facts.baseline.json` with `scripts/text-audit.py facts-baseline` (append-only, read-only; intake returns its `baseline_rows` and `baseline_sha256`, and the self-audit fails when the baseline later has fewer rows or its first rows hash differently, so deleting and re-creating it is caught), and `scripts/text-audit.py facts-guard <run>/facts.json` fails when a baseline row is deleted, changes value or stops being protected without a `changed_with_ok` or `removed_with_ok` row carrying the owner's OK. `protected` also checks the deliverables for baseline values whose row was deleted. The nothing-lost lens reports `protected_rows_lost` and the self-audit runs the guard again.
- Every fix and polish pass received `constraints.json` and kept it (`scripts/constraints-check.py`). A `changed_with_ok` (and a scope `cut_with_ok` in `coverage.py`) passes only when its `ok_quote` is the owner's OK, as `scripts/owner_quote.py` defines it: the words of an owner block in `ask.md` (`## <kind> | owner | <ISO time> | <link>`) or an owner answer in `answers.json`, given after the item's proposal, which the script reads itself: a `## proposal | orchestrator | <time> | <item id>` block in `ask.md` at the item's `proposed_at` (at or after `.started`; the OK must be an owner block below it), or a card in `cards.json` with its `created_at` (the OK must be the owner's answer to that card). Owner blocks dated before `.started` or in the future never count. The original ask (it asked for the work), orchestrator readings and stakeholder lines never count, and a paraphrased or invented OK fails. An OK is a yes: a quote that starts with a negation or has one before it in the same sentence ("Please don't cut the CSV export" quoted as "cut the CSV export") fails. An OK for a phone-screen budget must be a whole line or sentence of the owner block that names the budget, with no negation anywhere in it. An OK to share follows G14 below: always the owner's yes to the card "Share <url> with <audience>?"; check it with `report-check.py --may-share` before any share.
- Before a redo, the sources are backed up with `scripts/text-audit.py snapshot` (from the base branch with `--base` for repo files). `headings` exits 2 when it finds no headings to compare, so a saved `.txt` can no longer pass the check by having nothing in it; compare `.html` or the `.outline.json` files `shoot.mjs` writes.
- `protected` treats every fact as protected unless it says `protected: false` and was not set by the owner or a stakeholder, and it matches dates in any common spelling.
- Succinct means cutting filler, never substance.

Evidence: diff report.

## G11 Screenshot hygiene and render lint (everything with images)

- Widths: 1440 first, then 390. Light and dark if themed.
- Callouts numbered and burned into the image; they say only what the viewer sees and what happens next. No version history, process notes, ticket or code names.
- Looks like prod: no localhost bar, dev tools, broken images or fake-looking data.
- Redaction by audience per the profile.
- Render lint: image crop and object-fit, no overflow of long strings, clean wrapping of dates, prices and bullets, CSS parses, no horizontal scroll at 390, compiled CSS matches source, rendered aspect ratio matches the source image, no snapping or jank in motion, layout shift 0.
- The orchestrator (the main session, not a subagent) opened every PNG in the result's `must_open` at full size.
- Run the checks with `scripts/render-lint.mjs` (pages at each width and theme; `--pngs` for files too tall to send) instead of eyeballing them.
- Images sent as files are split above 8000 px tall; a requested full-page image is delivered at full height inside the review page.
- Side-by-side composites of real captures are fine; never stitch separate captures into a fake page.

Evidence: `shots/`.

## G12 Real-use verify (anything shipped)

| Surface | Passes when |
|---|---|
| Web | every changed page and state loaded in prod at 1440 and 390 (plus 360 and 430 for layout work), signed in where needed, screenshot as proof; error watch clean for the profile's watch duration (longer for strict), with its window and query returned; approved flags on, read back; requester told (message link) |
| Email | real send to the owner's test inbox, then an arrival check: the message is found in the inbox (or the platform's delivery log) and its real inbox render is captured in light and dark at desktop and 390; a missing message is checked against skip and suppression logs before anything is called broken |
| Chat post | real post to the owner's own DM |
| Native app or extension | real session on the installed build; the report names which build ran |
| Detectors, guards, config-driven features | a real or recorded case replayed against the exact live config, and it fires; empty config states count as tested states |
| Pipelines | the real code path on a sample, compared with ground truth |
| Published artifacts | read back after publishing |

- The live verifier does not grade itself. It writes `live/pages.json` (surface, url, width, tab, signed in, png, expected vs served version on a cache-bypassing request), and an independent auditor runs `scripts/live-coverage.py` against `scope.json`: every surface at every width, signed in where needed, the new build served (not a stale cache). A second independent auditor re-runs the error query for the reported window, reads every approved flag back and opens the requester message; the template checks the window covers `watchMinutes`, zero new errors, every `args.flags` name confirmed on, and a message link when the ask came from a thread. Any failure means one fix-forward round, then `live_with_defect` (`BLOCKED`). The live PNGs go into `must_open` for the orchestrator.

Evidence: `live/`, `review/live-coverage-*.json`.

## G13 Deadline and pre-ship coordination (anything that ships)

- Dated ships: a trigger at T-3h and a go/no-go at T-90 covering CI, review findings, the kill switch and the deploy slot.
- Before deploying: claim the shared environment per the profile, check for a teammate's deploy in progress and never overlap, read the infra status source, follow the hours rule and the freeze calendar (check the weekday against the owner's own statement).
- The freeze and weekday checks are mechanical: intake writes the freeze windows and deadlines to `ground-truth/freeze.json` for every track, the pre-ship step updates it and runs `scripts/date-check.py freeze ... --at <now>`, `scripts/date-check.py weekdays ask.md rules.md ground-truth/freeze.json <deliverables and posts>` and `scripts/date-check.py events ground-truth/freeze.json <deliverables, deploy notes and posts>`. Inside a freeze is a wait (`held_wait`); a weekday that does not match its date is `no_go` with a decision card, because only the owner can say which one they meant; a freeze or deadline date in the copy that disagrees with the owner's is fixed in the copy before shipping. The self-audit of every track runs `events` and `weekdays` on the deliverables and posts, and `report-check.py` runs `events` on every post text before it goes out.
- Merge = deploy: merge only when a deploy slot is ready.

Evidence: tracker entries.

## G14 Publish (all)

- The owner sees it first. Stakeholders then get the annotated version with no internal notes. Every `review/published.json` entry records `audience` (`owner` or who else saw it) and `published_at`; an entry for anyone other than the owner also records `owner_ok` (the owner's yes, word for word) and, when its url is not the owner copy's, `copy` (the owner copy's url); posts record `text`. The only share OK is the owner's yes and nothing else ("Yes", "Yes please") in `answers.json` to a card in `cards.json` (`{id, question, url, created_at}`) whose question is exactly "Share <url> with <audience>?", for THAT copy and audience ("stakeholders" and "the team" are one audience; a channel, the public or a named person needs its own card), given after the card was made and strictly after that copy's own `published_at`. An owner chat message ("<url> looks good, share it") is never the OK, because free text can hide a condition, a limit, a later "but" or another audience; it is the reason to put the card. The original ask is never the OK (it was written before the owner saw anything, #69). Only an answer whose `who` is absent or exactly "owner", with no other words in the entry (a `comment` or `note` counts as words), is the owner's; relayed or summarized words ("owner (via Sam)", "owner (Summary)") never approve, but they do take a yes back. The yes counts only while it is the newest owner word: any owner message or answer after it and before the share (an undated one when it sits below the yes in its file), other than another plain yes, means ask again. `scripts/report-check.py` fails a non-owner entry that breaks any of this, has no `published_at`, or whose text names a freeze or deadline date that disagrees with `freeze.json`. `report-check.py <run> --may-share <audience> --url <owner copy url> --ok-quote "<the yes>" --text <post or page text>` gates each share or post before it is made; it also fails when `review/index.html` changed after the owner's newest copy was read back.
- Share compliance: images PNG, WebP or GIF; fonts only from allowed sources (`scripts/publish-check.mjs compliance`, run by the package step and the self-audit).
- Format conversions: `scripts/publish-check.mjs diff --before <original> --after <converted>` on every converted image; blanked regions, lost SVGs, broken images or pixel drift fail it (#113).
- Read-back: after publishing, read the page back, run `publish-check.mjs diff --before review/index.html --after <read-back>`, record `{url, readback, diff_report, audience, published_at}` in `review/published.json`, and share only when `scripts/report-check.py <run> --require-publish` exits 0.
- Plugins and skills pass `scripts/portability_scrub.py` before every push.

Evidence: `review/`.

## G15 Comms (posts made as the owner)

- Ban-list grep (profile `comms.bans`) finds 0 hits. Typical bans: "we" or "us" for the owner's own work, emojis, filler words, apology clichés, echoing the other person's news back, who-asked attributions, ticket numbers or jargon in public threads.
- Says only what the owner said: no added dates, rules or promises. A worry is relayed as a question.
- Voice skill evidence in `skills.json`. Lists use the platform's list format. Images go up in one post.

Evidence: draft text and grep output.

## G16 Ops (third-party systems, backfills, prod writes)

- Read-only until approval. Backup and rollback ready.
- Dry run, then real run, then recount.
- One item at a time.
- Writes stay inside the approved scope. No probe calls on prod keys.
- Event and skip logs checked before anything is called broken.
- Template edits keep transactional or system status.

Evidence: run log with counts.

## G17 Spot-check (batch output)

The orchestrator samples random items itself plus known-bad cases until a fresh random sample is clean (`scripts/spot-sample.py` with `--exclude` and `--record`, so each round looks at items no earlier round saw). The templates also run an agent spot-check on batch manifests (art batches, pipeline batches, ops runs) and fix the rule behind each miss; that does not replace the orchestrator's own sample. Report the sample size and the misses fixed.

Evidence: sample list.

---

## Judge lens prompts

These are the lens definitions the templates use. Inline runs give the same text to subagents. Every lens reads `ask.md`, `constraints.json`, `prior-rejections.md` and `brief.md` every round, judges the whole page or message in context, and opens every image.

- **owner-rubric**: "You are the owner's proxy. Read the owner rubric and anti-exemplars in the profile (verbatim owner quotes) and `prior-rejections.md`. Be harsh: score 9+ only if the owner would say 'ship it' on first look. The rubric wins conflicts with other lenses."
- **cold-reader**: "You are a real member of the audience reading cold, from the screenshots or rendered output only. Answer the 5-second question; list every unclear word and anything you had to hunt for. pass only if the question is answered with zero unclear words and nothing hunted for."
- **evidence**: "Trace every number and claim to its source. Check that every screen state matches what the real system does and outputs, not hand-written stand-ins. Check the premise against `ask.md` and the decided items every round."
- **craft**: "Principal product designer. Invoke the craft and polish skills. Compare side by side with the exemplars and today's version; set beats_exemplars and beats_today with the dimension each wins on. Check the brand sheet, the signature elements of the existing UI, and the bans."
- **intent**: "UX and inclusion reviewer. Invoke the intent-evaluate and inclusion skills: every state, WCAG 2.2, dark patterns, placement and naming against the brief."
- **copy-cro**: "Conversion copywriter. Invoke the copy and CRO skills: one primary action, every line has a job, zero-context reader, word budget. Give exact replacement copy."
- **domain**: "Domain expert for this system (money, statistics, fraud, the business mechanic). Check the domain model against how it works today, with sources."
- **goal-fidelity**: "Re-read `ask.md` every round. Score how well the work serves the goal in the owner's words and the decision it informs. Flag drift toward a different, safer or smaller goal."
- **market-evidence** (ui gates and judges at sizes m and l, page copy, the outside-in plan approach): "Find market-leader examples doing the same thing; no example, no norm change." It invokes the profile's `market_research` skill when one is mapped.
- **readability** and **brand-g3**: see G5 and G3; both report hard measures the gate checks mechanically.
- **Code lenses**: correctness (including the cross-repo contract), tests and silent failures, security (new attack surface, injection, auth bypass, lockout), domain (statistics, money, fraud), design on real renders.
- **Copy judges**: domain expert, the recipient persona reading cold, the owner-rubric lens. Each also scores `excitement` and `far_better` against today's version.
- **Comms lens**: ban-list grep plus "says only what the owner said".
- **Skeptic** (optional, unproven for taste): "Try hard to refute each finding by checking the actual artifact or code; real=true only if it truly happens."

## Schemas

```js
const SEV = { type: 'string', enum: ['critical', 'high', 'medium', 'low'] }
// FINDING        { id, severity: SEV, where, surface?, evidence, problem, fix }
// GATE           { lens, score, pass, beats_exemplars?, beats_today?, wins_on?, excitement?, far_better?,
//                  prior_checks: [{ id, fixed, evidence }], findings: [FINDING], skills_invoked: [SKILL_EVIDENCE], summary }
// SKILL_EVIDENCE { skill, changed, proof }
// VERDICT        { id, real, reason }
// FIXREPORT      { fixed: [{ id, how, proof }], disputed: [{ id, evidence }], needs_owner: [{ id, why, options }], rendered, skills_invoked, summary }
// COLD           { reader, pass, answer, unclear_words: [], hunted_for: [] }
// LEDGER_ROW     { ...FINDING, lens, round, status: 'open|pending|fixed|refuted|deferred', verified_by, note }
// CONSTRAINT     { id, quote, source, kind: 'format|reference|stop|keep|forbid', status: 'met|changed_with_ok|open' }
// SCOPE_ITEM     { id, item, source_quote, surface, status: 'built|verified|cut_with_ok|open' }
// FACT           { id, claim, value, source, card?, quote?, evidence?, query?, set_by: 'owner|stakeholder|measured|existing_page', protected }
//                 after intake: card + quote (the owner's yes to a date card) for owner dates; evidence + query for measured rows
// DECISION_CARD  { id, question, created_at, url?, items?, what_happens, pick, alternative, numbers, metric, source, default, deadline }
// OUTCOME        { verdict, sentiment_quote, iterations, cost_usd, caught_by_gates: [], caught_only_by_owner: [] }
```

## Owner rubric format

The rubric lives in the profile (or a file it points to), never in the plugin. Each item is a short label plus the owner's verbatim quote. Rebuild and extend it after every run from the owner's own reactions (S10). The owner-rubric lens quotes the items it applies in each finding.
