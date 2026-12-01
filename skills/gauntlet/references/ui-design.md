# Track: ui (UI design)

Use for screens, pages, flows, components, admin UIs, redesigns, section redos and mockups. Template: `workflows/design-gauntlet.js` with `track: "ui"`. Default stop point: `preview`. When the owner asks for it built, the approved mock becomes the G9 reference and `build-gauntlet.js` takes over.

## What made UI great vs needing a lot of feedback

| Factor | Great | Needed a lot of feedback |
|---|---|---|
| Context | real pages, components and data; the existing design system | a fake gray page; an invented module; a long phone-only mock; local data with broken avatars |
| Bar | named exemplars, our own best screens, the brand | a generic "award-worthy" bar |
| Existing visual language | kept; approved references copied exactly | lost: shapes, lockups, tab placement, styles |
| Framing | intent first (placement, naming, 5-second question); the owner's verbatim constraints; one concrete note applied by removing elements | an ad scaled to a page; polish before purpose |
| Options | 3 directions for big asks; a recommended pick and combining options; 1-2 for a scoped note | one take, then many correction rounds |
| Copy density | one answer first; word budgets; every line has a job | walls of text, jargon, internal notes, fear copy, unrequested hedging |
| Polish | measured (grid audit, widths, aspect ratios) | eyeballed (stretched or squeezed images) |
| Consistency | one aesthetic across the surface; sibling states designed together | old and new styles mixed; identical heroes everywhere |
| Presentation | annotated 1440 then 390 in flow order; zoomable review page; decision pack | `.md` files, folders, process talk in callouts |

## S1 Ground truth

- Capture the target screen and every sibling state at 1440, then 390, light and dark if themed. Save visible text.
- List the current UI's signature elements (shapes, lockups, colors, type, tab placement) and keep them unless asked to change them.
- Code map: every entry point that renders it, components and tokens to reuse.
- Domain mechanic and "already exists or already fixed" (grep merged work, check live behavior).
- Surface inventory into `scope.json`: pages, emails and flows, admin, PR images, posts, sibling states.
- Brand sheet from live assets; 3-6 named exemplars (our own best first); the anti-exemplars from the profile.

## S2 Frame (intent)

Invoke the `intent` skill (journey and articulate modes if available). `brief.md` holds: the job and the 5-second question; every state (empty, error, loading, edge, signed out, phone); success metric; word budget; touch-list; protected content; constraints; premise answers; domain model with sources. Any change to a UX norm needs market-leader evidence.

## S3 Diverge

- Size s: 1-2 options on existing components, in the page's own style.
- Size m/l: 3 directions, each with its own brief (for example: least-footprint intent-first, strongest exemplar pattern adapted, first principles).
- Build every option in the real page DOM or on real components with real data. Measure the height each change adds.
- Skill chain per option (a convention, not a tested order): `intent` → `craft` → `copy` + `voice` → art only if a slot needs it (visual-art rules) → `polish`.
- Render 1440 then 390, light and dark, every state in the brief.

## S4 Judge

Lenses: owner-rubric, craft, intent + inclusion, copy-cro, cold reader from the real audience (screenshots only), evidence (every number traced; every screen matches real behavior and real output), market evidence for norm changes; domain for size l. Calibrate the taste lenses (gates.md G4). Tally, pick, list grafts. Within 0.5 on taste → decision card with a default.

## S5 Converge

- Build the winner plus grafts and its must-fix list. Cover every sibling state with real data.
- Invoke `measure`: grid and type audit on the profile's spacing scale; drive off-scale values to 0 and record before/after.
- Widths 360, 390, 430, plus 500-1280 for layout work. Image aspect ratios measured against the source.
- When a named designer owns the design, build it as drawn.

## S6-S7 Gate and verify

Gate bar: every lens >= 8.0, owner >= 8.5, `beats_exemplars` and `beats_today` true, cold reader passes, zero critical/high open. Verify: G6, G8 (surfaces), G10 (touch-scope, nothing lost, heading counts), G11 (render lint, viewer-only callouts, every PNG opened).

## Section redos

When asked to redo one section: back up the page, change only that section, diff headings and item counts against the backup, keep every protected fact (owner-set dates stay even if an auditor cannot source them).

## Pitfalls to guard against

- Showing mocks before the judge and refine steps finished.
- An auditor's flag resolved by deleting the owner's content.
- Self-judged "award level" with no owner rubric.
- A fix to one complaint that also moves things not named ("align the icons" means the icons only).
- DRY read as "move users to a new shared page": DRY means reuse code and components behind the scenes.
- A click that opens something other than the thing clicked (same name, scope, state and count).
