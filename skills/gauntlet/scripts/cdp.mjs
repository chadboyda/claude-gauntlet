// Minimal Chrome DevTools Protocol driver for the gauntlet render tools (Node 22+, no npm packages).
// Finds Chrome via CHROME_PATH or the usual install paths, launches it headless with a throwaway profile,
// and exposes page(): setViewport, goto, eval, screenshot, setCookies, close.
import { spawn } from 'node:child_process'
import { mkdtempSync, rmSync, existsSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const CANDIDATES = [
  process.env.CHROME_PATH,
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary',
  '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium', '/usr/bin/chromium-browser',
].filter(Boolean)

// Injected before any page script runs: cumulative layout shift and long-task tally.
const PRELUDE = `(() => {
  window.__gauntlet = { cls: 0, shifts: [] };
  try {
    new PerformanceObserver(list => {
      for (const e of list.getEntries()) {
        if (e.hadRecentInput) continue;
        window.__gauntlet.cls += e.value;
        window.__gauntlet.shifts.push({ value: e.value, t: Math.round(e.startTime),
          nodes: (e.sources || []).map(s => s.node && s.node.nodeName ? s.node.nodeName + (s.node.className && typeof s.node.className === 'string' ? '.' + s.node.className.split(' ')[0] : '') : '?') });
      }
    }).observe({ type: 'layout-shift', buffered: true });
  } catch (e) {}
})();`

export function findChrome() {
  return CANDIDATES.find(p => existsSync(p)) || null
}

export async function launch() {
  const bin = findChrome()
  if (!bin) throw new Error('gauntlet: no Chrome or Chromium found; set CHROME_PATH')
  const dir = mkdtempSync(join(tmpdir(), 'gauntlet-cdp-'))
  const proc = spawn(bin, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run',
    '--no-default-browser-check', '--hide-scrollbars', '--disable-gpu', '--force-color-profile=srgb',
    // never touch the OS keychain or password store: a headless capture must not raise a Keychain prompt on the owner's screen
    '--use-mock-keychain', '--password-store=basic', 'about:blank'],
  { stdio: ['ignore', 'ignore', 'pipe'] })
  const wsUrl = await new Promise((res, rej) => {
    let buf = ''
    const t = setTimeout(() => rej(new Error('gauntlet: Chrome did not start within 20s')), 20000)
    proc.stderr.on('data', d => {
      buf += d
      const m = buf.match(/DevTools listening on (ws:\/\/\S+)/)
      if (m) { clearTimeout(t); res(m[1]) }
    })
    proc.on('exit', c => { clearTimeout(t); rej(new Error(`gauntlet: Chrome exited (${c}): ${buf.slice(-400)}`)) })
  })
  const ws = new WebSocket(wsUrl)
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('gauntlet: CDP socket failed')) })
  let seq = 0
  const pending = new Map()
  const listeners = new Set()
  ws.onmessage = ev => {
    const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : ev.data.toString())
    if (msg.id && pending.has(msg.id)) {
      const { res, rej } = pending.get(msg.id)
      pending.delete(msg.id)
      if (msg.error) rej(new Error(`${msg.error.message}${msg.error.data ? `: ${msg.error.data}` : ''}`))
      else res(msg.result)
    } else listeners.forEach(fn => fn(msg))
  }
  const send = (method, params = {}, sessionId) => new Promise((res, rej) => {
    const id = ++seq
    pending.set(id, { res, rej })
    ws.send(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }))
  })

  async function page() {
    const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
    const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true })
    const s = (m, p) => send(m, p, sessionId)
    const waitFor = (name, ms) => new Promise(res => {
      const fn = msg => { if (msg.sessionId === sessionId && msg.method === name) { clearTimeout(t); listeners.delete(fn); res(msg.params) } }
      const t = setTimeout(() => { listeners.delete(fn); res(null) }, ms)
      listeners.add(fn)
    })
    await s('Page.enable')
    await s('Runtime.enable')
    await s('Network.enable')
    await s('Page.addScriptToEvaluateOnNewDocument', { source: PRELUDE })
    const api = {
      async setViewport(width, height, theme) {
        await s('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 600 })
        await s('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: theme === 'dark' ? 'dark' : 'light' }, { name: 'prefers-reduced-motion', value: 'reduce' }] })
      },
      async setCookies(file) {
        if (!file) return
        const cookies = JSON.parse(readFileSync(file, 'utf8'))
        await s('Network.setCookies', { cookies: Array.isArray(cookies) ? cookies : cookies.cookies || [] })
      },
      async goto(url, settleMs = 1200) {
        const loaded = waitFor('Page.loadEventFired', 45000)
        const r = await s('Page.navigate', { url })
        if (r.errorText) throw new Error(`gauntlet: navigation to ${url} failed: ${r.errorText}`)
        await loaded
        await api.eval(`document.fonts ? document.fonts.ready.then(() => true) : true`)
        await api.eval(`new Promise(r => setTimeout(r, ${Number(settleMs) || 0}))`)
      },
      async eval(expression) {
        const r = await s('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
        if (r.exceptionDetails) throw new Error(`gauntlet: page script failed: ${r.exceptionDetails.text} ${(r.exceptionDetails.exception && r.exceptionDetails.exception.description) || ''}`)
        return r.result.value
      },
      async size() {
        const m = await s('Page.getLayoutMetrics')
        const c = m.cssContentSize || m.contentSize
        return { width: Math.ceil(c.width), height: Math.ceil(c.height) }
      },
      // full: whole page (clamped to maxHeight); clip: {x, y, width, height}
      async screenshot({ full = true, clip = null, maxHeight = 16000 } = {}) {
        let area = clip
        if (!area && full) {
          const { width, height } = await api.size()
          area = { x: 0, y: 0, width, height: Math.min(height, maxHeight) }
        }
        const r = await s('Page.captureScreenshot', { format: 'png', ...(area ? { clip: { ...area, scale: 1 }, captureBeyondViewport: true } : {}) })
        return Buffer.from(r.data, 'base64')
      },
      close: () => send('Target.closeTarget', { targetId }).catch(() => {}),
    }
    return api
  }

  async function close() {
    try { await send('Browser.close') } catch (e) { /* already gone */ }
    try { ws.close() } catch (e) { /* ignore */ }
    try { proc.kill() } catch (e) { /* ignore */ }
    try { rmSync(dir, { recursive: true, force: true }) } catch (e) { /* ignore */ }
  }
  return { page, close }
}

// Tiny argv parser: --key value, --flag, repeated keys collect into arrays; bare words go to _.
export function parseArgs(argv) {
  const out = { _: [] }
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i]
    if (!a.startsWith('--')) { out._.push(a); continue }
    const key = a.slice(2)
    const next = argv[i + 1]
    const val = (next === undefined || next.startsWith('--')) ? true : (i++, next)
    if (out[key] === undefined) out[key] = val
    else out[key] = [].concat(out[key], val)
  }
  return out
}

export const list = v => v === undefined || v === true ? [] : [].concat(v).flatMap(x => String(x).split(',')).map(x => x.trim()).filter(Boolean)

export function slug(url) {
  return String(url).replace(/^[a-z]+:\/\//i, '').replace(/[?#].*$/, '').replace(/[^A-Za-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'page'
}

export function pngSize(buf) {
  // PNG IHDR: width at byte 16, height at byte 20
  if (buf.length < 24 || buf.readUInt32BE(12) !== 0x49484452) return null
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) }
}

export function toUrl(target) {
  if (/^[a-z]+:\/\//i.test(target)) return target
  return 'file://' + (target.startsWith('/') ? target : join(process.cwd(), target))
}
