#!/usr/bin/env node
// G14 share compliance and publish read-back checks. Node 22+, Chrome (diff only).
//
// Compliance (static, no browser):
//   node publish-check.mjs compliance page.html [--fonts fonts.googleapis.com,fonts.gstatic.com] [--out report.json]
//   Every image the page uses (<img src>, srcset, <source>, CSS url(), <image href>, favicons) must be PNG, WebP or GIF
//   (file extension or data: type); inline <svg> markup is fine. Fonts (stylesheet links, @import, @font-face src)
//   may come only from the allowed hosts or data: URIs. Exit 1 on any violation.
//
// Visual diff (rendered in Chrome):
//   node publish-check.mjs diff --before A --after B [--widths 1440,390] [--threshold 0.02] [--tile 24] [--out report.json]
//   A and B are images (.png .webp .gif .jpg .jpeg .svg) or pages (.html, or an http(s) URL you can load without auth).
//   Use it after any format conversion (original vs converted) and after publishing (local page vs the read-back copy).
//   Reports per width: diff_ratio (share of pixels that changed), blanked_tiles (tiles with content before and flat
//   after: lost rings, icons, charts), and for pages the loaded, broken and SVG element counts on both sides.
//   Exit 1 when any tile is blanked, the after side has more broken or fewer loaded images or fewer SVGs, the
//   heights differ by more than 2%, or diff_ratio is over the threshold. Writes a marked-up PNG next to --out.
import { readFileSync, writeFileSync, mkdtempSync, rmSync, existsSync, mkdirSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, resolve, dirname, extname } from 'node:path'
import { launch, parseArgs, list, pngSize } from './cdp.mjs'

const a = parseArgs(process.argv.slice(2))
const cmd = a._[0]
const IMG_OK = /\.(png|webp|gif)(\?|#|$)/i
const DATA_OK = /^data:image\/(png|webp|gif)[;,]/i
const IMG_EXT = /\.(png|webp|gif|jpe?g|svg|avif|bmp|tiff?)$/i

function writeOut(report) {
  if (a.out && a.out !== true) {
    mkdirSync(dirname(resolve(String(a.out))), { recursive: true })
    writeFileSync(String(a.out), JSON.stringify(report, null, 2))
  }
  console.log(JSON.stringify(report, null, 2))
}

if (cmd === 'compliance') {
  const file = a._[1]
  if (!file || !existsSync(file)) { console.log('usage: node publish-check.mjs compliance page.html [--fonts hosts] [--out report.json]'); process.exit(2) }
  const html = readFileSync(file, 'utf8')
  const hosts = list(a.fonts).length ? list(a.fonts) : ['fonts.googleapis.com', 'fonts.gstatic.com']
  const problems = []
  const imgs = new Set()
  for (const m of html.matchAll(/<img\b[^>]*?\bsrc\s*=\s*["']([^"']+)["']/gi)) imgs.add(m[1])
  for (const m of html.matchAll(/\bsrcset\s*=\s*["']([^"']+)["']/gi)) m[1].split(',').map(x => x.trim().split(/\s+/)[0]).filter(Boolean).forEach(x => imgs.add(x))
  for (const m of html.matchAll(/<image\b[^>]*?\b(?:xlink:)?href\s*=\s*["']([^"']+)["']/gi)) imgs.add(m[1])
  for (const m of html.matchAll(/<link\b[^>]*?rel\s*=\s*["'][^"']*icon[^"']*["'][^>]*>/gi)) { const h = m[0].match(/href\s*=\s*["']([^"']+)["']/i); if (h) imgs.add(h[1]) }
  // CSS url() outside @font-face blocks is an image
  const fontFaces = [...html.matchAll(/@font-face\s*{[^}]*}/gi)].map(m => m[0])
  const cssNoFonts = html.replace(/@font-face\s*{[^}]*}/gi, '')
  for (const m of cssNoFonts.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/gi)) if (!/^#/.test(m[1])) imgs.add(m[1])
  for (const src of imgs) {
    if (DATA_OK.test(src) || IMG_OK.test(src)) continue
    if (/^data:/i.test(src)) problems.push({ kind: 'image', src: src.slice(0, 40), problem: 'data URI is not PNG, WebP or GIF' })
    else problems.push({ kind: 'image', src, problem: 'image is not PNG, WebP or GIF (convert it, then run the diff check on the conversion)' })
  }
  const hostOk = u => { try { return hosts.includes(new URL(u).hostname) } catch { return false } }
  for (const m of html.matchAll(/<link\b[^>]*>/gi)) {
    const tag = m[0]
    const href = (tag.match(/href\s*=\s*["']([^"']+)["']/i) || [])[1]
    if (!href) continue
    const isFont = /rel\s*=\s*["'][^"']*(stylesheet|preload)[^"']*["']/i.test(tag) && (/fonts?/i.test(href) || /as\s*=\s*["']font["']/i.test(tag) || /\.(woff2?|ttf|otf)(\?|$)/i.test(href))
    if (isFont && /^https?:/i.test(href) && !hostOk(href)) problems.push({ kind: 'font', src: href, problem: `font loaded from a host that is not allowed (${hosts.join(', ')})` })
  }
  for (const m of html.matchAll(/@import\s+(?:url\()?["']?([^"');]+)/gi)) if (/^https?:/i.test(m[1]) && !hostOk(m[1])) problems.push({ kind: 'font', src: m[1], problem: 'stylesheet import from a host that is not allowed' })
  for (const ff of fontFaces) for (const m of ff.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/gi)) {
    const u = m[1]
    if (/^data:/i.test(u) || hostOk(u)) continue
    problems.push({ kind: 'font', src: u.slice(0, 80), problem: `@font-face source is not a data URI or an allowed host (${hosts.join(', ')})` })
  }
  const report = { ok: !problems.length, file: resolve(file), images_checked: imgs.size, font_hosts: hosts, problems }
  writeOut(report)
  process.exit(report.ok ? 0 : 1)
}

if (cmd !== 'diff' || !a.before || !a.after) {
  console.log('usage: node publish-check.mjs compliance page.html [--out r.json] | diff --before A --after B [--widths 1440,390] [--threshold 0.02] [--out r.json]')
  process.exit(2)
}

const THRESH = Number(a.threshold) > 0 ? Number(a.threshold) : 0.02
const TILE = Number(a.tile) > 0 ? Number(a.tile) : 24
const widths = list(a.widths).map(Number).filter(Boolean)
const isPage = p => /^https?:\/\//i.test(p) || /\.html?$/i.test(p)
const urlOf = p => /^https?:\/\//i.test(p) ? p : 'file://' + resolve(p)
const tmp = mkdtempSync(join(tmpdir(), 'gauntlet-publish-'))
const browser = await launch()

async function capturePage(src, width) {
  const page = await browser.page()
  try {
    await page.setViewport(width, 900, 'light')
    await page.goto(urlOf(src), 1500)
    await page.eval(`Promise.all([...document.images].map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 8000) })))`)
    const stats = await page.eval(`(() => { const im = [...document.images].filter(i => i.getAttribute('src') || i.currentSrc);
      return { images: im.length, loaded: im.filter(i => i.complete && i.naturalWidth > 0).length, broken: im.filter(i => i.complete && i.naturalWidth === 0).length,
        svgs: document.querySelectorAll('svg').length, words: (document.body ? document.body.innerText : '').split(/\\s+/).filter(Boolean).length } })()`)
    const png = await page.screenshot({ full: true, maxHeight: 16000 })
    return { png, stats }
  } finally { await page.close() }
}

async function captureImage(src) {
  const f = join(tmp, `img-${Math.abs([...resolve(src)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7))}.html`)
  writeFileSync(f, `<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff}img{display:block}</style><img id="i" src="${'file://' + resolve(src)}">`)
  const page = await browser.page()
  try {
    await page.setViewport(800, 600, 'light')
    await page.goto('file://' + f, 300)
    const dim = await page.eval(`new Promise(r => { const i = document.getElementById('i'); const d = () => r({ w: i.naturalWidth, h: i.naturalHeight }); i.complete ? d() : (i.onload = d, i.onerror = d) })`)
    if (!dim.w || !dim.h) return { png: null, stats: { images: 1, loaded: 0, broken: 1, svgs: 0 } }
    await page.setViewport(Math.min(dim.w, 4000), Math.min(dim.h, 4000), 'light')
    const png = await page.screenshot({ full: false, clip: { x: 0, y: 0, width: Math.min(dim.w, 4000), height: Math.min(dim.h, 16000) } })
    return { png, stats: { images: 1, loaded: 1, broken: 0, svgs: 0 } }
  } finally { await page.close() }
}

async function compare(pa, pb) {
  const page = await browser.page()
  try {
    await page.setViewport(800, 600, 'light')
    await page.goto('about:blank', 0)
    await page.eval(`window.__A = ${JSON.stringify('data:image/png;base64,' + pa.toString('base64'))}; window.__B = ${JSON.stringify('data:image/png;base64,' + pb.toString('base64'))}; true`)
    return await page.eval(`(async () => {
      const load = s => new Promise((r, j) => { const i = new Image(); i.onload = () => r(i); i.onerror = j; i.src = s })
      const [A, B] = await Promise.all([load(window.__A), load(window.__B)])
      const w = A.naturalWidth, hA = A.naturalHeight, hB = Math.round(B.naturalHeight * (w / B.naturalWidth))
      const h = Math.min(hA, hB)
      const ca = document.createElement('canvas'), cb = document.createElement('canvas'), cm = document.createElement('canvas')
      ;[ca, cb, cm].forEach(c => { c.width = w; c.height = h })
      const xa = ca.getContext('2d'), xb = cb.getContext('2d'), xm = cm.getContext('2d')
      xa.fillStyle = xb.fillStyle = '#fff'; xa.fillRect(0, 0, w, h); xb.fillRect(0, 0, w, h)
      xa.drawImage(A, 0, 0, w, hA); xb.drawImage(B, 0, 0, w, hB); xm.drawImage(B, 0, 0, w, hB)
      const da = xa.getImageData(0, 0, w, h).data, db = xb.getImageData(0, 0, w, h).data
      let changed = 0
      for (let i = 0; i < da.length; i += 4) {
        const d = (Math.abs(da[i] - db[i]) + Math.abs(da[i + 1] - db[i + 1]) + Math.abs(da[i + 2] - db[i + 2])) / 3
        if (d > 32) changed++
      }
      const T = ${TILE}, lum = (d, i) => 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2]
      const blanked = []
      for (let y = 0; y < h; y += T) for (let x = 0; x < w; x += T) {
        let sa = 0, qa = 0, sb = 0, qb = 0, n = 0
        for (let yy = y; yy < Math.min(h, y + T); yy++) for (let xx = x; xx < Math.min(w, x + T); xx++) {
          const i = (yy * w + xx) * 4, la = lum(da, i), lb = lum(db, i)
          sa += la; qa += la * la; sb += lb; qb += lb * lb; n++
        }
        const sdA = Math.sqrt(Math.max(0, qa / n - (sa / n) ** 2)), sdB = Math.sqrt(Math.max(0, qb / n - (sb / n) ** 2))
        if (sdA > 10 && sdB < 2.5) { blanked.push([x, y]); xm.strokeStyle = '#e5484d'; xm.lineWidth = 3; xm.strokeRect(x + 1, y + 1, T - 2, T - 2) }
      }
      return { width: w, height_before: hA, height_after: hB, diff_ratio: changed / (w * h), blanked_tiles: blanked.length, blanked_sample: blanked.slice(0, 20), marked: cm.toDataURL('image/png') }
    })()`)
  } finally { await page.close() }
}

const results = []
try {
  const pageMode = isPage(String(a.before)) || isPage(String(a.after))
  const ws = pageMode ? (widths.length ? widths : [1440, 390]) : [0]
  for (const width of ws) {
    const A = pageMode ? await capturePage(String(a.before), width) : await captureImage(String(a.before))
    const B = pageMode ? await capturePage(String(a.after), width) : await captureImage(String(a.after))
    const row = { width: width || (A.png && pngSize(A.png) ? pngSize(A.png).width : 0), before: A.stats, after: B.stats, problems: [] }
    if (!A.png) row.problems.push('the before side did not render')
    if (!B.png) row.problems.push('the after side did not render (broken or unsupported image)')
    if (A.png && B.png) {
      const c = await compare(A.png, B.png)
      Object.assign(row, { diff_ratio: Number(c.diff_ratio.toFixed(4)), blanked_tiles: c.blanked_tiles, blanked_sample: c.blanked_sample, height_before: c.height_before, height_after: c.height_after })
      if (c.blanked_tiles > 0) row.problems.push(`${c.blanked_tiles} region(s) had content before and are blank after`)
      if (c.diff_ratio > THRESH) row.problems.push(`pixel drift ${(c.diff_ratio * 100).toFixed(1)}% is over ${(THRESH * 100).toFixed(1)}%`)
      if (Math.abs(c.height_after - c.height_before) > 0.02 * c.height_before) row.problems.push(`height changed ${c.height_before} -> ${c.height_after}`)
      if (a.out && a.out !== true) {
        const mk = String(a.out).replace(/\.json$/i, '') + `-${row.width}.png`
        writeFileSync(mk, Buffer.from(c.marked.split(',')[1], 'base64'))
        row.marked_png = resolve(mk)
      }
    }
    if (B.stats.broken > A.stats.broken) row.problems.push(`${B.stats.broken - A.stats.broken} more broken image(s) after`)
    if (B.stats.loaded < A.stats.loaded) row.problems.push(`${A.stats.loaded - B.stats.loaded} fewer loaded image(s) after`)
    if ((B.stats.svgs || 0) < (A.stats.svgs || 0)) row.problems.push(`${A.stats.svgs - B.stats.svgs} fewer SVG element(s) after (icons or rings lost)`)
    results.push(row)
  }
} finally {
  await browser.close()
  rmSync(tmp, { recursive: true, force: true })
}
const report = { ok: results.every(r => !r.problems.length), before: resolve(String(a.before)), after: /^https?:/i.test(String(a.after)) ? String(a.after) : resolve(String(a.after)), threshold: THRESH, kind: extname(String(a.after)) || 'url', results }
writeOut(report)
process.exit(report.ok ? 0 : 1)
