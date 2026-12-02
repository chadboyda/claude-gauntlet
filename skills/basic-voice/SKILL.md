---
name: basic-voice
description: 'Gauntlet built-in basic for the "voice" role. Matches copy to the owner''s or brand''s voice using real samples of their writing. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic voice

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `voice` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Find 1-3 real samples of the voice: existing copy in the project (pages, emails, README), or text the owner wrote. Never invent samples.
2. Note the voice: sentence length, formality, person (I/we/you), words used and avoided, punctuation habits.
3. Rewrite the draft to match, keeping every fact.
4. Use voice_key "basic" unless the caller names another.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `voice`): voice_key; samples: [{source, register}] (where each real sample came from); changed: what changed to match. Name the concrete work: what, where, how many.
