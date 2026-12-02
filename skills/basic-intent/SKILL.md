---
name: basic-intent
description: 'Gauntlet built-in basic for the "intent" role. Writes a short intent brief before any design, copy or build work: who it is for, the one job, what success looks like. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic intent

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `intent` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Read the verbatim ask and any constraints. Name the reader, the moment they arrive, and the one decision or action the work must produce.
2. Write the 5-second question: what must a first-time reader understand in five seconds?
3. List the states the work must handle (empty, loading, error, success, edge cases) and the word budget per surface.
4. List the touch-list: every surface, file or page the work changes, and what must stay as it is.
5. Write it to `intent.md` (or the path the caller names) in under 300 words.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `intent`): artifact: absolute path of the brief; changed: what the brief fixed (reader, job, states, word budget). Name the concrete work: what, where, how many.
