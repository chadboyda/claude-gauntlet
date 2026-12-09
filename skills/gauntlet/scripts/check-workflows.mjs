#!/usr/bin/env node
// Validate gauntlet Workflow templates.
// Usage: node check-workflows.mjs [workflows-dir]
//
// Checks, per template:
//  1. The file starts with `export const meta = {` and meta is a PURE literal (no identifiers,
//     calls, spreads or template interpolation), with name, description and phases.
//  2. The script is plain JavaScript (no TypeScript): `node --check` on the file as written, and
//     `node --check` on a copy wrapped the way the Workflow runtime runs it (body inside an async
//     function, so top-level `await` and the final `return` are legal). If a Node version rejects
//     the bare file only for its top-level `return`, that is reported as a note, not a failure.
//  3. No Date.now(), Math.random() or argless new Date() (they break resume).
//  4. Every phase('X') call and every `phase: 'X'` agent option names a meta.phases title.
//  5. The shared core block is byte-identical across all templates.
//  6. Every helper the templates call as ${TOOLS}/<name> exists in this scripts dir.
//  7. F33: `snapshot ... --facts` appears only inside intake() (after intake it is refused, and only the intake
//     manifest counts as the owner's page); intake returns and the facts check re-checks the intake manifest
//     fingerprint and the run start (--expect-manifest-rows, --expect-manifest-sha, --expect-started).
//  9. The core RULES forbid opening anything on the owner's screen, milestonePreview has a quiet-run branch,
//     and no prompt line asks an agent to run open -a, xdg-open or osascript (only open-review.py opens, once).
// 10. Skill-role fallbacks (new user, no profile): an unmapped core role resolves to a Claude Code built-in or to a
//     plugin basic skill that exists in this plugin, an unmapped optional role is skipped (never blocks), a mapped role
//     keeps its own skill, and a "<placeholder>" value counts as unmapped.
// 11. Build self-test under a mock runtime: an owner answer keeps the resume cache for every step before its stage,
//     fixable spec findings never end the run at spec, and an owner finding always gets a decision card.
//     Only an owner-only call no standing source settles (irreversible, money, price, customer message, privacy) blocks at
//     spec; a settled item or a reversible pick rides into the build; no hard call slips through; after an answer a finding
//     no answer caused is marked no_new_cause for the writer. Design: the frame stops only for hard owner calls.
//  8. Every script in this dir answers --help (and each text-audit.py subcommand answers `<sub> --help`)
//     without a traceback or a Node stack (the 2026-12-02 smoke run found `text-audit.py lint --help` crashing).
// 15. Steering: no agent() call bypasses steered(); every agent prompt opens with the steer.md preamble; the steer gate
//     runs fresh before packaging and never lets an open owner steer block reach a PASS; steer.py --self-test passes.
import { readFileSync, readdirSync, writeFileSync, mkdtempSync, rmSync, existsSync } from 'node:fs'
import { join, dirname } from 'node:path'
import { tmpdir } from 'node:os'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
if (['-h', '--help'].includes(process.argv[2])) {
  console.log('Usage: node check-workflows.mjs [workflows-dir]  (validates the gauntlet Workflow templates and script --help)')
  process.exit(0)
}
const dir = process.argv[2] || join(here, '..', 'workflows')
const files = readdirSync(dir).filter(f => f.endsWith('.js')).sort()
const CORE_BEGIN = '// ---- gauntlet core v2 BEGIN'
const CORE_END = '// ---- gauntlet core v2 END ----'
let failed = 0
const cores = {}
const tmp = mkdtempSync(join(tmpdir(), 'gauntlet-check-'))

function extractLiteral(src, start) {
  // start points at the opening brace; walk to its matching brace, skipping strings and comments
  let depth = 0, i = start, q = null
  for (; i < src.length; i++) {
    const c = src[i]
    if (q) {
      if (c === '\\') { i++; continue }
      if (c === q) q = null
      continue
    }
    if (c === '"' || c === "'" || c === '`') { q = c; continue }
    if (c === '/' && src[i + 1] === '/') { i = src.indexOf('\n', i); continue }
    if (c === '{') depth++
    if (c === '}') { depth--; if (depth === 0) return src.slice(start, i + 1) }
  }
  throw new Error('unbalanced meta literal')
}

for (const f of files) {
  const path = join(dir, f)
  const src = readFileSync(path, 'utf8')
  const errs = []
  const head = 'export const meta = {'
  if (!src.startsWith(head)) errs.push('must start with `export const meta = {`')
  let meta = null
  try {
    const lit = extractLiteral(src, src.indexOf('{'))
    if (lit.includes('`') || lit.includes('${')) errs.push('meta uses a template literal')
    meta = Function('"use strict"; return (' + lit + ')')()
    if (!meta.name || !meta.description) errs.push('meta needs name and description')
    if (!Array.isArray(meta.phases) || !meta.phases.length) errs.push('meta needs phases')
  } catch (e) {
    errs.push(`meta is not a pure literal: ${e.message}`)
  }

  try {
    execFileSync(process.execPath, ['--check', path], { stdio: 'pipe' })
  } catch (e) {
    const msg = String(e.stderr || e.message)
    if (/Illegal return/.test(msg)) console.log(`note ${f}: bare node --check rejects the top-level return (the runtime allows it)`)
    else errs.push(`bare node --check failed:\n${msg.trim()}`)
  }

  const body = src.replace(/^export const meta =/, 'const meta =')
  const wrapped = `(async function workflow(args, agent, parallel, pipeline, phase, log, budget, workflow) {\n${body}\n})\n`
  const wf = join(tmp, f.replace(/\.js$/, '.cjs'))
  writeFileSync(wf, wrapped)
  try {
    execFileSync(process.execPath, ['--check', wf], { stdio: 'pipe' })
  } catch (e) {
    errs.push(`wrapped node --check failed:\n${String(e.stderr || e.message).trim()}`)
  }

  for (const bad of [/Date\.now\s*\(/, /Math\.random\s*\(/, /new Date\s*\(\s*\)/]) {
    if (bad.test(body)) errs.push(`uses ${bad.source} (breaks resume)`)
  }

  if (meta && Array.isArray(meta.phases)) {
    const titles = new Set(meta.phases.map(p => p.title))
    const used = new Set()
    for (const m of body.matchAll(/\bphase\(\s*'([^']+)'\s*\)/g)) used.add(m[1])
    for (const m of body.matchAll(/\bphase:\s*'([^']+)'/g)) used.add(m[1])
    for (const t of used) if (!titles.has(t)) errs.push(`phase "${t}" is used but missing from meta.phases`)
    for (const t of titles) if (!used.has(t)) errs.push(`meta phase "${t}" is never used`)
  }

  for (const m of body.matchAll(/\$\{TOOLS\}\/([A-Za-z0-9_.-]+\.(?:py|mjs|js))/g)) {
    if (!existsSync(join(here, m[1]))) errs.push(`references missing helper ${m[1]}`)
  }

  // 7. snapshot --facts only at intake; the intake anchors are returned and re-checked
  const ib = body.indexOf('async function intake()')
  const ie = ib < 0 ? -1 : body.indexOf('\nasync function ', ib + 1)
  for (const m of body.matchAll(/text-audit\.py snapshot[^;\n()]*?--facts \$\{RUN\}\/facts\.json/g)) {
    const inIntake = ib >= 0 && m.index > ib && (ie < 0 || m.index < ie)
    if (!inIntake) errs.push(`snapshot --facts outside intake() at line ${body.slice(0, m.index).split('\n').length} (refused after the baseline; drop --facts)`)
  }
  for (const k of ['intake_manifest_rows', 'intake_manifest_sha256', 'started_at']) {
    if (!new RegExp(`required: \\[[^\\]]*'restatement'[^\\]]*'${k}'`).test(body)) errs.push(`INTAKE schema does not require ${k}`)
  }
  for (const flag of ['--expect-manifest-rows', '--expect-manifest-sha', '--expect-started']) {
    if (!body.includes(`facts-guard \${RUN}/facts.json`) || !body.includes(flag)) errs.push(`the facts check does not pass ${flag} to facts-guard`)
  }

  // 9. nothing opens on the owner's screen from a workflow agent: the core says so, and no prompt asks for it
  if (!body.includes('Never open anything on the owner')) errs.push('core RULES lack the no-open rule')
  if (!/if \(QUIET\) \{/.test(body)) errs.push('milestonePreview has no quiet-run branch')
  for (const m of body.matchAll(/open -a|xdg-open |osascript/g)) {
    const line = body.slice(body.lastIndexOf('\n', m.index) + 1, body.indexOf('\n', m.index))
    if (!/Never open|never open|\(no open|no `open`/.test(line)) errs.push(`a prompt opens something on the owner's screen: ${line.trim().slice(0, 100)}`)
  }
  // 15. every agent call goes through steered(), the one helper that adds the steer.md preamble
  const bare = [...body.matchAll(/(?<![\w.$])agent\(/g)].filter(m => !/^function steered\(/.test(body.slice(body.lastIndexOf('\n', m.index) + 1)))
  if (bare.length) errs.push(`${bare.length} agent() call(s) bypass steered() (first at line ${body.slice(0, bare[0].index).split('\n').length})`)
  const b = src.indexOf(CORE_BEGIN), e = src.indexOf(CORE_END)
  if (b < 0 || e < 0) errs.push('core block markers missing')
  else cores[f] = src.slice(b, e + CORE_END.length)

  if (errs.length) { failed++; console.log(`FAIL ${f}\n  - ${errs.join('\n  - ')}`) }
  else console.log(`ok   ${f}  (${meta.name}, ${meta.phases.length} phases)`)
}

const coreNames = Object.keys(cores)
if (coreNames.length > 1) {
  const ref = cores[coreNames[0]]
  const drift = coreNames.filter(n => cores[n] !== ref)
  if (drift.length) { failed++; console.log(`FAIL core block differs from ${coreNames[0]} in: ${drift.join(', ')}`) }
  else console.log(`ok   core block identical in ${coreNames.length} templates`)
}
// 8. --help never crashes: a traceback or an uncaught Node error is a bug a reader hits first
{
  const crashed = []
  // a usage exit (non-zero status with output) is fine; a timeout, a signal or a process that never started is not
  const run = (cmd, argv) => {
    try { return { out: execFileSync(cmd, argv, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], timeout: 20000 }), failed: '' } }
    catch (e) {
      const failed = e.code === 'ETIMEDOUT' ? 'timed out' : e.signal ? `killed by ${e.signal}` : typeof e.status !== 'number' ? `did not start (${e.code || e.message})` : ''
      return { out: `${e.stdout || ''}${e.stderr || ''}`, failed }
    }
  }
  const crash = r => r.failed || (/Traceback \(most recent call last\)|\n\s+at .+:\d+:\d+\)?\n|^\w*Error: /m.test(r.out) ? 'traceback' : '')
  const scripts = readdirSync(here).filter(f => /\.(py|mjs)$/.test(f) && f !== 'check-workflows.mjs').sort()
  for (const s of scripts) {
    const why = crash(run(s.endsWith('.py') ? 'python3' : process.execPath, [join(here, s), '--help']))
    if (why) crashed.push(`${s} --help (${why})`)
  }
  const ta = readFileSync(join(here, 'text-audit.py'), 'utf8')
  for (const sub of new Set([...ta.matchAll(/^  text-audit\.py ([a-z][a-z-]+)/gm)].map(m => m[1]))) {
    const why = crash(run('python3', [join(here, 'text-audit.py'), sub, '--help']))
    if (why) crashed.push(`text-audit.py ${sub} --help (${why})`)
  }
  if (crashed.length) { failed++; console.log(`FAIL --help crashes:\n  - ${crashed.join('\n  - ')}`) }
  else console.log(`ok   --help answers cleanly in ${scripts.length} scripts and every text-audit.py subcommand`)
}
// 10. skill-role fallbacks, run on the role block of each template
{
  const bad = []
  const pluginSkills = join(here, '..', '..')
  for (const f of files) {
    const src = readFileSync(join(dir, f), 'utf8')
    const b = src.indexOf('// Skill roles.'), e = src.indexOf('const RULES', b)
    if (b < 0 || e < 0) { bad.push(`${f}: no role block`); continue }
    const mk = skills => new Function('SKILLS', 'PROFILE', `${src.slice(b, e)}; return { need, sk, skillOf, roleSource, roleReport, mapped, BASIC_ROLES, FALLBACK }`)(skills, '~/p.md')
    const none = mk({})
    const got = none.need('voice', 'humanize', 'review', 'brand_voice', 'design_system')
    if (JSON.stringify(got) !== JSON.stringify(['voice', 'humanize', 'review'])) bad.push(`${f}: need() with no profile gave ${JSON.stringify(got)}`)
    if (none.skillOf('voice') !== 'gauntlet:basic-voice' || none.roleSource('voice') !== 'basic') bad.push(`${f}: unmapped voice did not fall back to the basic skill`)
    if (none.skillOf('copy_edit') !== 'gauntlet:basic-copy-edit') bad.push(`${f}: basic skill names use dashes`)
    if (none.skillOf('review') !== 'code-review' || none.roleSource('review') !== 'built-in') bad.push(`${f}: unmapped review did not fall back to the built-in code-review`)
    if (none.roleSource('brand_voice') !== 'skipped') bad.push(`${f}: unmapped optional role is not reported as skipped`)
    const rep = none.roleReport()
    if (!rep.some(r => r.role === 'design_system' && r.source === 'skipped') || !rep.some(r => r.role === 'voice' && r.source === 'basic')) bad.push(`${f}: roleReport() misses asked roles`)
    for (const r of none.BASIC_ROLES) {
      const dirName = none.FALLBACK[r].replace('gauntlet:', '')
      if (!existsSync(join(pluginSkills, dirName, 'SKILL.md'))) bad.push(`${f}: basic skill ${dirName} is missing from skills/`)
    }
    const some = mk({ voice: 'my-voice', craft: '<design critique skill>', design_system: 'my-ds' })
    if (some.skillOf('voice') !== 'my-voice' || some.roleSource('voice') !== 'profile' || /fallback/.test(some.sk('voice'))) bad.push(`${f}: a mapped role lost its own skill`)
    if (some.roleSource('craft') !== 'basic') bad.push(`${f}: a "<placeholder>" value was treated as mapped`)
    if (JSON.stringify(some.need('design_system')) !== '["design_system"]') bad.push(`${f}: a mapped optional role was dropped`)
  }
  if (bad.length) { failed++; console.log(`FAIL skill-role fallbacks:\n  - ${bad.join('\n  - ')}`) }
  else console.log(`ok   skill-role fallbacks resolve in ${files.length} templates (basics exist, optional roles skip, mapped roles kept)`)
}
// 11. Self-test of the build template under a mock Workflow runtime (agents return schema stubs; no model calls):
//   a. resume: an owner answer reaches only the steps from its card's stage on. With one answer added, every agent call
//      before that stage has the same label and prompt as the run without it, so a resume replays them from cache;
//      an answer with no stage still applies at intake (the old behavior).
//   b. spec findings the run can fix (no fixer said needs_owner) never end the run at spec: the loop keeps fixing for at
//      least 3 rounds, then carries what is left into the build as spec checks.
//   c. a spec finding that needs the owner ends the run BLOCKED at spec with at least one decision card stamped
//      stage "spec", even when the card writer returns no cards.
if (!files.includes('build-gauntlet.js')) { failed++; console.log('FAIL build self-test: build-gauntlet.js is missing from the workflows dir') }
else {
  const bad = []
  const src = readFileSync(join(dir, 'build-gauntlet.js'), 'utf8')
  const body = src.replace(/^export const meta =/, 'const meta =')
  const val = sc => {
    if (!sc) return null
    if (sc.enum) return sc.enum[0]
    if (sc.type === 'object') return Object.fromEntries((sc.required || []).map(k => [k, val(sc.properties[k])]))
    return { array: [], string: 'x', number: 0, boolean: false }[sc.type] ?? null
  }
  const ids = p => [...String(p.split('\nFindings:\n')[1] || '').matchAll(/"id":"([^"]+)"/g)].map(m => m[1])
  // run the template until stop(label) is true (the stopping call and every later one throw); returns calls and result
  async function run(args, { stop = () => false, respond = () => undefined, src: script = body } = {}) {
    const calls = [], logs = []
    let halted = false
    const agent = async (prompt, opts = {}) => {
      const label = opts.label || ''
      if (halted) throw new Error('selftest: stop')
      calls.push({ label, key: `${prompt}\n${JSON.stringify(opts)}` })
      if (stop(label)) { halted = true; throw new Error('selftest: stop') }
      const r = respond(label, prompt, opts)
      if (r !== undefined) return r
      // the orchestrator wrote run-settings.json from these same args (SKILL.md): intake and the closing check read it back
      if (['intake:history+premise', 'audit:settings'].includes(label)) return { ...val(opts.schema), settings_found: true, settings: { goal: args.goal, reading: args.reading || '', audience: args.audience || '', targets: args.targets || [], exemplars: args.exemplars || [] } }
      return opts.schema ? val(opts.schema) : 'ok'
    }
    // a real error (not the stop) is recorded, so a broken template never passes as "a lens returned nothing"
    const errors = []
    const swallow = e => { if (!/selftest: stop/.test(String(e && e.message))) errors.push(e); return null }
    const parallel = async thunks => Promise.all(thunks.map(t => Promise.resolve().then(t).catch(swallow)))
    const pipeline = async (items, ...stages) => Promise.all(items.map(async (x, i) => { let v = x; for (const s of stages) { try { v = await s(v, x, i) } catch (e) { return swallow(e) } } return v }))
    const budget = { total: null, spent: () => 0, remaining: () => Infinity }
    const fn = new Function('args', 'agent', 'parallel', 'pipeline', 'phase', 'log', 'budget', 'workflow', `return (async () => {\n${script}\n})()`)
    let result = null, error = null
    try { result = await fn(args, agent, parallel, pipeline, () => {}, m => logs.push(m), budget, async () => null) } catch (e) { if (!/selftest: stop/.test(String(e && e.message))) error = e }
    if (!error && errors.length) error = errors[0]
    // the template's own limit() turns errors into null too: a TypeError there shows up as a missing lens in the logs
    if (!error && logs.some(m => /returned nothing/.test(m))) error = new Error(`a step returned nothing: ${logs.find(m => /returned nothing/.test(m))}`)
    return { calls, logs, result, error, halted }
  }
  const BASE = { goal: 'selftest goal', runDir: '/nonexistent/selftest-run', repos: [{ key: 'app', path: '/nonexistent/app', base: 'main' }], quiet: true }
  const answer = stage => ({ card: 'CARD-1', answer: 'selftest answer text', at: '2026-01-01T00:00:00+00:00', ...(stage ? { stage } : {}) })
  const isGate = name => l => l === `load:gate:${name}:r1` || l.startsWith(`gate:${name}:`)

  // a. resume keeps the cache before the answer's stage
  for (const [stage, stopAt] of [['spec', isGate('code')], ['stop', isGate('code')]]) {
    const plain = await run(BASE, { stop: stopAt })
    const withAns = await run({ ...BASE, answers: [answer(stage)] }, { stop: stopAt })
    for (const [n, x] of [['without', plain], ['with', withAns]]) if (x.error) bad.push(`resume (${stage}): the run ${n} the answer threw: ${x.error.message}`)
    const at = withAns.calls.findIndex(c => c.label === `answers:${stage}`)
    if (at < 0) { bad.push(`resume (${stage}): no answers:${stage} step ran`); continue }
    const rest = [...withAns.calls.slice(0, at), ...withAns.calls.slice(at + 1)]
    const same = rest.length === plain.calls.length && rest.every((c, i) => c.key === plain.calls[i].key)
    if (!same) {
      const k = rest.findIndex((c, i) => !plain.calls[i] || c.key !== plain.calls[i].key)
      bad.push(`resume (${stage}): adding one answer changed call ${k + 1} (${rest[k] ? rest[k].label : 'missing'}), so a resume would not replay it from cache`)
    }
    if (withAns.calls.slice(0, at).some(c => c.key.includes('selftest answer text'))) bad.push(`resume (${stage}): the answer text reached a prompt before its stage`)
    const before = new Set(withAns.calls.slice(0, at).map(c => c.label))
    for (const l of ['intake:history+premise', 'truth:code', 'frame:intent', 'spec:draft']) if (!before.has(l)) bad.push(`resume (${stage}): ${l} does not come before the answers step`)
  }
  {
    const plain = await run(BASE, { stop: isGate('spec') })
    const old = await run({ ...BASE, answers: [answer('')] }, { stop: isGate('spec') })
    if (!old.calls[0] || old.calls[0].key === plain.calls[0].key || !old.calls[0].key.includes('selftest answer text')) bad.push('resume: an answer with no stage is not applied at intake')
  }

  // b. fixable spec findings: a new medium finding every round, the fixer fixes each, nothing needs the owner.
  //    Run at the default size, at size s and with maxRounds 1: the spec loop keeps 3 rounds in every case.
  for (const extra of [{}, { size: 's' }, { maxRounds: 1 }]) {
    const tag = JSON.stringify(extra)
    const r = await run({ ...BASE, ...extra }, {
      stop: l => l.startsWith('build:'),
      respond: (label, prompt, opts) => {
        const m = /^gate:spec:security:r(\d)/.exec(label)
        if (m) return { ...val(opts.schema), findings: [{ id: `S${m[1]}`, severity: 'medium', where: 'spec.md', evidence: 'spec.md:1', problem: 'a spec defect the run can fix', fix: 'fix the text' }] }
        if (/^fix:spec:/.test(label)) return { ...val(opts.schema), fixed: ids(prompt).map(id => ({ id, how: 'fixed', proof: 'spec.md:1' })) }
      },
    })
    const rounds = new Set(r.calls.map(c => (/^gate:spec:security:r(\d)$/.exec(c.label) || [])[1]).filter(Boolean)).size
    const buildCall = r.calls.find(c => c.label.startsWith('build:'))
    if (r.error) bad.push(`spec loop ${tag}: the run threw: ${r.error.message}`)
    if (r.result && r.result.status === 'BLOCKED') bad.push(`spec loop ${tag}: fixable findings ended the run BLOCKED at ${r.result.stage}`)
    if (rounds < 3) bad.push(`spec loop ${tag}: only ${rounds} gate round(s) ran on fixable findings (want 3 or more)`)
    if (!buildCall) bad.push(`spec loop ${tag}: the run never reached the build after fixable spec findings`)
    else if (!buildCall.key.includes('"id":"security-r1-S1"')) bad.push(`spec loop ${tag}: the open spec finding did not reach the builder as a spec check`)
  }

  // c. findings that need the owner. A blocking one ends the run BLOCKED at spec with a card stamped "spec" for every
  //    item, even when the card writer returns no card or covers only some items; one the writer settles from the rules,
  //    or a low one, never blocks; a spec gate whose lenses all return nothing is a high gap, never a silent pass.
  const ownerRun = (sev, cards) => run(BASE, {
    stop: l => l.startsWith('build:'),
    respond: (label, prompt, opts) => {
      if (label === 'gate:spec:money-abuse:r1') return { ...val(opts.schema), findings: [{ id: 'M1', severity: sev, where: 'spec.md', evidence: 'spec.md:2', problem: 'a pricing choice only the owner can make', fix: 'ask the owner' }, { id: 'M2', severity: sev, where: 'spec.md', evidence: 'spec.md:3', problem: 'a second owner choice', fix: 'ask the owner' }] }
      if (/^fix:spec:/.test(label)) return { ...val(opts.schema), needs_owner: ids(prompt).map(id => ({ id, why: 'a pricing choice', options: 'A keep price; B raise price' })) }
      if (label.startsWith('decision-cards:')) return { ...val(opts.schema), ...cards, skills_invoked: [] }
    },
  })
  const keys = ['money-abuse-r1-M1', 'money-abuse-r1-M2']
  for (const [name, cards] of [['no cards', { cards: [], resolved: [] }], ['one card for two items', { cards: [{ ...val({ type: 'object', required: ['id', 'question', 'what_happens', 'pick', 'alternative', 'source', 'default', 'deadline'], properties: Object.fromEntries(['id', 'question', 'what_happens', 'pick', 'alternative', 'source', 'default', 'deadline'].map(k => [k, { type: 'string' }])) }), covers: [keys[0]] }], resolved: [] }]]) {
    const r = await ownerRun('high', cards)
    const res = r.result || {}
    const covered = new Set((res.decision_cards || []).flatMap(c => c.covers || (c.fallback ? [c.id.replace(/^spec-/, '')] : [])))
    if (res.status !== 'BLOCKED' || res.stage !== 'spec') bad.push(`owner finding (${name}): expected BLOCKED at spec, got ${res.status || (r.error ? `an error: ${r.error.message}` : 'no result')}`)
    else if (!(res.decision_cards || []).every(c => c.stage === 'spec')) bad.push(`owner finding (${name}): a decision card is not stamped stage "spec"`)
    else if (!keys.every(k => covered.has(k))) bad.push(`owner finding (${name}): an owner item is on no card (${keys.filter(k => !covered.has(k)).join(', ')})`)
    else if (!(res.gaps || []).some(g => g.kind === 'cards')) bad.push(`owner finding (${name}): plain cards were built with no gap recorded`)
  }
  {
    const r = await ownerRun('high', { cards: [], resolved: keys.map(id => ({ id, how: 'settled by a standing rule', source: 'rules.md:1', quote: 'the rule line' })) })
    if (r.result && r.result.status === 'BLOCKED') bad.push('owner finding settled from the rules: still BLOCKED at spec')
    if (!r.calls.some(c => c.label.startsWith('build:'))) bad.push('owner finding settled from the rules: the run never reached the build')
  }
  {
    // round 1: a high finding the fixer fixes and a low one it marks needs_owner; round 2 passes with the low one open
    const r = await run(BASE, {
      stop: l => l.startsWith('build:'),
      respond: (label, prompt, opts) => {
        if (label === 'gate:spec:money-abuse:r1') return { ...val(opts.schema), findings: [{ id: 'H1', severity: 'high', where: 'spec.md', evidence: 'spec.md:2', problem: 'a defect', fix: 'fix it' }, { id: 'L1', severity: 'low', where: 'spec.md', evidence: 'spec.md:3', problem: 'a small owner choice', fix: 'ask' }] }
        if (/^fix:spec:/.test(label)) return { ...val(opts.schema), fixed: [{ id: 'money-abuse-r1-H1', how: 'fixed', proof: 'spec.md:2' }], needs_owner: [{ id: 'money-abuse-r1-L1', why: 'a small choice', options: 'A or B' }] }
        if (label === 'gate:spec:money-abuse:r2') return { ...val(opts.schema), prior_checks: [{ id: 'money-abuse-r1-H1', fixed: true, evidence: 'spec.md:2' }] }
      },
    })
    if (r.result && r.result.status === 'BLOCKED') bad.push('low owner finding: BLOCKED at spec over a non-blocking item')
    const b = r.calls.find(c => c.label.startsWith('build:'))
    if (!b || !b.key.includes('owner question (not blocking)')) bad.push('low owner finding: not carried into the build with its options')
  }
  {
    const r = await run(BASE, { stop: l => l.startsWith('build:'), respond: label => (/^gate:spec:/.test(label) ? null : undefined) })
    if (!r.logs.some(m => /the spec was not fully reviewed/.test(m))) bad.push('spec lenses that return nothing: no high gap for an unreviewed spec')
  }
  // d. stop only for owner-only calls (2026-12-08: two real runs stopped five times on cards a written source or an obvious,
  //    switchable pick already answered). A medium owner finding under strict risk:
  //    - settled from a standing source with its quote, or taken as a reversible pick (taken, or a card marked hard "none"):
  //      the run builds, and the builder gets the settlement or the pick as a spec check;
  //    - on a card marked hard, or with a hard field that is missing, empty or outside the enum: BLOCKED with only that card;
  //    - a hard call never slips through: not when the writer also lists it as taken or resolved, not when the fixer called
  //      it hard and the writer took it, not when a retry pass flips it to taken, not when the hard card's covers are wrong,
  //      and not when a settlement has no quote;
  //    - the settle prompt names every standing source and asks for the ask.md settled and taken blocks.
  //  e. new causes: after an owner answer, an owner finding no answer caused reaches the card writer marked no_new_cause
  //     (settled from the answers or taken unless hard); a hard one still blocks, a reversible one builds.
  const STRICT = { ...BASE, risk: 'strict' }
  const cardOf = (covers, hard, id = 'Q-1') => ({ id, question: 'q', what_happens: 'w', pick: 'p', alternative: 'a', source: 's', default: 'd', deadline: 'x', covers, ...(hard !== undefined ? { hard } : {}) })
  const ownerAt = ({ args = STRICT, cause, cards = {}, again, fixHard } = {}) => run(args, {
    stop: l => l.startsWith('build:'),
    respond: (label, prompt, opts) => {
      if (label === 'gate:spec:money-abuse:r1') return { ...val(opts.schema), findings: [{ id: 'O1', severity: 'medium', where: 'spec.md', evidence: 'spec.md:2', problem: 'an owner choice', fix: 'ask', ...(cause ? { cause } : {}) }] }
      if (/^fix:spec:/.test(label)) return { ...val(opts.schema), needs_owner: ids(prompt).map(id => ({ id, why: 'a choice', options: 'A (recommended, behind a switch) or B', ...(fixHard ? { hard: fixHard } : {}) })) }
      if (label.endsWith(':again') && again) return { ...val(opts.schema), cards: [], resolved: [], taken: [], ...again, skills_invoked: [] }
      if (label.startsWith('decision-cards:')) return { ...val(opts.schema), cards: [], resolved: [], taken: [], ...cards, skills_invoked: [] }
    },
  })
  const KEY = 'money-abuse-r1-O1'
  const TAKE = { id: KEY, pick: 'A', reversible_by: 'the SWITCH_A flag, off by default', alternative: 'B' }
  const built = r => r.calls.find(c => c.label.startsWith('build:'))
  const blocked = r => !!(r.result && r.result.status === 'BLOCKED' && r.result.stage === 'spec')
  {
    const r = await ownerAt({ cards: { resolved: [{ id: KEY, how: 'the profile says so', source: 'profile.md:3', quote: 'always A' }] } })
    if (!built(r) || blocked(r)) bad.push('settled from a standing source: the run did not build')
    else if (!built(r).key.includes('settled by a standing source') || !built(r).key.includes('always A')) bad.push('settled from a standing source: the builder did not get the quoted settlement')
    const dc = r.calls.find(c => c.label.startsWith('decision-cards:'))
    for (const want of ['CLAUDE.md', 'memory', 'profile', 'tickets or issues', '## settled |', '## taken |', 'irreversible']) if (!dc || !dc.key.includes(want)) bad.push(`settle prompt does not mention ${want}`)
  }
  for (const [name, cards] of [['taken', { taken: [TAKE] }], ['card marked hard none', { cards: [cardOf([KEY], 'none')] }]]) {
    const r = await ownerAt({ cards })
    if (r.error) bad.push(`reversible pick (${name}): the run threw: ${r.error.message}`)
    if (!built(r) || blocked(r)) bad.push(`reversible pick (${name}): BLOCKED instead of taking the pick and building`)
    else if (!built(r).key.includes('pick taken')) bad.push(`reversible pick (${name}): the builder was not told the pick was taken`)
  }
  for (const hard of ['irreversible', 'spends_money', 'changes_price', 'messages_customers', 'weakens_privacy_security', null, '', 'money', undefined]) {
    const r = await ownerAt({ cards: { cards: [cardOf([KEY], hard)] } })
    const res = r.result || {}
    if (!blocked(r)) bad.push(`hard card (${JSON.stringify(hard)}): expected BLOCKED at spec, got ${res.status || (r.error ? r.error.message : 'no result')}`)
    else if ((res.decision_cards || []).length !== 1) bad.push(`hard card (${JSON.stringify(hard)}): BLOCKED with ${(res.decision_cards || []).length} cards, want only the hard one`)
  }
  {
    // a run that blocks sends only the hard card: a reversible card next to it is taken, not sent
    const r = await ownerAt({ cards: { cards: [cardOf([KEY], 'changes_price'), cardOf([], 'none', 'Q-2')] } })
    const res = r.result || {}
    if (!blocked(r) || (res.decision_cards || []).some(c => c.id === 'Q-2') || !(res.decision_cards || []).some(c => c.id === 'Q-1')) bad.push('mixed cards: the hard card was not the one sent, or a hard-none card was sent')
  }
  const slips = [
    ['the writer also lists the hard item as taken and resolved', { cards: { cards: [cardOf([KEY], 'spends_money')], taken: [TAKE], resolved: [{ id: KEY, how: 'h', source: 's', quote: 'q' }] } }],
    ['the fixer called it hard and the writer took it', { fixHard: 'spends_money', cards: { taken: [TAKE] } }],
    ['the fixer called it hard and the writer marked its card none', { fixHard: 'changes_price', cards: { cards: [cardOf([KEY], 'none')] } }],
    ['a retry pass flips the hard card to taken', { cards: { cards: [cardOf(['wrong-key'], 'spends_money')] }, again: { taken: [TAKE] } }],
    ['the hard card covers the wrong key and the item is taken', { cards: { cards: [cardOf(['O1'], 'spends_money')], taken: [TAKE] } }],
    ['a settlement with no quote', { cards: { resolved: [{ id: KEY, how: 'h', source: 'profile.md' }] } }],
  ]
  for (const [name, o] of slips) {
    const r = await ownerAt(o)
    if (!blocked(r)) bad.push(`hard call slipped through (${name}): ${r.result ? r.result.status : (r.error ? r.error.message : 'built')}`)
    else if ((r.result.owner_questions || []).some(q => q.id === KEY)) bad.push(`hard call (${name}): the blocked item is also listed as a taken pick`)
  }
  const RESUMED = { ...STRICT, answers: [{ card: 'Q-1', answer: 'A', at: '2026-01-01T00:00:00+00:00', stage: 'spec' }] }
  for (const [name, cause, flagged] of [['no cause', undefined, true], ['cause none', { kind: 'none', ref: '' }, true], ['a card nobody answered', { kind: 'answer', ref: 'Q-9' }, true], ['the answered card', { kind: 'answer', ref: 'Q-1' }, false]]) {
    const soft = await ownerAt({ args: RESUMED, cause, cards: { taken: [TAKE] } })
    const dc = soft.calls.find(c => c.label.startsWith('decision-cards:'))
    if (!dc || dc.key.includes('"no_new_cause":true') !== flagged) bad.push(`after an answer, an owner finding with ${name}: no_new_cause is ${flagged ? 'missing' : 'set'} on the card writer's item`)
    if (!built(soft) || blocked(soft)) bad.push(`after an answer, a reversible owner finding with ${name}: BLOCKED instead of taking the pick`)
    const hard = await ownerAt({ args: RESUMED, cause, cards: { cards: [cardOf([KEY], 'spends_money')] } })
    if (!blocked(hard)) bad.push(`after an answer, a hard owner finding with ${name}: not BLOCKED (a hard call no source settles always blocks)`)
  }
  if (bad.length) { failed++; console.log(`FAIL build self-test:\n  - ${bad.join('\n  - ')}`) }
  else console.log('ok   build self-test: answers keep the resume cache before their stage; fixable spec findings never block; owner findings always get a card; only hard owner calls no source settles block, and no hard call slips through')
  // 12. Design self-test (token waste, 2026-12-03 audit), under the same mock runtime:
  //   a. G1 proof repair: a step whose skill proof is missing is repaired on its own output (label :proof, the earlier
  //      result in the prompt, "Do NOT redo"), never rebuilt from scratch with a :rerun.
  //   b. a failing hard check is one finding across rounds (not a new one per round), and when two fix rounds do not
  //      move it, it is stuck: it goes to the owner (deferred, still blocking) and the gate stops before round 4.
  //   c. answers to the domain-model cards (stage "frame") keep intake and ground truth cached.
  //   d. a feedback round sends its preview as soon as the safety lenses pass, before the fixer's next round, and its
  //      apply step owes measure, so the audit never remedies it.
  if (!files.includes('design-gauntlet.js')) { failed++; console.log('FAIL design self-test: design-gauntlet.js is missing') }
  else {
    const dbad = []
    const dsrc = readFileSync(join(dir, 'design-gauntlet.js'), 'utf8').replace(/^export const meta =/, 'const meta =')
    const MIN1 = new Set(['rendered_in_real_page', 'added_height_measured', 'real_data', 'desktop_first', 'arrived', 'pages_checked'])
    // every gate lens passes cleanly unless over() overrides its measures or score
    const passing = (label, prompt, opts, over = {}) => {
      const fields = ((/Required fields: ([^.]+)\./.exec(prompt) || [])[1] || '').split(',').map(x => x.trim()).filter(Boolean)
      const names = ((/Required measures \(name, value, limit, ok, cmd\): ([^.]+)\./.exec(prompt) || [])[1] || '').split(',').map(x => x.trim()).filter(Boolean)
      const measures = names.map(n => ({ name: n, value: n in (over.measures || {}) ? over.measures[n] : (MIN1.has(n) ? 1 : 0), limit: 0, ok: true, cmd: 'selftest' }))
      return { ...val(opts.schema), ...Object.fromEntries(fields.map(f => [f, '/selftest/review/sbs.png'])), measures, score: over.score ?? 9, pass: true }
    }
    const DBASE = { goal: 'selftest design goal', runDir: '/nonexistent/selftest-design', quiet: true, variants: 1 }
    const limits = (label, prompt, opts) => (label.startsWith('brief-limits:') ? { ...val(opts.schema), exit_code: 0, limits: { words_total: 900, phone_screens: 6, off_palette: 0, pages_checked: 1 } } : undefined)
    {
      const r = await run(DBASE, { src: dsrc, stop: l => /:(proof|rerun)$/.test(l), respond: (label, prompt, opts) => (label === 'frame:intent' ? { ...val(opts.schema), summary: 'selftest brief written', files_written: ['/selftest/brief.md'], skills_invoked: [] } : undefined) })
      const last = r.calls[r.calls.length - 1] || { label: '', key: '' }
      if (last.label !== 'frame:intent:proof') dbad.push(`proof repair: a step with no skill proof was followed by ${last.label || 'nothing'}, not frame:intent:proof`)
      else if (!last.key.includes('Do NOT redo') || !last.key.includes('selftest brief written')) dbad.push('proof repair: the repair prompt does not carry the earlier result or still asks for a rebuild')
    }
    {
      const r = await run({ ...DBASE, maxRounds: 4 }, {
        src: dsrc, stop: l => l === 'load:gate:verify:r1' || l.startsWith('gate:verify:'),
        respond: (label, prompt, opts) => limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts, /^gate:design:readability:/.test(label) ? { measures: { lint_hits: 5 } } : {}) : undefined),
      })
      const rounds = new Set(r.calls.map(c => (/^gate:design:readability:r(\d)$/.exec(c.label) || [])[1]).filter(Boolean))
      if (r.error) dbad.push(`stuck check: the run threw: ${r.error.message}`)
      if (rounds.size !== 3) dbad.push(`stuck check: the design gate ran ${rounds.size} round(s) of 4 on a check no fix moved (want 3: find it, then two fix rounds that did not move it)`)
      if (!r.logs.some(m => /stuck checks to the owner: measure-lint_hits/.test(m))) dbad.push('stuck check: the unmoved lint_hits check was not handed to the owner')
      if (!r.logs.some(m => /^design: BLOCKED .*found 1 = fixed 0 \+ refuted 0 \+ deferred 1 \+ open 0/.test(m))) dbad.push('stuck check: the same failing check was not one deferred finding across rounds: ' + r.logs.filter(m => /^design: /.test(m)).join(' / '))
    }
    // b2. stuck needs two flat fix rounds in a row: 100 -> 90 -> 90 is one flat round, never stuck; and a check that
    //     passed and fails again starts over (5 -> 5 -> 0 -> 5 is open, not stuck)
    const series = (vals, extra = {}) => run({ ...DBASE, maxRounds: 4 }, {
      src: dsrc, stop: l => l === 'load:gate:verify:r1' || l.startsWith('gate:verify:'),
      respond: (label, prompt, opts) => {
        const m = /^gate:design:(.+):r(\d)$/.exec(label)
        if (m && m[1] === 'readability') return passing(label, prompt, opts, { measures: { lint_hits: vals[Number(m[2]) - 1] } })
        if (m && m[1] === 'owner-rubric' && extra.owner) return passing(label, prompt, opts, { score: extra.owner })
        return limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts) : undefined)
      },
    })
    {
      const r = await series([100, 90, 90, 90])
      const r3 = r.logs.find(m => /^design r3:/.test(m)) || ''
      if (r.error) dbad.push(`one flat round: the run threw: ${r.error.message}`)
      else if (!r3) dbad.push('one flat round: the design gate never reached round 3')
      else if (/stuck checks/.test(r3)) dbad.push('one flat round (100 -> 90 -> 90) already marked the check stuck')
    }
    {
      const r = await series([5, 5, 0, 5], { owner: 5 })
      const end = r.logs.find(m => /^design: /.test(m) && /found/.test(m)) || ''
      if (r.error) dbad.push(`regression: the run threw: ${r.error.message}`)
      else if (!r.logs.some(m => /^design r4:/.test(m))) dbad.push('regression: the design gate never reached round 4')
      else if (!/deferred 0 \+ open 1/.test(end)) dbad.push(`regression: a check that passed and failed again went to the owner without fresh fix rounds (${end})`)
    }
    {
      const stopAt = l => l === 'load:gate:domain:r1' || l.startsWith('gate:domain:')
      const plain = await run(DBASE, { src: dsrc, stop: stopAt })
      const withAns = await run({ ...DBASE, answers: [answer('frame')] }, { src: dsrc, stop: stopAt })
      const at = withAns.calls.findIndex(c => c.label === 'answers:frame')
      if (at < 0) dbad.push('frame answers: no answers:frame step ran')
      else {
        const rest = [...withAns.calls.slice(0, at), ...withAns.calls.slice(at + 1)]
        const k = rest.findIndex((c, i) => !plain.calls[i] || c.key !== plain.calls[i].key)
        if (k >= 0 && k < at) dbad.push(`frame answers: adding one answer changed call ${k + 1} (${rest[k].label}) before the frame stage`)
        const before = new Set(withAns.calls.slice(0, at).map(c => c.label))
        for (const l of ['intake:history+premise', 'truth:domain']) if (!before.has(l)) dbad.push(`frame answers: ${l} does not come before the answers step`)
      }
    }
    {
      const r = await run({ ...DBASE, quiet: false, feedback: [{ note: 'selftest owner note' }] }, {
        src: dsrc, stop: l => l.startsWith('fix:feedback'),
        respond: (label, prompt, opts) => {
          if (label === 'feedback:intake') return { round_dir: '/nonexistent/selftest-design/feedback/round-1', notes: [{ id: 'n1', quote: 'selftest owner note', restated: 'r', aspects: ['a'], touch: ['t'] }] }
          return limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts, /owner-rubric/.test(label) ? { score: 5 } : {}) : undefined)
        },
      })
      const pv = r.calls.findIndex(c => c.label === 'preview:feedback-fixes')
      if (pv < 0) dbad.push('feedback preview: no preview was sent after the safety lenses passed')
      const held = await run({ ...DBASE, quiet: false, feedback: [{ note: 'selftest owner note' }] }, {
        src: dsrc, stop: l => l.startsWith('fix:feedback'),
        respond: (label, prompt, opts) => {
          if (label === 'feedback:intake') return { round_dir: '/nonexistent/selftest-design/feedback/round-1', notes: [{ id: 'n1', quote: 'selftest owner note', restated: 'r', aspects: ['a'], touch: ['t'] }] }
          if (/^gate:feedback:nothing-lost:/.test(label)) return passing(label, prompt, opts, { measures: { open_constraints: 3 } })
          return limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts, /owner-rubric/.test(label) ? { score: 5 } : {}) : undefined)
        },
      })
      if (held.calls.some(c => c.label === 'preview:feedback-fixes')) dbad.push('feedback preview: sent while nothing-lost still had open constraints')
      const apply = r.calls.find(c => c.label === 'feedback:apply')
      if (!apply || !/REQUIRED SKILLS[^\n]*measure =/.test(apply.key)) dbad.push('feedback apply: the apply step does not owe the measure role')
    }
    // 13. Stable prompts and owned measures (second audit PR):
    //   a. the run context lives in run-settings.json: changing reading, audience, targets or exemplars leaves every
    //      prompt unchanged, so a resume replays the whole run;
    //   b. copy and research apply blocking-residual answers at a "stop" stage just before the main gate;
    //   c. a feedback round re-uses the saved intake (no second history pass), and a missing settings file stops it;
    //   d. the step that applies answers proves the constraints its cards name are settled, and a failure is a gap;
    //   e. one owning lens per shared measure: with render-lint in the gate, readability drops lint_hits, and other
    //      lenses are told not to re-run the owned tools.
    const sbad = []
    {
      const stopAt = l => l === 'load:gate:domain:r1' || l.startsWith('gate:domain:')
      const a = await run(DBASE, { src: dsrc, stop: stopAt })
      const b = await run({ ...DBASE, reading: 'selftest reading', audience: 'selftest audience', targets: ['https://selftest.example/page'], exemplars: ['selftest exemplar'] }, { src: dsrc, stop: stopAt })
      const k = b.calls.findIndex((c, i) => !a.calls[i] || c.key !== a.calls[i].key)
      if (a.calls.length < 5) sbad.push(`stable prompts: the run stopped after ${a.calls.length} call(s)`)
      else if (k >= 0 || a.calls.length !== b.calls.length) sbad.push(`stable prompts: changing the run context changed call ${k + 1} (${(b.calls[k] || {}).label}), so a resume would re-run it`)
    }
    for (const [file, name] of [['copy-gauntlet.js', 'copy'], ['research-gauntlet.js', 'plan']]) {
      const src2 = readFileSync(join(dir, file), 'utf8').replace(/^export const meta =/, 'const meta =')
      const stopAt = l => l === `load:gate:${name}:r1` || l.startsWith(`gate:${name}:`)
      const base2 = { goal: 'selftest goal', runDir: '/nonexistent/selftest-' + name, quiet: true, variants: 2 }
      const plain = await run(base2, { src: src2, stop: stopAt })
      const withAns = await run({ ...base2, answers: [answer('stop')] }, { src: src2, stop: stopAt })
      const at = withAns.calls.findIndex(c => c.label === 'answers:stop')
      if (withAns.error) sbad.push(`${file} stop answers: the run threw: ${withAns.error.message}`)
      else if (at < 0) sbad.push(`${file} stop answers: no answers:stop step ran before the ${name} gate`)
      else {
        const k = withAns.calls.slice(0, at).findIndex((c, i) => !plain.calls[i] || c.key !== plain.calls[i].key)
        if (k >= 0) sbad.push(`${file} stop answers: adding one answer changed call ${k + 1} (${withAns.calls[k].label}) before the stop stage`)
        if (at < 4) sbad.push(`${file} stop answers: answers:stop ran at call ${at + 1}, before the drafting steps`)
      }
    }
    const saved = { found: true, intake: { restatement: 'selftest saved intake', ambiguity: { blocking: false, question: '' }, surfaces: [], channels: [], handoffs: [] }, settings_found: true, settings: { goal: DBASE.goal }, baseline_rows: 1, baseline_sha256: 'a'.repeat(64), intake_manifest_rows: 0, intake_manifest_sha256: 'b'.repeat(64), started_at: '2026-01-01T00:00:00.000000+00:00', answers_applied: [] }
    {
      const r = await run({ ...DBASE, feedback: [{ note: 'selftest owner note' }] }, {
        src: dsrc, stop: l => l.startsWith('fix:feedback'),
        respond: (label, prompt, opts) => {
          if (label === 'intake:saved') return saved
          if (label === 'feedback:intake') return { round_dir: '/nonexistent/selftest-design/feedback/round-1', notes: [{ id: 'n1', quote: 'selftest owner note', restated: 'r', aspects: ['a'], touch: ['t'] }] }
          return limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts, /owner-rubric/.test(label) ? { score: 5 } : {}) : undefined)
        },
      })
      if (r.error) sbad.push(`saved intake: the run threw: ${r.error.message}`)
      if (!r.calls.some(c => c.label === 'intake:saved')) sbad.push('saved intake: a feedback round did not read the saved intake')
      if (r.calls.some(c => c.label === 'intake:history+premise')) sbad.push('saved intake: a feedback round redid the history pass')
      const rd = r.calls.find(c => c.label === 'gate:feedback:readability:r1')
      const rl = r.calls.find(c => c.label === 'gate:feedback:owner-rubric:r1')
      if (!rd || /Required measures[^\n]*lint_hits/.test(rd.key)) sbad.push('owned measures: with render-lint in the gate, readability still owes lint_hits')
      if (!rl || !rl.key.includes('OWNED MEASURES') || !/readability measures word counts/.test(rl.key)) sbad.push('owned measures: owner-rubric is not told which lens owns the shared measures')
      const missing = await run({ ...DBASE, feedback: [{ note: 'selftest owner note' }] }, { src: dsrc, stop: l => l.startsWith('feedback:'), respond: label => (label === 'intake:saved' ? { ...saved, settings_found: false } : undefined) })
      if (!missing.error || !/run-settings\.json is missing/.test(missing.error.message)) sbad.push('settings: a missing run-settings.json did not stop the run')
    }
    {
      const r = await run({ ...DBASE, answers: [answer('stop')] }, {
        src: dsrc, stop: l => l === 'package',
        respond: (label, prompt, opts) => {
          if (label === 'answers:stop') return { ...val(opts.schema), answered_constraints_exit: 1, answered_constraints_open: ['c-selftest'] }
          return limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts) : undefined)
        },
      })
      const ap = r.calls.find(c => c.label === 'answers:stop')
      const pk = r.calls.find(c => c.label === 'package')
      if (!ap || !ap.key.includes('constraints-check.py') || !ap.key.includes('--answered-only')) sbad.push('answered constraints: the answers step does not run constraints-check.py --answered-only')
      if (!pk || !pk.key.includes('an answered card left constraint(s) open: c-selftest')) sbad.push('answered constraints: an answered card that left a constraint open is not a gap')
      const dg = r.calls.find(c => c.label === 'gate:design:readability:r1')
      if (!dg || !/Required measures[^\n]*lint_hits/.test(dg.key)) sbad.push('owned measures: with no render-lint in the design gate, readability no longer owes lint_hits')
    }
    // 14. Review fixes on the stable-prompt PR:
    //   a. every measure a lens declares is still required by some lens in the same gate round (an owner that takes a
    //      measure must report it), and ownership never strips a lens that judges another target (build plan-dates);
    //   b. the full settings comparison is the closing call of every invocation (its prompt carries the args and
    //      args.invocation), so a cached intake readback never raises a false gap and an edit to the file alone is caught;
    //   c. intake must report settings_found and settings (throws otherwise), and with intake answers it must report the
    //      answered-constraints check (a gap otherwise);
    //   d. no answer is dropped: a feedback round applies stop answers, a full run applies feedback answers.
    const rbad = []
    {
      const declared = {}
      for (const m of dsrc.matchAll(/key: '([^']+)'[^\n]*?measures: \[([^\]]*)\]/g)) declared[m[1]] = [...new Set([...(declared[m[1]] || []), ...[...m[2].matchAll(/'([^']+)'/g)].map(x => x[1])])]
      const reqd = key => ((/Required measures \(name, value, limit, ok, cmd\): ([^.]+)\./.exec(key) || [])[1] || '').split(',').map(x => x.trim()).filter(Boolean)
      const r = await run({ ...DBASE, feedback: [{ note: 'selftest owner note' }] }, {
        src: dsrc, stop: l => l.startsWith('fix:feedback'),
        respond: (label, prompt, opts) => {
          if (label === 'feedback:intake') return { round_dir: '/nonexistent/selftest-design/feedback/round-1', notes: [{ id: 'n1', quote: 'q', restated: 'r', aspects: ['a'], touch: ['t'] }] }
          return limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts, /owner-rubric/.test(label) ? { score: 5 } : {}) : undefined)
        },
      })
      const round = r.calls.filter(c => /^gate:feedback:[^:]+:r1$/.test(c.label))
      const union = new Set(round.flatMap(c => reqd(c.key)))
      const lost = round.flatMap(c => (declared[c.label.split(':')[2]] || []).filter(n => !union.has(n)).map(n => `${n} (${c.label.split(':')[2]})`))
      if (!round.length) rbad.push('measure owners: the feedback gate never ran')
      else if (lost.length) rbad.push(`measure owners: declared measures no lens in the feedback gate requires: ${lost.join(', ')}`)
      const core = dsrc.slice(dsrc.indexOf('const MEASURE_OWNER'), dsrc.indexOf('function ownedNote'))
      const scope = new Function(`${core}; return scopeMeasures`)()
      const kept = scope({ key: 'plan-dates', measures: ['agent_dates', 'lint_hits'] }, new Set(['plan-dates', 'render-lint']))
      if (!(kept.measures || []).includes('lint_hits')) rbad.push('measure owners: build plan-dates (PR bodies and plan docs) lost lint_hits to render-lint')
    }
    const toEnd = (args, over = {}) => run(args, {
      src: dsrc,
      respond: (label, prompt, opts) => (over[label] ? over[label](label, prompt, opts) : (limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts) : undefined))),
    })
    const settingsOf = x => ({ goal: DBASE.goal, reading: '', audience: '', targets: [], ...x })
    {
      const args = { ...DBASE, exemplars: ['selftest new exemplar'], invocation: 'selftest-1' }
      const stale = await toEnd(args, {
        'intake:history+premise': (l, p, o) => ({ ...val(o.schema), settings_found: true, settings: settingsOf({ exemplars: ['selftest old exemplar'] }) }),
        'audit:settings': (l, p, o) => ({ settings_found: true, settings: settingsOf({ exemplars: ['selftest new exemplar'] }) }),
      })
      const gaps = (stale.result && stale.result.gaps) || []
      if (stale.error) rbad.push(`settings: the run threw: ${stale.error.message}`)
      else if (gaps.some(g => g.kind === 'settings')) rbad.push('settings: a cached intake readback of the old file raised a gap after the file and args were both updated')
      const edited = await toEnd(args, { 'audit:settings': (l, p, o) => ({ settings_found: true, settings: settingsOf({ exemplars: ['selftest edited only in the file'] }) }) })
      if (!((edited.result && edited.result.gaps) || []).some(g => g.kind === 'settings' && /exemplars/.test(g.detail))) rbad.push('settings: a file edited without the args is not caught at the end of the run')
      const again = await toEnd({ ...args, invocation: 'selftest-2' })
      const k1 = (stale.calls.find(c => c.label === 'audit:settings') || {}).key, k2 = (again.calls.find(c => c.label === 'audit:settings') || {}).key
      if (!k1 || !k2 || k1 === k2) rbad.push('settings: the closing settings check does not re-run on a new invocation')
    }
    {
      const r = await run(DBASE, { src: dsrc, stop: l => l.startsWith('truth:'), respond: (label, prompt, opts) => (label === 'intake:history+premise' ? { ...val(opts.schema), settings: undefined, settings_found: undefined } : undefined) })
      if (!r.error || !/settings_found and settings are required/.test(r.error.message)) rbad.push('settings: an intake that does not report settings_found/settings did not stop the run')
      const a = await toEnd({ ...DBASE, answers: [answer('')] }, { 'intake:history+premise': (l, p, o) => { const x = { ...val(o.schema), settings_found: true, settings: settingsOf({}), answers_applied: [{ card: 'CARD-1', applied_to: ['x'] }] }; delete x.answered_constraints_exit; return x } })
      if (!((a.result && a.result.gaps) || []).some(g => /did not report constraints-check/.test(g.detail))) rbad.push('answers: intake applied answers without reporting the answered-constraints check, and no gap was recorded')
    }
    {
      const fb = await run({ ...DBASE, feedback: [{ note: 'selftest owner note' }], answers: [answer('stop')] }, { src: dsrc, stop: l => l === 'feedback:intake' })
      const ap = fb.calls.find(c => c.label.startsWith('answers:'))
      if (!ap || !ap.key.includes('selftest answer text')) rbad.push('answers: a feedback round dropped an answer stamped stop')
      const full = await run({ ...DBASE, answers: [answer('feedback')] }, { src: dsrc, stop: l => l === 'load:gate:design:r1' || l.startsWith('gate:design:'), respond: (label, prompt, opts) => limits(label, prompt, opts) ?? (/^gate:/.test(label) ? passing(label, prompt, opts) : undefined) })
      const st = full.calls.find(c => c.label === 'answers:stop')
      if (!st || !st.key.includes('selftest answer text')) rbad.push('answers: a full run dropped an answer stamped feedback')
    }
    if (rbad.length) { failed++; console.log(`FAIL review self-test:\n  - ${rbad.join('\n  - ')}`) }
    else console.log('ok   review self-test: every measure keeps an owner, settings checked fresh each run, intake reports required, no answer dropped')
    if (sbad.length) { failed++; console.log(`FAIL stable-prompt self-test:\n  - ${sbad.join('\n  - ')}`) }
    else console.log('ok   stable-prompt self-test: settings file keeps prompts stable, stop answers keep the cache, saved intake, answered constraints, owned measures')
    // e. frame settle mode: a domain gate blocked only by owner questions continues to mocking when every one is settled
    //    with a quote or taken; a hard card stops it with only that card; a defect the run could fix, or a gate blocked
    //    with no residuals, still stops with NEEDS_OWNER
    {
      const frameRun = ({ finding = true, fixable = false, cards = {} }) => {
        let carded = false
        return run(DBASE, {
          src: dsrc,
          stop: l => { if (l.startsWith('decision-cards:')) { carded = true; return false } return carded && !/^(decision-cards|follow)/.test(l) },
          respond: (label, prompt, opts) => {
            if (/^gate:domain:/.test(label)) return { ...passing(label, prompt, opts), score: finding ? 9 : 5, findings: finding && /:r1$/.test(label) && /domain/.test(label.split(':')[2]) ? [{ id: 'D1', severity: 'high', where: 'domain.md', evidence: 'domain.md:1', problem: 'which mechanic applies', fix: 'ask' }] : [] }
            if (/^fix:domain:/.test(label)) return { ...val(opts.schema), ...(fixable ? {} : { needs_owner: ids(prompt).map(id => ({ id, why: 'owner choice', options: 'A or B' })) }) }
            if (label.startsWith('decision-cards:')) return { ...val(opts.schema), cards: [], resolved: [], taken: [], ...cards, skills_invoked: [] }
          },
        })
      }
      const DK = 'domain-r1-D1'
      const go = await frameRun({ cards: { taken: [{ id: DK, pick: 'A', reversible_by: 'a mock is only a mock' }] } })
      if (go.result && go.result.status === 'NEEDS_OWNER') dbad.push('frame settle: a domain owner question taken as a reversible pick still stopped with NEEDS_OWNER')
      else if (!go.logs.some(m => /mocking continues/.test(m))) dbad.push(`frame settle: the run did not continue to mocking: ${go.error ? go.error.message : go.logs.slice(-2).join(' / ')}`)
      const hard = await frameRun({ cards: { cards: [{ id: 'F-1', question: 'q', what_happens: 'w', pick: 'p', alternative: 'a', source: 's', default: 'd', deadline: 'x', covers: [DK], hard: 'irreversible' }] } })
      if (!hard.result || hard.result.status !== 'NEEDS_OWNER' || (hard.result.decision_cards || []).length !== 1) dbad.push('frame settle: a hard domain card did not stop the run with only that card')
      const none = await frameRun({ finding: false })
      if (!none.result || none.result.status !== 'NEEDS_OWNER') dbad.push('frame settle: a domain gate blocked with no residuals did not stop with NEEDS_OWNER')
      const fix = await frameRun({ fixable: true, cards: { taken: [{ id: DK, pick: 'A', reversible_by: 'x' }] } })
      if (!fix.result || fix.result.status !== 'NEEDS_OWNER') dbad.push('frame settle: an open domain defect was taken as a pick instead of stopping')
    }
    if (dbad.length) { failed++; console.log(`FAIL design self-test:\n  - ${dbad.join('\n  - ')}`) }
    else console.log('ok   design self-test: proof repair, stuck checks go to the owner, frame answers keep the cache, feedback preview lands early, the frame stops only for hard owner calls')
  }
  // 15. Mid-run steering (steer.py), under the same mock runtime and on a real temp run folder:
  //   a. every agent prompt in every template starts with the one steering preamble, naming its own label;
  //   b. a feedback round points the preamble at its own round's notes.json, and the auditor counts steered items in scope;
  //   c. the steer check runs before the package step, fresh on each invocation, without changing any earlier prompt;
  //   d. an open block gets one fix pass, and a block still open after it is a high gap, never a PASS;
  //   e. steer.py --self-test: add, fold once (parallel folds included) with the next id, acknowledge, done, check.
  {
    const tbad = []
    const PRE = 'OWNER STEERING ('
    const gatePass = (label, prompt, opts) => (/^gate:/.test(label) ? { ...val(opts.schema), score: 9, pass: true } : undefined)
    for (const f of files) {
      const src = readFileSync(join(dir, f), 'utf8').replace(/^export const meta =/, 'const meta =')
      const args = { goal: 'selftest steer goal', runDir: '/nonexistent/selftest-steer', quiet: true, variants: 1, repos: [{ key: 'app', path: '/nonexistent/app', base: 'main' }] }
      const r = await run(args, { src, stop: l => l === 'package' })
      if (r.calls.length < 3) tbad.push(`${f}: the mock run stopped after ${r.calls.length} call(s)`)
      const off = r.calls.filter(c => !c.key.startsWith(PRE) || !c.key.includes(`--agent "${c.label}"`))
      if (off.length) tbad.push(`${f}: ${off.length} agent prompt(s) lack the steering preamble for their own label (first: ${off[0].label})`)
    }
    const dsrc = readFileSync(join(dir, 'design-gauntlet.js'), 'utf8').replace(/^export const meta =/, 'const meta =')
    const DB = { goal: 'selftest steer design', runDir: '/nonexistent/selftest-steer', quiet: true, variants: 1 }
    {
      const RD = '/nonexistent/selftest-steer/feedback/round-3'
      const r = await run({ ...DB, feedback: [{ note: 'selftest owner note' }] }, {
        src: dsrc, stop: l => l.startsWith('fix:feedback'),
        respond: (label, prompt, opts) => (label === 'feedback:intake' ? { round_dir: RD, notes: [{ id: 'n1', quote: 'q', restated: 'r', aspects: ['a'], touch: ['t'] }] } : gatePass(label, prompt, opts)),
      })
      const ap = r.calls.find(c => c.label === 'feedback:apply'), au = r.calls.find(c => c.label === 'gate:feedback:feedback-notes:r1')
      if (!ap || !ap.key.includes(`--notes ${RD}/notes.json`)) tbad.push('feedback round: the apply step is not pointed at the round\'s own notes.json')
      if (!au || !/steered notes[^\n]*are in scope/.test(au.key)) tbad.push('feedback auditor: steered touch items are not counted as in scope')
      const odd = await run({ ...DB, feedback: [{ note: 'selftest owner note' }] }, {
        src: dsrc, stop: l => l === 'feedback:apply',
        respond: (label, prompt, opts) => (label === 'feedback:intake' ? { round_dir: '/nonexistent/selftest-steer/feedback/r3', notes: [{ id: 'n1', quote: 'q', restated: 'r', aspects: ['a'], touch: ['t'] }] } : undefined),
      })
      const oddApply = odd.calls.find(c => c.label === 'feedback:apply')
      if (!oddApply || oddApply.key.includes('--notes /nonexistent/selftest-steer/feedback/r3/notes.json')) tbad.push('feedback round: a round folder check never reads became the steer notes path')
    }
    {
      const toEnd = (args, over = {}) => run(args, { src: dsrc, respond: (label, prompt, opts) => (over[label] ? over[label](label, prompt, opts) : gatePass(label, prompt, opts)) })
      const a = await toEnd({ ...DB, invocation: 'selftest-1' }), b = await toEnd({ ...DB, invocation: 'selftest-2' })
      const ia = a.calls.findIndex(c => c.label === 'steer:check'), ib = b.calls.findIndex(c => c.label === 'steer:check')
      const pk = a.calls.findIndex(c => c.label === 'package')
      if (a.error) tbad.push(`steer gate: the run threw: ${a.error.message}`)
      else if (ia < 0 || pk < 0 || ia > pk) tbad.push('steer gate: no steer check before the package step')
      else {
        if (a.calls[ia].key === b.calls[ib].key) tbad.push('steer gate: the steer check does not re-run on a new invocation')
        const k = a.calls.slice(0, ia).findIndex((c, i) => !b.calls[i] || c.key !== b.calls[i].key)
        if (k >= 0 || ia !== ib) tbad.push(`steer gate: a new invocation changed call ${k + 1} before the steer check, so a resume would not replay it`)
        if (a.calls.some(c => c.label === 'steer:fix')) tbad.push('steer gate: a clean check still ran a fix pass')
      }
      const open = { exit_code: 1, missing: [{ block: '2026-12-03T15:35:00-06:00', problems: ['no step recorded applying it'] }] }
      const once = await toEnd(DB, { 'steer:check': () => open })
      if (!once.calls.some(c => c.label === 'steer:fix' && c.key.includes('2026-12-03T15:35:00-06:00'))) tbad.push('steer gate: an open block got no fix pass')
      if (((once.result && once.result.gaps) || []).some(g => g.kind === 'steer')) tbad.push('steer gate: a block the fix pass applied is still a gap')
      const stuck = await toEnd(DB, { 'steer:check': () => open, 'steer:check:again': () => open })
      if (!((stuck.result && stuck.result.gaps) || []).some(g => g.kind === 'steer' && g.severity === 'high')) tbad.push('steer gate: a block still open after the fix pass is not a high gap')
      if (stuck.result && ['PASS', 'PASS_WITH_RESIDUALS'].includes(stuck.result.status)) tbad.push(`steer gate: delivered ${stuck.result.status} with a steer block open`)
      const fixes = stuck.calls.filter(c => c.label === 'steer:fix').length, gates = stuck.calls.filter(c => c.label === 'steer:check').length
      if (!gates || fixes !== gates) tbad.push(`steer gate: ${fixes} fix pass(es) over ${gates} gate run(s); want exactly one per gate run`)
      const blank = await toEnd(DB, { 'steer:check': () => null, 'steer:check:again': () => null })
      if (!blank.calls.some(c => c.label === 'steer:fix') || !((blank.result && blank.result.gaps) || []).some(g => g.kind === 'steer' && g.severity === 'high')) tbad.push('steer gate: a steer check that returned nothing passed as clean')
      const quiet = await toEnd(DB, { 'steer:check': () => ({ exit_code: 0, missing: [{ block: null, problems: ['unreadable steer or ack text'] }] }) })
      if (!quiet.calls.some(c => c.label === 'steer:fix')) tbad.push('steer gate: exit 0 with a missing entry passed as clean')
    }
    try { execFileSync('python3', [join(here, 'steer.py'), '--self-test'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }) }
    catch (e) { tbad.push(`steer.py --self-test: ${String(e.stdout || e.message).trim().split('\n').filter(l => /^FAIL|self-test/.test(l)).join('; ')}`) }
    if (tbad.length) { failed++; console.log(`FAIL steering self-test:\n  - ${tbad.join('\n  - ')}`) }
    else console.log('ok   steering self-test: every prompt reads steer.md first, feedback rounds file steers in their own notes, the steer gate runs fresh before packaging and never delivers an open block, steer.py files each block once')
  }
}
rmSync(tmp, { recursive: true, force: true })
process.exit(failed ? 1 : 0)
