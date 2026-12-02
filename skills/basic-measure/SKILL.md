---
name: basic-measure
description: 'Gauntlet built-in basic for the "measure" role. Grid and type measurement: counts spacing and font sizes that are off the scale and brings them onto it. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic measure

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `measure` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Pick the scale: the product's own tokens if any, else a 4/8px spacing scale and the existing type scale.
2. Measure every margin, padding, gap and font size in the changed area (computed styles from the real page).
3. Count values off the scale (count_before), fix them, measure again (count_after).

Return to the caller (as the gauntlet's `skills_invoked` entry for role `measure`): count_before and count_after (off-scale values); proof: what was measured. Name the concrete work: what, where, how many.
