---
name: basic-polish
description: 'Gauntlet built-in basic for the "polish" role. Interaction and detail polish: states, transitions, alignment, empty and error details that make an interface feel finished. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic polish

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `polish` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Check every interactive element for hover, focus, active, disabled and loading states.
2. Check optical alignment, icon sizing, text truncation, number formatting, and empty and error states.
3. Check transitions: short (150-250ms), purposeful, and off under reduced motion.
4. Fix what is in scope; list what is not.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `polish`): proof: the details fixed and where; changed: what was fixed. Name the concrete work: what, where, how many.
