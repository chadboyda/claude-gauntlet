# Design step

For anything a person sees. The step prompt names the two skills: **intent** (UX reasoning: who, what, structure, words) and **craft** (visual design: type, layout, color, polish). With the public plugins these are `intent:*` and `impeccable <command> <target>`.

Each step below is a Skill tool call with args. Naming a skill in a prompt is not running it, and a bare call with no command loads only a menu. List the skills you ran (with their commands) in `skills`.

1. **Context (intent, once per repo).** Reuse the repo's `PRODUCT.md`, `DESIGN.md` or intent context doc. If there is none, run intent in context mode and write `<run>/design-context.md`: users by task, product context, hard constraints, ethical stance, success. Add "commit PRODUCT.md for <repo>" to `held`. Never commit it unasked.
2. **Setup (craft).** Run the craft skill's own setup on the target. For impeccable: `<skill dir>/scripts/impeccable context --target <file>` (it prints PRODUCT.md, DESIGN.md and the mode; staff tools, admin and dashboards are Operate). Read its craft floor right before any UI edit.
3. **Structure (intent).** When grouping, labels or order are unclear, run `intent:organize` (groups with one job, labels by meaning). For a new screen, `intent:wireframe` (named zones, the 5-second squint test).
4. **Shape (craft).** `shape <target>` before any code: 3-5 lines with the main user action, one scene sentence, the color strategy, 2-3 named real anchors, and scope. The ask's words pick the steer command: hierarchy, formatting or alignment add `layout` and `typeset`; a wall of text adds `distill`; labels and errors add `clarify`; bland adds `bolder`.
5. **Build.** Hierarchy from size, weight, space and position, so the squint test passes. One icon set from the project, never text glyphs. Every state: empty, loading, error, long text, 0 and very large numbers. One visual-design skill owns the task: do not stack others on the same edit.
6. **Look.** Phone 390 and desktop 1440 in one batch, light and dark when the surface has both. Read the PNGs, fix everything in one batch, at most one more round.
7. **Judge, then finish.** `critique <target>` (its design review first, then its detector; keep the score), `audit <target>` (accessibility, responsive, theming), then `polish <target>` last. A clean detector scan is evidence, not quality.
