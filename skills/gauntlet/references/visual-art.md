# Track: art (illustration, badges, hero art, share images, brand visuals)

Template: `workflows/design-gauntlet.js` with `track: "art"`. The run pauses at `AWAITING_PICK` after the sheet; re-invoke with `pick` to narrow and finish. Critic scores are advisory; the owner picks.

Divergence decided every art direction the owner locked: a sheet of many distinct options for one slot beat rounds of refinement on a single take.

## S1 Ground truth

- Brand audit: tokens, live hero art, emails, guidelines, campaign creative, collected into a brand sheet. Campaign work starts from the real campaign assets.
- Inspiration research: world-class references and current trends; name the specific visual moves to borrow.
- Facts: the current year and the brand's own vocabulary (profile `brand.vocabulary`).

## S2 Bar

- The everyday brand, not a one-off event theme, unless the work is for a campaign.
- Core bans plus profile bans; the anti-exemplar gallery.
- "Would a top brand designer post this?"

## S3 Sheet

- Invoke the `diverge` skill to make 12 distinct directions on the **same** card or slot (profile may change the count with `--variants`).
- One numbered sheet plus phone-size thumbnails. Aim for 2-7 minutes per round.
- A small test before the sheet also works (a "scenes check" of 3-4 thumbnails).
- Recommend a top 3, judged on: fit to the brand sheet, distance from the anti-exemplars, postage-stamp legibility, realism, and fit to the owner's last-picked words.

## S4 Pick

The owner picks (or combines). Record the pick and the exact words used.

## S5 Narrow

- 12 → 3 → 2 → 1 with focused passes (whitespace via the `polish` skill, tiers, sizes), each with a before/after.
- Exact text, numbers and logos set in code on top of the generated plate.
- Only the profile's image models (`art.models`); never a banned model (`art.banned_models`); never CSS-only or vector-only hero art. Photo-real people use the profile's people model.

## QA at full size

- Anatomy (hands, faces, merged objects) and garbled text or logos.
- Realism: regenerate anything fake-looking in 3-4 variants.
- Dates and vocabulary.
- Postage-stamp test: legible as a thumbnail; on-image text small and enforced in code.
- Every delivery size, in light and dark; art full-bleed and opaque in its slot; one focal mark.

## Batches

1. A sample that includes known-bad cases.
2. Fix the rules.
3. Rolling batches (about 50) with spot checks (G17).
4. Report cost per unit and total, using provider-reported costs.

## Pitfalls to guard against

- Generic vector tropes (sunbursts, laurels, gradients, big numerals) read as templated output.
- Invented brand motifs; clip-art; competing focal marks.
- Mixing old and new styles on one surface.
- Stacking motifs instead of one strong idea.
