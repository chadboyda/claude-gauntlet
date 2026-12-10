#!/usr/bin/env node
// Run a gauntlet template without the Workflow tool: each agent() is a headless `claude -p` call. It keeps the
// Workflow runtime's rules (null on a failed agent, a cap on agents at once, no Date/Math.random, resume reuses the
// longest unchanged prefix of calls), so check-workflows.mjs uses the same runner with a mock agent.
// Usage: node run-local.mjs <template.js> --args args.json [--journal run.jsonl] [--out result.json] [--model M] [--cwd DIR] [--conc 4]
import { readFileSync, appendFileSync, existsSync, writeFileSync } from 'node:fs'
import { spawn } from 'node:child_process'
import { createHash } from 'node:crypto'
import { fileURLToPath } from 'node:url'

const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const noClock = () => { throw new Error('Date.now(), new Date() and Math.random() break resume: pass times in args') }
const SafeDate = new Proxy(Date, { construct: (T, a) => (a.length ? new T(...a) : noClock()), get: (T, k) => (k === 'now' ? noClock : T[k]) })
const SafeMath = new Proxy(Math, { get: (T, k) => (k === 'random' ? noClock : T[k]) })
export const hash = (prompt, opts) => createHash('sha256').update(JSON.stringify([prompt, opts && opts.schema, opts && opts.label])).digest('hex').slice(0, 16)

export async function runTemplate(src, { args, agent, conc = 4, journal = [], onCall = () => {}, onLog = () => {} }) {
  const fn = new AsyncFunction('agent', 'parallel', 'pipeline', 'phase', 'log', 'args', 'budget', 'workflow', 'Date', 'Math', src.replace(/^export const meta\s*=/m, 'const meta ='))
  const calls = []
  let active = 0, broken = false, cur = null
  const waiting = []
  const slot = async f => {
    while (active >= conc) await new Promise(r => waiting.push(r))
    active++
    try { return await f() } finally { active--; const next = waiting.shift(); if (next) next() }
  }
  const ag = (prompt, opts = {}) => {
    const i = calls.length, h = hash(prompt, opts), j = journal[i]
    const call = { i, label: opts.label, phase: opts.phase || cur, effort: opts.effort, model: opts.model, prompt, h, cached: false }
    calls.push(call)
    if (!broken && j && j.h === h && j.result != null) { call.cached = true; call.result = j.result; onCall(call); return Promise.resolve(j.result) }
    broken = true
    return slot(async () => {
      try { const out = await agent(prompt, opts, i); call.result = out && out.result !== undefined && out.usage ? out.result : out; call.usage = out && out.usage } catch (e) { onLog(`${opts.label}: ${e}`); call.result = null }
      onCall(call)
      return call.result
    })
  }
  const parallel = thunks => Promise.all(thunks.map(t => Promise.resolve().then(t).catch(e => { onLog(`thunk threw: ${e}`); return null })))
  const pipeline = (items, ...stages) => parallel(items.map((it, i) => async () => { let v = it; for (const s of stages) v = await s(v, it, i); return v }))
  const budget = { total: null, spent: () => 0, remaining: () => Infinity }
  const result = await fn(ag, parallel, pipeline, t => { cur = t }, onLog, args, budget, () => { throw new Error('nested workflow() is not supported here') }, SafeDate, SafeMath)
  return { result, calls }
}

function claude(prompt, opts, { model, cwd, log, runDir }) {
  const a = ['-p', '--output-format', 'json', '--permission-mode', 'auto', '--append-system-prompt', 'You are one step of a workflow. Your final message is the return value: return data, not a letter.']
  if (opts.schema) a.push('--json-schema', JSON.stringify(opts.schema))
  if (opts.effort) a.push('--effort', opts.effort)
  if (opts.model || model) a.push('--model', opts.model || model)
  return new Promise(res => {
    // The env marker tells session hooks (gauntlet's Stop and brief checks, guardrails' wait rules) that this is a
    // workflow step, not the owner's session: a step must never be told to ship another run or to wait in the background.
    const env = { ...process.env, CLAUDE_WORKFLOW_STEP: '1', ...(runDir ? { GAUNTLET_RUN_DIR: runDir } : {}) }
    const p = spawn('claude', a, { cwd, env, stdio: ['pipe', 'pipe', 'ignore'] })
    let out = ''
    p.stdout.on('data', d => { out += d })
    p.on('error', e => { log(`${opts.label}: cannot start claude: ${e.message}`); res(null) })
    p.stdin.on('error', () => {})
    p.on('close', code => {
      try {
        const d = JSON.parse(out), u = d.usage || {}
        const tokens = (u.input_tokens || 0) + (u.output_tokens || 0) + (u.cache_creation_input_tokens || 0) + (u.cache_read_input_tokens || 0)
        const result = d.is_error ? null : opts.schema ? (d.structured_output ?? null) : d.result
        if (result == null) log(`${opts.label}: null (exit ${code}, ${d.subtype}, is_error ${d.is_error})`)
        res(result == null ? null : { result, usage: { tokens, usd: d.total_cost_usd || 0, ms: d.duration_ms || 0 } })
      } catch { log(`${opts.label}: unreadable output (exit ${code}): ${out.slice(0, 200)}`); res(null) }
    })
    p.stdin.end(prompt)
  })
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const argv = process.argv.slice(2), opt = k => { const i = argv.indexOf(k); return i >= 0 ? argv[i + 1] : undefined }
  if (!argv[0] || argv[0] === '--help' || argv[0] === '-h') { console.log(readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').slice(1, 5).join('\n')); process.exit(0) }
  const jpath = opt('--journal'), journal = []
  if (jpath && existsSync(jpath)) readFileSync(jpath, 'utf8').split('\n').filter(Boolean).map(l => JSON.parse(l)).forEach(r => { journal[r.i] = r })
  const done = journal.filter(Boolean)   // written after every call, so a crash keeps every finished step
  const fresh = []
  const t0 = performance.now()
  const args = JSON.parse(readFileSync(opt('--args'), 'utf8'))
  const { result, calls } = await runTemplate(readFileSync(argv[0], 'utf8'), {
    args, conc: Number(opt('--conc')) || 4, journal,
    agent: (p, o) => claude(p, o, { model: opt('--model'), cwd: opt('--cwd') || process.cwd(), runDir: typeof args.run === 'string' ? args.run : undefined, log: m => console.error(`[log] ${m}`) }),
    onLog: m => console.error(`[log] ${m}`),
    onCall: c => {
      if (jpath && !c.cached && c.result != null) { done.push({ i: c.i, label: c.label, h: c.h, result: c.result, usage: c.usage }); writeFileSync(jpath, done.map(r => JSON.stringify(r)).join('\n') + '\n') }
      console.error(`[agent] ${c.label}${c.cached ? ' (cached)' : ''} ${c.result == null ? 'NULL' : 'ok'} ${c.usage ? `${(c.usage.tokens / 1e3).toFixed(0)}k tok $${c.usage.usd.toFixed(2)}` : ''}`); fresh.push(c) },
  })
  if (jpath) writeFileSync(jpath, calls.filter(c => c.result != null).map(c => JSON.stringify({ i: c.i, label: c.label, h: c.h, result: c.result, usage: c.usage })).join('\n') + '\n')
  const live = calls.filter(c => !c.cached), sum = k => live.reduce((s, c) => s + ((c.usage && c.usage[k]) || 0), 0)
  const metrics = { agents: calls.length, live: live.length, cached: calls.length - live.length, tokens: sum('tokens'), usd: Number(sum('usd').toFixed(2)), wall_min: Number(((performance.now() - t0) / 60000).toFixed(1)) }
  if (opt('--out')) writeFileSync(opt('--out'), JSON.stringify({ ...result, metrics }, null, 1))
  console.log(JSON.stringify(metrics))
  if (opt('--out')) appendFileSync(opt('--out') + '.log', JSON.stringify(calls.map(c => ({ label: c.label, cached: c.cached, ok: c.result != null, usage: c.usage }))) + '\n')
}
