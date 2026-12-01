#!/usr/bin/env node
// Deterministic render lint for G11 (Node 22+, Chrome; no npm packages).
//
// Page mode:  node render-lint.mjs <url|file>... [--widths 1440,390] [--themes light,dark] [--height 900]
//                                   [--wait 1200] [--cookies f] [--out report.json] [--max-crop 0.25]
// PNG mode:   node render-lint.mjs --pngs DIR [--max-height 8000] [--out report.json]
//
// Page checks, per width and theme:
//   hscroll       page wider than the viewport (no horizontal scroll at 390)
//   offscreen     visible elements that stick out past the right edge (outside scroll containers)
//   clipped-text  text cut off by overflow:hidden without an ellipsis
//   broken-image  images that failed to load
//   distorted     rendered aspect ratio differs from the source by > 2% under object-fit: fill
//   over-cropped  object-fit: cover hides more than --max-crop of the source
//   split-token   a price, date or number broken across two lines
//   css-parse     style sheets with unbalanced braces or rules the browser dropped
//   layout-shift  cumulative layout shift above 0.001 after load
// PNG checks: zero-byte files, PNGs taller than --max-height (split them before sending as files).
// Exit 1 when any hit is found.
import { readdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { launch, parseArgs, list, toUrl, pngSize } from './cdp.mjs'

const a = parseArgs(process.argv.slice(2))
const report = { hits: [], checked: [] }
const hit = (where, check, detail) => report.hits.push({ where, check, detail })

function walkPngs(dir) {
  const out = []
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name)
    if (e.isDirectory()) out.push(...walkPngs(p))
    else if (/\.png$/i.test(e.name)) out.push(p)
  }
  return out
}

if (a.pngs) {
  const max = Number(a['max-height']) || 8000
  for (const f of walkPngs(String(a.pngs))) {
    report.checked.push(f)
    if (statSync(f).size === 0) { hit(f, 'empty-png', 'zero bytes'); continue }
    const sz = pngSize(readFileSync(f))
    if (!sz) hit(f, 'bad-png', 'not a PNG')
    else if (sz.height > max) hit(f, 'tall-image', `${sz.width}x${sz.height} is taller than ${max}px; split it before sending as a file (shoot.mjs --split ${max})`)
  }
}

const LINT = maxCrop => `(async () => {
  const hits = [];
  const vis = el => { const s = getComputedStyle(el); const r = el.getBoundingClientRect(); return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) > 0 && r.width > 0 && r.height > 0 };
  const label = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.') : '');
  const de = document.documentElement;
  const vw = de.clientWidth || innerWidth;
  if (de.scrollWidth > vw + 1) hits.push(['hscroll', 'page is ' + de.scrollWidth + 'px wide in a ' + vw + 'px viewport']);
  const scroller = el => { for (let p = el.parentElement; p; p = p.parentElement) { const s = getComputedStyle(p); if (/(auto|scroll|hidden|clip)/.test(s.overflowX)) return true } return false };
  let off = 0;
  for (const el of document.body ? document.body.querySelectorAll('*') : []) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1 && !scroller(el) && off < 15) { off++; hits.push(['offscreen', label(el) + ' ends at ' + Math.round(r.right) + 'px']) }
    const s = getComputedStyle(el);
    if ((s.overflowX === 'hidden' || s.overflow === 'hidden') && s.textOverflow !== 'ellipsis' && el.scrollWidth > el.clientWidth + 2 && el.textContent.trim() && el.children.length === 0)
      hits.push(['clipped-text', label(el) + ': "' + el.textContent.trim().slice(0, 60) + '"']);
  }
  for (const img of document.images) {
    if (!vis(img)) continue;
    if (img.complete && img.naturalWidth === 0) { hits.push(['broken-image', img.currentSrc || img.src]); continue }
    if (!img.naturalWidth) continue;
    const r = img.getBoundingClientRect(), fit = getComputedStyle(img).objectFit;
    const nat = img.naturalWidth / img.naturalHeight, ren = r.width / r.height;
    if ((fit === 'fill' || !fit) && Math.abs(ren - nat) / nat > 0.02) hits.push(['distorted', (img.currentSrc || img.src).slice(-80) + ': source ' + nat.toFixed(3) + ' rendered ' + ren.toFixed(3)]);
    if (fit === 'cover') { const shown = Math.min(nat, ren) / Math.max(nat, ren); if (1 - shown > ${maxCrop}) hits.push(['over-cropped', (img.currentSrc || img.src).slice(-80) + ': ' + Math.round((1 - shown) * 100) + '% hidden']) }
  }
  const TOK = /(\\$\\s?\\d[\\d,]*(?:\\.\\d+)?|\\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\\.?\\s\\d{1,2}(?:,\\s\\d{4})?|\\b\\d{1,2}\\/\\d{1,2}(?:\\/\\d{2,4})?\\b|\\b\\d[\\d,]*(?:\\.\\d+)?\\s?%)/g;
  const walker = document.createTreeWalker(document.body || de, NodeFilter.SHOW_TEXT);
  let splits = 0;
  for (let n = walker.nextNode(); n && splits < 15; n = walker.nextNode()) {
    if (!n.parentElement || !vis(n.parentElement)) continue;
    for (const m of n.textContent.matchAll(TOK)) {
      const rg = document.createRange(); rg.setStart(n, m.index); rg.setEnd(n, m.index + m[0].length);
      const tops = new Set([...rg.getClientRects()].filter(x => x.width > 0).map(x => Math.round(x.top)));
      if (tops.size > 1) { splits++; hits.push(['split-token', '"' + m[0] + '" wraps across lines in ' + label(n.parentElement)]) }
    }
  }
  const sheets = [];
  for (const st of document.querySelectorAll('style')) sheets.push(['inline <style>', st.textContent]);
  for (const ln of document.querySelectorAll('link[rel~=stylesheet]')) {
    try { const r = await fetch(ln.href); if (r.ok) sheets.push([ln.href, await r.text()]) } catch (e) {}
  }
  for (const [name, css] of sheets) {
    const bare = css.replace(/\\/\\*[\\s\\S]*?\\*\\//g, '').replace(/"(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\])*'/g, '""');
    const open = (bare.match(/{/g) || []).length, close = (bare.match(/}/g) || []).length;
    if (open !== close) hits.push(['css-parse', name.slice(-80) + ': ' + open + ' { vs ' + close + ' }']);
  }
  for (const ss of document.styleSheets) {
    try { if (ss.ownerNode && ss.ownerNode.tagName === 'STYLE' && ss.ownerNode.textContent.trim().length > 40 && ss.cssRules.length === 0) hits.push(['css-parse', 'an inline <style> produced no rules']) } catch (e) {}
  }
  await new Promise(r => setTimeout(r, 1000));
  const cls = (window.__gauntlet && window.__gauntlet.cls) || 0;
  if (cls > 0.001) hits.push(['layout-shift', 'CLS ' + cls.toFixed(4) + ' from ' + JSON.stringify((window.__gauntlet.shifts || []).slice(0, 5))]);
  return hits;
})()`

const targets = a._
if (targets.length) {
  const widths = list(a.widths).map(Number).filter(Boolean)
  const themes = list(a.themes)
  const W = widths.length ? widths : [1440, 390]
  const T = themes.length ? themes : ['light', 'dark']
  const browser = await launch()
  try {
    for (const t of targets) {
      const url = toUrl(t)
      for (const w of W) {
        for (const theme of T) {
          const where = `${url} @${w} ${theme}`
          const page = await browser.page()
          try {
            await page.setViewport(w, Number(a.height) || 900, theme)
            await page.setCookies(a.cookies)
            await page.goto(url, Number(a.wait) || 1200)
            const hits = await page.eval(LINT(Number(a['max-crop']) || 0.25))
            hits.forEach(([check, detail]) => hit(where, check, detail))
            report.checked.push(where)
          } catch (e) {
            hit(where, 'load-failed', e.message)
          } finally {
            await page.close()
          }
        }
      }
    }
  } finally {
    await browser.close()
  }
}

if (!targets.length && !a.pngs) {
  console.log('usage: node render-lint.mjs <url|file>... [--widths 1440,390] [--themes light,dark] [--out f] | --pngs DIR [--max-height 8000]')
  process.exit(2)
}
for (const h of report.hits) console.log(`${h.where}: ${h.check}: ${h.detail}`)
console.log(report.hits.length ? `render-lint: ${report.hits.length} hit(s) in ${report.checked.length} check(s)` : `render-lint: 0 hits in ${report.checked.length} check(s)`)
if (a.out) writeFileSync(String(a.out), JSON.stringify(report, null, 2))
process.exit(report.hits.length ? 1 : 0)
