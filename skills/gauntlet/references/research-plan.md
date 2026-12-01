# Track: plan (research, plans, strategy, analysis)

Template: `workflows/research-gauntlet.js`. Default stop point: `preview`. The deliverable is a layered review page or published page, never a long `.md`.

## S0 Anchor

- Anchor on the goal in the owner's words. Name the decision this work informs.
- Map sources across the whole business, not one channel or one team's systems.
- Check whether the problem already exists in another form or was already fixed.

## S1 Sources

- Measure from the source of truth before publishing any number.
- List every system before making any coverage claim.
- Pull the decisions ledger, earlier plans and the culture the owner works in; historical outliers count as evidence.

## S2 Decision bar

- Set the bar before running anything: what result would change the decision, on what metric, with what n.
- Fair tests: only the subset that has the data, several mappings, and a control (for example a permutation test).

## S3 Explore

Three approaches (size m/l). Each produces numbers with proof and a challenge pass:
- Is each cause a mechanism or just a label?
- Re-run the numbers independently.
- Check the premise against the decisions ledger and the culture. Generic caution fails here.

## S4 Judge

Lenses: goal fidelity (against `ask.md`, every round), evidence, domain, owner-rubric, cold readers. No blind rounds: rounds that cannot see the ask drift while their scores rise.

## Writing

Write in layers:
1. A two-minute brief at the top: the answer, the decision, the recommendation.
2. Intent cards per section: what it is, why it matters, the number with its proof.
3. Appendices, each with a TL;DR.

Also include:
- a "how it works" loop diagram and a "how it fits the current system" visual;
- a decisions ledger;
- plain proof beside every number;
- phases with `done_when` (no agent-estimated dates; owner-set dates stay);
- no named-person gates: alerts go to the team channel and roles are admin settings;
- a plain one-line explanation for any new page type or term and how it relates to existing ones.

Living plans and status pages are rebuilt, never appended.

## Gate

- Goal fidelity >= 9 against `ask.md`.
- G5 hard measures, then three cold readers from the real audience (profile `audiences` or the readers passed in args).
- G6: negative claims list the sources tried and pass a fair test; forecasts are net of churn, use gross profit and subtract discount cost; correlation is never cause.

## Pitfalls to guard against

- Analysis reaching the owner before its critique finished.
- Blind multi-round panels that drift from the real value toward a safer, smaller goal.
- An "X doesn't help" conclusion from an unfair test.
- Engineering-only sources for a whole-business question.
- Pitching a problem that was already fixed.
- Keeping humans in the loop when the ask was to remove them, or adding named-person approval gates.
- Over-cutting: a hard length cap that removes the most valuable section. Use word budgets plus a protected-content inventory instead.
