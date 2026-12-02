---
name: basic-copy-edit
description: 'Gauntlet built-in basic for the "copy_edit" role. Line edit: grammar, consistency, clarity and tone, without changing meaning or owner-set facts. Used by the gauntlet when no other skill is mapped to this role.'
user-invocable: false
---

# Basic copy edit

A short, dependency-free stand-in that the gauntlet runs when the profile maps no skill to the `copy_edit` role. Run `/gauntlet setup` to map or install a fuller skill.

1. Fix grammar, spelling, punctuation and consistency (terms, capitalization, numbers, dates).
2. Tighten wordy sentences; keep the meaning and every owner-set fact.
3. Write the edited copy to a file and list each change.

Return to the caller (as the gauntlet's `skills_invoked` entry for role `copy_edit`): artifact: absolute path of the edited copy; changed: the edits made. Name the concrete work: what, where, how many.
