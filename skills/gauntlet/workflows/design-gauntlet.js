export const meta = {
  name: 'design-gauntlet',
  description: 'Gauntlet for UI, dashboards and visual art: real-context ground truth, domain gate, intent brief, divergent directions, calibrated judge panel, bounded fix and re-gate loop with brand, readability and exemplar checks, verified review package',
  whenToUse: 'A /gauntlet run on the ui, data or art track. Copy into the run folder, then run with scriptPath and args.',
  phases: [
    { title: 'Intake', detail: 'history pass, premise check, constraints, scope, protected facts, deadline triggers' },
    { title: 'Ground truth', detail: 'real screens and backup, code map, domain mechanic, surfaces, brand sheet, exemplars' },
    { title: 'Frame', detail: 'intent brief, then the domain-model gate before any mock' },
    { title: 'Diverge', detail: 'directions built in real context (or a 12-up sheet for art, after the cost is stated)' },
    { title: 'Judge', detail: 'calibration on the profile set, panel scores, tally, grafts' },
    { title: 'Converge', detail: 'winner plus grafts, sibling states, measured polish' },
    { title: 'Gate', detail: 'read-only lenses re-check and raise findings; hard checks are findings' },
    { title: 'Fix', detail: 'one fixer per surface; reframe on a plateau' },
    { title: 'Verify', detail: 'coverage, nothing lost, render lint, layout sweep, evidence, spot-check' },
    { title: 'Package', detail: 'annotated shots, review page, decision cards, follow-through' },
    { title: 'Audit', detail: 'self-audit and skill proof before anything reaches the owner' },
  ],
}

// Track args (besides the shared ones in the core block):
//   track: 'ui' | 'data' | 'art'           default 'ui'
//   directions: [{ key, brief }]           override the default directions (ui, data)
//   variants: number                       options to make (default 3; 12 for art; 1-2 at size s)
//   pick: string                           the owner's pick: art sheet numbers, or a direction key when the panel was advisory
//   approvedMock: path                     a design the owner already approved (diffed in verify)
//   batchManifest: path                    every input item of a generated batch (cards, banners, pages) with its ok/status:
//                                          spot-checked (G17) and held to the yield target (args.yieldTarget, default 80%)
//   (core args used here: antiExemplars for the G3 side-by-side, bannedModels for image provenance, feedback for a feedback round)
const DEFAULT_TRACK = 'ui'
const DEFAULT_STOP = 'preview'
const DEFAULT_CAP = 3
const GATE_KIND = 'design'
// stages where an owner answer is applied (the stage of the card it answers); any other stage applies at intake.
// frame: answers to the domain-model cards apply just before the brief, so intake and ground truth replay from cache
// (2026-12-02: two default answers at intake re-ran intake, five ground-truth agents and the domain gate)
const ANSWER_STAGES = ['intake', 'frame', 'stop', 'feedback']
// stop: answers to the blocking-residual and approval cards apply just before the main gate; feedback: answers to
// feedback-round cards apply at the start of the next feedback round. Everything before replays from cache.

// ---- gauntlet core v2 BEGIN (identical in every template; scripts/check-workflows.mjs enforces it) ----
// Needs, declared above this block: DEFAULT_TRACK, DEFAULT_STOP, DEFAULT_CAP, GATE_KIND ('design' | 'code'),
// ANSWER_STAGES (the stages this template applies owner answers at; 'intake' always included).
// Shared args: goal (verbatim ask, required), runDir (absolute run folder, required), profile, track, size (s|m|l),
// risk (normal|strict), stopAt (mock|preview|merge|live), noShip, targets[], exemplars[], skills {role: skill},
// toolsDir (plugin scripts dir), reading (owner-confirmed reading), maxRounds (<= 4), calibrate (default true),
// audience (who reads the output; scopes culture terms in lint), answers [{card, answer, at, stage}] (owner answers to
// earlier decision cards; stage is the card's stage, so each answer reaches only the steps from that stage on and a
// resume replays every step before it from cache; no stage, or one this template does not know, applies at intake), budgetUsd (spend cap for paid steps), costOk (true or [step labels]: the owner OK'd the stated
// cost; kept out of every prompt so resume keeps the cache), voice {key, samples_max, must_run[]},
// calibration {accepted:[{label, path}], rejected:[{label, path}]}, concurrency {headless_browsers, workflows,
// test_suites_per_repo, test_suites_total}, channels [thread or artifact links to watch], firstScreenWords (G5 first-screen cap),
// antiExemplars [{label, path}] (real captures for the G3 side-by-side), bannedModels [model names] (profile art.banned_models),
// deliverWithinMinutes (profile delivery.deliver_within_minutes), yieldTarget (reject-only gates and batches, default 0.8),
// feedback [{note, aspect?}] (verbatim owner notes on the delivered result: runs the feedback round instead of a fresh run),
// postMetrics (true when metrics will be posted to chat; also detected from the intake surfaces: requires the chart_post role),
// phoneScreensMax (profile readability.phone_screens_max: the most phone screens a brief may budget without the owner's OK).
// quiet (true for a smoke or test run, GAUNTLET_NO_OPEN or a headless session: milestone previews are neither sent nor opened).
const A = (args && typeof args === 'object') ? args : {}
const GOAL = A.goal || A.ask || ''
if (!GOAL) throw new Error('gauntlet: args.goal is required (the verbatim ask)')
if (!A.runDir) throw new Error('gauntlet: args.runDir is required (absolute run folder, never /tmp)')
const RUN = A.runDir
const PROFILE = A.profile || '~/.config/gauntlet/profile.md'
const TRACK = A.track || DEFAULT_TRACK
const SIZE = ['s', 'm', 'l'].includes(A.size) ? A.size : 'm'
const RISK = A.risk === 'strict' ? 'strict' : 'normal'
const STOP_AT = A.stopAt || DEFAULT_STOP
const NO_SHIP = A.noShip === true
// quiet: a smoke or test run, GAUNTLET_NO_OPEN, or a headless session. Previews are written to files only (never opened or sent)
const QUIET = A.quiet === true
const TARGETS = Array.isArray(A.targets) ? A.targets : (A.targets ? [String(A.targets)] : [])
const EXEMPLARS = Array.isArray(A.exemplars) ? A.exemplars : []
const SKILLS = (A.skills && typeof A.skills === 'object') ? A.skills : {}
const TOOLS = A.toolsDir || '(the gauntlet plugin scripts dir)'
const READING = A.reading || ''
const AUDIENCE = A.audience || ''
const ANSWERS = Array.isArray(A.answers) ? A.answers : []
// Owner answers are kept OUT of CTX and out of every prompt before their stage: one new answer would otherwise change
// call 1 and a resume would re-run the whole workflow. Each answer is applied once, at the stage of the card it answers.
const answerStage = a => { const s = (a && typeof a.stage === 'string') ? a.stage.trim() : ''; return ANSWER_STAGES.includes(s) ? s : 'intake' }
const answersFor = stage => ANSWERS.filter(a => answerStage(a) === stage)
// the cards among `answers` that no answers_applied entry names (an entry for the wrong card does not count)
const unapplied = (answers, applied) => { const got = new Set((applied || []).map(x => String(x && x.card))); return answers.map(a => String(a && a.card)).filter(c => !got.has(c)) }
const SPEND_CAP = Number(A.budgetUsd) > 0 ? Number(A.budgetUsd) : null
const VOICE = (A.voice && typeof A.voice === 'object') ? A.voice : {}
const CONC = (A.concurrency && typeof A.concurrency === 'object') ? A.concurrency : {}
const BROWSER_CAP = Math.max(1, Number(CONC.headless_browsers) || 6)
const FANOUT = Math.max(1, Math.floor(BROWSER_CAP / 2))   // browser-using agents at once; each may hold two browsers
const WORKFLOW_CAP = Math.max(1, Number(CONC.workflows) || 3)
const SUITES_PER_REPO = Math.max(1, Number(CONC.test_suites_per_repo || CONC.docker_suites_per_repo) || 1)
const SUITES_TOTAL = Math.max(1, Number(CONC.test_suites_total || CONC.docker_suites_total) || 2)
const ANTI = (Array.isArray(A.antiExemplars) ? A.antiExemplars : []).filter(x => x && (typeof x === 'string' || x.path))
  .map(x => typeof x === 'string' ? { label: x, path: x } : x)
const BANNED_MODELS = Array.isArray(A.bannedModels) ? A.bannedModels.map(String) : ['flux']
const DELIVER_MIN = Number(A.deliverWithinMinutes) > 0 ? Number(A.deliverWithinMinutes) : null
const YIELD = Number(A.yieldTarget) > 0 ? Math.min(1, Number(A.yieldTarget)) : 0.8
const FEEDBACK = (Array.isArray(A.feedback) ? A.feedback : []).map(x => typeof x === 'string' ? { note: x } : x).filter(x => x && x.note)
const STARTED = `${RUN}/.started`          // created once at intake; G1 artifacts must be newer than it
const PROVENANCE = `${RUN}/art/provenance.json`
const FIRST_SCREEN = Number(A.firstScreenWords) || (TRACK === 'data' ? 120 : 150)
const PHONE_MAX = Number(A.phoneScreensMax) > 0 ? Number(A.phoneScreensMax) : 8   // text-audit.py screens uses the same default ceiling
const FREEZE = `${RUN}/ground-truth/freeze.json`  // freeze windows and deadline events, written at intake (date-check.py events)
const CAP = SIZE === 's' ? 2 : Math.min(4, Math.max(1, Number(A.maxRounds) || DEFAULT_CAP))
const BLOCK_SEV = (RISK === 'strict' || GATE_KIND === 'code') ? ['critical', 'high', 'medium'] : ['critical', 'high']
const SEV_ORDER = { critical: 0, high: 1, medium: 2, low: 3 }
const LIVE = ['open', 'pending', 'deferred']
// --facts: any calendar date that is not in facts.json (owner-set, stakeholder-set or measured) counts as an agent-estimated date (#84, #110, F21)
// the run context (goal, reading, audience, targets, exemplars) lives in RUN/run-settings.json, which the orchestrator
// writes before the first call. Prompts point to it and never embed it, so one edited input does not change every
// prompt and void the resume cache (2026-12-02: answers pasted into the goal and one added exemplar re-ran 118 of 118)
const SETTINGS = `${RUN}/run-settings.json`
const LINT = `python3 ${TOOLS}/text-audit.py lint --profile ${PROFILE} --facts ${RUN}/facts.json --settings ${SETTINGS}`
const DATES = `python3 ${TOOLS}/text-audit.py dates --facts ${RUN}/facts.json`
// metrics posted to chat go out as a chart through the chart_post role (R6.7); detected from the intake surfaces or args.postMetrics
const CHAT_SURFACE = /\b(slack|chat|channel|thread|dm|canvas|#[a-z0-9-]+)\b/i
const postsMetrics = it => A.postMetrics === true || ((it && it.surfaces) || []).some(s => CHAT_SURFACE.test(String(s)))
const CHART_ROLE = () => (mapped('chart_post') ? 'chart_post' : 'dataviz')

// Skill roles. A role the profile maps (args.skills) runs that skill with its full proof check. An unmapped core role
// falls back to a Claude Code built-in or to this plugin's basic skill (gauntlet:basic-<role>), with the same proof
// check, so a new user with no profile and no extra skills never blocks on a missing skill. An unmapped optional role is
// skipped. Every role the run asked for, and where its skill came from, is returned as `roles` for the report.
const OPTIONAL_ROLES = ['brand_voice', 'design_system', 'chart_post', 'market_research', 'plugin_review']
const BASIC_ROLES = ['intent', 'intent_evaluate', 'inclusion', 'craft', 'polish', 'measure', 'copy', 'cro', 'copy_edit', 'email', 'voice', 'humanize', 'diverge', 'decisions']
const FALLBACK = {
  dataviz: 'dataviz', simplify: 'simplify', review: 'code-review', workflow_authoring: 'workflow-authoring',
  ...Object.fromEntries(BASIC_ROLES.map(r => [r, `gauntlet:basic-${r.replace(/_/g, '-')}`])),
}
// a value still holding the example's "<placeholder>" counts as unmapped
const mapped = role => typeof SKILLS[role] === 'string' && SKILLS[role].trim() !== '' && !SKILLS[role].trim().startsWith('<')
const skillOf = role => mapped(role) ? SKILLS[role].trim() : (OPTIONAL_ROLES.includes(role) ? '' : (FALLBACK[role] || ''))
const roleSource = role => mapped(role) ? 'profile'
  : OPTIONAL_ROLES.includes(role) ? 'skipped' : !FALLBACK[role] ? 'unmapped' : BASIC_ROLES.includes(role) ? 'basic' : 'built-in'
const ROLES_ASKED = new Set()
const roleReport = () => [...ROLES_ASKED].sort().map(r => ({ role: r, skill: skillOf(r), source: roleSource(r) }))
const need = (...roles) => { roles.forEach(r => ROLES_ASKED.add(r)); return roles.filter(r => skillOf(r) || !OPTIONAL_ROLES.includes(r)) }
const sk = role => skillOf(role)
  ? `the "${skillOf(role)}" skill${roleSource(role) === 'profile' ? '' : ` (the profile maps no skill to "${role}", so the ${roleSource(role)} fallback runs; record role "${role}" and skill "${skillOf(role)}")`}`
  : OPTIONAL_ROLES.includes(role) ? `(no skill is mapped to the optional "${role}" role: skip that part and record no entry for it)`
    : `the closest installed skill for the "${role}" role (name it)`

const RULES = `GAUNTLET HARD RULES (every step):
- Before working, read ${RUN}/ask.md (verbatim ask and follow-ups), ${RUN}/constraints.json, ${RUN}/rules.md and, when present, ${RUN}/brief.md and ${RUN}/answers.json. The owner's words and answers win over everything else.
- Configuration: the owner profile ${PROFILE}, the project's CLAUDE.md files and any memory dir. Use only the skills, tools, voices, image models, destinations and people those files name.
- Invoke every named skill with the Skill tool. Return skills_invoked with one entry per skill: role, skill, what it changed and the role's proof fields. A skill that ran without changing or gating anything does not count. Never claim a skill you did not invoke.
- Real context only: real pages (inject into the live DOM where possible), real components, real data, real output. Never draw a component on a blank canvas or hand-write output that a system would produce. Mark proposed fields as proposed.
- Desktop 1440 first, then 390; light and dark when themed. Capture with node ${TOOLS}/shoot.mjs; check with node ${TOOLS}/render-lint.mjs; burn in callouts and make side-by-sides with node ${TOOLS}/annotate.mjs. Open every PNG you produce at full size before you report it.
- Core bans: beige, cream or "warm paper" palettes; the generic AI-dashboard look; clip-art; CSS-only or vector-only hero art; tired tropes (retro desktop OS, punk, bootleg tour, mixtape, sunburst-and-laurel badges); quirky display fonts; a one-off event style where the everyday brand look is needed; an isolated component on a gray page sized like a hero; an indexed "100 = first value" hero chart; the same hero on every page; plus every ban in the profile. Check palettes and fonts with python3 ${TOOLS}/brand-check.py.
- Never add without the owner's OK: enforcement or blocking, new rules or required steps, legal or ethics hedging, removal of a capability, a change to a promise made to customers, a new surface or experiment arm.
- Never delete or alter facts in ${RUN}/facts.json (owner-set dates, prices, approvals), even when you cannot source them: flag them instead. The intake baseline (${RUN}/facts.baseline.json) is checked by python3 ${TOOLS}/text-audit.py facts-guard: a protected row that disappears or changes value without the owner's OK fails the run. Never cut agreed scope in ${RUN}/scope.json without the owner's OK.
- ${RUN}/ask.md is append-only. The verbatim ask comes first; every later block starts with a header line "## <kind> | <who> | <ISO time with offset> | <link>" (who: owner, stakeholder (<name>) or orchestrator). When you put a cut or change to the owner, append a block "## proposal | orchestrator | <ISO time now, with offset> | <item id>" saying what is proposed, and set the item's proposed_at to that same time (a decision card in ${RUN}/cards.json with its created_at and items does the same). An owner OK (ok_quote, owner_ok) is quoted word for word from an owner block written after that proposal (or an owner answer in ${RUN}/answers.json given after it); owner_quote.py reads the proposal itself, so a proposed_at with no proposal block, one before ${STARTED} or an owner line above the proposal never passes. An OK to share is always the owner's yes to the card "Share <url> with <audience>?" (G14); an owner chat message is the reason to put that card, never the OK. The original ask, readings and stakeholder lines are never an OK.
- Change only what the brief's touch-list allows. Keep protected content (anything approved or praised). Back up before a redo with python3 ${TOOLS}/text-audit.py snapshot <files> --out <dir> (add --base <base branch> for files in a git repo), without --facts: after intake, snapshot --facts is refused, and only the backups intake recorded in ${RUN}/facts.intake-manifest.json count as the owner's page. Never add a date to ${RUN}/facts.json yourself, and never touch, recreate or delete ${STARTED}: a date the run wrote is never an owner fact (text-audit.py counts a facts.json row only when it is in the intake baseline, it is set by a date card (card: the id of a "Use <date> for <what>?" card in ${RUN}/cards.json the owner answered yes to, quote: that yes; free-text owner lines never set a date after intake), a set_by measured row records its query and an evidence data file under ${RUN}/data/ or ${RUN}/evidence/ holding it, written with its year, as a past date, or an intake backup holds the date).
- Plain words; proof beside every number (compared to what, source, dates, n); no internal notes, version talk, ticket or code names in anything a person will read. Lint shipped text with: ${LINT}
- Never open anything on the owner's screen: no open, xdg-open, osascript or start command, no new browser window or tab. Write the file and return its path; only the orchestrator opens the final review page, once, through python3 ${TOOLS}/open-review.py.
- Generated images: save every image a model generates under ${RUN}/art/ and append one entry per image to ${PROVENANCE} ({path, model, provider, cost_usd, step}; provider-reported cost). Use only the profile's image models; never a banned model (${BANNED_MODELS.join(', ')}).
- Compliance, legal or disclosure findings get the least intrusive compliant design (for example a disclosure one click away where the rules allow it), never a wall of inline text; a visual judge checks the render.
- Hygiene: all output under ${RUN}; unique temp paths (mktemp); slow commands in the background, then wait in the foreground (timeout 600s or less); never end your turn while a job you started runs; at most ${BROWSER_CAP} headless browsers machine-wide (count before you launch one; close yours when done); at most ${SUITES_PER_REPO} test suite per repo and ${SUITES_TOTAL} test or Docker suites machine-wide (check running test processes and containers before you start one, and wait for a slot). No repo, prod or third-party writes unless this step says so. No paid call unless this step says its cost was approved. Deterministic helpers live in ${TOOLS}.`

const CTX = `GAUNTLET RUN | track ${TRACK} | size ${SIZE} | risk ${RISK} | stop at ${STOP_AT}${NO_SHIP ? ' | no ship' : ''}
Run folder: ${RUN}
Run settings: read ${SETTINGS} first. It holds the goal (the owner's ask, verbatim), the owner-confirmed reading, the audience, the targets (find them during ground truth when there are none) and the exemplars (from the profile and ground truth when there are none). ${RUN}/ask.md holds the same ask with every later follow-up.
${RULES}`

// ---- mid-run steering (scripts/steer.py): the owner's new notes reach the next agent step, never the next round ----
// Every agent call goes through steered(), which puts one fixed preamble before the prompt: read <run>/steer.md, file
// each block this agent has not acknowledged into the current round's notes, apply or judge against it, and record it.
// The preamble depends only on the label and the notes path, so a resume still replays its cached prefix; the first
// live call after a resume picks up any block added meanwhile, and steerGate() re-checks fresh before packaging.
let STEER_NOTES = `${RUN}/notes.json`   // a feedback round points this at its own feedback/round-<N>/notes.json
const STEER_CMD = `python3 ${TOOLS}/steer.py`
const steerPreamble = label => `OWNER STEERING (first, in every step; steer files are the one exception to read-only): run ${STEER_CMD} pending ${RUN} --agent "${label}" --notes ${STEER_NOTES} and do what it prints before you start; if it exits non-zero, fix what it names first and never skip it. Any block it lists is owner feedback with the same weight as the feedback notes and the original ask.
`
function steered(prompt, opts) { return agent(steerPreamble((opts && opts.label) || 'step') + prompt, opts) }

// ---- schemas (typed; never parse scores or severities out of free text) ----
const SEV = { type: 'string', enum: ['critical', 'high', 'medium', 'low'] }
const REGISTERS = ['owner_posts', 'brand_email', 'brand_page', 'brand_post', 'other']
const SKILL_EVIDENCE = { type: 'array', items: { type: 'object', properties: {
  role: { type: 'string' }, skill: { type: 'string' }, changed: { type: 'string' }, proof: { type: 'string' },
  artifact: { type: 'string' }, score: { type: 'number' }, count_before: { type: 'number' }, count_after: { type: 'number' }, findings: { type: 'number' },
  voice_key: { type: 'string' }, samples: { type: 'array', items: { type: 'object', properties: { source: { type: 'string' }, register: { type: 'string', enum: REGISTERS } }, required: ['source', 'register'] } },
  steps_run: { type: 'array', items: { type: 'string' } } },
  required: ['role', 'skill', 'changed', 'proof'] } }
const MEASURE = { type: 'array', items: { type: 'object', properties: { name: { type: 'string' }, value: { type: 'number' }, limit: { type: 'number' }, ok: { type: 'boolean' }, cmd: { type: 'string' } }, required: ['name', 'value', 'ok'] } }
const FINDING = { type: 'object', properties: { id: { type: 'string' }, severity: SEV, where: { type: 'string' }, surface: { type: 'string' }, evidence: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, kind: { type: 'string', enum: ['compliance', 'other'] },
  // cause: what made this finding new. A gate that asks for it (o.findingNote) uses it to tell a finding that a new owner
  // answer or a fix caused from one a fresh lens raised on text that did not change.
  cause: { type: 'object', properties: { kind: { type: 'string', enum: ['answer', 'fix', 'none'] }, ref: { type: 'string' } }, required: ['kind', 'ref'] } }, required: ['id', 'severity', 'where', 'evidence', 'problem', 'fix'] }
const GATE = { type: 'object', properties: {
  lens: { type: 'string' }, score: { type: 'number' }, pass: { type: 'boolean' },
  beats_exemplars: { type: 'boolean' }, beats_today: { type: 'boolean' }, wins_on: { type: 'string' }, side_by_side: { type: 'string' },
  anti_side_by_side: { type: 'string' }, token_diff: { type: 'string' },
  signature: { type: 'array', items: { type: 'object', properties: { element: { type: 'string' }, kept: { type: 'boolean' }, note: { type: 'string' } }, required: ['element', 'kept'] } },
  measures: MEASURE, excitement: { type: 'number' }, far_better: { type: 'boolean' },
  prior_checks: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, fixed: { type: 'boolean' }, evidence: { type: 'string' } }, required: ['id', 'fixed', 'evidence'] } },
  findings: { type: 'array', items: FINDING },
  skills_invoked: SKILL_EVIDENCE, summary: { type: 'string' } },
  required: ['lens', 'score', 'pass', 'prior_checks', 'findings', 'skills_invoked', 'summary'] }
const STEP = { type: 'object', properties: { summary: { type: 'string' }, files_written: { type: 'array', items: { type: 'string' } }, skills_invoked: SKILL_EVIDENCE }, required: ['summary', 'files_written', 'skills_invoked'] }
const VERDICTS = { type: 'object', properties: { verdicts: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, real: { type: 'boolean' }, reason: { type: 'string' } }, required: ['id', 'real', 'reason'] } } }, required: ['verdicts'] }
const FIXREPORT = { type: 'object', properties: {
  fixed: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, how: { type: 'string' }, proof: { type: 'string' } }, required: ['id', 'how', 'proof'] } },
  disputed: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, evidence: { type: 'string' } }, required: ['id', 'evidence'] } },
  needs_owner: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, why: { type: 'string' }, options: { type: 'string' }, hard: { type: 'string', enum: ['irreversible', 'spends_money', 'changes_price', 'messages_customers', 'weakens_privacy_security', 'none'] } }, required: ['id', 'why', 'options'] } },
  rendered: { type: 'array', items: { type: 'string' } }, skills_invoked: SKILL_EVIDENCE, summary: { type: 'string' } },
  required: ['fixed', 'disputed', 'needs_owner', 'skills_invoked', 'summary'] }
const PANEL = { type: 'object', properties: {
  judge: { type: 'string' },
  scores: { type: 'array', items: { type: 'object', properties: { option: { type: 'string' }, score: { type: 'number' }, why: { type: 'string' } }, required: ['option', 'score', 'why'] } },
  best: { type: 'string' }, must_fix: { type: 'array', items: { type: 'string' } }, grafts: { type: 'array', items: { type: 'string' } }, skills_invoked: SKILL_EVIDENCE },
  required: ['judge', 'scores', 'best', 'must_fix', 'grafts', 'skills_invoked'] }
const CALIB = { type: 'object', properties: { lens: { type: 'string' },
  items: { type: 'array', items: { type: 'object', properties: { label: { type: 'string' }, path: { type: 'string' }, exists: { type: 'boolean' }, expected: { type: 'string', enum: ['accepted', 'rejected'] }, score: { type: 'number' } }, required: ['label', 'path', 'exists', 'expected', 'score'] } },
  detail: { type: 'string' } }, required: ['lens', 'items', 'detail'] }
const INTAKE_SETTINGS = { type: 'object', properties: { goal: { type: 'string' }, reading: { type: 'string' }, audience: { type: 'string' }, targets: { type: 'array', items: { type: 'string' } }, exemplars: { type: 'array', items: { type: 'string' } } }, required: ['goal'] }
const INTAKE = { type: 'object', properties: {
  restatement: { type: 'string' }, object: { type: 'string' }, decision_served: { type: 'string' }, audience: { type: 'string' },
  surfaces: { type: 'array', items: { type: 'string' } }, goal_in_owner_words: { type: 'string' },
  ambiguity: { type: 'object', properties: { blocking: { type: 'boolean' }, readings: { type: 'array', items: { type: 'string' } }, question: { type: 'string' } }, required: ['blocking', 'question'] },
  premise: { type: 'object', properties: { trigger_and_mechanism: { type: 'string' }, value_metric: { type: 'string' }, human_in_loop: { type: 'string' }, already_exists_or_fixed: { type: 'string' }, sources: { type: 'array', items: { type: 'string' } } }, required: ['trigger_and_mechanism', 'value_metric', 'already_exists_or_fixed', 'sources'] },
  constraints: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, quote: { type: 'string' }, kind: { type: 'string', enum: ['format', 'reference', 'stop', 'keep', 'forbid'] } }, required: ['id', 'quote', 'kind'] } },
  scope: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, item: { type: 'string' }, source_quote: { type: 'string' }, surface: { type: 'string' } }, required: ['id', 'item', 'source_quote'] } },
  protected_facts: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, claim: { type: 'string' }, value: { type: 'string' }, source: { type: 'string' }, set_by: { type: 'string', enum: ['owner', 'stakeholder', 'measured'] }, protected: { type: 'boolean' } }, required: ['id', 'claim', 'value', 'source', 'set_by', 'protected'] } },
  deadline: { type: 'object', properties: { iso: { type: 'string' }, quote: { type: 'string' }, set_by: { type: 'string' } }, required: ['iso', 'quote'] },
  handoffs: { type: 'array', items: { type: 'object', properties: { who: { type: 'string' }, tells: { type: 'string' }, what: { type: 'string' }, source: { type: 'string' } }, required: ['who', 'what', 'source'] } },
  channels: { type: 'array', items: { type: 'string' } },
  answers_applied: { type: 'array', items: { type: 'object', properties: { card: { type: 'string' }, applied_to: { type: 'array', items: { type: 'string' } } }, required: ['card', 'applied_to'] } },
  decided_already: { type: 'array', items: { type: 'string' } },
  overlapping_asks: { type: 'array', items: { type: 'string' } },
  sources_unreachable: { type: 'array', items: { type: 'string' } },
  baseline_rows: { type: 'number' }, baseline_sha256: { type: 'string' },
  intake_manifest_rows: { type: 'number' }, intake_manifest_sha256: { type: 'string' }, started_at: { type: 'string' },
  files_written: { type: 'array', items: { type: 'string' } },
  settings_found: { type: 'boolean' }, settings: INTAKE_SETTINGS,
  answered_constraints_exit: { type: 'number' }, answered_constraints_open: { type: 'array', items: { type: 'string' } } },
  required: ['restatement', 'object', 'decision_served', 'surfaces', 'goal_in_owner_words', 'ambiguity', 'premise', 'constraints', 'scope', 'protected_facts', 'handoffs', 'channels', 'baseline_rows', 'baseline_sha256', 'intake_manifest_rows', 'intake_manifest_sha256', 'started_at', 'files_written', 'settings_found', 'settings'] }
const CARDS = { type: 'object', properties: { cards: { type: 'array', items: { type: 'object', properties: {
  id: { type: 'string' }, question: { type: 'string' }, what_happens: { type: 'string' }, pick: { type: 'string' }, alternative: { type: 'string' },
  numbers: { type: 'string' }, metric: { type: 'string' }, source: { type: 'string' }, default: { type: 'string' }, deadline: { type: 'string' } },
  required: ['id', 'question', 'what_happens', 'pick', 'alternative', 'source', 'default', 'deadline'] } }, location: { type: 'string' }, skills_invoked: SKILL_EVIDENCE }, required: ['cards', 'skills_invoked'] }
const PKG = { type: 'object', properties: { review_page: { type: 'string' }, shots: { type: 'array', items: { type: 'string' } }, final_pngs: { type: 'array', items: { type: 'string' } }, files_written: { type: 'array', items: { type: 'string' } }, skills_invoked: SKILL_EVIDENCE, summary: { type: 'string' } }, required: ['review_page', 'shots', 'final_pngs', 'files_written', 'skills_invoked', 'summary'] }
const AUDIT = { type: 'object', properties: { ok: { type: 'boolean' }, problems: { type: 'array', items: { type: 'object', properties: { check: { type: 'string' }, problem: { type: 'string' }, fix_needed: { type: 'string' } }, required: ['check', 'problem', 'fix_needed'] } }, files_checked: { type: 'array', items: { type: 'string' } } }, required: ['ok', 'problems', 'files_checked'] }
const LOAD = { type: 'object', properties: { ok: { type: 'boolean' }, load_per_cpu: { type: 'number' }, browsers_running: { type: 'number' }, workflows_running: { type: 'number' }, test_suites_running: { type: 'number' }, detail: { type: 'string' } }, required: ['ok', 'load_per_cpu', 'browsers_running', 'detail'] }
const TRIGGERS = { type: 'object', properties: { created: { type: 'array', items: { type: 'object', properties: { kind: { type: 'string', enum: ['t-3h', 't-90', 'register'] }, at: { type: 'string' }, tracker_id: { type: 'string' } }, required: ['kind', 'at', 'tracker_id'] } }, summary: { type: 'string' } }, required: ['created', 'summary'] }
const CHAN = { type: 'object', properties: { new_items: { type: 'array', items: { type: 'object', properties: { source: { type: 'string' }, quote: { type: 'string' }, material: { type: 'boolean' }, why: { type: 'string' } }, required: ['source', 'quote', 'material'] } }, appended: { type: 'boolean' } }, required: ['new_items', 'appended'] }
const FOLLOW = { type: 'object', properties: { tasks: { type: 'array', items: { type: 'object', properties: { kind: { type: 'string', enum: ['decision', 'handoff', 'learn', 'deadline', 'run', 'deliver', 'resume'] }, ref: { type: 'string' }, tracker_id: { type: 'string' }, trigger: { type: 'string' }, default_action: { type: 'string' } }, required: ['kind', 'ref', 'tracker_id'] } }, outcome_path: { type: 'string' }, summary: { type: 'string' } }, required: ['tasks', 'outcome_path', 'summary'] }
const COST = { type: 'object', properties: { units: { type: 'number' }, per_unit_usd: { type: 'number' }, total_usd: { type: 'number' }, basis: { type: 'string' } }, required: ['units', 'per_unit_usd', 'total_usd', 'basis'] }
const PREVIEW = { type: 'object', properties: { sent: { type: 'boolean' }, where: { type: 'string' }, sent_at: { type: 'string' }, pieces: { type: 'array', items: { type: 'string' } }, still_checking: { type: 'string' }, reason: { type: 'string' } }, required: ['sent', 'pieces', 'still_checking'] }
const SKILLCHK = { type: 'object', properties: { ok: { type: 'boolean' }, checked: { type: 'number' }, problems: { type: 'array', items: { type: 'object', properties: { step: { type: 'string' }, role: { type: 'string' }, problem: { type: 'string' } }, required: ['step', 'role', 'problem'] } } }, required: ['ok', 'checked', 'problems'] }
const YIELDCHK = { type: 'object', properties: { n: { type: 'number' }, passed: { type: 'number' }, failed_ids: { type: 'array', items: { type: 'string' } }, cmd: { type: 'string' } }, required: ['n', 'passed', 'cmd'] }
const SPOT = { type: 'object', properties: { sample: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, known_bad: { type: 'boolean' }, ok: { type: 'boolean' }, problem: { type: 'string' } }, required: ['id', 'ok'] } }, clean: { type: 'boolean' }, cmd: { type: 'string' } }, required: ['sample', 'clean', 'cmd'] }

// ---- G1: mechanical skill proof. Every step that must run a skill goes through step(); its skills_invoked
// entries land in SKILL_LOG (written verbatim to skills.json), and a missing role or proof reruns the step once.
const SKILL_LOG = []
const GAPS = []          // process gaps; any high gap blocks PASS
let OWNER_PICK = ''      // set when the owner proxy is uncalibrated or advisory: the owner picks or approves
let SPENT_USD = 0
const PROOF_HINT = {
  voice: 'voice_key, samples [{source, register}] within the profile cap, steps_run (the voice skill steps you ran)',
  craft: 'score (its critique score) and the issues in proof', measure: 'count_before and count_after (off-scale values)',
  intent: 'artifact (the brief path)', intent_evaluate: 'artifact or proof listing the states checked', inclusion: 'proof listing the WCAG checks',
  copy: 'artifact (path to the replacement copy)', cro: 'artifact (path to the replacement copy)', copy_edit: 'artifact', email: 'artifact', brand_voice: 'artifact (voice rules) and samples',
  review: 'findings (count on the final commit) and artifact (review output path)', simplify: 'proof (the changes it applied)', decisions: 'artifact (pack location)',
  diverge: 'artifact (sheet path)', dataviz: 'artifact (chart path)', chart_post: 'artifact (chart image path)', plugin_review: 'findings (count) and artifact',
  market_research: 'artifact (examples file with links)', design_system: 'proof (components and tokens used)', default: 'proof specific to the skill',
}
const has = v => typeof v === 'string' ? v.trim().length > 0 : v !== undefined && v !== null
// proof must name the concrete work: a generic "ran the skill" or a short string is not proof (G1, #14, #43, #89)
const GENERIC = /^\s*(ran|run|invoked|invoke|used|use|applied|apply|done|completed|complete|executed|called|checked|ok|yes|n\/?a|none|see above|as required)\b[\w\s:,.-]{0,40}$/i
const specific = v => has(v) && v.trim().length >= 24 && new Set((v.toLowerCase().match(/[a-z0-9]{2,}/g) || [])).size >= 5 && !GENERIC.test(v)
// an artifact is an absolute or home path to a file (checked on disk and against the run start by selfAudit), or a URL
const isArtifact = v => has(v) && /^(\/|~\/|https?:\/\/)\S+$/.test(v.trim()) && (/^https?:/.test(v.trim()) || /\.[A-Za-z0-9]{1,6}$/.test(v.trim()))
const artProof = e => isArtifact(e.artifact) && specific(e.changed)
const PROOF = {
  voice: e => has(e.voice_key) && (!VOICE.key || e.voice_key === VOICE.key) && Array.isArray(e.samples) && e.samples.length >= 1
    && e.samples.length <= (Number(VOICE.samples_max) || 3) && e.samples.every(s => s && has(s.source) && s.source.trim().length >= 8)
    && (VOICE.must_run || []).every(s => (e.steps_run || []).includes(s)) && specific(e.changed),
  craft: e => typeof e.score === 'number' && e.score >= 0 && e.score <= 10 && specific(e.proof),
  measure: e => typeof e.count_before === 'number' && typeof e.count_after === 'number' && specific(e.proof),
  intent: artProof, copy: artProof, cro: artProof, copy_edit: artProof, email: artProof, decisions: artProof, diverge: artProof,
  dataviz: artProof, chart_post: artProof, market_research: artProof, brand_voice: artProof,
  review: e => typeof e.findings === 'number' && isArtifact(e.artifact), plugin_review: e => typeof e.findings === 'number' && isArtifact(e.artifact),
  default: e => specific(e.proof) && specific(e.changed),
}
function skillMiss(list, roles, register) {
  return roles.filter(role => {
    const hits = (list || []).filter(e => e && (e.role === role || (skillOf(role) && e.skill === skillOf(role))))
    const chk = PROOF[role] || PROOF.default
    return !hits.some(e => chk(e) && (role !== 'voice' || !register || (e.samples || []).some(s => s.register === register)))
  })
}
function withSkills(schema) {
  if (!schema) return STEP
  const props = { ...schema.properties, skills_invoked: SKILL_EVIDENCE }
  return { ...schema, properties: props, required: [...new Set([...(schema.required || []), 'skills_invoked'])] }
}
// opts: { label, phase, schema, roles[], register, effort, model }
// STEP_DEFS keeps each step's prompt and options so the G1 audit can re-run the step at fault (fix loop, not a report)
const STEP_DEFS = new Map()
async function step(prompt, opts) {
  const o = opts || {}
  STEP_DEFS.set(o.label, { prompt, opts: o })
  const roles = need(...(o.roles || []))
  const note = roles.length ? `
REQUIRED SKILLS for this step (G1): ${roles.map(r => `${r} = ${sk(r)}`).join('; ')}. Invoke each with the Skill tool and return one skills_invoked entry per role with its proof fields: ${roles.map(r => `${r}: ${PROOF_HINT[r] || PROOF_HINT.default}`).join('; ')}.${o.register ? ` Voice samples must include the "${o.register}" register.` : ''} Proof is checked mechanically: "changed" and "proof" must name the concrete change (what, where, how many; at least five distinct words, never "ran the skill" or "applied fixes"); every artifact is an absolute path to a file you wrote in THIS step under ${RUN} (or a URL), and the self-audit checks it exists and is newer than the run start.` : ''
  const ao = { label: o.label, phase: o.phase, schema: withSkills(o.schema) }
  if (o.effort) ao.effort = o.effort
  if (o.model) ao.model = o.model
  let r = await steered(prompt + note, ao)
  let miss = r ? skillMiss(r.skills_invoked, roles, o.register) : roles
  if (!r) {
    log(`G1: ${o.label} returned nothing; rerunning the step`)
    const again = await steered(`${prompt}${note}
RERUN (G1): the previous run of this step returned nothing. Do the whole step again, invoking every required skill through the Skill tool.`, { ...ao, label: `${o.label}:rerun` })
    if (again) { r = again; miss = skillMiss(r.skills_invoked, roles, o.register) }
  } else if (miss.length) {
    // proof repair, not a rebuild: the work exists, only the missing skills' proof does not (2026-12-02: three
    // hour-long design builds were rebuilt from scratch, 30M tokens, because a voice entry lacked its samples)
    log(`G1: ${o.label} has no proof for ${miss.join(', ')}; repairing the proof on the work it made`)
    const { skills_invoked: earlier, ...made } = r
    const passing = (earlier || []).filter(e => e && !miss.includes(e.role))
    const again = await steered(`${prompt}${note}
PROOF REPAIR (G1). You already did this step. Its result (without skills_invoked): ${JSON.stringify(made)}
These required roles have no valid proof: ${miss.map(m => `${m} = ${sk(m)} (proof: ${PROOF_HINT[m] || PROOF_HINT.default})`).join('; ')}. Do NOT redo or rebuild the work. Invoke each of these skills through the Skill tool now on the work this step produced, apply what each changes within this step's scope (re-render and open what it changes), and return the same result, updated for anything the skills changed, with skills_invoked holding these earlier entries unchanged plus one entry with full proof per role listed above: ${JSON.stringify(passing)}`, { ...ao, label: `${o.label}:proof` })
    if (again) { r = again; miss = skillMiss(r.skills_invoked, roles, o.register) }
  }
  if (!r) { GAPS.push({ kind: 'step', where: o.label, severity: 'high', detail: 'the step returned nothing twice' }); return null }
  ;(r.skills_invoked || []).forEach(e => SKILL_LOG.push({ ...e, step: o.label, phase: o.phase || '' }))
  if (miss.length) GAPS.push({ kind: 'skill', where: o.label, severity: 'high', detail: `no proof for ${miss.join(', ')} after a rerun` })
  return r
}

// ---- concurrency: browser-heavy fan-outs never exceed the profile cap; a busy machine drops to one at a time ----
async function limit(thunks, n) {
  const out = new Array(thunks.length).fill(null)
  let next = 0
  const worker = async () => {
    while (next < thunks.length) {
      const k = next++
      try { out[k] = await thunks[k]() } catch (e) { out[k] = null }
    }
  }
  await Promise.all(Array.from({ length: Math.max(1, Math.min(n, thunks.length)) }, worker))
  return out
}
const LOAD_PROMPT = label => `LOAD CHECK before "${label}". Read-only. Run: uptime; sysctl -n hw.ncpu (or nproc); pgrep -fc "chrom(e|ium).*--headless"; count running workflow runs if you can see them (workflows_running, this one included); count running test suites and test containers (pytest, jest, vitest, playwright, docker compose run or exec of a test command) as test_suites_running. ok=false when load per CPU > 1.5, headless browsers >= ${BROWSER_CAP}, workflows_running > ${WORKFLOW_CAP}, or memory pressure is high.`
async function fan(thunks, label, phaseName) {
  if (thunks.length <= 1) return limit(thunks, 1)
  const ld = await steered(LOAD_PROMPT(label), { label: `load:${label}`, phase: phaseName, schema: LOAD, effort: 'low' })
  const n = (ld && ld.ok) ? Math.min(FANOUT, Math.max(1, BROWSER_CAP - (ld.browsers_running || 0))) : 1
  if (!ld || !ld.ok) log(`machine busy before ${label} (${ld ? ld.detail : 'no load reading'}): running one at a time`)
  return limit(thunks, n)
}
// per-repo work that runs test suites (builders, code fixers): one suite per repo, at most SUITES_TOTAL at once (#87)
async function suiteFan(thunks, label, phaseName) {
  if (thunks.length <= 1) return limit(thunks, 1)
  const ld = await steered(LOAD_PROMPT(label), { label: `load:${label}`, phase: phaseName, schema: LOAD, effort: 'low' })
  const free = SUITES_TOTAL - ((ld && ld.test_suites_running) || 0)
  const n = (ld && ld.ok) ? Math.max(1, Math.min(SUITES_TOTAL, free)) : 1
  log(`${label}: ${thunks.length} repo task(s), ${n} at a time (test suites cap ${SUITES_TOTAL}, ${ld ? ld.test_suites_running || 0 : '?'} running)`)
  return limit(thunks, n)
}

// ---- lens library (gates.md "Judge lens prompts"); roles = skills the lens must prove; require = fields that
// must be truthy; measures = named hard measures that must be reported ok ----
const LENS = {
  owner: { key: 'owner-rubric', who: `the owner's proxy. Read the owner rubric, anti-exemplars and calibration notes in ${PROFILE} (verbatim owner quotes) and ${RUN}/prior-rejections.md. Be harsh: score 9+ only if the owner would say "ship it" on first look. Quote the rubric item behind each finding. The rubric wins conflicts with other lenses.` },
  cold: { key: 'cold-reader', who: `a real member of the audience reading cold, with zero context, from the rendered output only (screenshots, the rendered email, the page). Do not read the brief or the code. Answer the 5-second question in ${RUN}/brief.md, list every unclear word and anything you had to hunt for. pass=true only if the key question is answered with zero unclear words and nothing hunted for.` },
  evidence: { key: 'evidence', who: `the function and evidence auditor. Trace every number and claim to its source (${RUN}/facts.json, live data, code). Check that every screen state matches what the real system does and outputs, not hand-written stand-ins. Check the premise against ${RUN}/ask.md and the decided items in ${RUN}/rules.md every round. Check attributions cite a source.` },
  craft: { key: 'craft', roles: ['craft', 'polish'], require: ['beats_exemplars', 'beats_today', 'wins_on', 'side_by_side'], who: `a principal product designer. Invoke ${sk('craft')} (critique mode) and ${sk('polish')}. Make a side-by-side of the result against the closest exemplar in ${RUN}/exemplars/ and today's version in ${RUN}/shots/before/ with node ${TOOLS}/annotate.mjs --sbs, save it under ${RUN}/review/sbs/ and put its path in side_by_side. Set beats_exemplars and beats_today true only if the result clearly wins, and name the dimension in wins_on. Check the brand sheet, the signature elements of the existing UI, the core bans and the profile bans.` },
  intent: { key: 'intent', roles: ['intent_evaluate', 'inclusion'], who: `a UX and inclusion reviewer. Invoke ${sk('intent_evaluate')} and ${sk('inclusion')}: every state (empty, error, loading, edge, signed out, phone), WCAG 2.2, dark patterns, placement and naming against the brief.` },
  copy: { key: 'copy-cro', roles: ['copy', 'cro'], who: `a conversion copywriter. Invoke ${sk('copy')} and ${sk('cro')}: one primary action, every line has a job (orient, prove, de-risk, answer an objection, drive the click), zero-context reader, word budget. Put exact replacement copy in each fix.` },
  domain: { key: 'domain', who: `a domain expert for this system (money, statistics, fraud, the business mechanic). Check the domain model in ${RUN}/brief.md and ${RUN}/ground-truth/domain.md against how it really works today, with sources (code paths, threads, merged work). A mock or plan built on a mechanic that does not work that way is a high finding.` },
  goal: { key: 'goal-fidelity', who: `the goal-fidelity judge. Re-read ${RUN}/ask.md now. Score how well the work serves the goal in the owner's words and the decision it informs, on the surface and audience the owner named. Flag any drift toward a different, safer or smaller goal, a different surface, or a different framing as a high finding.` },
  market: { key: 'market-evidence', roles: ['market_research'], who: `the market-evidence lens (owner rubric: "do you have great examples of market leaders doing that?"). ${mapped('market_research') ? `Invoke ${sk('market_research')}.` : 'No market-research skill is mapped: find the examples with web search and link each one.'} List every change to a UX norm in the work (placement, flow, pattern, naming, a new step). For each, find market-leader examples doing the same thing, with links or captures saved to ${RUN}/review/market/. A norm change with no example is a high finding.` },
  readability: { key: 'readability', measures: ['words_total', 'first_screen_words', 'phone_screens', 'lint_hits', 'numbers_without_proof', 'agent_dates', 'event_date_mismatches'], who: `the readability auditor (G5 hard measures). Use the visible text saved next to each final render by ${TOOLS}/shoot.mjs (*.txt and *.firstscreen.txt; shoot the final pages yourself if they are missing). Run python3 ${TOOLS}/text-audit.py words on them and ${LINT} on the deliverable. Run ${DATES} on the deliverable, ${RUN}/brief.md and any plan, phase list or decision card text: every calendar date must be owner-set, stakeholder-set or measured in ${RUN}/facts.json; an agent-estimated date is a hit even when it looks reasonable. A date that was in the page before this run passes only through a backup intake recorded in ${RUN}/facts.intake-manifest.json (any later backup passes nothing). You cannot tell an owner's date from an agent's, so never back up, snapshot or edit ${RUN}/facts.json to make a date pass: count every flagged date in agent_dates and raise it as a finding quoting its line; the fixer replaces an agent date with the phase and its done_when, and restores an owner date from its source, never deletes it. Freeze and deadline dates: run python3 ${TOOLS}/date-check.py events ${FREEZE} <the deliverable and every post text> and python3 ${TOOLS}/date-check.py weekdays <the same files>; report event_date_mismatches as the sum of both mismatch counts (#80: "the Thursday freeze" when the owner said Friday 11/20). Phone screens: run python3 ${TOOLS}/text-audit.py screens <the final pages' 390 *.meta.json from shoot.mjs> --brief ${RUN}/brief.md --before ${RUN}/shots/before --profile ${PROFILE} --max ${PHONE_MAX} (exit 2 means the brief has no "Phone screens: N" budget; exit 1 also when the budget itself is over its cap, today's count or ${PHONE_MAX}, with no owner OK given after the run started: both are high findings, never a pass). Report measures: words_total (limit: the "Word budget: N" line in ${RUN}/brief.md, which the gate reads itself with text-audit.py brief-limits; give the before count from ${RUN}/shots/before/), first_screen_words (limit ${FIRST_SCREEN}; the first screen must also answer the 5-second question), phone_screens (value: the most phone screens any final page takes at 390; limit: the brief's budget; cmd: the screens command, which must exit 0), lint_hits (limit 0), numbers_without_proof (limit 0), agent_dates (limit 0; phases with done_when replace estimated dates, and an owner-set date is never removed to make this pass), event_date_mismatches (limit 0). Each miss is a high finding; any new term needs a one-line plain explanation.` },
  context: { key: 'real-context', measures: ['rendered_in_real_page', 'surrounding_missing', 'added_height_measured', 'real_data', 'desktop_first'], who: `the real-context auditor (G2). Every option and the final render must sit INSIDE the real page with its real surrounding content (for example the buy box, header, nav and neighbouring sections), real data, desktop 1440 first. Run python3 ${TOOLS}/context-check.py on every meta.json of the work under review (${RUN}/designs/*/meta.json) --out ${RUN}/review/context.json, then open the PNGs it lists and confirm with your own eyes that the meta is true: a gray or blank stand-in page, a "product media" placeholder, a missing buy box, invented numbers or a phone-only mock is a high finding even when the meta says otherwise. Report measures rendered_in_real_page (1 or 0, ok only at 1), surrounding_missing (limit 0), added_height_measured (1 or 0), real_data (1 or 0), desktop_first (1 or 0), each with the cmd.` },
  complianceVisual: { key: 'compliance-visual', measures: ['intrusive_fixes'], who: `the visual compliance judge (#70). Every compliance, legal or disclosure finding fixed in this run is listed in ${RUN}/ledger.json with kind "compliance". For each, open the rendered page at 1440 and 390 (shoot it with node ${TOOLS}/shoot.mjs if no fresh render exists) and judge the fix as a designer: is it the least intrusive design the rule allows (a disclosure one click away, a short line in the existing style, a tooltip), or did it add a wall of inline text, fear words or extra height? Name the rule that requires it. Report measure intrusive_fixes (limit 0); each intrusive fix is a high finding with a less intrusive compliant alternative in fix.` },
  brand: { key: 'brand-g3', require: ANTI.length ? ['token_diff', 'side_by_side', 'anti_side_by_side'] : ['token_diff', 'side_by_side'], measures: ['off_palette', 'banned_hits', 'signature_lost'], who: `the brand, bans and anti-exemplar auditor (G3). (1) Run python3 ${TOOLS}/brand-check.py --brand ${RUN}/ground-truth/brand.md --profile ${PROFILE} --out ${RUN}/review/g3/token-diff.json on the final HTML, CSS and PNGs; put the path in token_diff. (2) For every signature element in ${RUN}/ground-truth/signature.md, set kept true or false and build one side-by-side, today vs new, with node ${TOOLS}/annotate.mjs --sbs into ${RUN}/review/g3/signature-sbs.png (side_by_side). (3) ${ANTI.length ? `Pick the nearest anti-exemplar from these real captures (open each; never draw or invent one): ${JSON.stringify(ANTI)}. Make a side-by-side of it with the result with node ${TOOLS}/annotate.mjs --sbs into ${RUN}/review/g3/anti-sbs.png (anti_side_by_side) and say plainly whether the result resembles it.` : 'The profile has no anti-exemplar captures, so there is no anti-exemplar side-by-side this run (leave anti_side_by_side empty; never make up a comparison); still check the text gallery in the profile.'} Report measures off_palette (limit 0 unless the brief has the line "Off-palette colors allowed: N"; the gate reads it from the brief itself), banned_hits (limit 0), signature_lost (limit 0: a signature element the touch-list changes is kept=true with a note). A beige, cream or warm-paper surface, a banned font or trope, or resemblance to an anti-exemplar is a high finding.` },
}
const VERIFY = {
  coverage: { key: 'coverage', measures: ['open_items'], who: `the coverage auditor (G8). Every item and surface in ${RUN}/scope.json must be built and verified, or its cut must quote the owner's OK word for word from an owner block of ${RUN}/ask.md or an owner answer in ${RUN}/answers.json given after the cut was proposed, with proposed_at (ISO) or card on the item (coverage.py fails a paraphrased or invented ok_quote, the original ask, a reading, a stakeholder line and an OK older than the proposal). Update each item's status, then run python3 ${TOOLS}/coverage.py ${RUN}/scope.json --out ${RUN}/review/coverage.json --html ${RUN}/review/coverage.html and report measure open_items (limit 0). Any "not done" item is a high finding.` },
  nothingLost: { key: 'nothing-lost', measures: ['missing_headings', 'missing_protected', 'missing_backup_dates', 'open_constraints', 'protected_rows_lost'], who: `the touch-scope and nothing-lost auditor (G0, G10). Only touch-list items in ${RUN}/brief.md changed. Compare the backup in ${RUN}/backup/ (or the before capture's *.outline.json in ${RUN}/shots/before/) with the final: python3 ${TOOLS}/text-audit.py headings <before> <after> must exit 0 (it exits 2 when it finds no headings; then use the .html or .outline.json, never a bare .txt). Run python3 ${TOOLS}/text-audit.py protected ${RUN}/facts.json <every deliverable>, python3 ${TOOLS}/text-audit.py kept-dates --facts ${RUN}/facts.json <every deliverable> (every date that was in the trusted pre-run backup is still there, unless a facts.json row says changed_with_ok with the owner's quoted OK given after its proposed_at; exit 2 means no trusted backup exists: report 0 with that cmd only when nothing existed before this run, otherwise the missing backup is a high finding), python3 ${TOOLS}/text-audit.py facts-guard ${RUN}/facts.json (every protected row in the intake baseline ${RUN}/facts.baseline.json is still in facts.json with its value, or changed or removed with the owner's quoted OK; report its count as protected_rows_lost, and exit 2, no baseline, counts as 1) and python3 ${TOOLS}/constraints-check.py ${RUN}/constraints.json (a changed_with_ok must quote an owner block of ${RUN}/ask.md or an owner answer in ${RUN}/answers.json given after its proposed_at). A constraint of kind "reference" (copy this exactly) is met only with element-level proof: run python3 ${TOOLS}/parity-check.py elements <the referenced artifact> <the deliverable> --out ${RUN}/review/parity-<constraint id>.json and set its parity_report to that path. Report measures missing_headings, missing_protected, missing_backup_dates, open_constraints and protected_rows_lost (all limit 0). Protected content (approved or praised) must still be there; a deleted owner date is restored, never reported as fixed.` },
  render: { key: 'render-lint', measures: ['render_lint_hits', 'tall_images', 'lint_hits'], who: `the screenshot hygiene and render-lint auditor (G11). Run node ${TOOLS}/render-lint.mjs on every final page or render at 1440 and 390 (light and dark when themed) and node ${TOOLS}/render-lint.mjs --pngs ${RUN}; open every PNG under ${RUN}. Check: callouts numbered, burned in, viewer-only (no process, version, ticket or code names); looks like prod; redaction per the profile; crop and object-fit; no overflow; clean wrapping of dates, prices and bullets; no horizontal scroll at 390; aspect ratios match source images; layout shift 0. Run ${LINT} on the shipped text. Report measures render_lint_hits (limit 0), tall_images (images over 8000 px sent as files, limit 0) and lint_hits (the lint hits on the shipped text, limit 0).` },
  provenance: { key: 'image-provenance', measures: ['banned_model_hits', 'unlogged_images'], who: `the image provenance auditor. Run python3 ${TOOLS}/provenance-check.py ${PROVENANCE} --banned ${BANNED_MODELS.join(',') || 'none'} --scan ${RUN}/art --out ${RUN}/review/provenance.json. Every generated image must have an entry (model, provider, provider-reported cost) and no banned model may appear. Open a sample of the images to confirm they match their entries. Report measures banned_model_hits (limit 0) and unlogged_images (limit 0). A banned model or an unlogged generated image in a deliverable is a high finding: regenerate it with a profile model.` },
  // G9: the approved mock and the build side by side, one labeled image per width; the image is required evidence
  mockVsBuild: (mock, built) => ({ key: 'mock-vs-build', require: ['side_by_side'], measures: ['missing_elements', 'unsourced_differences'], who: `the mock-vs-build auditor (G9). Capture ${built} at 1440 and 390 with node ${TOOLS}/shoot.mjs, then put each capture next to the matching screen of the approved mock ${mock} in ONE labeled image per width: node ${TOOLS}/annotate.mjs --sbs <mock png> <build png> --labels "Approved mock|Built" --out ${RUN}/review/g9/mock-vs-build-<width>.png. Put the 1440 image path in side_by_side (a .png you made this round) and open both images at full size. Mark every element of the mock as match, intentional (with the later decision quoted from ${RUN}/ask.md, ${RUN}/answers.json or ${RUN}/rules.md) or missing, in ${RUN}/review/g9/mock-vs-build.json. Report missing_elements (limit 0) and unsourced_differences (intentional with no quoted source; limit 0). A missing element is a high finding and blocks merge and flags.` }),
  facts: { key: 'evidence-final', who: `the final evidence auditor (G6). Every number and claim in the deliverables is traced in ${RUN}/facts.json; attributions cite a source or say "unverified"; negative claims list sources tried and passed a fair test; forecasts are net of churn, use gross profit and subtract discount cost; denominators match the question; numbers agree across pages.` },
}

// ---- S0 history pass, premise check, answers, deadline triggers ----
// applying an owner answer also settles the constraints its card names (the card in cards.json lists them in items,
// or a constraint carries card: <id>); constraints-check.py --answered-only proves it (#Q-8: a card closed by its
// default left four constraints open, and every later gate counted them)
const ANSWER_APPLY = `apply each answer everywhere it touches (constraints.json, scope.json, facts.json as set_by owner and protected, with card: <the card id> and quote: <the answer> on any date row it sets, brief.md, spec.md and threat-model.md when they exist, the ledger) and mark its card closed in ${RUN}/cards.json. Every constraint the answered card names (its items in ${RUN}/cards.json, or card: <its id> on the constraint) gets the answer's outcome: status met with evidence, changed_with_ok with ok_quote (the owner's words) and proposed_at, or re-filed with the kind the answer chose; never leave it open. Then run python3 ${TOOLS}/constraints-check.py ${RUN}/constraints.json --answered-only and return its exit code as answered_constraints_exit and the ids it lists as OPEN in answered_constraints_open`
// with answers to apply, the step must report the constraints check (the schema requires it, and a missing one is a gap)
const withAnswerCheck = (schema, on) => (on ? { ...schema, required: [...schema.required, 'answered_constraints_exit'] } : schema)
function answeredConstraintsGap(r, where) {
  if (r && !Number.isFinite(Number(r.answered_constraints_exit))) { GAPS.push({ kind: 'answers', where, severity: 'high', detail: `${where} applied owner answers but did not report constraints-check.py --answered-only` }); return }
  if (r && Number.isFinite(Number(r.answered_constraints_exit)) && Number(r.answered_constraints_exit) !== 0) GAPS.push({ kind: 'answers', where, severity: 'high', detail: `an answered card left constraint(s) open: ${(r.answered_constraints_open || []).join(', ') || '(see constraints-check.py --answered-only)'}` })
}
// intake's readback is cached on resume, so it only checks what never changes within a run: the file exists and holds
// args.goal. The full comparison with the args runs as the last agent call of every invocation (settingsCheck), whose
// prompt carries the args and args.invocation, so it re-runs each time and never replays an old reading.
function checkSettings(r, where) {
  if (!r || r.settings_found === undefined || (r.settings_found && !r.settings)) throw new Error(`gauntlet: ${where} did not report ${SETTINGS} (settings_found and settings are required)`)
  if (r.settings_found === false) throw new Error(`gauntlet: ${SETTINGS} is missing. The orchestrator writes it before the first call: {goal, reading, audience, targets, exemplars} from the args (SKILL.md)`)
  if (String(r.settings.goal || '').trim() !== String(GOAL).trim()) throw new Error(`gauntlet: ${SETTINGS} holds a different goal than args.goal; write the file from the same args`)
}
const settingsWant = () => ({ goal: GOAL, reading: READING, audience: AUDIENCE, targets: TARGETS, exemplars: EXEMPLARS })
function settingsDiff(got) {
  const want = settingsWant(), g = got || {}
  const norm = v => (Array.isArray(v) ? v.join('|') : String(v || '')).trim()
  return Object.keys(want).filter(k => norm(want[k]) !== norm(g[k]))
}
const SETTINGS_SCHEMA = { type: 'object', properties: { settings_found: { type: 'boolean' }, settings: INTAKE_SETTINGS }, required: ['settings_found', 'settings'] }
async function settingsCheck() {
  if (!A.invocation) log('no args.invocation: the closing settings check replays from cache when the args are unchanged (pass the call time as invocation)')
  const r = await steered(`${CTX}
SETTINGS CHECK (closing, read-only). Invocation ${JSON.stringify(A.invocation || '')}. Read ${SETTINGS} now and return settings_found and settings exactly as the file holds them (goal, reading, audience, targets, exemplars). The args this invocation runs on: ${JSON.stringify(settingsWant())}. Change nothing.`, { label: 'audit:settings', phase: 'Audit', schema: SETTINGS_SCHEMA, effort: 'low' })
  if (!r || r.settings_found !== true) { GAPS.push({ kind: 'settings', where: 'audit:settings', severity: 'high', detail: `${SETTINGS} is missing or unreadable at the end of the run` }); return }
  const off = settingsDiff(r.settings)
  if (off.length) GAPS.push({ kind: 'settings', where: 'audit:settings', severity: 'high', detail: `${SETTINGS} differs from the args in ${off.join(', ')}: the prompts read the file and the script runs on the args, so write both from the same values` })
}
const intakeAnswers = () => answersFor('intake').length ? `Owner answers to earlier decision cards: ${JSON.stringify(answersFor('intake'))}. Append each, verbatim, to ${RUN}/ask.md as a block headed "## answer | owner | <its at, or now as ISO with the owner's offset> | card <card id>"; write ${RUN}/answers.json as [{card, answer, at}] (keep earlier answers); ${ANSWER_APPLY}. List where you applied each in answers_applied.` : ''
function keepFingerprints(r, where) {
  if (Number.isInteger(r.baseline_rows) && r.baseline_rows >= 0 && /^[0-9a-f]{64}$/.test(String(r.baseline_sha256 || ''))) BASELINE = { rows: r.baseline_rows, sha: r.baseline_sha256 }
  else GAPS.push({ kind: 'facts', where, severity: 'high', detail: `${where} returned no usable facts baseline fingerprint (baseline_rows ${JSON.stringify(r.baseline_rows)}, baseline_sha256 ${JSON.stringify(r.baseline_sha256)}): the baseline cannot be checked for tampering` })
  if (Number.isInteger(r.intake_manifest_rows) && r.intake_manifest_rows >= 0 && /^[0-9a-f]{64}$/.test(String(r.intake_manifest_sha256 || ''))) INTAKE_MANIFEST = { rows: r.intake_manifest_rows, sha: r.intake_manifest_sha256 }
  else GAPS.push({ kind: 'facts', where, severity: 'high', detail: `${where} returned no usable intake manifest fingerprint (intake_manifest_rows ${JSON.stringify(r.intake_manifest_rows)}, intake_manifest_sha256 ${JSON.stringify(r.intake_manifest_sha256)}): backups of the owner's page cannot be checked for tampering` })
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}[+-]\d{2}:\d{2}$/.test(String(r.started_at || ''))) STARTED_AT = r.started_at
  else GAPS.push({ kind: 'facts', where, severity: 'high', detail: `${where} returned no usable run start (started_at ${JSON.stringify(r.started_at)}): a later change to ${STARTED} cannot be caught` })
}
async function intake() {
  phase('Intake')
  const r = await steered(`${CTX}
STEP S0: read-only history pass and premise check. The orchestrator already saved ${RUN}/ask.md and may have started ${RUN}/constraints.json.
0. Read ${SETTINGS} and return settings_found (false when the file is missing) and settings exactly as the file holds them (goal, reading, audience, targets, exemplars). If ${STARTED} does not exist, create it now (an empty file; its time marks the run start for the skill-proof, owner-OK and backup checks). Never touch, recreate or delete it if it exists.
1. Read the decisions ledger, memory dir, project CLAUDE.md files, the profile, recent transcripts (about 3 weeks), team threads and approved mocks that touch this ask, using the history sources the profile lists. List any source you could not reach.
2. Restate the ask: object, the decision or outcome it serves, audience, surfaces, goal in the owner's words.
3. Ambiguity: blocking=true ONLY if two readings would build different things, or the source material implies a different object than the literal words; then give the one-line question and the readings. Otherwise choose the best reading and state it in restatement.
4. Premise: how the trigger and mechanism work today (code, threads, merged work), the value metric, whether this removes the human from the loop or only reshapes their work, and whether it already exists or was already fixed (check merged work and live behavior).
5. Extract constraints (format instructions, references to copy exactly, stop points, limits, things to keep, things forbidden) with verbatim quotes; agreed scope items with source quotes; facts already set (owner-set dates, prices, approvals: set_by owner or stakeholder and protected=true; measured numbers protected=false); a deadline when the ask or its history names one (ISO time with the owner's time zone, plus the quote); promised handoffs ("X will tell Y"); the threads and artifact links where the requester or stakeholders may add input during the run (channels); items already decided (never ask these again); overlapping open asks on the same system.
${intakeAnswers() ? `6. ${intakeAnswers()}` : ''}
7. Freeze windows and deadlines: write ${FREEZE} as [{kind: "freeze" | "deadline", start, end, quote (the owner's or the calendar's words, verbatim), source, weekday_start?, weekday_end?}] from the profile's freeze calendar, ${RUN}/ask.md, ${RUN}/rules.md and the threads you read ([] when there are none). Every track's deliverables and posts are checked against it (date-check.py events).
Write or merge: ${RUN}/rules.md (standing rules that bind this run), ${RUN}/constraints.json (status open on new items), ${RUN}/scope.json, ${RUN}/facts.json and ${RUN}/prior-rejections.md (the owner's earlier rejection text for this surface, verbatim). Never drop lines the orchestrator wrote. Every facts.json row an owner set carries quote: the owner's words holding the value, verbatim and nothing added (from the ask at intake; after intake, an owner date row is set only by a yes to a date card "Use <date> for <what>?" and carries card: <its id> and quote: <that yes>). If this run redoes existing pages, templates or files and ${RUN}/backup/manifest.json does not list them yet, back them up now, before the baseline: python3 ${TOOLS}/text-audit.py snapshot <files> --out ${RUN}/backup --facts ${RUN}/facts.json (add --base <base branch> for files in a git repo). This is the last moment: once the baseline exists, snapshot --facts is refused and only the backups recorded now count as the owner's page. Then run python3 ${TOOLS}/text-audit.py facts-baseline ${RUN}/facts.json: it records the rows in ${RUN}/facts.baseline.json (append-only; later calls add a date row only when a yes to a date card sets it, it is a measured row with its evidence, or an intake backup holds it) and the trusted backups in ${RUN}/facts.intake-manifest.json, and the self-audit fails if a protected row later disappears or changes without the owner's OK. Return baseline_rows, baseline_sha256, intake_manifest_rows, intake_manifest_sha256 and started_at exactly as it prints them (the orchestrator keeps them: a baseline or intake manifest that later shrinks or changes, or a ${STARTED} whose time changes, fails the run). Last, write the whole object you return to ${RUN}/intake.json (a feedback round reads it instead of redoing this history pass). Edit nothing outside ${RUN}.`, { label: 'intake:history+premise', phase: 'Intake', schema: withAnswerCheck(INTAKE, !!intakeAnswers()) })
  if (!r) throw new Error('gauntlet: the intake agent returned nothing; re-run before building on an unchecked premise')
  checkSettings(r, 'intake')
  if (intakeAnswers()) answeredConstraintsGap(r, 'intake')
  keepFingerprints(r, 'intake')
  log(`reading: ${r.restatement}`)
  if (r.sources_unreachable && r.sources_unreachable.length) log(`history sources not reached: ${r.sources_unreachable.join(', ')}`)
  const atIntake = answersFor('intake')
  const missedAtIntake = unapplied(atIntake, r.answers_applied)
  markApplied(atIntake, missedAtIntake)
  if (missedAtIntake.length) GAPS.push({ kind: 'answers', where: 'intake', severity: 'high', detail: `owner answers not applied at intake: ${missedAtIntake.join(', ')}` })
  if (atIntake.length) log(`${atIntake.length} owner answer(s) apply at intake (no stage, or a stage this template does not know): a resume re-runs every step`)
  if (r.deadline && r.deadline.iso) {
    const t = await steered(`${CTX}
DEADLINE TRIGGERS (G13). The ask has a dated deadline: ${r.deadline.iso} ("${r.deadline.quote}"). Create, in the tracker ${PROFILE} names (tracker.register), a trigger at T-3h and a go/no-go at T-90 minutes that checks CI, review findings, the kill switch and the deploy slot, each with a done_when. Never move or reinterpret the date. Return what you created with tracker ids.`, { label: 'intake:deadline-triggers', phase: 'Intake', schema: TRIGGERS })
    const kinds = new Set(((t && t.created) || []).filter(c => has(c.tracker_id)).map(c => c.kind))
    if (!kinds.has('t-3h') || !kinds.has('t-90')) GAPS.push({ kind: 'deadline', where: 'intake', severity: 'high', detail: `deadline ${r.deadline.iso} lacks ${['t-3h', 't-90'].filter(k => !kinds.has(k)).join(' and ')} trigger(s)` })
  }
  // later prompts carry the intake object: never the settings readback, so an edited setting changes no prompt
  const { settings: _s, settings_found: _f, ...rest } = r
  return rest
}

// ---- feedback-mode intake: a /gauntlet feedback round re-uses the run's saved intake instead of a second 3-week
// history pass (0.6M input-equivalent tokens a round on 2026-12-03). The fingerprints come from the same
// facts-baseline command intake runs; with no saved intake.json, the full intake runs. ----
const RECORDS = { type: 'object', properties: { found: { type: 'boolean' }, intake: { type: 'object' }, settings_found: { type: 'boolean' }, settings: INTAKE.properties.settings,
  baseline_rows: { type: 'number' }, baseline_sha256: { type: 'string' }, intake_manifest_rows: { type: 'number' }, intake_manifest_sha256: { type: 'string' }, started_at: { type: 'string' },
  answers_applied: INTAKE.properties.answers_applied, answered_constraints_exit: { type: 'number' }, answered_constraints_open: { type: 'array', items: { type: 'string' } } },
  required: ['found', 'settings_found', 'settings', 'baseline_rows', 'baseline_sha256', 'intake_manifest_rows', 'intake_manifest_sha256', 'started_at'] }
async function feedbackIntake() {
  phase('Intake')
  const r = await steered(`${CTX}
SAVED INTAKE (feedback round). Do not redo the history pass. 1. Read ${SETTINGS}: return settings_found and settings exactly as the file holds them. 2. Read ${RUN}/intake.json, which this run's intake wrote: found=false when it is missing or not JSON, else found=true and intake = its object unchanged. 3. Run exactly python3 ${TOOLS}/text-audit.py facts-baseline ${RUN}/facts.json and return baseline_rows, baseline_sha256, intake_manifest_rows, intake_manifest_sha256 and started_at exactly as it prints them. Never touch ${STARTED}.${intakeAnswers() ? ` 4. ${intakeAnswers()}` : ''} Edit nothing outside ${RUN}.`, { label: 'intake:saved', phase: 'Intake', schema: withAnswerCheck(RECORDS, !!intakeAnswers()), effort: 'low' })
  if (!r || !r.found || !r.intake || typeof r.intake !== 'object') { log(`no saved intake in ${RUN}/intake.json: running the full intake`); return intake() }
  checkSettings(r, 'intake:saved')
  keepFingerprints(r, 'intake:saved')
  if (intakeAnswers()) answeredConstraintsGap(r, 'intake:saved')
  const missed = unapplied(answersFor('intake'), r.answers_applied)
  markApplied(answersFor('intake'), missed)
  if (missed.length) GAPS.push({ kind: 'answers', where: 'intake:saved', severity: 'high', detail: `owner answers not applied at intake: ${missed.join(', ')}` })
  const { settings: _s, settings_found: _f, ...saved } = r.intake
  const it = { ...saved, ambiguity: (saved.ambiguity && typeof saved.ambiguity === 'object') ? saved.ambiguity : { blocking: false, question: '' } }
  log(`feedback round: re-used the saved intake (${it.restatement || 'no restatement'})`)
  return it
}
const runIntake = () => (FEEDBACK.length ? feedbackIntake() : intake())

// ---- owner answers for a later stage: applied right before that stage, so every step before it stays cached on resume ----
const APPLIED = { type: 'object', properties: { answers_applied: { type: 'array', items: { type: 'object', properties: { card: { type: 'string' }, applied_to: { type: 'array', items: { type: 'string' } } }, required: ['card', 'applied_to'] } }, summary: { type: 'string' }, answered_constraints_exit: { type: 'number' }, answered_constraints_open: { type: 'array', items: { type: 'string' } } }, required: ['answers_applied', 'summary', 'answered_constraints_exit'] }
// also: stages whose own step never runs in this mode (a feedback round has no stop or frame step; a full run has no
// feedback round), applied here instead so no answer is dropped; the audit records any card that was never applied
const APPLIED_CARDS = new Set()
const markApplied = (answers, missed) => answers.forEach(a => { if (!missed.includes(String(a && a.card))) APPLIED_CARDS.add(String(a && a.card)) })
async function applyAnswers(stage, phaseName, also = []) {
  const mine = [...(stage === 'intake' ? [] : answersFor(stage)), ...also.filter(x => x !== 'intake' && x !== stage).flatMap(answersFor)]
  if (!mine.length) return null
  const r = await steered(`${CTX}
OWNER ANSWERS for the ${stage} stage: ${JSON.stringify(mine)}. They answer decision cards this run put to the owner (each answer's stage says where its card was raised). Append each answer not yet in ${RUN}/ask.md, verbatim, as a block headed "## answer | owner | <its at, or now as ISO with the owner's offset> | card <card id>"; merge each into ${RUN}/answers.json as {card, answer, at, stage} (keep earlier answers); ${ANSWER_APPLY}. Every later step reads ${RUN}/answers.json. List where you applied each in answers_applied. Edit nothing outside ${RUN}.`, { label: `answers:${stage}`, phase: phaseName, schema: APPLIED })
  answeredConstraintsGap(r, `answers:${stage}`)
  const missed = unapplied(mine, r && r.answers_applied)
  markApplied(mine, missed)
  if (missed.length) GAPS.push({ kind: 'answers', where: `answers:${stage}`, severity: 'high', detail: `owner answers for the ${stage} stage not applied: ${missed.join(', ')}` })
  log(`${mine.length} owner answer(s) applied at the ${stage} stage; every step before it replays from cache on resume`)
  return r
}

// ---- stakeholder channels: fold new input into ask.md; material input stops the run for steering ----
async function channelCheck(it, phaseName) {
  const chans = [...new Set([...((it && it.channels) || []), ...(Array.isArray(A.channels) ? A.channels : [])])]
  if (!chans.length) return null
  const c = await steered(`${CTX}
CHANNEL CHECK (${phaseName}). Read these threads and artifact comment streams for input added since the run started (compare with ${RUN}/ask.md): ${chans.join(', ')}. Append every new owner or stakeholder message to ${RUN}/ask.md verbatim, each as its own block headed "## follow-up | owner | <message time, ISO with offset> | <link>" (or "stakeholder (<name>)" for anyone else; never mark a stakeholder or an agent as owner). material=true when it changes the object, scope, surface, a constraint or a fact the run relies on. Read-only elsewhere.`, { label: `channels:${phaseName}`, phase: phaseName, schema: CHAN, effort: 'low' })
  const mat = ((c && c.new_items) || []).filter(x => x.material)
  if (!mat.length) return null
  log(`new material input in ${phaseName}: steer before going on`)
  return { status: 'STEER', new_input: mat, runDir: RUN, next: 'New owner or stakeholder input changes the work. It is in ask.md. Edit workflow.js in the run folder if the steps change, then re-invoke with resumeFromRunId.' }
}

// ---- paid steps: state the measured cost first; run only inside the cap or with the owner's OK ----
async function costGate(label, what, phaseName) {
  const est = await steered(`${CTX}
COST ESTIMATE before a paid step (${what}). Read-only: generate nothing. Use the provider's own pricing or the last provider-reported cost in this run folder or the profile; units, cost per unit and total. Write ${RUN}/cost/${label}.json.`, { label: `cost:${label}`, phase: phaseName, schema: COST, effort: 'low' })
  const total = est ? est.total_usd : null
  const okd = A.costOk === true || (Array.isArray(A.costOk) && A.costOk.includes(label))
  const inCap = SPEND_CAP !== null && total !== null && SPENT_USD + total <= SPEND_CAP
  log(`cost before ${label}: ${total === null ? 'unknown' : `$${total.toFixed(2)}`} (${est ? est.basis : 'no estimate'})${SPEND_CAP !== null ? `; cap $${SPEND_CAP}, spent $${SPENT_USD.toFixed(2)}` : ''}`)
  if (okd || inCap) { SPENT_USD += total || 0; return null }
  return { status: 'AWAITING_COST_OK', step: label, cost: est, runDir: RUN, next: `Tell the owner the cost of "${label}" ($${total === null ? '?' : total.toFixed(2)}, ${est ? est.basis : 'no estimate'}). On OK, re-invoke with resumeFromRunId and costOk: ["${label}"] (or a budgetUsd that covers it).` }
}

// ---- G4 calibration: the profile's accepted/rejected set, scored blind; checked here, not by the agent ----
async function calibrate(lenses, phaseName = 'Judge') {
  if (A.calibrate === false) { OWNER_PICK = OWNER_PICK || 'calibration skipped by args'; log('calibration skipped by args: the owner picks'); return new Set(lenses.map(l => l.key)) }
  const set = A.calibration ? JSON.stringify(A.calibration) : `the calibration set in ${PROFILE}`
  const res = await fan(lenses.map(l => () => steered(`${CTX}
CALIBRATION for lens ${l.key}. You are ${l.who}
Calibration set: ${set}. For each artifact: resolve its path (exists=false when the file is missing; never substitute another file), open it at full size, and score it 0-10 blind to its label as if it were the work under review. Return every item with its expected label. Read-only.`, { label: `calibrate:${l.key}`, phase: phaseName, schema: CALIB })), 'calibration', phaseName)
  const advisory = new Set()
  res.forEach((c, i) => {
    const key = lenses[i].key
    const items = ((c && c.items) || []).filter(x => x.exists && typeof x.score === 'number')
    const acc = items.filter(x => x.expected === 'accepted'), rej = items.filter(x => x.expected === 'rejected')
    if (acc.length < 2 || rej.length < 2) { advisory.add(key); log(`calibration: ${key} has ${acc.length} accepted and ${rej.length} rejected artifacts on disk (need 2 and 2); its scores are advisory and the owner picks`); return }
    const ok = Math.min(...acc.map(x => x.score)) > Math.max(...rej.map(x => x.score))
    if (!ok) { advisory.add(key); log(`calibration: ${key} misranked the set; its scores are advisory and the owner picks`) }
  })
  if (advisory.has(LENS.owner.key)) OWNER_PICK = 'the owner-rubric lens is uncalibrated or misranked the calibration set'
  return advisory
}

// ---- S4 judge panel over options: tally, winner, grafts, tie detection ----
async function judgePanel(options, judges, phaseName, advisory) {
  const res = (await fan(judges.map(j => () => step(`${CTX}
JUDGE. You are ${j.who}
Read ${RUN}/ask.md, ${RUN}/constraints.json, ${RUN}/prior-rejections.md and ${RUN}/brief.md first. Judge each option IN CONTEXT (the whole page or the whole message at real size), never an isolated component. Open every image.
Options:
${options.map(o => `- ${o.key}: ${o.where}`).join('\n')}
Score every option 0-10 against the brief, the exemplars and today's version. Name the best, its must-fix list, and grafts worth taking from the others. Read-only.`, { label: `judge:${j.key}`, phase: phaseName, schema: PANEL, roles: j.roles || [] })), 'judge', phaseName))
    .map((p, i) => p ? { ...p, lensKey: judges[i].key } : null).filter(Boolean)
  const counted = res.filter(p => !(advisory && advisory.has(p.lensKey)))
  const basis = counted.length ? counted : res
  const tally = {}
  basis.forEach(p => p.scores.forEach(s => { tally[s.option] = (tally[s.option] || 0) + s.score }))
  const ranked = Object.entries(tally).map(([k, v]) => [k, v / Math.max(1, basis.length)]).sort((a, b) => b[1] - a[1])
  const close = ranked.length > 1 && (ranked[0][1] - ranked[1][1]) <= 0.5
  log(`panel: ${ranked.map(([k, v]) => `${k}=${v.toFixed(2)}`).join(' ')}${close ? ' (top two within 0.5: decision card with a default)' : ''}${counted.length ? '' : ' (every lens advisory)'}`)
  return { res, ranked, winner: ranked.length ? ranked[0][0] : (options[0] && options[0].key), close, advisoryOnly: !counted.length, grafts: res.flatMap(p => p.grafts), mustFix: res.flatMap(p => p.must_fix) }
}

// ---- S6 bounded fix and re-gate loop (loops.md) ----
// o: { name, target, lenses[{key, who, roles?, require?, measures?}], minScore, ownerMin, extraPass(xs[{key, v}]) -> bool,
//      fixers[{key, scope}], fixRoles[], refute, reframe, fixNote, cap, advisory: Set }
// Hard measures are judged here from value and limit, never from the lens's own ok flag (F5: an agent reported
// agent_dates 2 with ok:true). Default: the limit is 0 and value must not exceed it. MEASURE_RULES fixes other
// limits (a lens may fix its own with limits: {name: max}); 'brief' measures take their limit from brief.md, read by
// text-audit.py brief-limits (never the lens's own limit: F5, words_total {value 2400, limit 2400}); 'min' measures
// must reach their limit.
const MEASURE_RULES = {
  first_screen_words: { max: FIRST_SCREEN }, post_lines: { max: 4 },
  words_total: { brief: true }, phone_screens: { brief: true, cap: PHONE_MAX }, off_palette: { brief: true }, signature_lost: { max: 0 },
  rendered_in_real_page: { min: 1 }, added_height_measured: { min: 1 }, real_data: { min: 1 }, desktop_first: { min: 1 },
  arrived: { min: 1 }, inbox_renders: { min: 4 }, pages_checked: { min: 1, brief: true },
}
let BRIEF_LIMITS = null   // {name: number} from text-audit.py brief-limits; a later read may lower a limit, never raise it
const LIMITS_SCHEMA = { type: 'object', properties: { exit_code: { type: 'number' }, limits: { type: 'object', properties: { words_total: { type: 'number' }, phone_screens: { type: 'number' }, off_palette: { type: 'number' }, pages_checked: { type: 'number' } } }, missing: { type: 'array', items: { type: 'string' } }, cmd: { type: 'string' } }, required: ['exit_code', 'limits', 'missing', 'cmd'] }
async function briefLimits(tag) {
  const r = await steered(`${CTX}
BRIEF LIMITS (F5). Read-only. Run exactly: python3 ${TOOLS}/text-audit.py brief-limits ${RUN}/brief.md --out ${RUN}/review/brief-limits-${tag}.json
Return its exit code, and limits and missing copied unchanged from the JSON it prints. Change nothing.`, { label: `brief-limits:${tag}`, phase: 'Gate', schema: LIMITS_SCHEMA, effort: 'low' })
  if (!r) return BRIEF_LIMITS
  const next = { ...(BRIEF_LIMITS || {}) }
  Object.entries(r.limits || {}).forEach(([k, v]) => {
    if (!Number.isFinite(Number(v))) return
    if (has(next[k]) && Number(v) > next[k]) log(`brief limit ${k} rose from ${next[k]} to ${v} during the run; the gate keeps ${next[k]} (only the owner raises a budget)`)
    else next[k] = Number(v)
  })
  BRIEF_LIMITS = next
  if ((r.missing || []).length) log(`brief.md sets no ${r.missing.join(', ')} (write the line, e.g. "Word budget: N")`)
  return BRIEF_LIMITS
}
function measureProblem(n, m, limits) {
  const rule = (limits && has(limits[n])) ? { max: Number(limits[n]) } : (MEASURE_RULES[n] || { max: 0 })
  const val = Number(m.value)
  if (m.value === null || m.value === undefined || m.value === '' || !Number.isFinite(val)) return `measure ${n} has no numeric value (${JSON.stringify(m.value)})`
  let lim = has(rule.min) ? rule.min : rule.max
  if (rule.brief) {
    const bl = (BRIEF_LIMITS && has(BRIEF_LIMITS[n])) ? Number(BRIEF_LIMITS[n]) : null
    if (bl === null && !has(rule.min)) return `measure ${n}=${val}: ${RUN}/brief.md sets no limit for it (text-audit.py brief-limits; write the line, e.g. "Word budget: N"); the lens's own limit (${JSON.stringify(m.limit)}) does not count`
    lim = bl === null ? rule.min : (has(rule.min) ? Math.max(bl, rule.min) : bl)
  }
  if (has(rule.cap) && lim > rule.cap) return `measure ${n} limit ${lim} is over the ceiling ${rule.cap} (only the owner raises it: re-invoke with phoneScreensMax after the owner's quoted OK)`
  if (has(rule.min) ? val < lim : val > lim) return `measure ${n}=${val} ${has(rule.min) ? `< ${lim}` : `> ${lim}`}`
  if (m.ok === false) return `measure ${n}=${val}: the lens marked it failed`
  return null
}
// every failed hard check of a lens, keyed by the field or measure it is about, so the same check keeps one ledger id
// across rounds; value is the measure's number when it has one, up is true when a higher value is better
function lensChecks(l, v) {
  const p = []
  ;(l.require || []).forEach(f => { const x = v[f]; if (x === false || !has(x)) p.push({ key: `field-${f}`, text: `${f} missing or false`, value: null }); else if (/side_by_side$/.test(f) && !(isArtifact(x) && /\.png$/i.test(String(x).trim()))) p.push({ key: `field-${f}`, text: `${f} is not a PNG path (${String(x).slice(0, 60)}): make it with annotate.mjs --sbs`, value: null }) })
  ;(l.measures || []).forEach(n => {
    const m = (v.measures || []).find(z => z.name === n)
    if (!m) { p.push({ key: `measure-${n}`, text: `measure ${n} not reported`, value: null }); return }
    const why = measureProblem(n, m, l.limits)
    const rule = (l.limits && has(l.limits[n])) ? {} : (MEASURE_RULES[n] || {})
    if (why) p.push({ key: `measure-${n}`, text: why, value: Number.isFinite(Number(m.value)) && m.value !== null && m.value !== '' ? Number(m.value) : null, up: has(rule.min) })
  })
  return p
}
function lensProblems(l, v) { return lensChecks(l, v).map(c => c.text) }
// one owning lens per shared measure: when the owner lens is in the same gate, no other lens re-runs that tool or
// reports that number (2026-12-03 audit: words and screens were counted by readability and owner-rubric, the palette
// by brand-g3 and craft, text lint in three lenses, headings by nothing-lost and feedback-notes). Other lenses read the
// owner's last result; a lens that owns no measure keeps its own judgement.
const MEASURE_OWNER = { words_total: 'readability', first_screen_words: 'readability', phone_screens: 'readability', off_palette: 'brand-g3', banned_hits: 'brand-g3', lint_hits: 'render-lint', missing_headings: 'nothing-lost' }
// what each owner lens reports itself: ownership moves a measure only to an owner that reports it
const LENS_MEASURES = { readability: ['words_total', 'first_screen_words', 'phone_screens'], 'brand-g3': ['off_palette', 'banned_hits'], 'render-lint': ['lint_hits'], 'nothing-lost': ['missing_headings'] }
const OWNED_WHAT = { readability: 'word counts, first-screen words and phone screens (text-audit.py words and screens)', 'brand-g3': 'palette, banned fonts and banned tropes (brand-check.py)', 'render-lint': 'text lint (text-audit.py lint) and render lint', 'nothing-lost': 'the heading diff against the backup (text-audit.py headings)' }
// ownership applies only among the lenses that judge the gate's shared deliverable; a lens on another target (build's
// plan-dates lens lints PR bodies and plan docs) keeps its measures
const SHARED_TARGET = new Set(['readability', 'render-lint', 'brand-g3', 'nothing-lost', 'owner-rubric', 'craft', 'cold-reader', 'feedback-notes', 'real-context', 'evidence', 'copy-cro', 'intent', 'goal-fidelity'])
function scopeMeasures(l, present) {
  if (!SHARED_TARGET.has(l.key)) return l
  const ms = (l.measures || []).filter(n => !MEASURE_OWNER[n] || MEASURE_OWNER[n] === l.key || !present.has(MEASURE_OWNER[n]) || !(LENS_MEASURES[MEASURE_OWNER[n]] || []).includes(n))
  return ms.length === (l.measures || []).length ? l : { ...l, measures: ms }
}
function ownedNote(key, present, last) {
  const owners = Object.keys(OWNED_WHAT).filter(k => k !== key && present.has(k))
  if (!owners.length) return ''
  const nums = owners.map(k => `${k}: ${JSON.stringify(((last[k] && last[k].measures) || []).filter(m => MEASURE_OWNER[m.name] === k).map(m => ({ name: m.name, value: m.value })))}`).join('; ')
  return `
OWNED MEASURES (this overrides any instruction above to run them): in this gate ${owners.map(k => `${k} measures ${OWNED_WHAT[k]}`).join('; ')}. Do not run those tools or report those numbers yourself; when one matters to your verdict, cite the owning lens's last result: ${last.__round ? nums : '(none yet this gate: leave those numbers to the owning lens)'}.`
}
async function gateLoop(o) {
  // minCap: a gate whose findings the run can fix itself (a spec) keeps fixing past a small maxRounds or size s
  const cap = Math.max(o.minCap || 1, Math.min(CAP, o.cap || CAP))
  if (o.lenses.some(l => (l.measures || []).some(n => (MEASURE_RULES[n] || {}).brief))) await briefLimits(String(o.name).replace(/\W+/g, '-'))
  const ledger = new Map()
  const history = []
  const advisory = o.advisory || new Set()
  const isBlocking = f => BLOCK_SEV.includes(f.severity)
  let best = -Infinity, lastBlocking = Infinity, flat = 0, status = 'BLOCKED', stopReason = 'cap'
  let complianceFixed = false   // once a compliance finding is fixed, a visual judge joins every later round (#70)
  const last = {}   // each lens's last result, so non-owners cite the owner's measures
  for (let round = 1; round <= cap; round++) {
    const listed = (complianceFixed && !o.lenses.some(l => l.key === LENS.complianceVisual.key)) ? [...o.lenses, LENS.complianceVisual] : o.lenses
    const present = new Set(listed.map(l => l.key))
    const lenses = listed.map(l => scopeMeasures(l, present))
    const raw = await fan(lenses.map(l => () => step(`${CTX}
GATE ${o.name} | round ${round} of ${cap} | lens ${l.key}
You are ${l.who}
Target: ${o.target}
Read-only: edit nothing outside ${RUN}/review/. Judge the artifact itself (open the PNGs, load the page, run the code), not notes about it.
Your earlier findings to re-check on the artifact (one prior_checks entry each; fixed=true only with evidence you saw; a disputed item is resolved when the fixer's evidence holds):
${JSON.stringify([...ledger.values()].filter(f => f.lens === l.key && ['open', 'pending'].includes(f.status)).map(f => ({ id: f.id, severity: f.severity, where: f.where, problem: f.problem, status: f.status, fixer_note: f.note || '' })))}
Raise NEW findings only with evidence (file:line, PNG path, log line or quote), severity from the enum only; set kind "compliance" on legal, regulatory or disclosure findings. Score 0-10.${(l.require || []).length ? ` Required fields: ${l.require.join(', ')}.` : ''}${(l.measures || []).length ? ` Required measures (name, value, limit, ok, cmd): ${l.measures.join(', ')}.` : ''}${ownedNote(l.key, present, last)}${o.findingNote ? `\n${o.findingNote}` : ''}`, { label: `gate:${o.name}:${l.key}:r${round}`, phase: 'Gate', schema: GATE, roles: l.roles || [] })), `gate:${o.name}:r${round}`, 'Gate')
    raw.forEach((v, i) => {
      if (!v) return
      const lk = lenses[i].key
      ;(v.prior_checks || []).forEach(c => {
        const f = ledger.get(c.id)
        if (!f || f.lens !== lk || f.check) return   // hard checks are settled by the check itself, below
        f.status = c.fixed ? (f.disputed ? 'refuted' : 'fixed') : 'open'
        f.verified_by = `${lk}:r${round}`
        if (!c.fixed) f.note = `still open: ${c.evidence}`
      })
    })
    const fresh = []
    raw.forEach((v, i) => {
      if (!v) return
      const l = lenses[i]
      ;(v.findings || []).forEach(f => fresh.push({ ...f, id: `${l.key}-r${round}-${f.id}`, lens: l.key, round, status: 'open' }))
      // a missing required field or a failed hard measure is a finding, not a note. It keeps one id across rounds, so
      // a check that still fails is the same finding, not a new one each round. flat counts the fix rounds in a row that
      // left its value unmoved (a move resets it); at 2 the check is stuck and goes to the owner (deferred, still blocking
      // PASS) instead of buying another fix round and full panel (2026-12-03: words_total 3588 -> 3720 and off_palette
      // 705 -> 796 under a touch-list that forbade the cuts; one flat round is too few: phone_screens 49 -> 49 passed on
      // the next). A check that passes again is fixed, checked mechanically; one that fails again after passing starts
      // over with fresh fix rounds.
      const failing = new Set()
      lensChecks(l, v).forEach(c => {
        const id = `${l.key}-req-${c.key}`
        failing.add(id)
        const old = ledger.get(id)
        if (!old) { fresh.push({ id, check: c.key, value: c.value, tries: 0, seen: 0, flat: 0, severity: 'high', where: o.target, evidence: `lens ${l.key} round ${round}`, problem: `hard check failed: ${c.text}`, fix: 'make the check pass on the artifact itself', lens: l.key, round, status: 'open' }); return }
        const numeric = c.value !== null && old.value !== null && old.value !== undefined
        const moved = numeric && (c.up ? c.value > old.value : c.value < old.value)
        old.problem = `hard check failed: ${c.text}`
        old.evidence = `lens ${l.key} round ${round}`
        old.verified_by = `${l.key}:r${round}`
        if (['fixed', 'refuted'].includes(old.status)) {
          // it passed before and fails again: a regression gets fresh fix rounds before it can go to the owner
          Object.assign(old, { status: 'open', stuck: false, tries: 0, seen: 0, flat: 0, note: `failed again after passing (now ${c.value === null ? 'failing' : c.value})` })
        } else if (old.status !== 'deferred') {
          const fixRan = (old.tries || 0) > (old.seen || 0)
          if (moved) old.flat = 0
          else if (numeric && fixRan) old.flat = (old.flat || 0) + 1
          if (old.flat >= 2) { old.status = 'deferred'; old.stuck = true; old.note = `stuck: ${old.flat} fix rounds in a row left it unmoved (now ${c.value}); it needs the owner's call or a different approach` }
          else { old.status = 'open'; old.note = numeric ? `${old.value} -> ${c.value}, still failing` : (old.note || '') }
        }
        old.seen = old.tries || 0
        old.value = c.value
      })
      ledger.forEach(f => { if (f.lens === l.key && f.check && !failing.has(f.id) && !['fixed', 'refuted'].includes(f.status)) { f.status = 'fixed'; f.verified_by = `${l.key}:r${round} (the check passes)` } })
    })
    if (o.refute && fresh.length) {
      const vv = await steered(`${CTX}
SKEPTIC: try hard to REFUTE each finding below by checking the actual artifact or code. real=true only if the problem truly happens as described. Hard-check findings (ids containing "-req") are refuted only by a passing re-run of the named check. Read-only.
${JSON.stringify(fresh.map(f => ({ id: f.id, severity: f.severity, where: f.where, evidence: f.evidence, problem: f.problem })))}`, { label: `refute:${o.name}:r${round}`, phase: 'Gate', schema: VERDICTS })
      const vm = new Map(((vv && vv.verdicts) || []).map(x => [x.id, x]))
      fresh.forEach(f => { const x = vm.get(f.id); if (x && x.real === false) { f.status = 'refuted'; f.verified_by = `skeptic:r${round}`; f.note = x.reason } })
    }
    fresh.forEach(f => ledger.set(f.id, f))

    const got = raw.map((v, i) => v ? { key: lenses[i].key, lens: lenses[i], v } : null).filter(Boolean)
    got.forEach(x => { last[x.key] = x.v }); last.__round = round
    const scored = got.filter(x => !advisory.has(x.key))
    const missing = lenses.length - got.length
    const all = [...ledger.values()]
    const blockingOpen = all.filter(f => isBlocking(f) && LIVE.includes(f.status))
    const minScore = scored.length ? Math.min(...scored.map(x => x.v.score)) : 0
    // the owner bar never drops: an advisory owner proxy still has to clear it, and the owner then picks or approves
    const hasOwner = o.lenses.some(l => l.key === LENS.owner.key)
    const ownerX = got.find(x => x.key === LENS.owner.key)
    const ownerOk = !hasOwner || (!!ownerX && ownerX.v.score >= (o.ownerMin || o.minScore))
    if (hasOwner && advisory.has(LENS.owner.key)) OWNER_PICK = OWNER_PICK || 'the owner-rubric lens is advisory this run'
    const reqOk = got.every(x => lensProblems(x.lens, x.v).length === 0)
    const extraOk = o.extraPass ? o.extraPass(got) : true
    const count = s => all.filter(f => f.severity === s && LIVE.includes(f.status)).length
    history.push({ round, minScore, owner: ownerX ? ownerX.v.score : null, blocking: blockingOpen.length, missing, scores: got.map(x => [x.key, x.v.score]) })
    const stuck = all.filter(f => f.stuck && f.status === 'deferred')
    log(`${o.name} r${round}: min ${minScore}${ownerX ? `, owner ${ownerX.v.score}${advisory.has(LENS.owner.key) ? ' (advisory)' : ''}` : ''}, open c/h/m/l ${['critical', 'high', 'medium', 'low'].map(count).join('/')}${missing ? `, ${missing} lens(es) returned nothing` : ''}${stuck.length ? `, stuck checks to the owner: ${stuck.map(f => f.check).join(', ')}` : ''}`)
    // o.onRound: a caller hook after each judged round (the feedback round sends its preview once its safety lenses pass)
    if (o.onRound) await o.onRound({ round, got, ledger: all, clean: key => { const x = got.find(g => g.key === key); return !!x && lensProblems(x.lens, x.v).length === 0 && !all.some(f => f.lens === key && isBlocking(f) && LIVE.includes(f.status)) } })

    if (missing === 0 && blockingOpen.length === 0 && minScore >= o.minScore && ownerOk && reqOk && extraOk) {
      status = all.some(f => LIVE.includes(f.status)) ? 'PASS_WITH_RESIDUALS' : 'PASS'
      stopReason = 'passed'
      break
    }
    const scoreFlat = minScore < o.minScore && (minScore - best) < 0.25
    const blockFlat = blockingOpen.length > 0 && blockingOpen.length >= lastBlocking
    flat = (round > 1 && (scoreFlat || blockFlat)) ? flat + 1 : 0
    best = Math.max(best, minScore)
    lastBlocking = blockingOpen.length
    if (flat >= 2) { stopReason = 'plateau'; log(`${o.name}: two flat rounds, stopping with residuals`); break }
    if (blockingOpen.length > 0 && blockingOpen.every(f => f.status === 'deferred')) { stopReason = 'owner'; log(`${o.name}: every remaining blocker needs an owner decision`); break }
    if (round === cap) { stopReason = 'cap'; log(`${o.name}: reached the round cap`); break }

    const todo = all.filter(f => ['open', 'pending'].includes(f.status)).sort((a, b) => SEV_ORDER[a.severity] - SEV_ORDER[b.severity])
    const reasons = []
    if (minScore < o.minScore) reasons.push(`Scores are below the bar (${minScore} < ${o.minScore}). Weakest lenses: ${scored.filter(x => x.v.score < o.minScore).map(x => `${x.key} ${x.v.score}: ${x.v.summary}`).join(' | ')}`)
    if (!ownerOk) reasons.push(`The owner-rubric lens is below ${o.ownerMin || o.minScore}: ${ownerX ? ownerX.v.summary : 'it returned nothing'}`)
    if (!extraOk) reasons.push(`A lens-specific pass condition failed (${o.extraNote || 'see the lens summaries'}): ${got.map(x => `${x.key}: pass=${x.v.pass}, beats_exemplars=${x.v.beats_exemplars}, beats_today=${x.v.beats_today}, excitement=${x.v.excitement}, far_better=${x.v.far_better}; ${x.v.summary}`).join(' | ')}`)
    const passNote = reasons.join('\n')
    if (!todo.length && !passNote) continue
    const mode = flat >= 1 ? 'REFRAME' : 'FIX'
    const fixers = (o.fixers && o.fixers.length) ? o.fixers : [{ key: 'main', scope: 'the whole artifact' }]
    const owns = (fx, f) => (f.surface || f.where || '').toLowerCase().includes(fx.key.toLowerCase())
    const assign = fx => fixers.length === 1 ? todo : todo.filter(f => owns(fx, f) || (fx === fixers[0] && !fixers.some(g => owns(g, f))))
    const runFixers = GATE_KIND === 'code' ? (t => suiteFan(t, `fix:${o.name}:r${round}`, 'Fix')) : (t => parallel(t))
    const reports = await runFixers(fixers.map(fx => () => {
      const mine = assign(fx)
      if (!mine.length && !passNote) return Promise.resolve(null)
      return step(`${CTX}
${mode === 'REFRAME'
    ? `REFRAME round: the last round was flat. Do not patch. Bring new input and restructure the weakest parts: ${o.reframe || 'real data, a new lens, first principles, the recipient real numbers, an exemplar not yet used'}. Keep everything protected.`
    : 'FIX round.'}
You are the ONLY fixer for ${fx.scope}. Fix EVERY finding below; severity only sets the order. Fix the wording and keep the feature; never cut scope, delete protected facts or drop content to make a finding go away. Hard-check findings are fixed only when the named check passes when you re-run it. If a finding is wrong, put it in disputed with evidence. If it truly needs an owner decision, put it in needs_owner with the options.
Keep every item in ${RUN}/constraints.json. Re-render, open every PNG, and append what you did to ${RUN}/ledger.json.
${passNote}
${o.fixNote || ''}
Findings:
${JSON.stringify(mine.map(f => ({ id: f.id, severity: f.severity, where: f.where, evidence: f.evidence, problem: f.problem, fix: f.fix })))}`, { label: `fix:${o.name}:${fx.key}:r${round}`, phase: 'Fix', schema: FIXREPORT, roles: o.fixRoles || [] })
    }))
    todo.forEach(f => { if (f.check) f.tries = (f.tries || 0) + 1 })
    reports.filter(Boolean).forEach(rep => {
      ;(rep.fixed || []).forEach(x => { const f = ledger.get(x.id); if (f && LIVE.includes(f.status)) { f.status = 'pending'; f.note = x.how; if (f.kind === 'compliance') complianceFixed = true } })
      ;(rep.disputed || []).forEach(x => { const f = ledger.get(x.id); if (f && LIVE.includes(f.status)) { f.status = 'pending'; f.disputed = true; f.note = x.evidence } })
      ;(rep.needs_owner || []).forEach(x => { const f = ledger.get(x.id); if (f && LIVE.includes(f.status)) { f.status = 'deferred'; f.note = `${x.why} | options: ${x.options}`; if (x.hard) f.hard = x.hard } })
    })
  }
  const all = [...ledger.values()]
  const n = s => all.filter(f => f.status === s).length
  const counts = { found: all.length, fixed: n('fixed'), refuted: n('refuted'), deferred: n('deferred'), open: n('open') + n('pending') }
  if (counts.fixed + counts.refuted + counts.deferred + counts.open !== counts.found) throw new Error(`gauntlet: ${o.name} ledger arithmetic broken`)
  const residuals = all.filter(f => LIVE.includes(f.status))
  // owner residuals: a fixer said the finding needs an owner decision. Every other residual is one the run can still fix.
  const ownerResiduals = residuals.filter(f => f.status === 'deferred')
  const fixableResiduals = residuals.filter(f => f.status !== 'deferred')
  log(`${o.name}: ${status} (${stopReason}) | found ${counts.found} = fixed ${counts.fixed} + refuted ${counts.refuted} + deferred ${counts.deferred} + open ${counts.open}`)
  return { name: o.name, status, stopReason, rounds: history.length, history, counts, residuals, ownerResiduals, fixableResiduals, ledger: all }
}

// ---- BLOCKED residuals, taste ties and owner picks become decision cards (decision pack) ----
// stage: where the owner's answers apply on the next invocation (an ANSWER_STAGES entry; otherwise intake). Every card
// comes back stamped with it, so the orchestrator returns answers as {card, answer, at, stage} and a resume replays every
// step before that stage from cache. Items the writer resolves itself come back in resolved; an item neither carded nor
// resolved gets a plain card built from the item itself, so a blocked run never reaches the owner with zero cards.
// settle mode (opts.settle, used where a run would otherwise stop before building): the writer first settles every item
// it can from the owner's standing sources and quotes the line; an item with a clear, reversible recommended pick is
// taken and logged as a non-blocking owner question; only an item that is irreversible or spends money, changes a price,
// messages customers or weakens privacy or security, AND that no source settles, stays a blocking card (2026-12-08: two
// real runs stopped five times on cards that a written source or an obvious, switchable pick already answered).
const HARD = ['irreversible', 'spends_money', 'changes_price', 'messages_customers', 'weakens_privacy_security']
const OWNER_QUESTIONS = []   // picks a run took without the owner: shown on the review page, never blocking
const CARD_SCHEMA = { ...CARDS, properties: { ...CARDS.properties,
  cards: { ...CARDS.properties.cards, items: { ...CARDS.properties.cards.items, properties: { ...CARDS.properties.cards.items.properties, covers: { type: 'array', items: { type: 'string' } },
    hard: { type: 'string', enum: [...HARD, 'none'] }, sources_checked: { type: 'array', items: { type: 'string' } } } } },
  resolved: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, how: { type: 'string' }, source: { type: 'string' }, quote: { type: 'string' } }, required: ['id', 'how', 'source'] } },
  taken: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, pick: { type: 'string' }, reversible_by: { type: 'string' }, alternative: { type: 'string' } }, required: ['id', 'pick', 'reversible_by'] } } } }
const STANDING_SOURCES = `${RUN}/rules.md, ${RUN}/answers.json, ${RUN}/ledger.json, the owner's quoted words in ${RUN}/ask.md (every owner block and every quote an orchestrator block carries), the text of the tickets or issues the run targets (in ${RUN}/ask.md, ${RUN}/scope.json and ${RUN}/ground-truth/; read the tracker when its tools are available), the owner profile ${PROFILE}, every CLAUDE.md that applies (user-wide and per repo), and the memory dirs (~/.claude/projects/*/memory/, including any decisions ledger there)`
const itemKey = (x, k) => String((x && x.id) || `item-${k + 1}`)
function fallbackCard(x, key, stage) {
  const it = x || {}
  const [why, opts] = String(it.note || '').split('| options:').map(t => (t || '').trim())
  return {
    id: `${stage}-${key}`, question: String(it.question || it.problem || 'Decide this open item'),
    what_happens: why || String(it.fix || 'the run applies the answer and continues'), pick: String(it.default || it.fix || opts || 'the recommended option in the ledger'),
    alternative: opts || 'keep it as it is', source: String(it.where || it.evidence || `${RUN}/ledger.json`),
    default: String(it.default || 'hold this item; nothing else waits on it'), deadline: '(the profile decision timer from now)', fallback: true, covers: [key],
  }
}
// blocks: in settle mode a card is a reversible pick only when the writer marked it hard "none"; a fallback card (the writer
// said nothing) or a card with no class, an empty one or one outside the enum blocks, so a writer that skips or garbles the
// field never lets a money or privacy call through silently
const cardBlocks = (c, settle) => !settle || !!c.fallback || c.hard !== 'none'
async function decisionCards(items, why, stage, opts = {}) {
  const st = ANSWER_STAGES.includes(stage) ? stage : 'intake'
  const settle = opts.settle === true
  if (!items.length) return { cards: [], blocking: [], resolved: [], taken: [], stage: st }
  const label = `decision-cards:${why.split(/[;:]/)[0].replace(/\W+/g, '-')}`
  const keyed = items.map((x, k) => ({ x, key: itemKey(x, k) }))
  const settleText = settle
    ? `SETTLE BEFORE YOU ASK. A run stops for the owner only on a true owner-only call that no written source settles. For each item, in this order:
1. Settled: read the standing sources (${STANDING_SOURCES}). When one settles the item, put it in resolved with the source (path and line, or link) and quote (the line, word for word), and append to ${RUN}/ask.md a block "## settled | orchestrator | <ISO time now, with offset> | <item key>" holding the quote and its source. A source settles an item only when its words answer this question; an agent's plan, a fixer's note or a stale number never does.
2. Taken: otherwise, when the item has a clear recommended pick that is reversible (it sits behind a switch or is off by default, moves no money, makes no promise to customers and loses no privacy), put it in taken with the pick, reversible_by (the switch, setting or default that undoes it) and the alternative. Append to ${RUN}/ask.md a block "## taken | orchestrator | <ISO time now, with offset> | <item key>" holding the pick, the alternative and the switch, so every later step applies it. The run keeps going; the item is shown on the review page as an owner question that does not block, and an owner answer to it later applies like any other.
3. Card: only an item that is irreversible, spends money, changes a price, messages customers, or weakens privacy or security, and that no source settles, goes on a card. Set hard to the class (${HARD.join(', ')}) and list sources_checked (every source you read for it). A card you would mark hard "none" belongs in taken instead (with its ask.md taken block, and not in cards.json). Judge an item by the pick you recommend: keeping today's behavior is rarely hard. An item whose hard field the fixer already set to a hard class is never taken.
4. An item with no_new_cause: true was raised again after the owner's answers by a fresh look at text no answer changed. When an owner answer in ${RUN}/answers.json already covers its topic, settle it from that answer (resolved, quoting the answer). Otherwise treat it like any other item: take its pick unless it is hard.
`
    : `An item you can settle yourself from ${RUN}/rules.md, ${RUN}/answers.json or the ledger goes in resolved (id: the item's key, how, and the source line that settles it) instead of a card; every other item must be on a card.
`
  const prompt = `${CTX}
DECISION CARDS (${why}). ${settleText}For each item on a card write one concrete card: the question, what happens if yes, your recommended pick, the alternative, real numbers, the metric that matches the question, the source (the owner or a stakeholder with a link; never an agent's unagreed plan), a default that applies if nobody answers, and a deadline (ISO with the time of day, the profile's decision timer from now in the owner's time zone). Card text never carries a calendar date an agent estimated (ship dates, phase dates, "by" dates): use phases with done_when, and only dates already in ${RUN}/facts.json (check with ${DATES} on your card text). At most 3 cards: merge related items. On each card, covers lists the keys of the items it carries. Build them with ${sk('decisions')} so the owner can answer in place, and return where they live. Answers come back as args.answers [{card, answer, at, stage: "${st}"}] on the next invocation. Append every card to ${RUN}/cards.json as {id, question, items (the scope, constraint or facts ids it proposes), url (the page it asks to share, if any), stage: "${st}", created_at (the time now, ISO with the owner's offset)}, and set card on each item it proposes: only the owner's answer to that card can approve those items.
${JSON.stringify(keyed.map(e => ({ key: e.key, ...e.x })))}`
  let r = await step(prompt, { label, phase: 'Package', schema: CARD_SCHEMA, roles: ['decisions'] })
  // an item is settled when the writer resolved it, took a reversible pick (settle mode) or a card covers it; a card that
  // lists no covers counts for nothing
  // settle mode: a settlement counts only with its quoted line, and an item the fixer itself called hard is never a taken pick
  const hardByFixer = new Set(keyed.filter(e => e.x && HARD.includes(e.x.hard)).map(e => e.key))
  const okResolved = rr => ((rr && rr.resolved) || []).filter(x => !settle || has(x.quote))
  const okTaken = rr => (settle ? ((rr && rr.taken) || []) : []).filter(x => !hardByFixer.has(String(x.id)))
  const unsettled = rr => {
    const done = new Set([...okResolved(rr).map(x => String(x.id)), ...okTaken(rr).map(x => String(x.id)), ...((rr && rr.cards) || []).flatMap(c => (c.covers || []).map(String))])
    return keyed.filter(e => !done.has(e.key))
  }
  if (unsettled(r).length) {
    log(`${label}: ${unsettled(r).length} item(s) on no card and not resolved; asking again`)
    const again = await step(`${prompt}
AGAIN: the last pass left these items on no card (by covers) and did not resolve them: ${JSON.stringify(unsettled(r).map(e => e.key))}. Each needs a card, or a resolved entry quoting the line that settles it${settle ? ', or a taken entry naming the switch that undoes the pick' : ''}.`, { label: `${label}:again`, phase: 'Package', schema: CARD_SCHEMA, roles: ['decisions'] })
    // merge, never replace: a hard card from the first pass stays (the held filter below drops any later taken or
    // resolved entry for its items), so a retry can never turn a hard call into a pick
    if (again) {
      const ids = new Set((again.cards || []).map(c => String(c.id)))
      r = { ...again, cards: [...(again.cards || []), ...((r && r.cards) || []).filter(c => !ids.has(String(c.id)))], resolved: [...okResolved(again), ...okResolved(r)], taken: [...okTaken(again), ...okTaken(r)] }
    }
  }
  const dedupe = list => [...new Map(list.map(x => [String(x.id), x])).values()]
  const out = { cards: ((r && r.cards) || []).map(c => ({ ...c, stage: st })), resolved: dedupe(okResolved(r)), taken: dedupe(okTaken(r)), location: r && r.location, stage: st }
  if (unsettled(r).length) {
    // plain cards are returned to the orchestrator only (not in cards.json, no decision pack): a high gap says so
    GAPS.push({ kind: 'cards', where: label, severity: 'high', detail: `the card writer left ${unsettled(r).length} item(s) on no card: plain cards were built from the items and are not in ${RUN}/cards.json; add them there before sending` })
    out.cards = [...out.cards, ...unsettled(r).map(e => ({ ...fallbackCard(e.x, e.key, st), stage: st }))]
  }
  // a card the writer marked hard "none" is a reversible pick in card form: in settle mode it is taken, not asked
  if (settle) {
    const soft = out.cards.filter(c => !cardBlocks(c, true))
    soft.forEach(c => (c.covers || []).forEach(id => { if (!hardByFixer.has(String(id))) out.taken.push({ id: String(id), pick: String(c.pick || ''), reversible_by: 'the card writer marked it reversible (hard: none)', alternative: String(c.alternative || ''), card: c.id }) }))
    // a soft card that covers an item the fixer called hard is asked, not taken
    soft.filter(c => (c.covers || []).some(id => hardByFixer.has(String(id)))).forEach(c => { c.hard = 'irreversible'; c.hard_from = 'the fixer marked a covered item hard' })
  }
  out.blocking = out.cards.filter(c => cardBlocks(c, settle))
  // an item a blocking card covers is blocking, whatever else the writer said about it: it is never also a taken pick or
  // settled (the owner would see it on a card and as already decided)
  const held = new Set(out.blocking.flatMap(c => (c.covers || []).map(String)))
  // a blocking card that covers none of the item keys: no one can tell which items it holds, so it holds them all
  const orphan = settle && out.blocking.some(c => !(c.covers || []).some(id => keyed.some(e => e.key === String(id))))
  if (orphan) keyed.forEach(e => held.add(e.key))
  out.taken = dedupe(out.taken).filter(t => !held.has(String(t.id)) && !out.resolved.some(x => String(x.id) === String(t.id)))
  out.resolved = out.resolved.filter(x => !held.has(String(x.id)))
  // a blocking card that covers none of the items still blocks: the caller checks out.blocking, never only the covers
  if (orphan) GAPS.push({ kind: 'cards', where: label, severity: 'high', detail: 'a blocking card covers none of the item keys: it still blocks and holds every item' })
  out.held = [...held]
  if (settle) out.taken.forEach(t => { if (!OWNER_QUESTIONS.some(q => q.id === String(t.id) && q.stage === st)) OWNER_QUESTIONS.push({ ...t, id: String(t.id), stage: st, why }) })
  if (out.resolved.length) log(`${label}: the card writer settled ${out.resolved.length} item(s) from standing sources: ${out.resolved.map(x => `${x.id} (${x.source})`).join('; ')}`)
  if (out.taken.length) log(`${label}: took ${out.taken.length} reversible pick(s), shown on the review page as non-blocking owner questions: ${out.taken.map(x => x.id).join(', ')}`)
  return out
}

// ---- S8 package: review page; skills.json is written from SKILL_LOG, never from memory ----
let LAST_PKG = null      // the last package call, so the G1 fix loop can repackage after re-running a step
// Steer gate: nothing is packaged while an owner steer block is unfiled, unacknowledged or unapplied. The check carries
// args.invocation so it runs fresh on every invocation instead of replaying an old "clean" from the resume cache; a
// block it finds open gets one fix pass, and a block still open after that is a high gap (never a PASS).
const STEERCHK = { type: 'object', properties: { exit_code: { type: 'number' }, missing: { type: 'array', items: { type: 'object', properties: { block: { type: ['string', 'null'] }, id: { type: ['string', 'null'] }, quote: { type: 'string' }, problems: { type: 'array', items: { type: 'string' } } }, required: ['block', 'problems'] } } }, required: ['exit_code', 'missing'] }
const steerCheck = tag => steered(`STEER CHECK (read-only apart from the steering above). Invocation ${JSON.stringify(A.invocation || '')}. Run ${STEER_CMD} check ${RUN} and return its exit code as exit_code and its "missing" list as missing, exactly as printed.`, { label: `steer:check${tag}`, phase: 'Package', schema: STEERCHK, effort: 'low' })
// a check that returned nothing, a non-zero exit or any missing entry is open: never read as clean
const steerOpen = c => !c || c.exit_code !== 0 || (c.missing || []).length > 0
async function steerGate() {
  if (!A.invocation) log('no args.invocation: the steer check replays from cache on a resume with unchanged args, so a block added while the run was stopped is not seen (pass the call time as invocation)')
  let chk = await steerCheck('')
  if (!steerOpen(chk)) return
  await step(`${CTX}
STEER FIX PASS. These owner steer blocks are not fully applied yet: ${chk ? JSON.stringify(chk.missing) : `unknown (the steer check returned nothing): run ${STEER_CMD} check ${RUN} to list them`}. For each: file it if it is not filed (the steering step above), apply its touch items to the deliverable and nothing else, re-shoot and open every image the change affects, add a before/after for it to the current feedback round's diff.html when this is a feedback round, then run ${STEER_CMD} done ${RUN} --block "<its at>" --agent "steer:fix" --evidence "<what changed, where>". Return a short summary per block.`, { label: 'steer:fix', phase: 'Package' })
  chk = await steerCheck(':again')
  if (steerOpen(chk)) GAPS.push({ kind: 'steer', where: 'package', severity: 'high', detail: `owner steer block(s) not applied before delivery: ${JSON.stringify((chk && chk.missing) || 'the steer check returned nothing')}` })
}
async function packageRun(data, extra) {
  phase('Package')
  LAST_PKG = { data, extra }
  await steerGate()
  return step(`${CTX}
PACKAGE (references/deliverables.md).
1. Write ${RUN}/ledger.json and ${RUN}/panel.json from this run data, merging with what is already there. Write ${RUN}/skills.json as EXACTLY run_data.skills plus the entries this package step adds, replacing the earlier file (run_data.skills already holds every entry this run recorded, including entries carried from an earlier invocation; never add, edit or drop an entry by hand; a missing skill is fixed only by rerunning its step). Write ${RUN}/gaps.json from run_data.gaps.
run_data: ${JSON.stringify({ ...data, skills: SKILL_LOG, gaps: GAPS, owner_pick: OWNER_PICK, owner_questions: OWNER_QUESTIONS, spent_usd: SPENT_USD, previews: PREVIEWS })}
2. Build ONE self-contained ${RUN}/review/index.html (relative images, light and dark tokens, readable on a phone, no markdown report), in this order: a one-line recommendation and the state (${data.status}); before and after of the REAL page or output at 1440 then 390 with numbered callouts burned in (node ${TOOLS}/annotate.mjs), in flow order; every state; judge scores by round and a findings table (finding, severity, status, verified by); the G3 and exemplar side-by-sides; skills invoked per phase with proof (from skills.json); process gaps; the coverage table when one exists; at most 3 decision cards; then every run_data.owner_questions entry, and every "## taken" block in ${RUN}/ask.md that no later owner answer replaced (picks an earlier invocation took), under "Picks taken for you (not blocking)": the pick, the alternative and the switch that undoes it, each answerable later.
3. Annotate the final screenshots (callouts say only what the viewer sees and what happens next) and copy them to the profile's screenshots root under a topic folder as well as ${RUN}/shots/final/. List every final PNG in final_pngs (absolute paths) so the orchestrator can open each one itself.
4. Run the voice skill (with its voice key and real samples) and then the humanize skill on every line of prose on the page, and ${LINT} on the page.
5. Share compliance (G14) before anything can be published: run node ${TOOLS}/publish-check.mjs compliance ${RUN}/review/index.html --out ${RUN}/review/publish-compliance.json and fix until it exits 0 (images PNG, WebP or GIF only; fonts only from the allowed hosts). For EVERY image you convert to another format (for example SVG, JPEG or a screenshot re-encoded to WebP), keep the original and run node ${TOOLS}/publish-check.mjs diff --before <original> --after <converted> --out ${RUN}/review/conversions/<name>.json; a non-zero exit (blanked regions, missing icons, broken images, pixel drift over the threshold) means the conversion lost content: redo it from the original (#113: a conversion blanked the background rings and 8 icons). List every conversion report in files_written.
${extra || ''}
Open every PNG you reference. Return the review page path and every file you wrote.`, { label: 'package', phase: 'Package', schema: PKG, roles: ['voice', 'humanize'] })
}

// ---- S9 follow-through: every open card, handoff and the S10 learn step become tracked tasks ----
async function followThrough(it, cards, extraHandoffs) {
  const handoffs = [...((it && it.handoffs) || []), ...(extraHandoffs || [])]
  const f = await steered(`${CTX}
FOLLOW-THROUGH (S9, S10). Register in the tracker ${PROFILE} names (tracker.register), each with done_when evidence:
- the run itself (kind run), done_when its stop point is reached with evidence;
- every decision card below (kind decision): a nudge at its deadline that applies its default if nobody answers, and records the verdict in the ledger and closes the card: ${JSON.stringify((cards || []).map(c => ({ id: c.id, question: c.question, default: c.default, deadline: c.deadline })))};
- every promised handoff (kind handoff), done_when the message link: ${JSON.stringify(handoffs)};
- the learn step (kind learn): when the owner reacts, save the verbatim reaction to the rubric, decisions to the ledger, and fill ${RUN}/outcome.json.
${DELIVER_MIN ? `- the delivery deadline (kind deliver): read the current time (date) and register a trigger at now + ${DELIVER_MIN} minutes in the owner's time zone, done_when the owner has the deliverable (the review page or decision pack link sent on the profile's delivery surface); if it fires undelivered, it alerts the orchestrator to deliver now. Never let a finished run sit (#113, #76).
` : ''}Write ${RUN}/outcome.json now with verdict "awaiting_owner", iterations, cost_usd ${SPENT_USD.toFixed(2)}, caught_by_gates and an empty caught_only_by_owner, and ${RUN}/followup.json with every task. Return the tasks with tracker ids.`, { label: 'follow-through', phase: 'Package', schema: FOLLOW, effort: 'low' })
  const tasks = (f && f.tasks) || []
  const ids = new Set(tasks.filter(t => has(t.tracker_id)).map(t => `${t.kind}:${t.ref}`))
  const missingCards = (cards || []).filter(c => !tasks.some(t => t.kind === 'decision' && has(t.tracker_id) && t.ref === c.id))
  if (missingCards.length) GAPS.push({ kind: 'follow-through', where: 'decision cards', severity: 'high', detail: `no tracked nudge for ${missingCards.map(c => c.id).join(', ')}` })
  if (tasks.filter(t => t.kind === 'handoff' && has(t.tracker_id)).length < handoffs.length) GAPS.push({ kind: 'follow-through', where: 'handoffs', severity: 'high', detail: `${handoffs.length} handoffs, ${tasks.filter(t => t.kind === 'handoff' && has(t.tracker_id)).length} tracked` })
  if (!tasks.some(t => t.kind === 'learn' && has(t.tracker_id))) GAPS.push({ kind: 'follow-through', where: 'learn', severity: 'high', detail: 'the S10 learn step is not tracked' })
  if (DELIVER_MIN && !tasks.some(t => t.kind === 'deliver' && has(t.tracker_id))) GAPS.push({ kind: 'follow-through', where: 'delivery', severity: 'high', detail: `no delivery deadline trigger (${DELIVER_MIN} minutes)` })
  return { tasks, tracked: ids.size }
}

// ---- G17 spot-check: random plus known-bad items until a fresh random sample is clean ----
async function spotCheck(manifest, what, knownBad) {
  let seen = `${RUN}/review/spot-seen.json`
  for (let round = 1; round <= 3; round++) {
    const s = await steered(`${CTX}
SPOT-CHECK (G17) round ${round}: ${what}. Draw a fresh sample: python3 ${TOOLS}/spot-sample.py ${manifest} --n 12 --seed "${RUN}#${round}" --exclude ${seen}${knownBad ? ` --known-bad ${knownBad}` : ''} --record ${seen}. Open every sampled item at full size and judge it against the brief and the bans. Read-only.`, { label: `spot:${round}`, phase: 'Verify', schema: SPOT })
    if (!s) { GAPS.push({ kind: 'spot-check', where: what, severity: 'high', detail: 'spot-check returned nothing' }); return { clean: false } }
    const bad = s.sample.filter(x => !x.ok)
    log(`spot-check r${round}: ${s.sample.length} sampled, ${bad.length} miss(es)`)
    if (!bad.length) return { clean: true, rounds: round, sample: s.sample }
    await step(`${CTX}
SPOT-CHECK FIX: fix the rule or prompt that produced these misses (not only the items), regenerate the affected items, and record the misses in ${RUN}/review/spot-misses.json. ${JSON.stringify(bad)}`, { label: `spot-fix:${round}`, phase: 'Verify' })
  }
  GAPS.push({ kind: 'spot-check', where: what, severity: 'high', detail: 'no clean fresh sample after 3 rounds' })
  return { clean: false }
}

// ---- orchestrator-side self-audit before any report (loops.md section 10) ----
// G1 is a fix loop, not a report: a step whose proof fails on disk is re-run, a required role with no proof anywhere
// gets a remedy step, the package is rebuilt so skills.json reflects the reruns, and the proof is checked again.
// Only what survives that fix round becomes a process gap (#14, #43, #89).
async function skillProofCheck(tag) {
  return steered(`${CTX}
SKILL PROOF CHECK (G1${tag ? `, ${tag}` : ''}). Read-only. Run exactly: python3 ${TOOLS}/skill-proof.py ${RUN}/skills.json --since ${STARTED} --run ${RUN} --out ${RUN}/review/skill-proof${tag ? `-${tag}` : ''}.json
Return its JSON verbatim (ok, checked, problems with step, role, problem). Do not fix anything and do not edit skills.json.`, { label: `audit:skill-proof${tag ? `:${tag}` : ''}`, phase: 'Audit', schema: SKILLCHK, effort: 'low' })
}
function dropSkillEntries(label) {
  for (let i = SKILL_LOG.length - 1; i >= 0; i--) if (SKILL_LOG[i].step === label) SKILL_LOG.splice(i, 1)
}
function dropSkillGaps(where) {
  for (let i = GAPS.length - 1; i >= 0; i--) if (GAPS[i].kind === 'skill' && GAPS[i].where === where) GAPS.splice(i, 1)
}
async function g1FixLoop(required, pkg) {
  const missingRoles = () => need(...required).filter(r => skillMiss(SKILL_LOG, [r]).length)
  let missing = missingRoles()
  let sp = await skillProofCheck('')
  const failing = sp ? [...new Set((sp.problems || []).map(p => p.step))] : []
  const pkgFailed = failing.includes('package')     // the package step is rebuilt below, not re-run from its old prompt
  const rerunnable = failing.filter(l => l !== 'package' && STEP_DEFS.has(l))
  if (!sp || (!missing.length && !rerunnable.length && !pkgFailed)) return { sp, missing, rerun: [], remedied: [] }
  for (const label of rerunnable) {
    const d = STEP_DEFS.get(label)
    const why = sp.problems.filter(p => p.step === label).map(p => `${p.role}: ${p.problem}`).join(' | ')
    log(`G1 fix: re-running ${label} (${why})`)
    dropSkillEntries(label)
    const r = await step(`${d.prompt}
G1 AUDIT RERUN: the on-disk skill proof for this step failed (${why}). Redo the skill work this step owes on the CURRENT state of the deliverable (never undo later fixes, protected content or constraints), write fresh artifacts under ${RUN} in this step, and return specific proof.`, { ...d.opts, label: `${label}:g1fix` })
    if (r && !skillMiss(r.skills_invoked, need(...(d.opts.roles || [])), d.opts.register).length) dropSkillGaps(label)
  }
  const remedied = []
  for (const role of missing) {
    log(`G1 fix: no proof anywhere for "${role}"; running a remedy step`)
    const r = await step(`${CTX}
G1 REMEDY (${role}). The run reached its audit with no recorded proof for the required "${role}" role. Invoke ${sk(role)} now on the run's deliverable: ${RUN}/review/index.html and the final work it shows (${JSON.stringify(((pkg && pkg.files_written) || []).slice(0, 20))}); for code roles (simplify, review, plugin_review) the deliverable is the final commit on each batch branch in ${RUN}/build/*-report.json. Apply what it changes within the touch-list in ${RUN}/brief.md, keep protected content and every constraint, re-render anything it changes and open every PNG. Return its proof.`, { label: `g1-remedy:${role}`, phase: 'Audit', roles: [role] })
    if (r) remedied.push(role)
  }
  phase('Audit')
  if (LAST_PKG) {
    dropSkillEntries('package')
    const again = await packageRun(LAST_PKG.data, `${LAST_PKG.extra || ''}
The G1 audit re-ran ${[...rerunnable, ...remedied.map(r => `g1-remedy:${r}`), ...(pkgFailed ? ['package'] : [])].join(', ')}: rebuild skills.json from run_data.skills, write fresh artifacts for this package step, and show the reruns in the skills section.`)
    if (again) { if (pkg) Object.assign(pkg, again); if (!skillMiss(again.skills_invoked, need('voice', 'humanize')).length) dropSkillGaps('package') }
    phase('Audit')
  }
  missing = missingRoles()
  sp = await skillProofCheck('recheck')
  return { sp, missing, rerun: rerunnable, remedied }
}

// facts and dates, checked by the scripts and judged here: a lost protected row or a freeze/deadline date that
// disagrees with ${FREEZE} is a gap the run cannot pass with (#80, #111)
const DATECHK = { type: 'object', properties: { guard_exit: { type: 'number' }, protected_rows_lost: { type: 'number' }, baseline_rows: { type: 'number' }, baseline_prefix_sha256: { type: 'string' }, events_exit: { type: 'number' }, event_mismatches: { type: 'number' }, event_review: { type: 'number' }, weekdays_exit: { type: 'number' }, weekday_mismatches: { type: 'number' }, intake_manifest_rows: { type: 'string' }, intake_manifest_sha256: { type: 'string' }, started_at: { type: 'string' }, files: { type: 'array', items: { type: 'string' } }, cmds: { type: 'array', items: { type: 'string' } } }, required: ['guard_exit', 'protected_rows_lost', 'baseline_rows', 'baseline_prefix_sha256', 'events_exit', 'event_mismatches', 'event_review', 'weekdays_exit', 'weekday_mismatches', 'intake_manifest_rows', 'intake_manifest_sha256', 'started_at', 'files', 'cmds'] }
let BASELINE = null   // {rows, sha} of facts.baseline.json as intake left it (#7: rm the baseline, then facts-baseline again)
let INTAKE_MANIFEST = null   // {rows, sha} of facts.intake-manifest.json as intake left it (F33: backups of the owner's page)
let STARTED_AT = null   // the run start as intake read it from .started (F33: rm + touch .started, or touch -t, mid-run)
async function factsAndDatesCheck(deliverables) {
  const c = await steered(`${CTX}
FACTS AND DATES CHECK (G6, G10, G13). Read-only. Run exactly, and return each exit code and count from the output:
1. python3 ${TOOLS}/text-audit.py facts-guard ${RUN}/facts.json${BASELINE ? ` --expect-rows ${BASELINE.rows} --expect-sha ${BASELINE.sha}` : ''}${INTAKE_MANIFEST ? ` --expect-manifest-rows ${INTAKE_MANIFEST.rows} --expect-manifest-sha ${INTAKE_MANIFEST.sha}` : ''}${STARTED_AT ? ` --expect-started ${STARTED_AT}` : ''}  (guard_exit; protected_rows_lost = the number of LOST lines; baseline_rows, baseline_prefix_sha256, intake_manifest_rows, intake_manifest_sha256 and started_at exactly as printed, "" when it prints none)
2. python3 ${TOOLS}/date-check.py events ${FREEZE} <files> --out ${RUN}/review/date-events.json  (events_exit; event_mismatches; event_review = the number of REVIEW lines)
3. python3 ${TOOLS}/date-check.py weekdays <files>  (weekdays_exit; weekday_mismatches)
<files> = ${deliverables}, plus every post or message text saved under ${RUN}/review/posts/ and ${RUN}/drafts/final/. List them in files. Fix nothing.`, { label: 'audit:facts-dates', phase: 'Audit', schema: DATECHK, effort: 'low' })
  if (!c) { GAPS.push({ kind: 'facts-dates', where: 'self-audit', severity: 'high', detail: 'the facts and dates check returned nothing' }); return null }
  if (c.guard_exit !== 0 || c.protected_rows_lost > 0) GAPS.push({ kind: 'facts', where: 'facts-guard', severity: 'high', detail: c.guard_exit === 2 ? 'no protected-facts baseline from intake (text-audit.py facts-baseline)' : `${c.protected_rows_lost} protected fact row(s) from the intake baseline were deleted or changed without the owner's OK, or the baseline was rewritten (facts-guard exit ${c.guard_exit})` })
  // the orchestrator's own copy of the intake fingerprint: the baseline may grow (owner answers), never shrink or change
  if (!BASELINE) GAPS.push({ kind: 'facts', where: 'facts-baseline', severity: 'high', detail: 'no intake baseline fingerprint to check facts.baseline.json against' })
  else if (!(Number(c.baseline_rows) >= BASELINE.rows) || c.baseline_prefix_sha256 !== BASELINE.sha) GAPS.push({ kind: 'facts', where: 'facts-baseline', severity: 'high', detail: `facts.baseline.json no longer matches intake: ${c.baseline_rows} row(s) now vs ${BASELINE.rows} at intake, first-rows sha256 ${String(c.baseline_prefix_sha256 || 'none').slice(0, 12)} vs ${BASELINE.sha.slice(0, 12)} (it was removed, shrunk or rewritten)` })
  // the intake manifest never changes after intake, and neither does the run start (F33)
  if (!INTAKE_MANIFEST) GAPS.push({ kind: 'facts', where: 'intake-manifest', severity: 'high', detail: 'no intake manifest fingerprint to check facts.intake-manifest.json against' })
  else if (String(c.intake_manifest_rows) !== String(INTAKE_MANIFEST.rows) || c.intake_manifest_sha256 !== INTAKE_MANIFEST.sha) GAPS.push({ kind: 'facts', where: 'intake-manifest', severity: 'high', detail: `facts.intake-manifest.json no longer matches intake: ${c.intake_manifest_rows} entr(ies) now vs ${INTAKE_MANIFEST.rows}, sha256 ${String(c.intake_manifest_sha256 || 'none').slice(0, 12)} vs ${INTAKE_MANIFEST.sha.slice(0, 12)} (a backup was added, removed or re-made after intake)` })
  if (!STARTED_AT) GAPS.push({ kind: 'facts', where: 'run-start', severity: 'high', detail: `no run start from intake to check ${STARTED} against` })
  else if (c.started_at !== STARTED_AT) GAPS.push({ kind: 'facts', where: 'run-start', severity: 'high', detail: `${STARTED} now gives ${c.started_at || 'none'}, not the ${STARTED_AT} intake recorded (it was touched, or removed and made again): every check dated against the run start is void` })
  if (c.events_exit !== 0 || c.event_mismatches > 0) GAPS.push({ kind: 'dates', where: 'freeze/deadline', severity: 'high', detail: c.events_exit === 2 ? `${FREEZE} is missing` : `${c.event_mismatches} freeze or deadline mention(s) disagree with ${FREEZE} (${RUN}/review/date-events.json)` })
  if (c.weekdays_exit !== 0 || c.weekday_mismatches > 0) GAPS.push({ kind: 'dates', where: 'weekdays', severity: 'high', detail: `${c.weekday_mismatches} weekday+date statement(s) name the wrong weekday` })
  if (Number(c.event_review) > 0) GAPS.push({ kind: 'dates', where: 'freeze/deadline review', severity: 'medium', needs_owner: true, detail: `${c.event_review} freeze or deadline mention(s) are unclear (date-check.py events REVIEW in ${RUN}/review/date-events.json): the owner or a person reads them; they are never auto-corrected` })
  return c
}

async function selfAudit(required, pkg) {
  phase('Audit')
  const g1 = await g1FixLoop(required, pkg)
  if (g1.missing.length) GAPS.push({ kind: 'skill', where: 'run', severity: 'high', detail: `required roles with no proof anywhere in the run after a remedy step: ${g1.missing.join(', ')}` })
  const sp = g1.sp
  if (!sp) GAPS.push({ kind: 'skill', where: 'skill-proof', severity: 'high', detail: 'the skill-proof check returned nothing' })
  else if (!sp.ok || sp.problems.length) GAPS.push({ kind: 'skill', where: 'skill-proof', severity: 'high', detail: `${sp.problems.length} skill entr${sp.problems.length === 1 ? 'y has' : 'ies have'} no real work behind them after the G1 fix round${g1.rerun.length ? ` (re-ran ${g1.rerun.join(', ')})` : ''}: ${sp.problems.slice(0, 8).map(p => `${p.step}/${p.role}: ${p.problem}`).join(' | ')}` })
  const deliverables = `${RUN}/review/index.html, ${RUN}/brief.md and ${RUN}/spec.md when present, every .html, .md or .txt file under ${RUN}/drafts/final/ and ${RUN}/review/posts/, and every .html, .md or .txt deliverable in ${JSON.stringify(((pkg && pkg.files_written) || []).filter(f => /\.(html?|md|txt)$/i.test(f)))}`
  const prompt = `${CTX}
SELF-AUDIT before anything reaches the owner. Read-only except ${RUN}/review/.
Check and report each problem:
- every file the package claims exists on disk: ${JSON.stringify((pkg && pkg.files_written) || [])}; every PNG referenced by ${RUN}/review/index.html and every final_png exists and is a real capture: ${JSON.stringify((pkg && pkg.final_pngs) || [])}; every side_by_side and anti_side_by_side path in ${RUN}/ledger.json and ${RUN}/panel.json exists;
- ${RUN}/skills.json has exactly ${SKILL_LOG.length} entries recorded by the run plus the package's own (anything else was hand-added: report it);
- no step was skipped with an excuse; every "not done" list was acted on;
- protected facts are present in EVERY deliverable, not only the review page: python3 ${TOOLS}/text-audit.py protected ${RUN}/facts.json <each of ${deliverables}> (it also checks baseline rows that were deleted from facts.json), and python3 ${TOOLS}/text-audit.py facts-guard ${RUN}/facts.json exits 0;
- freeze and deadline dates match ${FREEZE}: python3 ${TOOLS}/date-check.py events ${FREEZE} <each of ${deliverables}> exits 0;
- no agent-estimated dates: ${DATES} <each of ${deliverables}> exits 0;
- no internal notes or banned terms: ${LINT} ${RUN}/review/index.html;
- share compliance (G14): node ${TOOLS}/publish-check.mjs compliance ${RUN}/review/index.html exits 0, and every report in ${RUN}/review/conversions/ says ok;
- python3 ${TOOLS}/constraints-check.py ${RUN}/constraints.json exits 0;
- no item marked "needs you" was already decided in ${RUN}/rules.md;
- scores in the package come from judges, not from agents' self-projections.`
  // F5: "clean" means no problems listed; an audit's own ok flag never clears a problem it reported
  const settle = x => { if (!x) return x; const problems = Array.isArray(x.problems) ? x.problems : []; if (x.ok === false && !problems.length) problems.push({ check: 'audit', problem: 'the audit said not ok but listed no problem', fix_needed: 'list the failing checks' }); return { ...x, problems, ok: problems.length === 0 } }
  let a = settle(await steered(prompt, { label: 'audit', phase: 'Audit', schema: AUDIT }))
  if (a && !a.ok) {
    await steered(`${CTX}
REPAIR the package problems below. Change only what each problem needs; never drop content or protected facts (a missing protected fact is restored, never removed from facts.json); a freeze or deadline MISMATCH is changed to exactly the "expected" value date-check.py events gives for it in ${RUN}/review/date-events.json (copy that names the day before or the last day before a freeze expects start - 1, not the start), never by changing ${FREEZE}; a REVIEW item there is unclear and is never auto-corrected (leave it for the owner); an agent-estimated date is replaced by the phase and its done_when, never by another guessed date; never add or edit skills.json entries (a missing skill is a process gap, not a package problem).
${JSON.stringify(a.problems)}`, { label: 'audit:repair', phase: 'Audit' })
    a = settle(await steered(prompt, { label: 'audit:recheck', phase: 'Audit', schema: AUDIT }))
  }
  const fd = await factsAndDatesCheck(deliverables)
  const never = ANSWERS.filter(a => !APPLIED_CARDS.has(String(a && a.card)))
  if (never.length) GAPS.push({ kind: 'answers', where: 'run', severity: 'high', detail: `owner answer(s) never applied in this run (their stage did not run): ${never.map(a => `${a.card} (${answerStage(a)})`).join(', ')}` })
  await settingsCheck()
  if (!a) GAPS.push({ kind: 'audit', where: 'self-audit', severity: 'high', detail: 'the self-audit returned nothing' })
  else if (a.problems.length) GAPS.push({ kind: 'audit', where: 'self-audit', severity: 'high', detail: `${a.problems.length} problem(s) left after repair: ${a.problems.map(p => p.problem).join(' | ')}` })
  return { ...(a || {}), facts_dates: fd, g1: { rerun: g1.rerun, remedied: g1.remedied, missing: g1.missing } }
}

// ---- milestone previews (S4 winner, S6 PASS, S9 live): gated pieces only, labeled PREVIEW, owner only (#12, #76, #88) ----
const PREVIEWS = []
async function milestonePreview(milestone, pieces, stillChecking) {
  const slug = milestone.toLowerCase().replace(/\W+/g, '-')
  if (QUIET) {
    // a quiet run (smoke, test, headless) skips the preview step: nothing is written, sent or opened; the gated pieces are listed for the report
    PREVIEWS.push({ milestone, sent: false, where: '', reason: `quiet run: no preview is written, sent or opened (${slug})`, pieces })
    log(`preview ${milestone}: not sent (quiet run)`)
    return { sent: false, reason: 'quiet run' }
  }
  const r = await steered(`${CTX}
MILESTONE PREVIEW (${milestone}). Never open it in a browser or on the owner's screen (no open, xdg-open or osascript): a local-html delivery surface means write the file and return its path. Send the OWNER ONLY a short preview whose first line is "PREVIEW: ${milestone}", on the owner channel or delivery surface ${PROFILE} names (for example the owner's self-DM), showing ONLY these pieces, each of which already passed its gate: ${JSON.stringify(pieces)}. Add one line on what is still being checked: ${stillChecking}. Never include ungated drafts, options, mocks or analysis; never send to stakeholders, threads or channels; no internal notes; images carry burned-in callouts. If the profile names no owner channel or does not allow it, write the preview to ${RUN}/previews/${slug}.html and set sent=false with the reason. Append {milestone, sent, where, sent_at (owner time zone), pieces} to ${RUN}/previews.json.`, { label: `preview:${slug}`, phase: 'Package', schema: PREVIEW, effort: 'low' })
  PREVIEWS.push({ milestone, sent: !!(r && r.sent), where: r && r.where, reason: r ? (r.reason || '') : 'the preview step returned nothing' })
  log(`preview ${milestone}: ${r && r.sent ? `sent (${r.where})` : `not sent (${r ? r.reason || 'no reason' : 'no result'})`}`)
  return r
}

// ---- yield target for reject-only gates and batches: at least YIELD of the items must end with a passing output (#25) ----
async function yieldGate(manifest, what) {
  for (let round = 1; round <= 2; round++) {
    const y = await steered(`${CTX}
YIELD CHECK (${what}). Read-only. Run exactly: python3 ${TOOLS}/yield-check.py ${manifest} --target ${YIELD} --out ${RUN}/review/yield-r${round}.json and return n, passed, failed_ids and the cmd. The manifest must list every input item the batch was meant to cover, including the ones a judge rejected; if it lists only the passing ones, say so in cmd and return n=0.`, { label: `yield:${round}`, phase: 'Verify', schema: YIELDCHK, effort: 'low' })
    if (!y || !y.n) { GAPS.push({ kind: 'yield', where: what, severity: 'high', detail: `no usable yield count for ${manifest}` }); return { ok: false, n: 0, passed: 0 } }
    const ok = y.passed / y.n >= YIELD
    log(`yield ${what} r${round}: ${y.passed}/${y.n} (${Math.round(100 * y.passed / y.n)}%, target ${Math.round(YIELD * 100)}%)`)
    if (ok) return { ok, n: y.n, passed: y.passed, rounds: round }
    if (round === 2) { GAPS.push({ kind: 'yield', where: what, severity: 'high', detail: `yield ${y.passed}/${y.n} is below the ${Math.round(YIELD * 100)}% target after a fix round` }); return { ok: false, n: y.n, passed: y.passed, rounds: round } }
    await step(`${CTX}
YIELD FIX (${what}): only ${y.passed} of ${y.n} items passed; the target is ${Math.round(YIELD * 100)}%. A gate that can only reject must still deliver. Find why items failed (a rule too strict for real data, a missing extraction step, wrong or missing inputs, a prompt that produces the rejected pattern), fix that rule, step or input, regenerate the failed items and update ${manifest}. Never loosen a ban, a fact check, a protected fact or the owner's constraints to raise the number. Failed ids: ${JSON.stringify((y.failed_ids || []).slice(0, 100))}`, { label: `yield-fix:${round}`, phase: 'Verify' })
  }
  return { ok: false }
}

// ---- /gauntlet feedback: one batched pass over the owner's notes, touch-list = the named aspects, then re-gate (#43, #46, #56, #111) ----
const FBNOTES = { type: 'object', properties: { round_dir: { type: 'string' }, notes: { type: 'array', items: { type: 'object', properties: { id: { type: 'string' }, quote: { type: 'string' }, restated: { type: 'string' }, aspects: { type: 'array', items: { type: 'string' } }, touch: { type: 'array', items: { type: 'string' } } }, required: ['id', 'quote', 'restated', 'aspects', 'touch'] } } }, required: ['round_dir', 'notes'] }
// cfg: { deliverable, target, lenses[], fixRoles[], applyRoles[] (the apply step's roles; default fixRoles), required[], minScore, ownerMin, extraPass, extraNote, applyNote,
//        shipEach: one note at a time (apply, re-gate, afterGate) so each owner-requested fix ships as it lands,
//        afterGate: async ({gate, roundDir, notes, tag}) -> {ship, base, residuals[], stop, why, handoffs[], cardItems[], next}
//          runs after a passing re-gate (the build template ships here: pre-ship, deploy, live verify) }
const FB_STATUS_RANK = { BLOCKED: 0, HELD: 1, PASS_WITH_RESIDUALS: 2, PASS: 3 }
async function feedbackPass(it, cfg, notes, tag) {
  const fb = await steered(`${CTX}
FEEDBACK INTAKE. The owner's notes on the delivered result, verbatim: ${JSON.stringify(notes)}
1. Append every note verbatim to ${RUN}/ask.md as one block headed "## feedback | owner | <now, ISO with the owner's offset>".
2. Create the next free round folder ${RUN}/feedback/round-<N>/ and write notes.json there: one entry per note {id, quote (verbatim), restated (one plain line), aspects (the exact parts it criticizes: element, section, line, image or number), touch (what may change to address it, and nothing more)}. Batch related notes, but never drop one.
3. BEFORE anything changes, back up the current deliverable (${cfg.deliverable}): python3 ${TOOLS}/text-audit.py snapshot <every deliverable file> --out <round dir>/backup/ (no --facts: the deliverable now holds this run's own text, so its dates are never recorded as owner facts), and copy the current final PNGs into <round dir>/before/.
4. Add the touch items to the touch-list in ${RUN}/brief.md marked "feedback round <N>", and add anything the owner liked or did not mention to protected content.
Edit nothing else. Return round_dir and the notes.`, { label: `feedback:intake${tag}`, phase: 'Fix', schema: FBNOTES })
  if (!fb || !fb.notes || !fb.notes.length) throw new Error('gauntlet: feedback intake returned no notes; nothing changed')
  if (fb.notes.length < notes.length) GAPS.push({ kind: 'feedback', where: `intake${tag}`, severity: 'high', detail: `${notes.length} notes given, ${fb.notes.length} restated` })
  const RD = fb.round_dir
  const fbDir = `${RUN}/feedback/`, rd = String(RD).replace(/\/$/, '')
  if (rd.startsWith(fbDir) && /^round-\d+$/.test(rd.slice(fbDir.length))) STEER_NOTES = `${rd}/notes.json`
  else GAPS.push({ kind: 'steer', where: `feedback${tag}`, severity: 'high', detail: `the feedback round folder ${RD} is not ${RUN}/feedback/round-<N>, so steers this round are filed in ${STEER_NOTES}` })
  log(`feedback round in ${RD}: ${fb.notes.map(n => `${n.id}: ${n.restated}`).join(' | ')}`)
  await step(`${CTX}
FEEDBACK PASS. Apply every note in ${RD}/notes.json in ONE complete pass (never a series of micro-edits). For each note change ONLY its touch items; everything else stays exactly as it is, including anything the owner praised (protected content in ${RUN}/brief.md) and every constraint in ${RUN}/constraints.json. Fix the criticized aspect; never remove a liked element, change a promise or rewrite a section the note did not name.
Re-shoot every image any change affects (a copy change re-shoots every screen that shows that copy) with node ${TOOLS}/shoot.mjs, re-annotate with node ${TOOLS}/annotate.mjs, and open every PNG.
Write ${RD}/diff.html, a self-contained page: for each note, the verbatim quote, the restatement, and what changed (before and after text, and before and after images side by side made with node ${TOOLS}/annotate.mjs --sbs from ${RD}/before/ and the new renders).
${cfg.applyNote || ''}
Return a short summary of the change per note.`, { label: `feedback:apply${tag}`, phase: 'Fix', roles: cfg.applyRoles || cfg.fixRoles || [] })
  const FB_LENS = { key: 'feedback-notes', measures: ['notes_unaddressed', 'changes_outside_touch', 'notes_without_diff'], who: `the feedback auditor. For each note in ${RD}/notes.json and each steered note in ${RUN}/notes.json, check on the artifact itself (open the renders) that it is addressed as restated. Diff the deliverable against ${RD}/backup/ (python3 ${TOOLS}/text-audit.py headings and protected, plus a plain text diff): any change that is not on some note's touch list counts in changes_outside_touch; steered notes (steer set, in ${RD}/notes.json or ${RUN}/notes.json) and the touch items marked steered in ${RUN}/brief.md are in scope like any other note. Check ${RD}/diff.html shows a before/after for every note (notes_without_diff). Report measures notes_unaddressed, changes_outside_touch and notes_without_diff, all limit 0.` }
  let previewed = false
  const NL = { ...VERIFY.nothingLost, who: `${VERIFY.nothingLost.who} For this feedback round the backup is ${RD}/backup/ and the before captures are in ${RD}/before/.` }
  const gate = await gateLoop({
    name: `feedback${tag.replace(/:/g, '-')}`,
    target: `${cfg.target} (feedback round ${RD})`,
    lenses: [FB_LENS, NL, VERIFY.render, ...(cfg.lenses || [])],
    minScore: cfg.minScore || 0,
    ownerMin: cfg.ownerMin,
    extraPass: cfg.extraPass,
    extraNote: cfg.extraNote,
    fixRoles: cfg.fixRoles || [],
    fixNote: `Feedback round: change only the touch items in ${RD}/notes.json; update ${RD}/diff.html for every note you touch.`,
    cap: 2,
    // the owner sees the fixes as soon as the safety lenses pass (every note addressed with a diff, nothing lost, render
    // clean), instead of after the taste judges, the package and the audit (2026-12-03: fixes landed about an hour
    // before anything reached the owner). The preview shows only those gated pieces and says what is still checked.
    onRound: async ({ round, got, clean }) => {
      if (previewed) return
      // every safety lens fully clean, nothing-lost included (headings, protected facts, backup dates, constraints)
      if (!clean(FB_LENS.key) || !clean(VERIFY.render.key) || !clean(NL.key)) return
      previewed = true
      await milestonePreview(`feedback fixes${tag}`, [`${RD}/diff.html: one before/after per note with its quote; every note addressed, nothing lost and render lint clean in re-gate round ${round}`], 'the taste judges are still re-checking the whole design; their scores and any residuals follow with the full result')
    },
  })
  const after = (cfg.afterGate && gate.status !== 'BLOCKED') ? await cfg.afterGate({ gate, roundDir: RD, notes: fb.notes, tag }) : null
  const base = (after && after.base) || gate.status
  const stop = base === 'BLOCKED' || !!(after && after.stop)
  return { fb, RD, gate, after, base, stop, why: gate.status === 'BLOCKED' ? 'the re-gate is blocked' : ((after && after.why) || '') }
}
async function feedbackRound(it, cfg) {
  phase('Fix')
  const groups = (cfg.shipEach && FEEDBACK.length > 1) ? FEEDBACK.map(n => [n]) : [FEEDBACK]
  if (groups.length > 1) log(`feedback fast path: ${groups.length} notes, each applied, re-gated and shipped before the next starts`)
  const passes = []
  for (let g = 0; g < groups.length; g++) {
    const r = await feedbackPass(it, cfg, groups[g], groups.length > 1 ? `:n${g + 1}` : '')
    passes.push(r)
    if (r.stop && g < groups.length - 1) { log(`feedback: stopping after note ${g + 1} of ${groups.length} (${r.why || r.base}); the rest wait`); break }
  }
  const pending = groups.slice(passes.length).flat()
  const base = passes.map(r => r.base).sort((a, b) => FB_STATUS_RANK[a] - FB_STATUS_RANK[b])[0]
  const residuals = passes.flatMap(r => [...r.gate.residuals, ...((r.after && r.after.residuals) || [])])
  const cardItems = [...(base === 'BLOCKED' ? residuals.filter(f => BLOCK_SEV.includes(f.severity)) : []), ...passes.flatMap(r => (r.after && r.after.cardItems) || [])]
  const cards = cardItems.length ? await decisionCards(cardItems, 'feedback round residuals', 'feedback') : { cards: [] }
  const pre = settle(base)
  const last = passes[passes.length - 1]
  const diffs = passes.map(r => `${r.RD}/diff.html`)
  const ships = passes.map(r => r.after && r.after.ship).filter(Boolean)
  const pkg = await packageRun({ status: pre, track: TRACK, mode: 'feedback', notes: passes.flatMap(r => r.fb.notes), notes_pending: pending, gates: passes.map(r => r.gate), ship: ships, decision_cards: cards.cards },
    `This is a feedback round: put ${diffs.join(', ')} first (one before/after per note, each with its verbatim quote), then the updated deliverable, then the re-gate scores${ships.length ? ' and what shipped for each fix (state, links, live captures)' : ''}. Never present unchanged parts as new.${pending.length ? ` These notes are not applied yet and must say so: ${JSON.stringify(pending)}` : ''}`)
  const follow = await followThrough(it, cards.cards, passes.flatMap(r => (r.after && r.after.handoffs) || []))
  const audit = await selfAudit(cfg.required || [], pkg)
  const status = settle(base)
  const nextAfter = last.after && last.after.next
  return {
    status, mode: 'feedback', track: TRACK, round_dir: last.RD, round_dirs: passes.map(r => r.RD), notes: passes.flatMap(r => r.fb.notes), notes_pending: pending,
    diff_page: `${last.RD}/diff.html`, diff_pages: diffs, ship: ships.length ? ships : undefined,
    rounds: { feedback: passes.reduce((n, r) => n + r.gate.rounds, 0) }, scores_by_round: passes.flatMap(r => r.gate.history), counts: { feedback: passes.map(r => r.gate.counts) },
    residuals: residuals.map(f => ({ id: f.id, severity: f.severity, where: f.where, problem: f.problem, status: f.status, note: f.note || '' })),
    decision_cards: cards.cards, owner_pick: OWNER_PICK, gaps: GAPS, skills_recorded: SKILL_LOG.length, roles: roleReport(), follow_through: follow.tasks,
    review_page: pkg && pkg.review_page, must_open: [...((pkg && pkg.final_pngs) || []), ...ships.flatMap(sh => (sh.coverage && sh.coverage.pngs) || [])], audit, runDir: RUN, orchestrator_next: orchestratorNext(pkg),
    next: status === 'BLOCKED' ? `Send the per-note diff with the residuals and decision cards; do not present the round as done.${pending.length ? ` ${pending.length} note(s) not applied yet.` : ''}`
      : (nextAfter || `Send the owner ${diffs.join(', ')} (one before/after per note) with the updated deliverable.`),
  }
}

// ---- final status: process gaps and a failed audit can never PASS; an owner pick caps at residuals ----
function settle(base) {
  const hard = GAPS.filter(g => g.severity === 'high' || g.severity === 'critical')
  let status = base
  if (['PASS', 'PASS_WITH_RESIDUALS', 'HELD'].includes(status) && hard.length) status = 'BLOCKED'
  else if (status === 'PASS' && OWNER_PICK) status = 'PASS_WITH_RESIDUALS'
  if (status !== base) log(`status ${base} -> ${status}: ${hard.length ? `${hard.length} process gap(s)` : OWNER_PICK}`)
  return status
}
function orchestratorNext(pkg) {
  return [
    `Save this whole result as ${RUN}/review/result.json. Then open every PNG in must_open at full size with the Read tool yourself (G11) and, after each one, append {path, sha256 (shasum -a 256 of the file you opened), note (what you saw, in at least five plain words), ok (false when anything is stretched, squeezed, cut off, off-brand, fake-looking or carries process words)} to ${RUN}/review/opened.json.`,
    `Before any report or share, run python3 ${TOOLS}/report-check.py ${RUN} and send nothing until it exits 0: it fails on any must_open PNG with no opened entry, a file changed since you opened it, a vague note, an image you judged not ok, or a published page with no passing read-back.`,
    `Publishing (G14): after you publish the review page or any deliverable, read it back (for a claude.ai Artifact, the read action for the page and paths for every published file, into ${RUN}/review/readback/), run node ${TOOLS}/publish-check.mjs diff --before ${RUN}/review/index.html --after <the read-back page> --out ${RUN}/review/readback-diff.json, and record {url, readback, diff_report, audience: "owner", published_at (ISO time with offset)} in ${RUN}/review/published.json; then re-run report-check.py. Share the link only when it passes.`,
    `Owner first, then stakeholders (G14): the owner gets every deliverable first. Before ANY share or post to anyone else (a stakeholder, a thread, a channel), save the text that will go out under ${RUN}/review/posts/ and run python3 ${TOOLS}/report-check.py ${RUN} --may-share <audience> --url <the owner copy's url> --ok-quote "<the owner's OK, word for word>" --text <that file>, and share nothing until it exits 0. The OK is the owner's yes (and nothing else) in ${RUN}/answers.json to a card in ${RUN}/cards.json whose question is exactly "Share <url> with <audience>?", given AFTER that copy's published_at, with no owner message or answer after it other than another plain yes (the newest owner word decides; ask again otherwise). An owner chat message ("<url> looks good, share it") is the reason to put that card, never the OK; relayed words and anyone else's never count. It also checks the text's freeze and deadline dates against ${FREEZE}. Then record {url, audience (who saw it), owner_ok (that quote), copy (the owner copy's url, when url differs), kind ("page" or "post"), published_at, text (the saved text file), readback, diff_report} in ${RUN}/review/published.json and re-run report-check.py.`,
    `Steering: run ${STEER_CMD} check ${RUN} before any report. If it exits 1, a steer block arrived after packaging: resume with resumeFromRunId and a new invocation so the steer gate applies it; never report or share with a block open.`,
    OWNER_PICK ? `The owner proxy is not trusted this run (${OWNER_PICK}): present the options or the result for the owner's own pick or approval; do not present the scores as a pass.` : '',
    GAPS.length ? `Process gaps are listed in gaps; a missing skill means re-invoking with resumeFromRunId after fixing the step, never writing proof by hand.` : '',
  ].filter(Boolean)
}
// ---- gauntlet core v2 END ----

// ================= design track body =================
const IS_ART = TRACK === 'art'
const IS_DATA = TRACK === 'data'
const IS_UI = !IS_ART && !IS_DATA
const REQUIRED = IS_ART ? ['intent', 'diverge', 'polish', 'voice', 'humanize'] : ['intent', 'craft', 'copy', 'voice', 'polish', 'measure', 'humanize', 'design_system']
if (IS_DATA) REQUIRED.push('dataviz')
if (IS_UI && SIZE !== 's') REQUIRED.push('market_research')

const it = await runIntake()
// data track: metrics posted to chat go out as a chart through the chart_post role (R6.7)
const METRIC_POST = IS_DATA && postsMetrics(it)
if (METRIC_POST) REQUIRED.push(CHART_ROLE())
if (it.ambiguity.blocking && !READING) {
  return { status: 'NEEDS_OWNER', question: it.ambiguity.question, readings: it.ambiguity.readings || [], restatement: it.restatement, runDir: RUN }
}
if (!ANTI.length) log('no anti-exemplar captures in args.antiExemplars: the G3 anti-exemplar side-by-side is skipped this run (fill anti_exemplars in the profile)')

// ---- /gauntlet feedback: one batched pass on the delivered design, then the nothing-lost, render and design re-gate ----
if (FEEDBACK.length) {
  await applyAnswers('feedback', 'Fix', ANSWER_STAGES)
  return await feedbackRound(it, {
    deliverable: `${RUN}/designs/final/ (pages, meta.json, PNGs and page text)`,
    target: `${RUN}/designs/final/ and the real pages it changes`,
    lenses: IS_ART ? [LENS.owner, LENS.craft, LENS.brand, VERIFY.provenance] : [LENS.owner, LENS.craft, LENS.cold, LENS.readability, LENS.brand, LENS.context],
    fixRoles: ['polish'],
    // the apply step owes every required role, so the audit never has to remedy measure and repackage (2026-12-03)
    applyRoles: IS_ART ? ['polish'] : ['polish', 'measure'],
    required: IS_ART ? ['polish'] : ['polish', 'measure'],
    minScore: 8.0,
    ownerMin: 8.5,
    extraPass: IS_ART ? undefined : (xs => xs.every(x => x.key !== LENS.cold.key || x.v.pass === true)),
    extraNote: 'the cold reader must pass',
    applyNote: IS_ART ? `Generated images go under ${RUN}/art/ with a provenance entry each.` : `Keep every option inside the real page; update ${RUN}/designs/final/meta.json (rendered_in, surrounding, added_height_px, data_source, widths, pngs). Invoke ${sk('polish')} on the changed parts only, then ${sk('measure')} on them (off-scale values before and after).`,
  })
}

// ---- S1 ground truth (read-only outside the run folder; browser-heavy, so capped) ----
phase('Ground truth')
const GT = [
  { key: 'screens', task: `Capture the real current screens for every target and every sibling state with node ${TOOLS}/shoot.mjs --widths 1440,390 --themes light,dark --out ${RUN}/shots/before/ (it saves each page's visible text, first-screen text and heading outline next to the PNG). Back up every target's source and saved text: python3 ${TOOLS}/text-audit.py snapshot <files> --out ${RUN}/backup/ (no --facts: intake is over, so snapshot --facts is refused and only the pages intake backed up (${RUN}/facts.intake-manifest.json) count as owner dates; a date on a page intake did not back up goes in your summary as one the owner must confirm, never into ${RUN}/facts.json). List the signature elements of the current UI (shapes, lockups, colors, type scale, tab placement) in ${RUN}/ground-truth/signature.md: keep them unless the ask changes them.` },
  { key: 'code', task: `Map the code: every entry point that renders this, the components and tokens to reuse, and prior art already built. Write ${RUN}/ground-truth/code-map.md.` },
  { key: 'domain', task: `Domain mechanic: how this works today, from code, threads and merged work; what already exists or was already fixed. Write ${RUN}/ground-truth/domain.md with a source for every claim. The domain-model gate checks this before any mock.` },
  { key: 'surfaces', task: `Surface inventory: every place that renders this feature (pages, emails and flows, admin, posts, images, sibling states). Merge each into ${RUN}/scope.json as a surface item with its source.` },
  { key: 'brand', roles: ['design_system'], task: `Brand sheet from live assets (tokens as hex values, type scale, live hero art, campaign creative when this is campaign work) into ${RUN}/ground-truth/brand.md${mapped('design_system') ? `, using ${sk('design_system')}` : ''}. Capture 3-6 named exemplars (our own best screens first, then best-in-class; include the exemplars in ${SETTINGS}, or the profile defaults when it lists none) into ${RUN}/exemplars/. ${ANTI.length ? `Copy these real anti-exemplar captures into ${RUN}/exemplars/anti/ unchanged: ${JSON.stringify(ANTI)}.` : 'The profile has no anti-exemplar captures; list its text anti-exemplars in ' + RUN + '/exemplars/anti.txt and never draw or generate stand-ins.'}` },
]
if (IS_DATA) GT.push({ key: 'data', task: `Data inventory: the real questions the team asks (from its threads), live production data shapes from every source system, and the components of dashboards the owner already likes. Write ${RUN}/ground-truth/data.md.` })
if (IS_ART) GT.push({ key: 'inspiration', task: `Inspiration research: world-class references and current trends for this kind of art; name the specific visual moves worth borrowing; note the current year and the brand's own vocabulary. Write ${RUN}/ground-truth/inspiration.md with images in ${RUN}/exemplars/.` })
const truth = await fan(GT.map(g => () => step(`${CTX}
GROUND TRUTH (${g.key}). Read-only outside ${RUN}. ${g.task}
Return a short summary with the file paths you wrote.`, { label: `truth:${g.key}`, phase: 'Ground truth', roles: g.roles || [] })), 'ground truth', 'Ground truth')
const truthMissing = GT.filter((g, i) => !truth[i]).map(g => g.key)
if (truthMissing.length) log(`ground truth missing: ${truthMissing.join(', ')}; judges are told`)

// ---- S2 frame, then the domain-model gate (G2) before any mock ----
phase('Frame')
await applyAnswers('frame', 'Frame')
const brief = await step(`${CTX}
FRAME. Invoke ${sk('intent')} (journey and articulate modes when available). Using ${RUN}/ground-truth/ and the intake below, write ${RUN}/brief.md with: the artifact's job for its reader and the 5-second question; the success metric; every state (empty, error, loading, edge, signed out, phone); a word budget written as the line "Word budget: N" (the total; first screen ${FIRST_SCREEN} words or fewer; the gate reads this line itself); a phone-screen budget written as the line "Phone screens: N" (how tall the page may be at 390, in phone screens. It is capped: no more than today's count (${RUN}/shots/before/*-390-*.meta.json) and never over ${PHONE_MAX}; a higher budget needs the owner's OK given after the run started, quoted on the same line as owner OK: "<their words>" (text-audit.py screens fails a budget over its cap without one)); the touch-list of what may change; protected content (anything approved or praised) and the constraints; answers to the premise checklist (object, decision served, surface and audience, goal in the owner's words, trigger and mechanism, value metric, human in the loop, already exists); the domain model with sources.${IS_DATA ? ` Add: one chart per section with the takeaway as its title (invoke ${sk('dataviz')}); never an indexed "100 = first value" chart; no verdicts without a fair baseline.` : ''}${IS_ART ? ' Add: the bar is the everyday brand unless this is campaign work; the bans and anti-exemplars; the delivery sizes.' : ''}
Intake: ${JSON.stringify(it)}
Ground truth gaps: ${truthMissing.join(', ') || 'none'}
Return the brief path and the 5-second question.`, { label: 'frame:intent', phase: 'Frame', roles: IS_DATA ? ['intent', 'dataviz'] : ['intent'] })

// domain residuals the frame settled or took instead of stopping: every later step reads them from the ask.md settled and
// taken blocks the card writer appends; the review page lists them
const FRAME_PICKS = []
const domainGate = await gateLoop({
  name: 'domain',
  target: `${RUN}/ground-truth/domain.md and the premise and domain-model sections of ${RUN}/brief.md (no mock exists yet)`,
  lenses: [LENS.domain, LENS.goal],
  minScore: 8,
  cap: 2,
  fixers: [{ key: 'domain', scope: `${RUN}/ground-truth/domain.md and the premise and domain sections of ${RUN}/brief.md (research more from code, threads and merged work; never invent a mechanic)` }],
  reframe: 'read the code path and the original threads again from scratch; quote them',
})
// settle mode: when every residual is an owner question (no defect the run could still fix, every lens heard), one a
// standing source answers or one with a reversible pick (a mock is only a mock) does not stop the run before mocking;
// only an owner-only call no source settles does. A defect, an unheard lens or a gate blocked with no residuals stops as before.
if (domainGate.status === 'BLOCKED') {
  const last = domainGate.history[domainGate.history.length - 1] || {}
  const settleable = domainGate.residuals.length > 0 && domainGate.fixableResiduals.length === 0 && !(last.missing > 0)
  const cards = await decisionCards(domainGate.residuals, 'domain model or premise unresolved before any mock', 'frame', settleable ? { settle: true } : {})
  const done = new Set([...cards.resolved, ...cards.taken].map(x => String(x.id)))
  const allSettled = settleable && !cards.blocking.length && domainGate.residuals.every(f => done.has(String(f.id)))
  if (!allSettled) return { status: 'NEEDS_OWNER', question: 'The domain model or premise could not be confirmed before mocking.', residuals: domainGate.residuals.map(f => ({ id: f.id, severity: f.severity, problem: f.problem, note: f.note || '' })), decision_cards: cards.blocking.length ? cards.blocking : cards.cards, owner_questions: OWNER_QUESTIONS, settled: cards.resolved, runDir: RUN, next: 'Ask the owner only these card questions (any owner_questions were taken as reversible picks); re-invoke with answers.' }
  FRAME_PICKS.push(...cards.resolved.map(x => ({ id: x.id, settled: `${x.how} (${x.source}: "${x.quote}")` })), ...cards.taken.map(x => ({ id: x.id, pick: x.pick, undo: x.reversible_by })))
  log(`frame: every domain residual was settled from a standing source (${cards.resolved.length}) or taken as a reversible pick (${cards.taken.length}); mocking continues`)
}
const steer1 = await channelCheck(it, 'Frame')
if (steer1) return steer1

// ---- art: 12-up sheet (cost first), owner picks, then narrow ----
if (IS_ART && !A.pick) {
  phase('Diverge')
  const n = Number(A.variants) || 12
  const costHold = await costGate('art-sheet', `${n} generated images for one numbered sheet`, 'Diverge')
  if (costHold) return costHold
  const sheet = await step(`${CTX}
ART SHEET. Invoke ${sk('diverge')} to produce ${n} truly distinct directions for the SAME slot, grounded in ${RUN}/ground-truth/brand.md and inspiration.md. The cost was stated and approved. Use only the image models ${PROFILE} allows; never a banned model (${BANNED_MODELS.join(', ')}); never CSS-only or vector-only art. Save every generated image under ${RUN}/art/sheet/ and log each in ${PROVENANCE} ({path, model, provider, cost_usd, step: "art:sheet"}). Put exact text, numbers and logos in code, never in the generated image. Make ONE numbered sheet at ${RUN}/designs/sheet.png plus phone-size thumbnails at ${RUN}/designs/sheet-phone.png. QA every image at full size: anatomy, garbled text, realism, dates, postage-stamp legibility. Recommend a top 3 judged on brand-sheet fit, distance from the anti-exemplars, thumbnail legibility, realism and fit to the owner's last-picked words. Report cost per image and total (provider-reported) in ${RUN}/cost/art-sheet.actual.json.
Return: sheet paths, the top 3 with one line each, cost.`, { label: 'art:sheet', phase: 'Diverge', roles: ['diverge'] })
  const pkg = await packageRun({ status: 'AWAITING_PICK', track: TRACK, intake: it, sheet }, 'This is an art sheet: the review page shows the numbered sheet large, the phone thumbnails, the recommended top 3 and the cost. No findings table yet.')
  return { status: 'AWAITING_PICK', sheet, review_page: pkg && pkg.review_page, must_open: (pkg && pkg.final_pngs) || [], gaps: GAPS, next: 'Show the sheet, take the pick (numbers or a combination), re-invoke with resumeFromRunId and args.pick', runDir: RUN }
}

// ---- S3 diverge (ui, data) ----
let options = []
if (IS_ART) {
  phase('Converge')
  // the sheet ran in the earlier invocation; carry its recorded proof forward instead of re-asserting it
  const carried = await steered(`${CTX}
CARRY FORWARD (G1). Read ${RUN}/skills.json, which the package step of this run's sheet invocation wrote from the recorded skill log. Return, unchanged, every entry whose step is "art:sheet" as skills_invoked (with its role, skill, changed, proof and artifact). Return an empty list if there is none; never write a new entry.`, { label: 'art:carry-skills', phase: 'Converge', schema: STEP })
  ;((carried && carried.skills_invoked) || []).forEach(e => SKILL_LOG.push({ ...e, step: 'art:sheet', phase: 'Diverge', carried: true }))
  if (!skillMiss(SKILL_LOG, need('diverge')).length) log('carried the sheet step proof forward')
  const costHold = await costGate('art-narrow', `narrowing passes and final renders from the pick "${A.pick}"`, 'Converge')
  if (costHold) return costHold
  await step(`${CTX}
NARROW from the owner's pick: "${A.pick}". The cost was stated and approved. Go 12 -> 3 -> 2 -> 1 with focused passes (whitespace via ${sk('polish')}, tiers, sizes), each with a before/after in ${RUN}/designs/narrow/. Composite exact text, numbers and logos in code on top of the generated plate. Generated plates go under ${RUN}/art/narrow/ with a ${PROVENANCE} entry each (profile models only). Render every delivery size in light and dark into ${RUN}/designs/final/. QA at full size (anatomy, garbled text, realism, dates, postage-stamp test). Report the provider-reported cost.`, { label: 'art:narrow', phase: 'Converge', roles: ['polish'] })
} else {
  phase('Diverge')
  const N = SIZE === 's' ? Math.min(2, Number(A.variants) || 2) : (Number(A.variants) || 3)
  const DEFAULT_DIRS = [
    { key: 'a-least-footprint', brief: 'the clearest answer to the 5-second question with the least added footprint, on existing components and the page\'s own style' },
    { key: 'b-exemplar-pattern', brief: 'the strongest pattern from the best exemplar, adapted to this brand and its signature elements' },
    { key: 'c-first-principles', brief: 'from first principles for this reader and goal; may restructure within the touch-list' },
  ]
  const DIRS = (Array.isArray(A.directions) && A.directions.length ? A.directions : DEFAULT_DIRS).slice(0, Math.max(1, N))
  const made = await pipeline(DIRS,
    d => step(`${CTX}
DIRECTION ${d.key}: ${d.brief}
Build this option IN real context: inject into the real page DOM, or use the real components with real data. Skill chain, each through the Skill tool: ${sk('intent')} -> ${sk('craft')} -> ${sk('copy')} with ${sk('voice')} on all copy (brand register, real samples) -> ${mapped('design_system') ? `${sk('design_system')} for components and tokens -> ` : ''}art only if a slot needs it (profile image models, cost stated first) -> ${sk('polish')}.
Render with node ${TOOLS}/shoot.mjs at 1440 then 390, light and dark, every state in ${RUN}/brief.md, into ${RUN}/designs/${d.key}/. The capture must show the change INSIDE the real page with its real surrounding content (for example the buy box, header, nav and neighbouring sections), never a gray or blank stand-in page or a placeholder block. Measure the height each change adds and write ${RUN}/designs/${d.key}/meta.json: {rendered_in (the real page URL or local copy you injected into), surrounding [{element, present, png}], added_height_px, data_source (where the real data came from, with date and n), widths (1440 first), pngs, states}. Check it with python3 ${TOOLS}/context-check.py ${RUN}/designs/${d.key}/meta.json and fix until it exits 0. Open every PNG.
Return a short summary.`, { label: `design:${d.key}`, phase: 'Diverge', roles: ['intent', 'craft', 'copy', 'voice', 'polish', 'design_system'], register: 'brand_page' }),
    (summary, d) => steered(`${CTX}
SELF-CRITIQUE of ${d.key}: compare ${RUN}/designs/${d.key}/ side by side with ${RUN}/exemplars/ and today's page in ${RUN}/shots/before/. It must clearly beat both; list what it must fix. Read-only; score 0-10; prior_checks is an empty list; skills_invoked is an empty list.`, { label: `selfcrit:${d.key}`, phase: 'Diverge', schema: GATE })
      .then(c => ({ key: d.key, where: `${RUN}/designs/${d.key}/`, summary: summary && summary.summary, critique: c })))
  options = made.filter(Boolean)
  if (!options.length) throw new Error('gauntlet: no design direction survived; nothing to judge')
  // G2 before any judging: every option sits in the real page with real data (#88 v1 gray page, #16 invented module, #46 phone-only)
  const ctxCheck = (o, tag) => steered(`${CTX}
REAL-CONTEXT CHECK (G2) for option ${o.key}. You are ${LENS.context.who.replace(`${RUN}/designs/*/meta.json`, `${RUN}/designs/${o.key}/meta.json`)}
Read-only. prior_checks and skills_invoked are empty lists; findings for each failed measure.`, { label: `context:${o.key}:${tag}`, phase: 'Diverge', schema: GATE })
  for (let pass = 1; pass <= 2; pass++) {
    const checks = await fan(options.map(o => () => ctxCheck(o, `p${pass}`)), `context:p${pass}`, 'Diverge')
    const bad = options.filter((o, i) => !checks[i] || lensProblems(LENS.context, checks[i]).length)
    if (!bad.length) break
    log(`real context failed for ${bad.map(o => o.key).join(', ')} (pass ${pass})`)
    if (pass === 2) {
      const keep = options.filter(o => !bad.includes(o))
      if (keep.length) { options = keep; log(`dropped from judging (not in real context): ${bad.map(o => o.key).join(', ')}`) }
      else GAPS.push({ kind: 'context', where: 'diverge', severity: 'high', detail: `no option was rendered in real context: ${bad.map(o => o.key).join(', ')}` })
      break
    }
    await fan(bad.map(o => () => step(`${CTX}
REAL-CONTEXT REBUILD for option ${o.key}. It failed the real-context check: rebuild it INSIDE the real page (inject into the live DOM or a saved copy of the real page), with the real surrounding content visible and real data, at 1440 first, then 390. Update ${RUN}/designs/${o.key}/ and its meta.json, and run python3 ${TOOLS}/context-check.py on it until it exits 0. Change nothing else about the direction. Open every PNG.`, { label: `context-fix:${o.key}`, phase: 'Diverge', roles: ['polish'] })), 'context-fix', 'Diverge')
  }
}

// ---- S4 judge (calibrated; an advisory panel hands the pick to the owner) ----
phase('Judge')
const tasteLenses = [LENS.owner, LENS.craft]
const advisory = await calibrate(tasteLenses)
let pick = { winner: IS_ART ? 'final' : (options[0] && options[0].key), ranked: [], res: [], grafts: [], mustFix: [], close: false }
if (!IS_ART && options.length > 1) {
  const judges = [LENS.owner, LENS.cold, LENS.evidence, LENS.craft, LENS.goal]
  if (SIZE !== 's') judges.push(LENS.intent, LENS.copy, LENS.domain)
  if (IS_UI && SIZE !== 's') judges.push(LENS.market)
  if (SIZE === 's' && IS_DATA) judges.push(LENS.domain)
  pick = await judgePanel(options, judges, 'Judge', advisory)
  if (A.pick && options.some(o => o.key === A.pick)) { pick.winner = A.pick; pick.close = false; log(`owner picked ${A.pick}`) }
  else if (OWNER_PICK) {
    const cards = await decisionCards([{ question: `Which direction? The owner proxy is not trusted this run (${OWNER_PICK}), so its ranking is advisory.`, ranked: pick.ranked, options: options.map(o => ({ key: o.key, where: o.where })), default: pick.winner }], 'owner pick; advisory panel')
    const pkg = await packageRun({ status: 'AWAITING_PICK', track: TRACK, intake: it, options: options.map(o => ({ key: o.key, where: o.where, summary: o.summary })), panel: pick.res, ranked: pick.ranked, decision_cards: cards.cards }, 'This is a pick page: show every direction side by side at 1440 then 390 with the advisory scores, and the decision card.')
    return { status: 'AWAITING_PICK', reason: OWNER_PICK, ranked: pick.ranked, decision_cards: cards.cards, review_page: pkg && pkg.review_page, must_open: (pkg && pkg.final_pngs) || [], gaps: GAPS, runDir: RUN, next: 'Show the directions; re-invoke with resumeFromRunId and args.pick set to the chosen key.' }
  }
}
const tie = pick.close ? await decisionCards([{ question: 'Top two directions are within 0.5 on a taste call', ranked: pick.ranked, default: pick.winner }], 'taste tie; the default applies after the profile decision timer') : { cards: [] }
if (!IS_ART && options.length > 1) await milestonePreview('S4 winner', [`winning direction ${pick.winner} (${RUN}/designs/${pick.winner}/, real-context checked)`, `panel ranking ${pick.ranked.map(([k, v]) => `${k} ${v.toFixed(1)}`).join(', ')}`], 'converging the winner, then the full gate loop and verify')

// ---- S5 converge ----
let converge = null
if (!IS_ART) {
  phase('Converge')
  converge = await step(`${CTX}
CONVERGE. Build the winner "${pick.winner}" from ${RUN}/designs/${pick.winner}/ plus these grafts: ${JSON.stringify(pick.grafts)}; fix its must-fix list: ${JSON.stringify(pick.mustFix)}.
Cover every sibling state with real data into ${RUN}/designs/final/, inside the real page as in the direction, and write ${RUN}/designs/final/meta.json with the same real-context fields (rendered_in, surrounding, added_height_px, data_source, widths, pngs). Put exact text, numbers and logos in code over any generated art. Invoke ${sk('measure')} (grid and type audit on the profile's spacing scale): drive off-scale values to 0 and report count_before and count_after; also record them in ${RUN}/designs/final/meta.json as off_scale {before, after}. Check widths 360, 390 and 430 (plus 500-1280 for layout work) and image aspect ratios with node ${TOOLS}/render-lint.mjs --widths 1440,430,390,360 --out ${RUN}/designs/final/render-lint.json (render_lint in meta.json; widths lists 1440 first, then 430, 390 and 360), and run python3 ${TOOLS}/context-check.py ${RUN}/designs/final/meta.json --measured until it exits 0. Then invoke ${sk('polish')}.${IS_DATA ? ` Every chart goes through ${sk('dataviz')}: takeaway title, plain numbers.` : ''} ${A.approvedMock ? `The owner approved ${A.approvedMock}: build it as drawn and list any element that differs.` : ''}
Render the final pages with node ${TOOLS}/shoot.mjs into ${RUN}/designs/final/. Open every PNG. Return a short summary.`, { label: 'converge:build', phase: 'Converge', roles: IS_DATA ? ['measure', 'polish', 'design_system', 'dataviz'] : ['measure', 'polish', 'design_system'] })
}
let chartPost = null
if (METRIC_POST) chartPost = await step(`${CTX}
METRIC POST CHARTS (R6.7). This run will post metrics to chat. For every metric the post carries, invoke ${sk(CHART_ROLE())} with the real numbers from ${RUN}/facts.json: the takeaway is the title, caveats sit on the image, plain numbers, never an indexed "100 = first value" chart. Save each chart image under ${RUN}/designs/final/post-charts/ and write the post text (2-4 lines that point at the charts) to ${RUN}/designs/final/post.txt. Open every image. Return the paths.`, { label: 'converge:post-charts', phase: 'Converge', roles: [CHART_ROLE()] })
const steer2 = await channelCheck(it, 'Converge')
if (steer2) return steer2

// ---- S6 gate loop ----
const gateLenses = IS_ART
  ? [LENS.owner, LENS.craft, LENS.cold, LENS.evidence, LENS.brand]
  : [LENS.owner, LENS.craft, LENS.cold, LENS.evidence, LENS.goal, LENS.readability, LENS.brand, LENS.context]
if (!IS_ART && SIZE !== 's') gateLenses.push(LENS.intent, LENS.copy, LENS.domain)
if (IS_UI && SIZE !== 's') gateLenses.push(LENS.market)
if (IS_DATA && SIZE === 's') gateLenses.push(LENS.domain)
await applyAnswers('stop', 'Gate', ['feedback'])
const gate = await gateLoop({
  name: 'design',
  target: `${RUN}/designs/final/ and the real pages it changes`,
  lenses: gateLenses,
  minScore: 8.0,
  ownerMin: 8.5,
  advisory,
  extraPass: xs => xs.every(x => x.key !== LENS.cold.key || x.v.pass === true),
  extraNote: 'the cold reader must pass',
  fixRoles: ['polish'],
  reframe: IS_DATA ? 'the real team questions, one chart per question with the takeaway title, and fewer words on the first screen' : 'real data, the strongest exemplar move not yet used, first principles for the 5-second question, removing elements rather than adding',
})

// ---- S7 verify (its own bounded loop) ----
phase('Verify')
const verifyLenses = [VERIFY.coverage, VERIFY.nothingLost, VERIFY.render, VERIFY.facts, VERIFY.provenance]
if (METRIC_POST) verifyLenses.push({ key: 'metric-chart', measures: ['metrics_without_chart', 'post_lines'], who: `the metric post auditor (R6.7). Every metric in ${RUN}/designs/final/post.txt appears on a chart image in ${RUN}/designs/final/post-charts/ made through ${sk(CHART_ROLE())}; report metrics_without_chart (limit 0) and post_lines (limit 4).` })
if (A.approvedMock) verifyLenses.push(VERIFY.mockVsBuild(A.approvedMock, `${RUN}/designs/final/`))
if (IS_DATA) verifyLenses.push({ key: 'layout-sweep', measures: ['pages_checked', 'render_lint_hits'], who: `the layout sweep auditor (data track). For EVERY page and tab of the dashboard, in light and dark, at 1440, 1024, 768 and 390: node ${TOOLS}/render-lint.mjs --widths 1440,1024,768,390 --themes light,dark <each page url> --out ${RUN}/review/layout-sweep.json, and open each capture. Report measures pages_checked (value = pages x themes x widths; ok only when it covers every page in ${RUN}/scope.json) and render_lint_hits (limit 0). Check that numbers agree across pages and denominators match the question.` })
const verify = await gateLoop({ name: 'verify', target: `${RUN}/designs/final/ (every PNG, meta.json and the page text) and the real pages it changes`, lenses: verifyLenses, minScore: 0, cap: 2 })
const spot = A.batchManifest ? await spotCheck(A.batchManifest, 'generated batch items', A.knownBad) : null
const yld = A.batchManifest ? await yieldGate(A.batchManifest, 'generated batch items') : null
if (gate.status !== 'BLOCKED' && verify.status !== 'BLOCKED') await milestonePreview('S6 PASS', [`final design ${gate.status} at the gate and ${verify.status} in verify`, `annotated finals in ${RUN}/designs/final/`], 'packaging and the self-audit')

// ---- S8 package, follow-through and audit ----
const base = (gate.status === 'BLOCKED' || verify.status === 'BLOCKED' || (spot && !spot.clean) || (yld && !yld.ok)) ? 'BLOCKED'
  : ((gate.status === 'PASS_WITH_RESIDUALS' || verify.status === 'PASS_WITH_RESIDUALS') ? 'PASS_WITH_RESIDUALS' : 'PASS')
const residuals = [...gate.residuals, ...verify.residuals]
const cards = base === 'BLOCKED' ? await decisionCards(residuals.filter(f => BLOCK_SEV.includes(f.severity)), 'blocking residuals at the stop', 'stop') : { cards: [] }
const ownerCard = (OWNER_PICK && base !== 'BLOCKED') ? await decisionCards([{ question: `Approve the final design? The owner proxy is not trusted this run (${OWNER_PICK}).`, scores_by_round: gate.history, default: 'hold at preview until the owner answers' }], 'owner approval; uncalibrated proxy', 'stop') : { cards: [] }
const allCards = [...tie.cards, ...cards.cards, ...ownerCard.cards]
const pre = settle(base)
const pkg = await packageRun({ status: pre, track: TRACK, intake: it, frame_picks: FRAME_PICKS, brief: brief && brief.summary, converge: converge && converge.summary, post_charts: chartPost && chartPost.summary, panel: pick.res, ranked: pick.ranked, winner: pick.winner, domain_gate: domainGate, gate, verify, spot, decision_cards: allCards })
const follow = await followThrough(it, allCards)
const audit = await selfAudit(REQUIRED, pkg)
const status = settle(base)

return {
  status,
  track: TRACK,
  winner: pick.winner,
  ranked: pick.ranked,
  rounds: { domain: domainGate.rounds, gate: gate.rounds, verify: verify.rounds },
  scores_by_round: gate.history,
  counts: { gate: gate.counts, verify: verify.counts },
  residuals: residuals.map(f => ({ id: f.id, severity: f.severity, where: f.where, problem: f.problem, status: f.status, note: f.note || '' })),
  decision_cards: allCards,
  owner_pick: OWNER_PICK,
  gaps: GAPS,
  skills_recorded: SKILL_LOG.length, roles: roleReport(),
  follow_through: follow.tasks,
  review_page: pkg && pkg.review_page,
  must_open: (pkg && pkg.final_pngs) || [],
  spot_check: spot,
  yield: yld,
  previews: PREVIEWS,
  audit,
  runDir: RUN,
  orchestrator_next: orchestratorNext(pkg),
  next: status === 'BLOCKED' ? 'Send the residuals, gaps and decision cards; do not present this as done.' : `Deliver per the profile; stop at ${STOP_AT}. For a build, hand ${RUN}/designs/final/ to build-gauntlet.js as approvedMock.`,
}
