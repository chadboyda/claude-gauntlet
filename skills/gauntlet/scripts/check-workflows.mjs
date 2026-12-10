#!/usr/bin/env node
// Check the gauntlet templates and helpers. Usage: node check-workflows.mjs [--sync]
//   --sync   copy scripts/core.js into every template (at "// @@CORE@@" or over the old core block) first
// Static: pure meta literal with phases; plain JS that parses as a Workflow body; no Date/Math.random; phase names match
// meta; the core block equals scripts/core.js; 5-16 KB per template (12 KB of it is the shared core); helpers under 20 KB; no mid-run owner stops.
// Mock runs (run-local.mjs runtime, fake agents): small asks take 2-4 agents; a null agent gets one retry and never
// aborts the run; the fix cap ends PASS_WITH_RESIDUALS; findings add up; resume reuses every step; strict risk holds
// the merge; security and money lenses only when the ask touches them; at most 3 calls; helper self-tests pass.
import { readFileSync, writeFileSync, readdirSync, mkdtempSync, rmSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { tmpdir } from 'node:os'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { runTemplate } from './run-local.mjs'

const here = dirname(fileURLToPath(import.meta.url)), wdir = join(here, '..', 'workflows')
if (['-h', '--help'].includes(process.argv[2])) { console.log('Usage: node check-workflows.mjs [--sync]'); process.exit(0) }
const CORE = readFileSync(join(here, 'core.js'), 'utf8').trimEnd()
const BEGIN = '// ---- gauntlet core v3 BEGIN', END = '// ---- gauntlet core v3 END ----'
const files = readdirSync(wdir).filter(f => f.endsWith('.js')).sort()
let failed = 0
const ok = (cond, msg) => { if (!cond) { failed++; console.log(`FAIL ${msg}`) } }
const src = {}
for (const f of files) {
  let s = readFileSync(join(wdir, f), 'utf8')
  if (process.argv.includes('--sync')) {
    s = s.includes('// @@CORE@@') ? s.replace('// @@CORE@@', CORE) : s.slice(0, s.indexOf(BEGIN)) + CORE + s.slice(s.indexOf(END) + END.length)
    writeFileSync(join(wdir, f), s)
  }
  src[f] = s
}

// ---- static checks
const tmp = mkdtempSync(join(tmpdir(), 'gauntlet-check-'))
for (const f of files) {
  const s = src[f], kb = Buffer.byteLength(s) / 1024
  ok(s.startsWith('export const meta = {'), `${f}: must start with export const meta`)
  const lit = s.slice(s.indexOf('{'), s.indexOf('\n}\n') + 2)
  ok(!/\$\{|\.\.\.|`/.test(lit), `${f}: meta must be a pure literal`)
  let meta = {}
  try { meta = Function(`return (${lit})`)() } catch (e) { ok(false, `${f}: meta does not parse: ${e.message}`) }
  ok(meta.name && meta.description && Array.isArray(meta.phases), `${f}: meta needs name, description, phases`)
  const titles = new Set((meta.phases || []).map(p => p.title)), body = s.replace(CORE, '')
  for (const m of body.matchAll(/phase\('([^']+)'\)|phase: '([^']+)'/g)) ok(titles.has(m[1] || m[2]), `${f}: phase "${m[1] || m[2]}" is not in meta.phases`)
  for (const [fn, ps] of [['intake(', ['Intake']], ['gate(', ['Review', 'Fix']], ['finish(', ['Report']]]) if (body.includes(`await ${fn}`)) ps.forEach(p => ok(titles.has(p), `${f}: calls ${fn}) so meta.phases needs ${p}`))
  ok(!/Date\.now\(|Math\.random\(|new Date\(\s*\)/.test(s), `${f}: Date.now/Math.random/new Date() break resume`)
  ok(s.includes(CORE), `${f}: core block differs from scripts/core.js (run with --sync)`)
  ok(kb >= 5 && kb <= 16, `${f}: ${kb.toFixed(1)} KB, want 5-16 KB`)
  ok(!/NEEDS_OWNER|AWAITING_|decision card|deadline|default applies/i.test(s), `${f}: no mid-run owner stops, cards or timers`)
  const wrapped = join(tmp, f.replace('.js', '.mjs'))
  writeFileSync(wrapped, `export default async function (agent, parallel, pipeline, phase, log, args, budget) {\n${s.replace(/^export const meta\s*=/m, 'const meta =')}\n}\n`)
  try { execFileSync(process.execPath, ['--check', wrapped], { stdio: 'pipe' }) } catch (e) { ok(false, `${f}: does not parse: ${String(e.stderr).split('\n').slice(0, 4).join(' ')}`) }
}
rmSync(tmp, { recursive: true, force: true })
// helper code budget: run.py + steer.py + core.js, without the shared prompt and lens texts (budgeted as the prompt)
const prompts = CORE.slice(CORE.indexOf('const BASE'), CORE.indexOf('const SEV'))
const helpers = ['run.py', 'steer.py', 'core.js'].reduce((n, h) => n + Buffer.byteLength(readFileSync(join(here, h))), 0) - Buffer.byteLength(prompts)
ok(Buffer.byteLength(prompts) < 3 * 1024, `shared prompt and lens texts are ${(Buffer.byteLength(prompts) / 1024).toFixed(1)} KB, want under 3 KB`)
ok(helpers < 20 * 1024, `helper code (run.py + steer.py + core.js, prompts excluded) is ${(helpers / 1024).toFixed(1)} KB, want under 20 KB`)
{ // helper CLIs: steer notes, calls, spend cap, protected facts and dates
  const t = mkdtempSync(join(tmpdir(), 'gauntlet-help-')), py = (...a) => { try { execFileSync('python3', a, { stdio: 'pipe' }); return 0 } catch (e) { return e.status } }
  const S = join(here, 'steer.py'), R = join(here, 'run.py'), run = join(t, 'run')
  for (const h of [S, R]) ok(py(h, '--help') === 0, `${h} --help`)
  py(R, 'init', run, '--template', 'small', '--ask', 'Fix the 404 line by Dec 12', '--cap', '1')
  py(S, run, 'make the header bigger'); py(S, run, 'keep the gif')
  ok(py(S, 'open', run) === 1, 'steer.py open: two unapplied notes must exit 1')
  py(S, 'ack', run, '1', '--label', 'fix:r1', '--how', '32px'); py(S, 'ack', run, '2', '--label', 'fix:r1', '--how', 'kept')
  ok(py(S, 'open', run) === 0 && readFileSync(join(run, 'ask.md'), 'utf8').includes('keep the gif'), 'steer.py: acked notes close; notes mirror to ask.md')
  writeFileSync(join(run, 'facts.json'), JSON.stringify([{ fact: 'Dec 12', keep: true, source: 'ask' }]))
  writeFileSync(join(t, 'doc.md'), 'Ship by Dec 12.')
  ok(py(R, 'facts-check', run, join(t, 'doc.md')) === 0, 'run.py facts-check: kept fact passes')
  writeFileSync(join(t, 'doc.md'), 'Ship by Dec 20.')
  ok(py(R, 'facts-check', run, join(t, 'doc.md')) === 1, 'run.py facts-check: a lost owner date fails')
  writeFileSync(join(t, 'doc.md'), 'Ship by Dec 12; review Dec 20.')
  ok(py(R, 'facts-check', run, join(t, 'doc.md')) === 1, 'run.py facts-check: an invented date fails even with the owner date kept')
  writeFileSync(join(run, 'facts.json'), JSON.stringify([{ fact: 'keep the gif', keep: true, source: 'ask' }]))
  writeFileSync(join(t, 'doc.md'), 'A page with no dates.')
  ok(py(R, 'facts-check', run, join(t, 'doc.md')) === 1, 'run.py facts-check: a missing must-keep fact fails')
  ok(py(R, 'spend', run, '0.6', '--what', 'a', '--estimate') === 0 && py(R, 'spend', run, '0.6', '--what', 'a') === 0, 'run.py spend: inside the cap passes')
  ok(py(R, 'spend', run, '0.6', '--what', 'b', '--estimate') === 1, 'run.py spend: an estimate past the cap exits 1')
  ok(py(R, 'spend', run, '0.6', '--what', 'b') === 1 && readFileSync(join(run, 'spend.jsonl'), 'utf8').includes('"b"'), 'run.py spend: a real spend past the cap is still logged, and exits 1')
  const nocap = join(t, 'nocap'); py(R, 'init', nocap, '--template', 'art', '--ask', 'x')
  ok(py(R, 'spend', nocap, '5', '--what', 'x', '--estimate') === 1 && py(R, 'spend', nocap, '5', '--what', 'x') === 1, 'run.py spend: no cap means any paid step exits 1')
  ok(py(R, 'call', run, 'Kept the gif', '--why', 'owner said so', '--undo', 'remove it') === 0, 'run.py call')
  const fin = obj => { writeFileSync(join(t, 'r.json'), JSON.stringify(obj)); return py(R, 'finish', run, '--result', join(t, 'r.json')) }
  ok(fin({ status: 'PASS', findings: [{ status: 'fixed', severity: 'high' }], calls: ['a'] }) === 0, 'run.py finish: a clean PASS')
  ok(fin({ status: 'PASS', findings: [{ status: 'open', severity: 'high' }] }) === 1, 'run.py finish: PASS with an open high must fail')
  ok(fin({ status: 'PASS_WITH_RESIDUALS', findings: [{ status: 'lost' }] }) === 1, 'run.py finish: an unknown finding status fails the accounting')
  ok(fin({ status: 'PASS', findings: [], calls: ['a', 'b', 'c', 'd'] }) === 1, 'run.py finish: more than 3 calls fails')
  ok(fin({ status: 'NEEDS_OWNER', findings: [] }) === 1, 'run.py finish: only PASS, PASS_WITH_RESIDUALS, BLOCKED are states')
  ok(fin({ status: 'PASS', findings: [{ status: 'deferred', severity: 'high' }] }) === 1, 'run.py finish: PASS with a deferred high must fail')
  py(S, run, 'one more note')
  ok(fin({ status: 'PASS', findings: [] }) === 1, 'run.py finish: PASS with an unapplied owner note must fail')
  writeFileSync(join(run, 'run.json'), JSON.stringify({ started_at: '2026-12-09T10:00:00' }))
  ok(fin({ status: 'PASS_WITH_RESIDUALS', findings: [] }) === 0, 'run.py finish: a start time with no zone does not crash')
  rmSync(t, { recursive: true, force: true })
}

// ---- mock runs
const WORK = { summary: 'done', paths: ['/out/a.png'], pr: 'https://example/pr/1', calls: ['Kept the old title: the owner said so on the ticket'] }
function mock(rules = {}) {   // rules: { label-prefix: value | (prompt, opts, nthCallOfThatLabel) => value }
  const seen = {}
  return (prompt, opts) => {
    const label = opts.label || ''
    seen[label] = (seen[label] || 0) + 1
    const key = Object.keys(rules).sort((a, b) => b.length - a.length).find(k => label.startsWith(k))
    if (key) { const v = rules[key]; return typeof v === 'function' ? v(prompt, opts, seen[label]) : v }
    const props = (opts.schema && opts.schema.properties) || {}
    if (props.findings && props.findings.type === 'array' && props.findings.items.type === 'object') return { findings: [] }
    if (props.brief) return { brief: 'Fix the 404 line.', lenses: ['intent', 'copy'], risk: { security: false, money: false, strict: false }, directions: 3 }
    if (props.fixed) return { fixed: [], refuted: [], deferred: [], summary: 'ok' }
    if (props.winner) return { winner: 1, scores: [{ direction: 1, score: 8, why: 'x' }], grafts: [] }
    if (props.ranking) return { ranking: [{ draft: 1, score: 9, why: 'x' }], grafts: [] }
    if (props.excitement) return { score: 9.5, excitement: 9, far_better: true, fixes: [] }
    if (props.top) return { top: [1, 2, 3], why: 'x', fixes: [] }
    if (props.pick) return { pick: 'refine-1', score: 9, findings: [] }
    if (props.preview) return { summary: 'report', preview: ['/out/r.png'], calls: ['a', 'b', 'c', 'd'] }
    if (props.paths) return WORK
    return 'text result'
  }
}
const ARGS = { run: '/tmp/g-run', tools: '/plugin/scripts', stopAt: 'pr' }
const run = (f, rules, args = {}, journal = []) => runTemplate(src[f], { args: { ...ARGS, ...args }, agent: mock(rules), journal })
const adds = r => { const c = s => r.findings.filter(f => f.status === s).length; return r.findings.length === c('fixed') + c('refuted') + c('deferred') + c('open') }
const STATES = ['PASS', 'PASS_WITH_RESIDUALS', 'BLOCKED']

for (const f of files) {
  const { result: r, calls } = await run(f)
  ok(STATES.includes(r.status) && r.status === 'PASS', `${f}: clean mock run should PASS, got ${r.status} ${JSON.stringify(r.gaps)}`)
  ok(r.calls.length <= 3, `${f}: at most 3 calls, got ${r.calls.length}`)
  ok(adds(r), `${f}: findings do not add up`)
  ok(calls.length <= 20, `${f}: ${calls.length} agents on a clean run, want at most 20`)
  ok(calls.every(c => !/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(c.prompt)), `${f}: a prompt carries a timestamp (breaks resume)`)
  ok(calls.every(c => c.prompt.includes('steer.md first')), `${f}: every step reads steer.md at its start`)
  const rep = await run(f, { report: { summary: 'x', preview: [], calls: [], open_notes: ['note 1 not applied'] } })
  ok(f === 'small.js' || (rep.result.status === 'PASS_WITH_RESIDUALS' && adds(rep.result)), `${f}: an open owner note at report time is a residual, not a PASS`)
  const again = await runTemplate(src[f], { args: { ...ARGS }, agent: () => { throw new Error('resume must not call a live agent') }, journal: calls.map(c => ({ h: c.h, result: c.result })) })
  ok(again.calls.every(c => c.cached) && again.result.status === r.status, `${f}: resume with the same args must reuse every step`)
}

{ // small: 2 agents clean; 4 with one fix; a cap ends with residuals, never a dead stop
  const clean = await run('small.js')
  ok(clean.calls.length === 2, `small.js: clean run should take 2 agents, took ${clean.calls.length}`)
  const fixed = await run('small.js', { 'review:': (p, o, n) => ({ findings: /r1$/.test(o.label) ? [{ severity: 'high', title: 'typo', fix: 'fix it' }] : [] }), 'fix:': () => ({ fixed: ['intent+copy+taste-r1-1'], refuted: [], deferred: [], summary: 'fixed' }) })
  ok(fixed.calls.length === 4 && fixed.result.status === 'PASS' && fixed.result.findings[0].status === 'fixed', `small.js: one fix round should PASS in 4 agents (${fixed.calls.length}, ${fixed.result.status})`)
  const capped = await run('small.js', { 'review:': { findings: [{ severity: 'medium', title: 'still off', fix: 'x' }] }, 'fix:': { fixed: [], refuted: [], deferred: [], summary: 'no' } })
  ok(capped.result.status === 'PASS_WITH_RESIDUALS' && capped.result.residuals.length > 0 && adds(capped.result), `small.js: fix cap must end PASS_WITH_RESIDUALS with a list (${capped.result.status})`)
  const lows = await run('small.js', { 'review:': { findings: [{ severity: 'low', title: 'nit', fix: 'x' }] } })
  ok(lows.result.status === 'PASS' && lows.calls.length === 2 && lows.result.findings[0].status === 'deferred', 'small.js: a low finding is listed, not fixed, and does not block a PASS')
  ok(capped.calls.length <= 5, `small.js: capped run took ${capped.calls.length} agents, want at most 5`)
}
{ // a null agent gets one retry; two nulls leave a gap and the run goes on
  const once = await run('build.js', { scout: (p, o, n) => (o.label === 'scout' ? null : 'scouted') })
  ok(once.calls.some(c => c.label === 'scout:retry') && once.result.status === 'PASS', `build.js: a null scout gets one retry and the run passes (${once.result.status})`)
  const twice = await run('build.js', { 'review:intent': null })
  ok(twice.calls.filter(c => c.label.startsWith('review:intent')).length === 2, 'build.js: a null reviewer is retried exactly once')
  ok(twice.result.status === 'PASS_WITH_RESIDUALS' && twice.result.gaps.length === 1 && twice.calls.some(c => c.label === 'report'), `build.js: a reviewer that fails twice is a reported gap, and the run still reports (${twice.result.status}, gaps ${twice.result.gaps})`)
  const dead = await run('build.js', { build: null })
  ok(dead.result.status === 'BLOCKED' && dead.calls.some(c => c.label === 'report'), 'build.js: no deliverable is BLOCKED, and it still reports')
  const thrown = await run('ui.js', { 'direction:2': () => { throw new Error('API 529 overloaded') } })
  ok(thrown.result.status === 'PASS_WITH_RESIDUALS' && thrown.result.gaps.includes('direction:2'), `ui.js: an agent that throws is a gap, not an abort (${thrown.result.status})`)
}
{ // strict risk holds the merge; lenses follow the ask's risk
  const strict = await run('build.js', { intake: { brief: 'refund flow', lenses: ['code', 'intent'], risk: { security: false, money: true, strict: true } } }, { stopAt: 'live' })
  ok(!strict.calls.some(c => c.label === 'ship') && strict.result.held.some(h => /strict/.test(h)), 'build.js: strict risk must stop at a merge-ready PR and hold the merge')
  ok(strict.calls.some(c => c.label.startsWith('review:money')) && !strict.calls.some(c => c.label.startsWith('review:security')), 'build.js: a money ask gets the money lens and no security lens')
  const plain = await run('build.js', { intake: { brief: 'filter', lenses: ['code', 'security', 'money', 'intent', 'correctness'], risk: { security: false, money: false, strict: false } } }, { stopAt: 'live' })
  const ls = [...new Set(plain.calls.filter(c => c.label.startsWith('review:')).map(c => c.label.split(':')[1]))]
  ok(!ls.includes('security') && !ls.includes('money') && ls.length >= 2 && ls.length <= 4, `build.js: lenses ${ls} (want 2-4, no security or money without risk)`)
  ok(plain.calls.some(c => c.label === 'ship'), 'build.js: a non-strict change ships to the stop point')
  const sec = await run('build.js', { intake: { brief: 'sign-in', lenses: ['code'], risk: { security: true, money: false, strict: false } } })
  const sl = [...new Set(sec.calls.filter(c => c.label.startsWith('review:')).map(c => c.label.split(':')[1]))]
  ok(sl.includes('security') && !sl.includes('money') && sl.length >= 2, `build.js: an auth ask gets the security lens (${sl})`)
  const noIntake = await run('build.js', { intake: null }, { stopAt: 'live' })
  ok(!noIntake.calls.some(c => c.label === 'ship') && noIntake.result.held.length > 0, 'build.js: with no intake the risk is unknown, so the merge is held')
  const smallLive = await run('small.js', {}, { stopAt: 'live' })
  ok(smallLive.result.held.some(h => /strict/.test(h)), 'small.js: merge or live needs risk.strict false in args')
  const hot = await run('build.js', { intake: { brief: 'x', lenses: ['code', 'intent'], risk: { security: false, money: false, strict: false } }, 'review:code': { findings: [{ severity: 'high', title: 'bug', fix: 'x' }] } }, { stopAt: 'live' })
  ok(!hot.calls.some(c => c.label === 'ship') && hot.result.held.some(h => /critical or high/.test(h)), 'build.js: open high findings at the cap hold the merge')
  const one = await run('build.js', { intake: { brief: 'x', lenses: ['code', 'intent'], risk: { security: false, money: false, strict: false } }, 'review:code:r1': { findings: [{ severity: 'high', title: 'bug', fix: 'x' }] }, 'fix:r1': { fixed: ['code-r1-1'], refuted: [], deferred: [], summary: 'ok' } })
  ok(one.calls.some(c => c.label === 'review:code:r2') && !one.calls.some(c => c.label === 'review:intent:r2') && one.result.status === 'PASS', 'build.js: round 2 re-checks only the lens that found something')
  const prev = await run('build.js', { intake: { brief: 'x', lenses: ['code', 'intent'], risk: { security: false, money: false, strict: false } } }, { stopAt: 'preview' })
  ok(prev.calls.find(c => c.label === 'build').prompt.includes('Open no PR'), 'build.js: stopAt preview opens no PR')
}
{ // resume after a crash mid-run reuses the finished prefix; a steer note never changes a prompt
  const full = await run('ui.js')
  const cut = full.calls.slice(0, 6).map(c => ({ h: c.h, result: c.result }))
  const resumed = await runTemplate(src['ui.js'], { args: { ...ARGS }, agent: mock(), journal: cut })
  ok(resumed.calls.filter(c => c.cached).length === 6, `ui.js: resume after 6 finished steps should reuse all 6, reused ${resumed.calls.filter(c => c.cached).length}`)
  const changed = await runTemplate(src['ui.js'], { args: { ...ARGS, directions: 1 }, agent: mock(), journal: full.calls.map(c => ({ h: c.h, result: c.result })) })
  const firstLive = changed.calls.findIndex(c => !c.cached)
  ok(firstLive >= 0 && changed.calls.slice(firstLive).every(c => !c.cached), 'ui.js: after the first changed prompt, no later step is reused')
  const fixedLater = await run('ui.js', { 'review:intent:r1': { findings: [{ severity: 'high', title: 'flat', fix: 'x' }] }, 'review:intent:r2': { findings: [] }, 'fix:r1': { fixed: [], refuted: [], deferred: [], summary: 'skipped' }, 'fix:r2': { fixed: ['intent-r1-1'], refuted: [], deferred: [], summary: 'done' } })
  ok(fixedLater.calls.some(c => c.label === 'review:intent:r3'), 'ui.js: a fix in the last fix round is re-checked by its lens')
}
{ // design: visible work runs the design skills' own process (design.md), not a skill name; a missing skills map is logged
  const sk = { skills: { intent: 'intent:intent', intent_evaluate: 'intent:evaluate', fortify: 'intent:fortify', inclusion: 'intent:include', craft: 'impeccable' } }
  const d = readFileSync(join(here, 'design.md'), 'utf8')
  ok(['context', 'shape', 'critique', 'audit', 'polish', 'organize', 'layout', 'typeset', 'distill'].every(w => d.includes(w)), 'design.md: names setup, shape before build, critique + audit, polish last')
  const sm = (await run('small.js', {}, sk)).calls.find(c => c.label === 'do').prompt
  ok(sm.includes('H/design.md') && sm.includes('craft = impeccable'), 'small.js: the do step runs the design step with the mapped craft skill')
  ok((await run('small.js', {}, sk)).calls.some(c => c.label === 'review:intent+copy+taste:r1'), 'small.js: the one reviewer also carries the taste lens')
  const u = (await run('ui.js', {}, sk)).calls
  ok(u.find(c => c.label === 'current').prompt.includes('steps 1-2') && u.filter(c => c.label.startsWith('direction:')).every(c => c.prompt.includes('shape first')) && u.find(c => c.label === 'final').prompt.includes('step 6'), 'ui.js: setup in current, shape before each comp, critique/audit/polish on the final')
  const vis = await run('build.js', { intake: { brief: 'x', lenses: ['code', 'intent'], visible: true, risk: { security: false, money: false, strict: false } } }, sk)
  ok(vis.calls.some(c => c.label.startsWith('review:taste')) && vis.calls.find(c => c.label === 'build').prompt.includes('H/design.md'), 'build.js: a visible change gets the design step and the taste lens')
  ok(['intent in `context` mode', 'INTENT-CONTEXT.md', 'intent:organize', 'intent:wireframe', 'Before any code', 'intent:evaluate', 'UX health score', 'intent:fortify', 'intent:include', 'never another round'].every(w => d.includes(w)), 'design.md: intent context in intake, organize or wireframe in shape, evaluate/fortify/include as capped lenses')
  const ik = (await run('small.js', {}, sk)).calls.find(c => c.label === 'intake')
  ok(!ik || ik.prompt.includes("intent's context mode"), 'intake: visible work runs intent context mode')
  ok(/intent:evaluate.*UX health.*never another round/.test(vis.calls.filter(c => c.label.startsWith('review:intent')).map(c => c.prompt).join(' ')), 'build.js: the intent lens runs intent:evaluate and logs the health score as a residual, not a round')
  const sui = await run('build.js', { intake: { brief: 'x', lenses: ['intent', 'states', 'polish'], visible: true, risk: { security: false, money: false, strict: false } } }, sk)
  const rvs = sui.calls.filter(c => c.label.startsWith('review:')).map(c => c.prompt).join(' ')
  ok(rvs.includes('intent:fortify') && rvs.includes('intent:include'), 'build.js: states and polish lenses run intent:fortify and intent:include when the ask picks them')
  // no unbounded review: agent counts, round cap and lens cap stay at the Dec 9 baseline, even when every reviewer always finds a high
  const BASE_MAX = { 'art.js': 9, 'build.js': 23, 'copy.js': 13, 'ship.js': 17, 'small.js': 4, 'ui.js': 25 }
  const hotAll = { intake: { brief: 'x', lenses: ['intent', 'copy', 'polish', 'states', 'taste', 'code'], visible: true, risk: { security: false, money: false, strict: false } }, 'review:': () => ({ findings: [{ severity: 'high', title: `t${Math.random()}`, fix: 'x' }] }) }
  for (const f of files) {
    const h = await run(f, hotAll, sk), rv = h.calls.filter(c => c.label.startsWith('review:'))
    const rounds = Math.max(0, ...rv.map(c => +(c.label.match(/:r(\d+)/) || [0, 0])[1])), groups = new Set(rv.map(c => c.label.split(':')[1]))
    const lensN = Math.max(0, groups.size, ...[...groups].map(g => g.split('+').length))
    ok(h.calls.length <= BASE_MAX[f], `${f}: ${h.calls.length} agents when every review finds a high, baseline max ${BASE_MAX[f]}`)
    ok(rounds <= 4 && lensN <= 4, `${f}: ${rounds} review rounds and ${lensN} lenses, want at most 4 each`)
    console.log(`agents ${f}: clean ${(await run(f, {}, sk)).calls.length}, always-high ${h.calls.length}`)
  }
  const logs = []
  await runTemplate(src['small.js'], { args: { ...ARGS }, agent: mock(), onLog: m => logs.push(m) })
  ok(logs.some(m => /no skills map/.test(m)), 'core: a run with no skills map logs that roles use the stand-ins')
}
{ // copy: the judge gate loops and caps with residuals
  const c = await run('copy.js', { 'gate:': { score: 7, excitement: 6, far_better: false, fixes: ['flat opening'] } })
  ok(c.result.status === 'PASS_WITH_RESIDUALS' && c.calls.filter(x => x.label.startsWith('revise')).length === 2 && adds(c.result), `copy.js: the gate revises up to the cap, then reports residuals (${c.result.status})`)
}
{ // session hooks (Stop on open runs, UI brief check): their stdin fixtures
  try { execFileSync('python3', [join(here, 'test_session_hooks.py')], { stdio: 'pipe' }); ok(true, 'session_hooks.py: stdin fixtures pass') }
  catch (e) { ok(false, `session_hooks.py: ${String(e.stderr).split('\n').slice(-6).join(' ')}`) }
}
console.log(failed ? `${failed} check(s) failed` : `all checks passed (${files.length} templates, helpers ${(helpers / 1024).toFixed(1)} KB)`)
process.exit(failed ? 1 : 0)
