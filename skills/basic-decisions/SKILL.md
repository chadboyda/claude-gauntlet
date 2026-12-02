---
name: basic-decisions
description: 'Gauntlet built-in basic for the "decisions" role. Turns open questions into a short decision pack: each decision with options, a recommendation and a default. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic decisions

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `decisions` role. Run `/gauntlet setup` to map or install a fuller skill.

1. List each open decision as a question with 2-3 options.
2. For each option give the trade-off in one line and the evidence.
3. Recommend one and name the default that applies if nobody answers.
4. Write the pack to one file (at most 3 decisions; the rest wait).

Return to the caller (as the gauntlet's `skills_invoked` entry for role `decisions`): artifact: absolute path (or URL) of the decision pack; changed: the decisions it holds. Name the concrete work: what, where, how many.
