---
name: basic-inclusion
description: Gauntlet built-in basic for the "inclusion" role. Accessibility and inclusion pass: contrast, keyboard, screen reader, plain language, and who might be left out. Used by the gauntlet when no other skill is mapped to this role.
user-invocable: false
---

# Basic inclusion

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `inclusion` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Check text contrast (WCAG 2.2 AA: 4.5:1 body, 3:1 large text and UI parts), focus order and visible focus, labels and alt text, target sizes (24px minimum), motion and reduced-motion.
2. Check language: reading level, jargon, idioms that do not translate, assumptions about the reader (gender, culture, ability, money, device).
3. List each failure with where it is and the fix.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `inclusion`): proof: the WCAG checks run and the failures found; changed: the fixes made. Name the concrete work: what, where, how many.
