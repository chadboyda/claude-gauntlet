---
name: basic-humanize
description: 'Gauntlet built-in basic for the "humanize" role. Removes AI writing tells from text so it reads as written by a person. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic humanize

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `humanize` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Find the tells: em dashes used as pauses, "not X but Y" turns, triads, inflated words (delve, seamless, robust, elevate), filler openers and closers, hedges, overuse of colons and bold.
2. Rewrite each one plainly. Keep meaning, facts and voice.
3. List the tells removed and how many.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `humanize`): proof: the tells found and removed (with counts); changed: the lines changed. Name the concrete work: what, where, how many.
