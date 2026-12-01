#!/usr/bin/env node
// Burn numbered callouts into a screenshot, or build a labeled side-by-side (G11, G3, G4). Node 22+, Chrome.
//
// Callouts:     node annotate.mjs --image in.png --callouts callouts.json --out out.png [--allow-process-words]
//   callouts.json: [{ "x": 120, "y": 340, "w": 300, "h": 80, "text": "Your savings show next to the price" }, ...]
//   (x, y, w, h in image pixels; w and h optional; numbers follow array order, which should be flow order)
// Side by side: node annotate.mjs --sbs before.png after.png [more.png] --labels "Today|New" --out out.png [--max-width 2880]
//
// Callout text must describe only what the viewer sees and what happens next: text that names versions, tickets,
// commits, branches, rounds, agents or fixers fails (exit 1) unless --allow-process-words is passed.
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { launch, parseArgs, pngSize } from './cdp.mjs'

const a = parseArgs(process.argv.slice(2))
const PROCESS = /\b(v\d+(\.\d+)?|version \d+|PR ?#?\d+|#\d{2,}|DEV-\d+|ticket|commit|branch|round \d+|agent|fixer|TODO|FIXME|lint|gate|workflow|was:|now:)\b/i
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))
const fileUrl = p => 'file://' + resolve(p)

async function render(html, width) {
  const dir = mkdtempSync(join(tmpdir(), 'gauntlet-annotate-'))
  const f = join(dir, 'page.html')
  writeFileSync(f, html)
  const browser = await launch()
  try {
    const page = await browser.page()
    await page.setViewport(Math.ceil(width), 800, 'light')
    await page.goto('file://' + f, 300)
    await page.eval(`Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r })))`)
    const png = await page.screenshot({ full: true, maxHeight: 30000 })
    await page.close()
    return png
  } finally {
    await browser.close()
    rmSync(dir, { recursive: true, force: true })
  }
}

if (a.sbs) {
  const imgs = [].concat(a.sbs, a._).filter(x => typeof x === 'string')
  if (imgs.length < 2 || !a.out) { console.log('usage: node annotate.mjs --sbs a.png b.png [c.png] --labels "Today|New" --out out.png'); process.exit(2) }
  const labels = String(a.labels || 'Today|New').split('|')
  const sizes = imgs.map(p => pngSize(readFileSync(p)) || { width: 1440, height: 900 })
  const maxW = Number(a['max-width']) || 2880
  const gap = 24
  const scale = Math.min(1, (maxW - gap * (imgs.length + 1)) / sizes.reduce((s, z) => s + z.width, 0))
  const cols = imgs.map((p, i) => `<figure><figcaption>${esc(labels[i] || `Option ${i + 1}`)}</figcaption><img src="${fileUrl(p)}" style="width:${Math.round(sizes[i].width * scale)}px"></figure>`).join('')
  const width = sizes.reduce((s, z) => s + Math.round(z.width * scale), 0) + gap * (imgs.length + 1)
  const html = `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#f4f5f7;font:600 22px/1.3 -apple-system,system-ui,sans-serif;color:#111}
  main{display:flex;gap:${gap}px;padding:${gap}px;align-items:flex-start;width:max-content}figure{margin:0}figcaption{margin:0 0 10px}img{display:block;border:1px solid #d0d4da;border-radius:6px}</style><main>${cols}</main>`
  writeFileSync(String(a.out), await render(html, width))
  console.log(`ok   ${a.out}  (${imgs.length} images, scale ${scale.toFixed(2)})`)
  process.exit(0)
}

if (!a.image || !a.callouts || !a.out) {
  console.log('usage: node annotate.mjs --image in.png --callouts callouts.json --out out.png | --sbs a.png b.png --labels "Today|New" --out out.png')
  process.exit(2)
}
const callouts = JSON.parse(readFileSync(String(a.callouts), 'utf8'))
const bad = callouts.filter(c => PROCESS.test(c.text || ''))
if (bad.length && !a['allow-process-words']) {
  bad.forEach(c => console.log(`FAIL callout "${c.text}" names process, versions or tickets; say what the viewer sees and what happens next`))
  process.exit(1)
}
const size = pngSize(readFileSync(String(a.image)))
if (!size) { console.log(`FAIL ${a.image} is not a PNG`); process.exit(2) }
const marks = callouts.map((c, i) => {
  const n = c.n || i + 1
  const box = (c.w && c.h) ? `<div class="box" style="left:${c.x}px;top:${c.y}px;width:${c.w}px;height:${c.h}px"></div>` : ''
  const bx = c.w ? c.x + c.w - 18 : c.x - 18, by = c.y - 18
  return `${box}<div class="dot" style="left:${Math.max(0, bx)}px;top:${Math.max(0, by)}px">${n}</div>`
}).join('')
const legend = callouts.map((c, i) => `<li><b>${c.n || i + 1}</b><span>${esc(c.text)}</span></li>`).join('')
const html = `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff;font:500 ${size.width >= 1000 ? 22 : 17}px/1.35 -apple-system,system-ui,sans-serif;color:#111}
.wrap{position:relative;width:${size.width}px}.wrap img{display:block;width:${size.width}px}
.box{position:absolute;border:3px solid #e5484d;border-radius:8px;box-shadow:0 0 0 2px #fff}
.dot{position:absolute;width:36px;height:36px;border-radius:50%;background:#e5484d;color:#fff;font-weight:700;display:flex;align-items:center;justify-content:center;box-shadow:0 0 0 3px #fff,0 2px 6px rgba(0,0,0,.3)}
ol{list-style:none;margin:0;padding:20px 24px;width:${size.width - 48}px;border-top:1px solid #e3e5e8}li{display:flex;gap:12px;align-items:flex-start;margin:0 0 10px}
li b{flex:none;width:30px;height:30px;border-radius:50%;background:#e5484d;color:#fff;display:flex;align-items:center;justify-content:center;font-size:.8em}</style>
<div class="wrap"><img src="${fileUrl(String(a.image))}">${marks}</div><ol>${legend}</ol>`
writeFileSync(String(a.out), await render(html, size.width))
console.log(`ok   ${a.out}  (${callouts.length} callouts burned in)`)
