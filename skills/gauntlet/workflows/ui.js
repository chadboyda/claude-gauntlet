export const meta = {
  name: 'gauntlet-ui',
  description: 'UI or design: real context, 3 directions judged with the owner\'s words, a final comp, optional build, 2-4 lens review and fix loop, annotated preview',
  whenToUse: 'A screen, a redesign, a dashboard: visible UI where taste matters',
  phases: [
    { title: 'Intake', detail: 'one agent reads the context, writes a short brief' },
    { title: 'Understand', detail: 'today\'s surface and exemplars' },
    { title: 'Directions', detail: '3 directions, 2 judges, final comp' },
    { title: 'Build', detail: 'only past preview' },
    { title: 'Review', detail: '2-4 lenses' },
    { title: 'Fix', detail: 'bounded fix loop' },
    { title: 'Report', detail: 'annotated before/after' },
  ],
}
const DEFAULTS = { rounds: 3, stopAt: 'preview' }
// ---- gauntlet core v3 BEGIN (edit scripts/core.js, then check-workflows.mjs --sync) ----
// Prompts never change per call (no times, steer text or answers), so a resume reuses every finished step.
const A = args || {}
const RUN = String(A.run || ''), OUT = String(A.out || `${RUN}/out`)
const H = String(A.tools || '${CLAUDE_PLUGIN_ROOT}/skills/gauntlet/scripts'), PY = 'python3 H'
const ROUNDS = Math.max(1, Math.min(4, Number(A.maxRounds) || DEFAULTS.rounds))
const SK = { review: 'code-review', simplify: 'simplify', intent_evaluate: 'gauntlet:basic-intent-evaluate', fortify: 'gauntlet:basic-polish', ...Object.fromEntries('intent craft polish inclusion copy voice humanize diverge'.split(' ').map(k => [k, `gauntlet:basic-${k}`])), ...(A.skills || {}) }
if (!A.skills) log('no skills map: roles use gauntlet:basic-* stand-ins')
const BASE = `RUN ${RUN}. Ask: ${RUN}/ask.md. More: ${RUN}/context.md (read only what you need). H = ${H}.
- Read ${RUN}/steer.md first if it exists: the owner's newest notes win. Apply those your step touches, then python3 H/steer.py ack ${RUN} <n> --label <step> --how "<what>". Reviewers: an unfollowed note is a high finding.
- Decide, never ask: settle calls from the owner's written words or take the reversible pick. Log notable calls: python3 H/run.py call ${RUN} "<call>" --why "<source>" --undo "<how>".
- Hard stops only: moving money, prod data writes, customer sends, weaker security or privacy, merging strict-risk work, paid spend over the cap (python3 H/run.py spend ${RUN} <usd> --what "<step>" --estimate exits 1). Skip it, list it under held, finish the rest.
- Keep owner facts in ${RUN}/facts.json; invent no dates. Use named skills via the Skill tool.
- Write under ${OUT}/<step>/ or the brief's worktree. Long commands: background plus Monitor. Read each PNG you make. Open nothing on the owner's screen.`
const LENSES = {
  intent: `${SK.intent_evaluate}: does it do the job the ask names, in the owner's words? Check each must-keep item and done_when. Visible: add a low finding 'UX health N/100'; a low score is a residual, never another round.`,
  taste: `${SK.craft} critique then audit of the real render, harsh, against the exemplars and the owner's taste words (quote them). Nothing visible: no findings.`,
  states: `${SK.fortify}: every state (empty, loading, error, long text, 0 and huge numbers) works and reads well.`,
  polish: `${SK.polish} and ${SK.inclusion}: states, spacing, focus, keyboard, hit areas, motion, phone 390 and desktop 1440.`,
  code: `${SK.review} and ${SK.simplify} on the diff: real bugs, missing tests, silent failures, contract mismatches. High confidence only.`,
  correctness: 'Adversarial: try to make it give a wrong number, state or result; cross-check one number against the real source, read-only.',
  copy: `${SK.copy}, ${SK.voice}, ${SK.humanize} on every string: the reader's register, plain words, no AI tells, nothing embarrassing.`,
  security: 'Security, privacy: auth, abuse, injection, data exposure, rate limits.',
  money: 'Money: totals, prices, refunds, payouts, rounding, double charges; check real records read-only.',
}
const DESIGN = `DESIGN (anything a person sees): follow H/design.md with intent = ${SK.intent}, craft = ${SK.craft}, each a Skill call with args; list them in skills.`
const SEV = ['critical', 'high', 'medium', 'low'], STR = { type: 'string' }, BOOL = { type: 'boolean' }, LIST = { type: 'array', items: STR }
const OBJ = (properties, required) => ({ type: 'object', properties, required })
const WHY = { type: 'array', items: OBJ({ id: STR, why: STR }, ['id', 'why']) }
const BRIEF_SCHEMA = OBJ({ brief: STR, taste: LIST, exemplars: LIST, lenses: { type: 'array', items: { type: 'string', enum: Object.keys(LENSES) } }, directions: { type: 'integer' }, visible: BOOL,
  risk: OBJ({ security: BOOL, money: BOOL, strict: BOOL }, ['security', 'money', 'strict']) }, ['brief', 'lenses', 'risk'])
const WORK = OBJ({ summary: STR, paths: LIST, pr: STR, held: LIST, calls: LIST, skills: LIST }, ['summary', 'paths'])
const FIND = OBJ({ findings: { type: 'array', items: OBJ({ severity: { type: 'string', enum: SEV }, title: STR, where: STR, fix: STR }, ['severity', 'title', 'fix']) } }, ['findings'])
const FIXED = OBJ({ fixed: LIST, refuted: WHY, deferred: WHY, held: LIST, summary: STR }, ['fixed', 'refuted', 'deferred', 'summary'])
const REPORT = OBJ({ summary: STR, preview: LIST, calls: LIST, facts_problems: LIST, open_notes: LIST }, ['summary', 'preview', 'calls'])
const LEDGER = [], GAPS = [], HELD = []
let AGENTS = 0, CTX = BASE, B = { brief: String(A.brief || ''), taste: [], exemplars: [], lenses: [], risk: A.risk || {} }

async function step(label, prompt, o) {   // one retry, then go on and report the gap
  for (let i = 0; i < 2; i++) {
    AGENTS++
    let r = null
    try { r = await agent(`${CTX}\n\nSTEP ${label}\n${prompt}`, { ...o, label: i ? `${label}:retry` : label }) } catch (e) { log(`${label}: ${String(e).slice(0, 120)}`) }
    if (r != null) { (r.held || []).forEach(h => HELD.push(`${label}: ${h}`)); return r }
    log(`${label}: no result${i ? '; going on, reported as a gap' : '; one retry'}`)
  }
  GAPS.push(label)
  return null
}
function setBrief(r) {
  if (r) B = { ...B, ...r }
  const t = String(B.brief || '')
  if (t.length > 1000) log(`brief cut to 1000 of ${t.length} chars`)
  CTX = `${BASE}\nBRIEF: ${t.slice(0, 1000)}` + ((B.taste || []).length ? `\nOWNER'S TASTE WORDS: ${B.taste.slice(0, 4).join(' | ')}` : '') + ((B.exemplars || []).length ? `\nEXEMPLARS: ${B.exemplars.slice(0, 6).join('; ')}` : '')
}
async function intake(extra) {
  const r = await step('intake', `INTAKE: only you read the big context: ${RUN}/ask.md, ${JSON.stringify(A.sources || [])}, CLAUDE.md and memory files.
- Name the object (surface, repo, reader) and the decision it serves. Find what exists (PRs, branches, past runs); redo no done work.
- Write ${RUN}/context.md (at most 10 KB, sourced excerpts) and ${RUN}/facts.json ([{fact, quote, source, keep: true}]: owner dates, numbers, names, promises, must-keep).
- Settle open questions from the sources; log each (run.py call). Visible work: run intent's context mode as a Skill call (reuse docs/design/INTENT-CONTEXT.md) and put users, constraints and success in the brief.
- Return a brief (800 chars max: goal, object, decisions with quotes, must-keep, done_when, repo, worktree), taste words verbatim (4 max), exemplars, visible (anything a person sees changes), 2-4 lenses (security: auth or user data only; money: payments, prices, refunds, payouts only; states: stateful UI only; polish: UI that ships), and risk (strict: checkout, payments, pricing, refunds, auth, customer sends, prod writes${(A.strictAreas || []).length ? ', ' + A.strictAreas.join(', ') : ''}).${extra || ''}`, { phase: 'Intake', schema: BRIEF_SCHEMA })
  setBrief(r || { brief: `${B.brief} (no intake: read ask.md)` })
}
function lenses(dflt) {   // 2-4; security and money only when the ask touches them
  const r = B.risk || {}, pick = A.lenses || ((B.lenses || []).length ? B.lenses : dflt)
  const ks = [...new Set([r.security && 'security', r.money && 'money', B.visible && 'taste', ...pick])].filter(k => LENSES[k] && (k !== 'security' || r.security) && (k !== 'money' || r.money))
  dflt.forEach(k => { if (ks.length < 2 && !ks.includes(k)) ks.push(k) })
  if (ks.length > 4) log(`lenses capped at 4; dropped ${ks.slice(4).join(', ')}`)
  return ks.slice(0, 4)
}
async function gate(what, keys, fixTask, one) {   // the cap ends with residuals, never a dead stop
  let round = 1
  for (; round <= ROUNDS; round++) {
    const seen = LEDGER.map(f => `${f.id} ${f.status}: ${f.title}`), groups = one ? [keys] : keys.map(k => [k])
    const got = await parallel(groups.map(g => () => step(`review:${g.join('+')}:r${round}`, `Review round ${round}. Lens: ${g.map(k => LENSES[k]).join(' ALSO ')}\nReview: ${what}\nLogged (raise again only if its fix failed): ${JSON.stringify(seen)}\nChange nothing. Real, concrete findings only.`, { phase: 'Review', schema: FIND })))
    let n = 0
    got.forEach((r, i) => ((r && r.findings) || []).forEach(f => {
      const low = f.severity === 'low'
      LEDGER.push({ id: `${groups[i].join('+')}-r${round}-${++n}`, g: groups[i], ...f, status: low ? 'deferred' : 'open', why: low ? 'low: listed, not fixed' : '' })
    }))
    const open = LEDGER.filter(f => f.status === 'open')
    log(`review r${round}: ${n} new, ${open.length} open medium+`)
    if (!open.length) break
    if (round === ROUNDS) { log(`fix cap: ${open.length} open go to the report as residuals`); break }
    const fx = await step(`fix:r${round}`, `${fixTask}\nFix each finding, refute it with evidence, or defer it (only out of scope or a hard stop). Run ${PY}/run.py facts-check ${RUN} <changed text files>. Put every id in fixed, refuted or deferred.\n${JSON.stringify(open)}`, { phase: 'Fix', schema: FIXED })
    const set = (ids, st) => (ids || []).forEach(x => { const f = open.find(y => y.id === String(x.id || x)); if (f) { f.status = st; f.why = x.why || '' } })
    if (fx) { set(fx.fixed, 'fixed'); set(fx.refuted, 'refuted'); set(fx.deferred, 'deferred') }
    keys = [...new Set(LEDGER.filter(f => f.g && f.severity !== 'low' && f.status !== 'refuted').flatMap(f => f.g))]   // re-check lenses that found something
    if (!keys.length) break
  }
  return Math.min(round, ROUNDS)
}
const ORDER = ['preview', 'pr', 'merge', 'live']
function target() {   // strict or unknown risk stops at a merge-ready PR
  const s = ORDER.includes(A.stopAt) ? A.stopAt : DEFAULTS.stopAt
  if ((B.risk || {}).strict !== false && ORDER.indexOf(s) > 1) { HELD.push(`merge and ship (strict or unknown risk; asked: ${s})`); return 'pr' }
  return s
}
const PRS = 'Push the branch, open a PR to the default branch, get CI green, answer every review thread'
const ready = s => {   // open critical or high findings stop the ship at the PR
  const hi = LEDGER.some(f => f.status === 'open' && SEV.indexOf(f.severity) < 2)
  if (hi && ORDER.indexOf(s) > 1) HELD.push('merge and ship: open critical or high findings')
  return hi ? 'pr' : s
}
const SHIP = s => ({ preview: 'Open no PR; leave the preview and screenshots ready.', pr: `${PRS}. Do not merge.`, merge: `${PRS}, then merge by the repo rules. Do not deploy.`,
  live: `${PRS}, merge, deploy by the repo docs, then check it live: load the real page or endpoint and quote what you saw. Deploy green is not done.` })[s]
function result(deliverable, extra) {
  const res = LEDGER.filter(f => f.severity !== 'low' && ['open', 'deferred'].includes(f.status)).map(f => f.title)
  return { status: !deliverable ? 'BLOCKED' : res.length || GAPS.length ? 'PASS_WITH_RESIDUALS' : 'PASS', residuals: res, held: HELD, gaps: GAPS, findings: LEDGER, agents: AGENTS, deliverable, ...extra }
}
async function finish(deliverable, task, rounds) {
  const rep = await step('report', `REPORT. ${task || ''}\nFrom ${RUN}/calls.jsonl pick the 3 calls the owner most needs (plain words, no IDs: what, why, how to undo). Return problems from ${PY}/steer.py open ${RUN} and ${PY}/run.py facts-check ${RUN} <text files>. Summary: 8 short lines max. Deliverable: ${JSON.stringify(deliverable)}`, { phase: 'Report', schema: REPORT, effort: 'low' })
  const r = rep || {}
  ;[...(r.facts_problems || []), ...(r.open_notes || [])].forEach((t, i) => LEDGER.push({ id: `report-${i + 1}`, severity: 'high', title: String(t), status: 'open' }))
  return result(deliverable, { summary: r.summary, preview: r.preview || [], calls: (r.calls || []).slice(0, 3), rounds })
}
// ---- gauntlet core v3 END ----

const NUM = { type: 'number' }, JUDGE = OBJ({ winner: NUM, scores: { type: 'array', items: OBJ({ direction: NUM, score: NUM, why: STR }, ['direction', 'score', 'why']) }, grafts: LIST }, ['winner', 'scores', 'grafts'])
phase('Intake')
await intake(' Also return directions: 1 when the ask already names one concrete design (a revision with clear notes), else 3.')
const to = target()

phase('Understand')
const [now, ex] = await parallel([
  () => step('current', `Capture today's surface with real data, every state (empty, loading, error, one, many), phone 390 and desktop 1440, in ${OUT}/current/. List problems and what must stay (visual language, liked parts). Do DESIGN steps 1-2; save what they print to ${OUT}/current/context.md. ${DESIGN}`, { phase: 'Understand' }),
  () => step('exemplars', `Screenshot 4-6 best-in-class examples in ${OUT}/exemplars/ (the brief's first, incl. the owner's best screens). Name the 5 patterns that make them great.`, { phase: 'Understand', effort: 'low' }),
])

phase('Directions')
const n = Number(A.directions) === 1 || B.directions === 1 ? 1 : 3
const DIRS = n === 1 ? ['the one design the brief describes'] : ['the most direct answer to the owner\'s words', 'calmer and denser, keeping today\'s visual language', 'bolder, with more personality, still on brand']
const comps = await parallel(DIRS.map((d, i) => () => step(`direction:${i + 1}`, `Today: ${now}\nExemplars: ${ex}\nDirection ${i + 1}: ${d}. Read ${OUT}/current/context.md, then DESIGN steps 3-5 (shape first). ${DESIGN} Make a high-fidelity static comp with the real styles, tokens, assets and copy (no blank canvas) at ${OUT}/direction-${i + 1}/index.html, phone and desktop; screenshot it. Return paths and a 3-line rationale.`, { phase: 'Directions' })))
let votes = []
if (n > 1) votes = await parallel(['the owner: use the taste words and exemplars in the brief, and quote the words you apply', 'the person doing the job, on a phone, in a hurry'].map((who, j) => () => step(`judge:${j + 1}`, `Judge the ${n} comps as ${who}. Read every screenshot. Score each 0-10, pick the winner, list ideas to graft.\n${JSON.stringify(comps)}`, { phase: 'Directions', schema: JUDGE })))
const final = await step('final', `Make the final design${n > 1 ? ' from the winner plus the grafts' : ''}. ${n > 1 ? `Votes: ${JSON.stringify(votes)}\n` : ''}Comps: ${JSON.stringify(comps)}\nDo DESIGN step 6 on it. Write ${OUT}/final/spec.md (at most 10 KB: components, states, exact copy, interactions, a11y) and ${OUT}/final/index.html with phone and desktop shots.`, { phase: 'Directions', schema: WORK })

let what = `the final comp and spec in ${OUT}/final/ (render it; compare with ${OUT}/current/ and ${OUT}/exemplars/)`
let fixTask = `Fix the comp and spec in ${OUT}/final/, re-shoot phone and desktop, and read every PNG.`, b = null
if (final && to !== 'preview') {
  phase('Build')
  b = await step('build', `Build ${OUT}/final/spec.md as drawn, in a worktree on a branch of the brief's repo, with tests. Run it with realistic data; shoot every state, phone and desktop, into ${OUT}/build/. ${SHIP('pr')} Return the PR, branch and screenshot paths.`, { phase: 'Build', schema: WORK })
  if (b) {
    what = `the built change ${JSON.stringify(b)}: run it and compare with ${OUT}/final/`
    fixTask = `Fix on the PR branch, rerun the tests, re-shoot ${OUT}/build/, and push one commit.`
  }
}
const rounds = final ? await gate(what, lenses(['intent', 'taste', 'polish']), fixTask) : 0
let shipped = null
const go = b ? ready(to) : to
if (b && ORDER.indexOf(go) > 1) shipped = await step('ship', `${SHIP(go)} PR: ${JSON.stringify(b)}`, { phase: 'Report', schema: WORK })
return await finish(final && { final, shipped }, `Make annotated before/after shots (numbered callouts burned in) in ${OUT}/report/: today vs result, phone and desktop, key states; 6 max.`, rounds)
