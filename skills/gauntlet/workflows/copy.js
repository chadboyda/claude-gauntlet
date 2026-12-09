export const meta = {
  name: 'gauntlet-copy',
  description: 'Copy or email: real voice samples, 3 angles, 2 judges, a synthesis, a numeric gate with revisions, then applied and previewed',
  whenToUse: 'Emails, page copy, announcements, any words a customer or partner reads',
  phases: [
    { title: 'Intake', detail: 'one agent reads the context, writes a short brief' },
    { title: 'Research', detail: 'voice samples, audience culture' },
    { title: 'Draft', detail: '3 angles, 2 judges, synthesis' },
    { title: 'Review', detail: 'gate: score 9, excitement 8' },
    { title: 'Fix', detail: 'revise to the cap' },
    { title: 'Report', detail: 'applied and rendered' },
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

const NUM = { type: 'number' }, SCORE = OBJ({ score: NUM, excitement: NUM, far_better: BOOL, fixes: LIST }, ['score', 'excitement', 'far_better', 'fixes'])
const RANK = OBJ({ ranking: { type: 'array', items: OBJ({ draft: NUM, score: NUM, why: STR }, ['draft', 'score', 'why']) }, grafts: LIST }, ['ranking', 'grafts'])
phase('Intake')
await intake(' The brief names the reader, the register (whose voice: the brand or the owner), the template or page the copy goes into, and today\'s copy.')
const to = target()

phase('Research')
const research = await parallel([
  () => step('voice', `Run ${SK.voice} on 3 real samples of this register (live emails or pages for brand copy; the owner's posts for posts as the owner). Return the profile and sample lines.`, { phase: 'Research' }),
  () => step('culture', `How do we talk to this reader? Search real sources (chat, live emails, pages): greetings, names, how wins are celebrated, words to avoid. Run ${SK.intent} on the reader's moment: feel, know, do. Return the vocabulary, 5 real lines and the intent brief.`, { phase: 'Research' }),
])

phase('Draft')
const ANGLES = ['lead with what the reader gets', 'lead with proof and progress', 'lead with momentum and the one next step']
const drafts = await parallel(ANGLES.map((a, i) => () => step(`draft:${i + 1}`, `Research: ${JSON.stringify(research)}\nWrite the copy from the angle: ${a}. Run ${SK.copy}, then ${SK.humanize}. Give every piece the brief needs (subjects, preheader, headline, body, main action and target). Short, native to the reader.`, { phase: 'Draft' })))
const ranks = await parallel(['a world-class lifecycle and copy lead', 'the reader, receiving it today'].map((who, j) => () => step(`judge:${j + 1}`, `Rank the 3 drafts as ${who}, with the owner's taste words in the brief. Score each 0-10; name lines to graft.\n${JSON.stringify(drafts)}`, { phase: 'Draft', schema: RANK })))
let best = await step('synthesis', `Write the final copy from the top draft, grafting the best lines, then run ${SK.humanize} once more. Rankings: ${JSON.stringify(ranks)}\nDrafts: ${JSON.stringify(drafts)}`, { phase: 'Draft' })

let pass = false, rounds = 0, last = []
for (let round = 1; best && round <= ROUNDS && !pass; round++) {
  rounds = round
  last = (await parallel(['a skeptical copy lead', 'the reader'].map((who, j) => () => step(`gate:${j + 1}:r${round}`, `Gate the copy as ${who}. Bar: score 9+, excitement 8+, and far_better (clearly better than today's copy in the brief). List the fixes that would get it there.\nCOPY:\n${best}`, { phase: 'Review', schema: SCORE })))).filter(Boolean)
  pass = last.length === 2 && last.every(g => g.score >= 9 && g.excitement >= 8 && g.far_better)
  log(`gate r${round}: ${JSON.stringify(last.map(g => [g.score, g.excitement, g.far_better]))}`)
  if (!pass && round < ROUNDS) best = (await step(`revise:r${round}`, `Revise to clear the gate. Apply every fix; run ${SK.copy} and ${SK.humanize} again.\nCOPY:\n${best}\nGATE:\n${JSON.stringify(last)}`, { phase: 'Fix' })) || best
}
if (best && !pass) last.flatMap(g => g.fixes || []).forEach((t, i) => LEDGER.push({ id: `gate-${i + 1}`, lens: 'copy gate', severity: 'medium', title: t, fix: t, status: 'open' }))
const applied = best && await step('apply', `Put the final copy into the brief's real template or page (clone it; never invent a layout). Render phone 390 and desktop 1440 (email: light and dark) into ${OUT}/apply/. Test sends only to the owner's own inbox. ${SHIP(to)}\nCOPY:\n${best}`, { phase: 'Report', schema: WORK })
return await finish(applied && { copy: best, applied, pass }, `Make annotated screenshots with numbered callouts into ${OUT}/report/, and put the final copy as text in ${OUT}/report/copy.md.`, rounds)
