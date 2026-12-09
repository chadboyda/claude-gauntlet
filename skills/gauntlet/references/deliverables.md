# Deliverables and presentation

What the owner sees decides whether the work lands. The surfaces, review page order and callout rules below are universal; the destinations come from the profile (`delivery`).

## Delivery surfaces (profile `delivery`)

| Purpose | Default surface |
|---|---|
| Owner review of visuals (needs zoom) | a self-contained local HTML review page opened in the browser, images as relative files beside it; give the absolute path too |
| Proposals, reports, plans meant to be read or shared | a published, private-by-default page (artifact) or the profile's document tool |
| Team sharing | the team doc surface in the profile (with images embedded and callouts burned in) |
| Decisions | a decision pack via the profile's `decisions` skill, answered in place |

Never a `.md` path or a folder as the thing to review. Keep `.md` only as working sources.

## Review page (`<run>/review/index.html`)

Order:
1. One-line recommendation and the current state (`PASS`, `PASS_WITH_RESIDUALS`, `BLOCKED`).
2. Before and after of the real page, 1440 then 390, numbered callouts in flow order. Add one full-page image without callouts when asked.
3. Every state (empty, error, loading, edge, signed out, phone; light and dark).
4. Judge scores by round and a findings table: finding, severity, status, verified by.
5. Skills invoked, phase by phase, with proof.
6. Coverage table, for builds and redesigns.
7. At most 3 open decisions, as decision cards.

Self-contained: relative images, tokens with light and dark, no markdown report, readable on a phone.

## Annotated screenshots (the SHOOT recipe)

- Capture full page at 1440, 768 and 390; per-section crops at 1440 and 390; light and dark; key interactive states. Save the page's visible text beside the images.
- Annotate with numbered callouts burned into the image, plus a title, a caption and a legend, in flow order.
- Callouts describe only what the viewer sees and what happens next. No version history, "unchanged", process notes, ticket or code names.
- Real viewport captures only. Side-by-side before/after composites of real captures are fine; stitched fake pages and stand-in bands are not.
- Looks like prod: real data, no broken images, no localhost, no dev tools, redaction per the profile's audience rules.
- Open every PNG before sending. Split anything taller than 8000 px when sending images as files.
- Screenshots go under the profile's `paths.screenshots_root/<topic>/` (and are copied into the run folder for the review page). Report absolute paths.
- "Tab not active" is never a blocker: bring the window forward and capture.

## Before/after

- Always against today's real version, captured in S1, same widths and themes.
- Measured changes beside the images: words before/after, added height, off-scale spacing before/after.
- For copy: today's email or page rendered next to the new one, with judge scores for both.

## Decision cards

Each card: the question, what happens if yes, my pick, the alternative, real numbers, the metric that matches the question, the source (owner or a stakeholder, never an agent's unagreed plan), a default, and a deadline.
- Build them inline as a decision pack so the owner answers in place.
- At most 3 per delivery; everything else the run decides itself, using the ledger and standing permissions.
- Settle before asking: an item a standing source answers (rules, answers, ledger, the owner's quoted words, the targeted tickets, the profile, CLAUDE.md files, memory) is settled with the quoted line, never carded. Where a stop is being decided (the build spec, the design frame), an item with a clear, reversible pick (behind a switch or off by default, no money, no customer promise, no privacy loss) is taken and listed on the review page under "Picks taken for you (not blocking)". Only an irreversible, money, price, customer-message or privacy and security call that no source settles blocks.
- Questions to stakeholders go out together with the visuals and recommendations, images in reading order.

## Previews and timing

- Interim analysis or mocks never reach the owner or stakeholders before their gate passes.
- Milestone previews, labeled PREVIEW, show only gated pieces and say what is still being checked: S4 winner picked, S6 PASS, S9 live.
- When the run finishes, deliver within the profile's window; a finished run must not sit unannounced.
- The owner sees everything first; stakeholders after the owner's OK.

## Real-medium preview

- Email: in an inbox (real test send).
- Chat post: as a real DM to the owner.
- Published pages: read back after publishing, then `scripts/publish-check.mjs diff` against the local page and `scripts/report-check.py --require-publish` before the link is shared (G14).
- Native apps: on the installed build.
- A phone-friendly page when the owner says they are on their phone.

## Living status and plan pages

Rebuilt, never appended. Current numbers, the goal scoreboard and decisions on top; history folded; one final answer, no "update" callouts.

## Writing in every deliverable

- The profile's voice skill with real samples on all prose, then the humanize skill.
- Headed bullets of about 15 words; plain words; proof next to each number; ask last, in bold, as a yes/no.
- First person singular in posts made as the owner.
- No internal notes, bylines, status lines or source footers.
- Absolute paths, the owner's time zone, plain names for work instead of bare ticket numbers, and the cost.

## For builds

- The PR body carries the final annotated shots, unless the work ships dark or staff-only (then no images).
- The requester gets an annotated before/after in their thread once live.

## Feedback rounds after the result

1. Batch every note into one complete pass. Never relay notes as micro-edits.
2. Restate each note.
3. Change only the criticized aspect.
4. Re-shoot every image a copy change affects.
5. Re-run the gates on what changed.
6. Show a diff of what changed for each note.
