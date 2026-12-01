#!/usr/bin/env node
// Standard gauntlet captures (G11, G5, G10). Node 22+, Chrome; no npm packages.
//
// Usage:
//   node shoot.mjs <url|file>... --out DIR [--name PREFIX] [--widths 1440,390] [--themes light,dark]
//                  [--height 900] [--phone-height 844] [--wait 1200] [--cookies cookies.json] [--split 8000] [--viewport-only]
//
// Per target x width x theme it writes, into DIR:
//   <name>-<w>-<theme>.png              full page (split into -partN.png above --split px when given)
//   <name>-<w>-<theme>.txt              visible text of the page
//   <name>-<w>-<theme>.firstscreen.txt  visible text inside the first viewport (G5 first-screen budget)
//   <name>-<w>-<theme>.outline.json     headings, list items and word count (text-audit.py headings reads it)
//   <name>-<w>-<theme>.meta.json        page height, viewport height, screens (page height / viewport height,
//                                       rounded up: the G5 phone-screen count at 390), horizontal overflow,
//                                       layout shift, broken images
// Widths default to 1440 then 390; themes default to light,dark. Widths of 430 or less are phones: their viewport
// is --phone-height tall (default 844), so first-screen text and the screen count match a real phone.
// Exit 1 if any capture failed.
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { launch, parseArgs, list, slug, toUrl } from './cdp.mjs'

const a = parseArgs(process.argv.slice(2))
const targets = a._
if (!targets.length || !a.out) {
  console.log('usage: node shoot.mjs <url|file>... --out DIR [--name PREFIX] [--widths 1440,390] [--themes light,dark] [--height 900] [--wait ms] [--cookies f] [--split px] [--viewport-only]')
  process.exit(2)
}
const widths = list(a.widths).map(Number).filter(Boolean)
const themes = list(a.themes)
const W = widths.length ? widths : [1440, 390]
const T = themes.length ? themes : ['light', 'dark']
const H = Number(a.height) || 900
const PHONE_H = Number(a['phone-height']) || 844
const vh = w => (w <= 430 && !a.height ? PHONE_H : H)
const split = Number(a.split) || 0
mkdirSync(a.out, { recursive: true })

const EXTRACT = `(() => {
  const vis = el => { const s = getComputedStyle(el); return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) > 0 };
  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
  const all = [], first = [];
  const vh = innerHeight;
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const t = n.textContent.replace(/\\s+/g, ' ').trim();
    if (!t) continue;
    const p = n.parentElement;
    if (!p || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(p.tagName) || !vis(p)) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    const rects = [...r.getClientRects()].filter(x => x.width > 0 && x.height > 0);
    if (!rects.length) continue;
    all.push(t);
    if (rects.some(x => x.top < vh && x.bottom > 0)) first.push(t);
  }
  const heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')].filter(vis)
    .map(h => ({ level: Number((h.tagName.match(/H(\\d)/) || [0, h.getAttribute('aria-level') || 2])[1]), text: h.innerText.replace(/\\s+/g, ' ').trim() }))
    .filter(h => h.text);
  const items = [...document.querySelectorAll('li,[role=listitem],tr')].filter(vis).length;
  const de = document.documentElement;
  const imgs = [...document.images].filter(i => i.complete && i.naturalWidth === 0 && vis(i)).map(i => i.currentSrc || i.src);
  return { text: all.join('\\n'), first: first.join('\\n'), headings: heads, items,
    scrollWidth: de.scrollWidth, clientWidth: de.clientWidth, height: de.scrollHeight,
    cls: (window.__gauntlet && window.__gauntlet.cls) || 0, broken_images: imgs, title: document.title };
})()`

const words = s => (s.match(/[A-Za-z0-9][A-Za-z0-9'’.,%$/-]*/g) || []).length
let failed = 0
const browser = await launch()
try {
  for (const target of targets) {
    const url = toUrl(target)
    const base = (a.name && targets.length === 1) ? String(a.name) : `${a.name ? `${a.name}-` : ''}${slug(target)}`
    for (const w of W) {
      for (const theme of T) {
        const stem = join(a.out, `${base}-${w}-${theme}`)
        const page = await browser.page()
        try {
          await page.setViewport(w, vh(w), theme)
          await page.setCookies(a.cookies)
          await page.goto(url, Number(a.wait) || 1200)
          const x = await page.eval(EXTRACT)
          const { height } = await page.size()
          const files = []
          if (a['viewport-only']) {
            writeFileSync(`${stem}.png`, await page.screenshot({ full: false })); files.push(`${stem}.png`)
          } else if (split && height > split) {
            for (let y = 0, k = 1; y < height; y += split, k++) {
              const f = `${stem}-part${k}.png`
              writeFileSync(f, await page.screenshot({ clip: { x: 0, y, width: w, height: Math.min(split, height - y) } })); files.push(f)
            }
          } else {
            writeFileSync(`${stem}.png`, await page.screenshot({ full: true })); files.push(`${stem}.png`)
          }
          writeFileSync(`${stem}.txt`, x.text + '\n')
          writeFileSync(`${stem}.firstscreen.txt`, x.first + '\n')
          writeFileSync(`${stem}.outline.json`, JSON.stringify({ url, width: w, theme, headings: x.headings, items: x.items, words: words(x.text), first_screen_words: words(x.first), text: x.text }, null, 2))
          const meta = { url, width: w, theme, height, viewport_height: vh(w), screens: Math.max(1, Math.ceil(height / vh(w))), title: x.title, horizontal_overflow: x.scrollWidth > x.clientWidth + 1, scroll_width: x.scrollWidth, layout_shift: Number(x.cls.toFixed(4)), broken_images: x.broken_images, words: words(x.text), first_screen_words: words(x.first), files }
          writeFileSync(`${stem}.meta.json`, JSON.stringify(meta, null, 2))
          console.log(`ok   ${files.join(', ')}  (${height}px = ${meta.screens} screen(s), ${meta.words} words, first screen ${meta.first_screen_words}${meta.horizontal_overflow ? ', HORIZONTAL OVERFLOW' : ''}${meta.layout_shift ? `, CLS ${meta.layout_shift}` : ''}${x.broken_images.length ? `, ${x.broken_images.length} broken image(s)` : ''})`)
        } catch (e) {
          failed++
          console.log(`FAIL ${url} @${w} ${theme}: ${e.message}`)
        } finally {
          await page.close()
        }
      }
    }
  }
} finally {
  await browser.close()
}
process.exit(failed ? 1 : 0)
