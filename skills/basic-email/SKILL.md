---
name: basic-email
description: 'Gauntlet built-in basic for the "email" role. Email copy: subject, preview text, body and call to action that read well in the inbox and on a phone. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic email

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `email` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Subject under 50 characters, specific; preview text that adds to it.
2. One idea per email, the call to action above the fold on a phone, plain-text friendly.
3. Check light and dark rendering when the email is HTML.
4. Write subject, preview and body to a file.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `email`): artifact: absolute path of the email copy; changed: what changed. Name the concrete work: what, where, how many.
