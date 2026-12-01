# Track: data (dashboards, metrics pages, data views)

Template: `workflows/design-gauntlet.js` with `track: "data"`. Default stop point: `preview`, then the build track ships it.

## S1 Ground truth

- Jobs to be done from the real questions the team asks in its threads.
- Live production data shapes from every source system (never sample or invented data).
- Components from dashboards the owner already likes; best-in-class exemplars.
- A domain expert's view of the mechanic (for example price-change windows, fair baselines).

## S2 Frame

- The 5-second question.
- First screen: 120 words or fewer.
- One chart per section, takeaway as its title (invoke the `dataviz` skill).
- No "run again" or "skip" verdicts without a fair baseline.
- Plain proof beside every number: compared to what, source, dates, n.

## S3 Diverge

Three directions on real data shapes, in light and dark.

## S4 Judge

Lenses: the target user reading cold, craft, a domain expert, data honesty (evidence), owner-rubric.

## S7 Verify

- Re-run every number on production independently.
- Numbers agree across pages; denominators match the question.
- Layout sweep: every page × light/dark × 1440/1024/768/390.
- After deploy: check production signed in, on every tab (G12).

## Charts

- Takeaway as the title, plain numbers, sliders for what-if math.
- Never an indexed "100 = first value" chart as the hero.
- Metrics posted to a team channel go through the profile's chart skill: takeaway title, caveats on the image, 2-4 lines of text.

## Pitfalls to guard against

- A lint score passing domain errors and information overload.
- Numbers that contradict across pages.
- Walls of text above the fold.
- "Live" reported without loading every tab signed in, or while a cache serves the old version.
