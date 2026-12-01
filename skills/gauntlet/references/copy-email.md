# Track: copy (email, pages, announcements) and comms (posts made as the owner)

Template: `workflows/copy-gauntlet.js` with `track: "copy"` or `track: "comms"`. Default stop point: `preview`. The owner sees it first, then stakeholders.

## S1 Research triad (parallel)

- **Culture check**: how this audience is addressed in the team's own threads and live messages, and which terms are banned for them (profile `brand.culture_terms`).
- **Voice from real samples**: invoke the `voice` skill with the profile's voice key or profile and up to the profile's sample count of real samples in the right register (`voice.samples`). A voice run that read no samples does not count.
- **Template and data**: clone the existing template (never invent a layout); get the recipient's real data; capture today's version for the before/after.

## S2 Frame

Invoke `intent`: what should the reader feel and do? One primary action. Word budget. Constraints (for example "plain emoji text", "keep the gif") go in `constraints.json` and bind every pass.

## S3 Draft

Three angle drafts (size m/l), one for size s. Observed approved chains, conventions rather than tested orders:
- email: `voice` research first → `copy` → `email` → `craft` → `humanize`
- page: `cro` → `voice` → `copy_edit` → `humanize`

## S4 Judge

- Per draft: a domain expert, the recipient persona reading cold, the owner-rubric lens. Each scores 0-10 plus `excitement` and `far_better` versus today's version.
- Rank by average; synthesize the winner with the best lines grafted from the others.

## S6 Gate

- Bar (G4 copy): every judge >= 9, excitement >= 8, `far_better` true for every judge.
- If excitement stalls, the reframe adds the recipient's real numbers before another round. If it still stalls, stop and report the best version with its scores.

## S7 Render and verify

- Render in light and dark, at desktop and 390. Annotated before/after against today's version.
- Real test send to the owner's test inbox (profile `owner.test_inbox`) through the method the profile names.
- `scripts/text-audit.py lint --profile <profile> --audience <reader>` on the final copy (add `--comms` for posts made as the owner); G6 on every claim and number.
- Coverage (G8): the research step writes every surface into `scope.json` (each email in the flow and its siblings, page variants, previews, posts); the verify loop's coverage lens fails on any surface left open.
- Reference parity (G9 for copy): `scripts/parity-check.py elements <reference> <final>` against the approved reference (`approvedMock`), or the cloned template for emails; dropped elements or style declarations fail. Every `reference` constraint needs its own passing parity report.
- Brand (G3) on rendered emails and pages: the brand-g3 lens runs `brand-check.py` (beige, cream and warm-paper bans, off-palette colors, signature elements) and the anti-exemplar side-by-side.
- More than one page: `parity-check.py heroes` fails on the same hero across pages (#76).
- Posts that report metrics go out as a chart through the `chart_post` role (the profile maps it): takeaway title, caveats on the image, 2-4 lines of text (R6.7).

## Email platform safety (also G16)

- Read-only until approval. Back up before any change. Prefer cloning into a draft over editing a live flow.
- Send tests through the platform's own send-test path when it is more reliable.
- API edits only after a backup, with rollback ready, one email at a time.
- When a test does not arrive, check the profile's skip and suppression logs before calling the flow broken. Test with established addresses.
- Template edits can drop transactional status: check it after every edit.

## Pages

- Write for a reader with zero context. Say what each section is first. Define every term.
- Every line has a named job (orient, prove, de-risk, answer an objection, drive the click, SEO depth) or it is cut.
- A page built from an ad answers search intent from first principles; never scale the ad up.
- On comparison pages, the hero is the ad: confident and pro-saving. Never assume the reader uses the competitor.
- Check competitor facts live, including add-on toggles, and record the source.
- Each page gets its own theme; keep parity with the approved template across every element.

## Announcements

- Say what changed and why, for a new reader. A headline, the hook first, no "before vs now" opening, no invented hype, evergreen answers, only what changed.
- Annotated shots. First person singular when posted as the owner. No internal design talk.

## Comms (posts, DMs, replies, team docs made as the owner)

- Run the `voice` skill on every post, including one-liners.
- Profile `comms` rules bind: typically first person singular for the owner's own work, no emojis, no filler words, no apology clichés, no echoing their news back, 1-2 plain lines, no ticket numbers or review jargon in public threads, never say who asked.
- Say only what the owner said. Add no dates, rules or promises. Relay a worry as a question. Replies commit ("I'll …") instead of asking.
- Lists use the platform's list format; images go up together in one post through the profile's posting tool; metrics go out as a chart via the profile's chart skill (takeaway as the title, caveats on the image, 2-4 lines of text).
- Team docs: annotations burned into the images, no internal notes, questions posted together with the doc.
- Preview as a real DM to the owner. Gate: G15.

## Pitfalls to guard against

- Copy skills claimed but not run; the wrong voice source.
- Polish overriding an explicit format instruction.
- Interpreting an approved reference instead of copying it.
- Fear copy, unrequested legal or ethics hedging, policing proven copy.
- Changing copy a teammate wrote, or turning an agent's copy observation into a task.
- Internal job times or internal numbers in customer copy.
