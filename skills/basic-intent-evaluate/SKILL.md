---
name: basic-intent-evaluate
description: 'Gauntlet built-in basic for the "intent_evaluate" role. Checks a draft, screen or flow against its intent brief and lists every state or goal it misses. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic intent evaluate

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `intent_evaluate` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Read the intent brief and the work.
2. For each goal, state and touch-list item, mark met, missed or partial, with the exact place in the work.
3. Check the 5-second question with a cold read: what does a first-time reader take away?
4. Return the misses as findings, worst first.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `intent_evaluate`): proof: the states and goals checked and how many were missed; changed: what the check led to. Name the concrete work: what, where, how many.
