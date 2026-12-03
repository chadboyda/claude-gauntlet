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
//  8. Every script in this dir answers --help (and each text-audit.py subcommand answers `<sub> --help`)
//     without a traceback or a Node stack (the 2026-12-02 smoke run found `text-audit.py lint --help` crashing).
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
if (files.includes('build-gauntlet.js')) {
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
  async function run(args, { stop = () => false, respond = () => undefined } = {}) {
    const calls = [], logs = []
    let halted = false
    const agent = async (prompt, opts = {}) => {
      const label = opts.label || ''
      if (halted || stop(label)) { halted = true; throw new Error('selftest: stop') }
      calls.push({ label, key: `${prompt}\n${JSON.stringify(opts)}` })
      const r = respond(label, prompt, opts)
      return r !== undefined ? r : (opts.schema ? val(opts.schema) : 'ok')
    }
    const parallel = async thunks => Promise.all(thunks.map(t => Promise.resolve().then(t).catch(() => null)))
    const pipeline = async (items, ...stages) => Promise.all(items.map(async (x, i) => { let v = x; for (const s of stages) { try { v = await s(v, x, i) } catch { return null } } return v }))
    const budget = { total: null, spent: () => 0, remaining: () => Infinity }
    const fn = new Function('args', 'agent', 'parallel', 'pipeline', 'phase', 'log', 'budget', 'workflow', `return (async () => {\n${body}\n})()`)
    let result = null, error = null
    try { result = await fn(args, agent, parallel, pipeline, () => {}, m => logs.push(m), budget, async () => null) } catch (e) { error = e }
    return { calls, logs, result, error, halted }
  }
  const BASE = { goal: 'selftest goal', runDir: '/nonexistent/selftest-run', repos: [{ key: 'app', path: '/nonexistent/app', base: 'main' }], quiet: true }
  const answer = stage => ({ card: 'CARD-1', answer: 'selftest answer text', at: '2026-01-01T00:00:00+00:00', ...(stage ? { stage } : {}) })
  const isGate = name => l => l === `load:gate:${name}:r1` || l.startsWith(`gate:${name}:`)

  // a. resume keeps the cache before the answer's stage
  for (const [stage, stopAt] of [['spec', isGate('code')], ['stop', isGate('code')]]) {
    const plain = await run(BASE, { stop: stopAt })
    const withAns = await run({ ...BASE, answers: [answer(stage)] }, { stop: stopAt })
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

  // b. fixable spec findings: a new medium finding every round, the fixer fixes each, nothing needs the owner
  {
    const r = await run(BASE, {
      stop: l => l.startsWith('build:') || l === 'load:build',
      respond: (label, prompt, opts) => {
        const m = /^gate:spec:security:r(\d)/.exec(label)
        if (m) return { ...val(opts.schema), findings: [{ id: `S${m[1]}`, severity: 'medium', where: 'spec.md', evidence: 'spec.md:1', problem: 'a spec defect the run can fix', fix: 'fix the text' }] }
        if (/^fix:spec:/.test(label)) return { ...val(opts.schema), fixed: ids(prompt).map(id => ({ id, how: 'fixed', proof: 'spec.md:1' })) }
      },
    })
    const rounds = new Set(r.calls.map(c => (/^gate:spec:security:r(\d)$/.exec(c.label) || [])[1]).filter(Boolean)).size
    if (r.result && r.result.status === 'BLOCKED') bad.push(`spec loop: fixable findings ended the run BLOCKED at ${r.result.stage}`)
    if (rounds < 3) bad.push(`spec loop: only ${rounds} gate round(s) ran on fixable findings (want 3 or more)`)
    if (!r.halted) bad.push('spec loop: the run never reached the build after fixable spec findings')
    if (!r.logs.some(m => /carried into the build as spec checks/.test(m))) bad.push('spec loop: open fixable findings were not carried into the build as spec checks')
  }

  // c. a finding that needs the owner: BLOCKED at spec with a card stamped stage spec, even from an empty card writer
  {
    const r = await run(BASE, {
      stop: l => l.startsWith('build:') || l === 'load:build',
      respond: (label, prompt, opts) => {
        if (label === 'gate:spec:money-abuse:r1') return { ...val(opts.schema), findings: [{ id: 'M1', severity: 'high', where: 'spec.md', evidence: 'spec.md:2', problem: 'a pricing choice only the owner can make', fix: 'ask the owner' }] }
        if (/^fix:spec:/.test(label)) return { ...val(opts.schema), needs_owner: ids(prompt).map(id => ({ id, why: 'a pricing choice', options: 'A keep price; B raise price' })) }
        if (label.startsWith('decision-cards:')) return { ...val(opts.schema), cards: [], resolved: [], skills_invoked: [] }
      },
    })
    const res = r.result || {}
    if (res.status !== 'BLOCKED' || res.stage !== 'spec') bad.push(`owner finding: expected BLOCKED at spec, got ${res.status || (r.error ? `an error: ${r.error.message}` : 'no result')}`)
    else if (!(res.decision_cards || []).length) bad.push('owner finding: BLOCKED at spec with zero decision cards')
    else if (!res.decision_cards.every(c => c.stage === 'spec')) bad.push('owner finding: a decision card is not stamped stage "spec"')
  }
  if (bad.length) { failed++; console.log(`FAIL build self-test:\n  - ${bad.join('\n  - ')}`) }
  else console.log('ok   build self-test: answers keep the resume cache before their stage; fixable spec findings never block; owner findings always get a card')
}
rmSync(tmp, { recursive: true, force: true })
process.exit(failed ? 1 : 0)
