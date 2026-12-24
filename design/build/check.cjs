// Checks the generated page in Chromium with the real fonts, in both languages: no sideways
// scroll, the T and L keys, and the line breaks of every paragraph (no short word left alone at
// either end of a line).
// Author: Rocco Casadei, a.k.a. Roccobot
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

// Run build.py, then fonts.py, then this script: the fonts and mark.json live in build/.cache/.
const cache = path.join(__dirname, '.cache');
const doc = fs.readFileSync(path.join(__dirname, '..', 'index.html'), 'utf8');
const fontsCss = fs.readFileSync(path.join(cache, 'fonts', 'fonts.css'), 'utf8');

(async () => {
  // CHROMIUM: the browser to use where Playwright has none of its own
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM || undefined });
  const report = [];
  // node check.cjs [width] [scheme] checks one case only, so the four can run at the same time
  const [onlyWidth, onlyScheme] = process.argv.slice(2);
  for (const [w, h] of [[390, 844], [1280, 900]]) {
    for (const scheme of ['light', 'dark']) {
      if ((onlyWidth && Number(onlyWidth) !== w) || (onlyScheme && onlyScheme !== scheme)) continue;
      const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: scheme, deviceScaleFactor: 2 });
      await ctx.route('https://fonts.googleapis.com/**', r => r.fulfill({ contentType: 'text/css', body: fontsCss }));
      await ctx.route('https://fonts.gstatic.com/local/**', r => r.fulfill({ contentType: 'font/woff2', body: fs.readFileSync(path.join(cache, 'fonts', path.basename(r.request().url()))) }));
      // the page, and the files it links in assets/, read from design/ as Pages serves them
      const types = { '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.mp4': 'video/mp4' };
      await ctx.route('https://page.local/**', r => {
        const file = new URL(r.request().url()).pathname;
        // design/assets/ for the page's own files, and the hub root for a file of another page that
        // the design system shows as it is (the Aomidori icon, the photos of the mosaic)
        const base = file.startsWith('/assets/') ? path.join(__dirname, '..')
          : /^\/(Aomidori|mosaic|photos)\//.test(file) ? path.join(__dirname, '..', '..') : null;
        if (!base) return r.fulfill({ contentType: 'text/html', body: doc });
        const local = path.join(base, decodeURIComponent(file));
        if (!fs.existsSync(local)) return r.fulfill({ status: 404, body: '' });
        return r.fulfill({ contentType: types[path.extname(local)] || 'application/octet-stream', body: fs.readFileSync(local) });
      });
      const p = await ctx.newPage();
      const errors = [];
      p.on('pageerror', e => errors.push(e.message));
      await p.goto('https://page.local/');
      await p.evaluate(() => document.fonts.ready);
      const fontsLoaded = await p.evaluate(() => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family).filter((v, i, a) => a.indexOf(v) === i));
      const mk = JSON.parse(fs.readFileSync(path.join(cache, 'mark.json'), 'utf8'));
      const measure = async () => ({
        overflow: await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
        lines: await lineCheck(p),
        marks: await markCheck(p, mk),
        // the other language must be hidden everywhere: a visible element of it is a leak
        leaks: await p.evaluate(() => {
          const other = document.documentElement.getAttribute('data-lang') === 'en' ? 'it' : 'en';
          return [...document.querySelectorAll(`body [lang="${other}"]`)].filter(el => el.getClientRects().length).length;
        }),
      });
      const it = await measure();
      // L key: switches to English, and does nothing while typing in a field
      await p.keyboard.press('l');
      const toEn = await p.evaluate(() => [document.documentElement.lang, document.getElementById('h-come').innerText.replace(/\s+/g, ' ').trim()]);
      const en = await measure();
      await p.evaluate(() => { const i = document.createElement('input'); i.id = 'probe-l'; document.body.prepend(i); i.focus(); });
      await p.keyboard.press('l');
      const lTyped = await p.evaluate(() => [document.documentElement.lang, document.getElementById('probe-l').value]);
      await p.evaluate(() => document.getElementById('probe-l').remove());
      await p.keyboard.press('l');
      const back = await p.evaluate(() => document.documentElement.lang);
      // every image of the page (the owner's files in assets/) is loaded and drawn
      const imagesLoaded = await p.evaluate(async () => {
        const imgs = [...document.images];
        imgs.forEach(i => { i.loading = 'eager'; });
        await Promise.all(imgs.map(i => i.decode().catch(() => {})));
        return imgs.length > 0 && imgs.every(i => i.complete && i.naturalWidth > 0);
      });
      report.push({ w, scheme, fontsLoaded, errors, it, en, imagesLoaded,
        lFlips: toEn[0] === 'en' && toEn[1] === 'One single source' && back === 'it',
        lIgnoredInField: lTyped[0] === 'en' && lTyped[1] === 'l' });
      const t = await themeCheck(p);
      Object.assign(report[report.length - 1], t);
      Object.assign(report[report.length - 1], await stillCheck(p));
      Object.assign(report[report.length - 1], await tocCheck(p, w));
      Object.assign(report[report.length - 1], await mosaicCheck(p));
      // the Roccobot icon beside the title is centered on the text group, from the top of the
      // eyebrow to the bottom of the last line of the paragraph (only where it sits beside it)
      // measured on the ink, as the house rules ask: the rows of the screenshot that hold text
      // pixels in the text column, and the rows that hold the tile's pixels
      if (w >= 1280) {
        await p.evaluate(() => window.scrollTo(0, 0));
        const boxes = await p.evaluate(() => {
          const r = el => { const b = el.getBoundingClientRect(); return { x: b.left, y: b.top, width: b.width, height: b.height }; };
          return { text: r(document.querySelector('.hero > div')), tile: r(document.querySelector('.hero-tile')) };
        });
        const ink = async b => {
          const shot = (await p.screenshot({ clip: b })).toString('base64');
          return p.evaluate(async src => {
            const img = new Image(); img.src = 'data:image/png;base64,' + src; await img.decode();
            const c = document.createElement('canvas'); c.width = img.width; c.height = img.height;
            const g = c.getContext('2d'); g.drawImage(img, 0, 0);
            const d = g.getImageData(0, 0, c.width, c.height).data;
            const bg = [d[0], d[1], d[2]];
            const rows = [];
            for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
              const i = (y * c.width + x) * 4;
              if (Math.abs(d[i] - bg[0]) + Math.abs(d[i + 1] - bg[1]) + Math.abs(d[i + 2] - bg[2]) > 60) { rows.push(y); break; }
            }
            return { top: rows[0] / 2, bottom: (rows[rows.length - 1] + 1) / 2 };
          }, shot);
        };
        const t = await ink(boxes.text), k = await ink(boxes.tile);
        const off = (boxes.tile.y + (k.top + k.bottom) / 2) - (boxes.text.y + (t.top + t.bottom) / 2);
        Object.assign(report[report.length - 1], { heroCentered: Math.abs(off) <= 1, heroOffset: Math.round(off * 10) / 10 });
      }
      for (const id of ['accenti', 'marchio', 'lettere', 'icona', 'colori', 'caratteri', 'movimento', 'effetti', 'componenti', 'mosaico']) {
        await p.evaluate(i => { document.getElementById(i).scrollIntoView(); }, id);
        await p.screenshot({ path: path.join(cache, `shot-${w}-${scheme}-${id}.png`), fullPage: false });
      }
      await ctx.close();
    }
  }
  await browser.close();
  console.log(JSON.stringify(report, null, 1));
})();

async function lineCheck(p) {
  return p.evaluate(() => {
        const bad = [];
        const els = document.querySelectorAll('main p, main li, main figcaption, main td, main dd, main h1, main h2, main h3');
        for (const el of els) {
          if (el.closest('.chip, .sizes, .duo, .spec-meta, .ratio')) continue;
          if (el.querySelector('p, div, dl, ul')) continue;
          const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
          const words = [];
          let n;
          while ((n = walker.nextNode())) {
            if (n.parentElement.closest('svg')) continue;
            // NBSP ties words into one group, so only ordinary spaces separate tokens here
            const re = /[^ \t\n\r]+/g; let m;
            while ((m = re.exec(n.data))) {
              const r = document.createRange();
              r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length);
              const rects = [...r.getClientRects()].filter(x => x.width > 0);
              if (!rects.length) continue;
              words.push({ t: m[0], top: Math.round(rects[0].top), last: Math.round(rects[rects.length - 1].top) });
            }
          }
          if (words.length < 3) continue;
          const rows = [];
          for (const wd of words) {
            const row = rows.find(r => Math.abs(r.top - wd.top) < 4);
            if (row) row.w.push(wd.t); else rows.push({ top: wd.top, w: [wd.t] });
          }
          if (rows.length < 2) continue;
          const text = el.textContent.replace(/\s+/g, ' ').trim().slice(0, 70);
          const lastRow = rows[rows.length - 1].w.join(' ');
          const lastWords = rows[rows.length - 1].w;
          if (lastWords.length === 1 && lastRow.length < 10) bad.push(['ultima riga di una parola sola', lastRow, text]);
          for (const r of rows.slice(0, -1)) {
            const end = r.w[r.w.length - 1].replace(/[.,;:!?)]$/, '');
            if (end.length <= 2 && /^[\p{L}']+$/u.test(end)) bad.push(['parola corta in fondo', end, text]);
          }
          for (const r of rows.slice(1)) if (/^[.,;:!?)]/.test(r.w[0])) bad.push(['riga che comincia con un segno', r.w[0], text]);
        }
        return bad;
      });
}

async function markCheck(p, mk) {
      // Every drawn mark must sit whole inside its box (a <use> with a shifted viewBox clipped it,
      // Rocco saw it) and with the centre of its IDEAL SQUARE in the middle of the box: that is
      // his weighted centring, from his reference image. The centre is found from the drawn ink,
      // so the check does not depend on how the page frames the mark.
      return p.evaluate(mk => {
        const [ix, iy, iw, ih] = mk.ink; const [sx, sy, ss] = mk.square;
        const fx = (sx + ss / 2 - ix) / iw, fy = (sy + ss / 2 - iy) / ih;
        const bad = [];
        for (const u of document.querySelectorAll('svg use[href="#tian"]')) {
          const s = u.ownerSVGElement.getBoundingClientRect();
          const g = u.getBoundingClientRect();
          if (!s.width || !g.width) continue;
          const out = g.left < s.left - .5 || g.top < s.top - .5 || g.right > s.right + .5 || g.bottom > s.bottom + .5;
          const dx = Math.abs(g.left + fx * g.width - (s.left + s.right) / 2);
          const dy = Math.abs(g.top + fy * g.height - (s.top + s.bottom) / 2);
          if (out || dx > .75 || dy > .75) bad.push([u.ownerSVGElement.getAttribute('class') || u.ownerSVGElement.parentElement.className, +dx.toFixed(2), +dy.toFixed(2), out]);
        }
        return bad;
      }, mk);
}

async function stillCheck(p) {
  // Rocco's rule on language and theme (Roccobot.md 5.18): the two buttons keep the same box in
  // every language and theme, so switching moves nothing; and nothing is remembered, so a reload
  // after the L key opens the page in its default language again.
  const boxes = () => p.evaluate(() => ['lang', 'theme'].map(id => {
    const r = document.getElementById(id).getBoundingClientRect();
    return [Math.round(r.left * 10), Math.round(r.width * 10)].join(':');
  }).join(' '));
  // in every state each label stack shows exactly one label, and it is not empty (the build ties
  // words with a no-break space, and a stack once showed none because of it)
  const shown = () => p.evaluate(() => [...document.querySelectorAll('.ctl-stack')]
    .every(s => [...s.children].filter(c => c.hasAttribute('data-on') && c.textContent.trim()).length === 1));
  const seen = new Set([await boxes()]);
  let labelsShown = await shown();
  for (const k of ['t', 'l', 't', 'l']) { await p.keyboard.press(k); seen.add(await boxes()); labelsShown = labelsShown && await shown(); }
  await p.keyboard.press('l');
  const switched = await p.evaluate(() => document.documentElement.lang);
  await p.reload();
  await p.evaluate(() => document.fonts.ready);
  const afterReload = await p.evaluate(() => document.documentElement.lang);
  return { buttonsStill: seen.size === 1, labelsShown, reloadIsDefault: switched === 'en' && afterReload === 'it' };
}

async function tocCheck(p, w) {
  // The section index, as on RoccobotOS: where the side index is hidden (60 rem and below), a round
  // button appears while scrolling and opens it; a link closes it and goes to its section, Escape
  // and a tap outside close it. On a wide window the side index is always there and the button
  // does not exist.
  const state = () => p.evaluate(() => {
    const b = document.getElementById('toc-btn'), t = document.querySelector('nav.toc');
    const cs = getComputedStyle(b);
    return { btn: cs.display !== 'none' && cs.opacity === '1' && cs.pointerEvents !== 'none',
      btnShown: cs.display !== 'none', toc: getComputedStyle(t).display !== 'none' && t.getBoundingClientRect().width > 0,
      // the open panel reaches the bottom of the screen (as a grid child it once stopped halfway)
      full: t.getBoundingClientRect().height >= window.innerHeight - 1,
      // on a phone the button and the panel sit on the right (the owner's choice)
      right: Math.abs(b.getBoundingClientRect().right - (document.documentElement.clientWidth - 16)) < 2
        && (getComputedStyle(t).display === 'none' || Math.abs(t.getBoundingClientRect().right - document.documentElement.clientWidth) < 1),
      y: Math.round(window.scrollY) };
  });
  await p.evaluate(() => window.scrollTo(0, 0));
  await p.waitForTimeout(50);
  if (w > 960) {
    const s = await state();
    return { tocWide: !s.btnShown && s.toc };
  }
  const still = await state();
  await p.mouse.wheel(0, 600);
  await p.waitForTimeout(400);
  const moving = await state();
  await p.click('#toc-btn');
  const open = await state();
  // with the index open the page underneath does not scroll: on a phone a scroll would hide or
  // show the browser bar, and the panel would no longer cover the screen
  const before = await p.evaluate(() => window.scrollY);
  await p.mouse.move(380, 700);
  await p.mouse.wheel(0, 400);
  await p.waitForTimeout(300);
  const locked = (await p.evaluate(() => window.scrollY)) === before;
  await p.click('nav.toc a[href="#movimento"]');
  // the jump scrolls smoothly: wait until the page stops, then the section must be at the top
  let last = -1;
  for (let i = 0; i < 40; i++) {
    await p.waitForTimeout(150);
    const y = await p.evaluate(() => window.scrollY);
    if (y === last) break;
    last = y;
  }
  const went = await p.evaluate(() => Math.abs(document.getElementById('movimento').getBoundingClientRect().top) < 200);
  const closed = await state();
  await p.mouse.wheel(0, 200);
  await p.waitForTimeout(300);
  await p.click('#toc-btn');
  await p.keyboard.press('Escape');
  const esc = await state();
  return { tocNarrow: !still.btn && moving.btn && moving.right && open.toc && open.full && open.right && locked && !open.btn && went && !closed.toc && !esc.toc,
    tocParts: { moving: moving.btn, right: moving.right && open.right, open: open.toc && open.full, locked, went, closed: !closed.toc && !esc.toc } };
}

async function mosaicCheck(p) {
  // The giant name: still at rest, moving under the mouse, back in its exact place after, and never
  // moving with reduced motion. The mosaic sample: no hole and no overlap in the grid, a photo that
  // turns to color, and the tile with the plus sign that opens on the whole window and closes.
  const places = () => p.evaluate(() => [...document.querySelectorAll('#lt [data-l]')].map(n => n.getAttribute('transform')).join('|'));
  const go = id => p.evaluate(i => document.getElementById(i).scrollIntoView({ block: 'center', behavior: 'instant' }), id);
  const enter = async sel => { const b = await p.locator(sel).first().boundingBox(); await p.mouse.move(b.x + b.width * .3, b.y + b.height * .5, { steps: 4 }); };
  await p.mouse.move(2, 2);
  await go('lt');
  const rest = await places();
  await enter('#lt');
  await p.waitForTimeout(500);
  const moved = (await places()) !== rest;
  await p.mouse.move(2, 2);
  await p.waitForTimeout(3500);
  const home = (await places()) === rest;
  await p.emulateMedia({ reducedMotion: 'reduce' });
  await enter('#lt');
  await p.waitForTimeout(300);
  const calm = (await places()) === rest;
  await p.emulateMedia({ reducedMotion: 'no-preference' });
  await p.mouse.move(2, 2);
  await go('mz');
  // no word of a tile is cut by its edge, covered by its arrow, or wider than its column
  const whole = await p.evaluate(() => [...document.querySelectorAll('.mz-t')].every(t => {
    const box = t.getBoundingClientRect(), arrow = t.querySelector('.mz-arrow');
    return [...t.querySelectorAll('b, :scope > span:not(.mz-plus)')].every(el => {
      const r = document.createRange(); r.selectNodeContents(el);
      return [...r.getClientRects()].every(q => {
        const a = arrow && arrow.getBoundingClientRect();
        return q.left >= box.left - .5 && q.right <= box.right + .5 && q.bottom <= box.bottom + .5 && !(a && q.right > a.left && q.top < a.bottom);
      });
    });
  }));
  const grid = await p.evaluate(() => {
    const g = document.getElementById('mz').getBoundingClientRect();
    const area = [...document.querySelectorAll('.mz-t')].map(t => t.getBoundingClientRect()).reduce((a, r) => a + r.width * r.height, 0);
    return Math.abs(area / (g.width * g.height) - 1) < .001;
  });
  await enter('.mz-ph');
  await p.waitForSelector('.mz-full[data-on]', { state: 'attached', timeout: 5000 });
  await p.waitForTimeout(1000);
  const color = await p.evaluate(() => getComputedStyle(document.querySelector('.mz-full')).clipPath === 'inset(0px)');
  await p.click('#mz-open');
  await p.waitForTimeout(1000);
  const opened = await p.evaluate(() => { const d = document.getElementById('mz-dlg'); return d.open && getComputedStyle(d).clipPath === 'inset(0px)' && d.scrollWidth <= d.clientWidth; });
  await p.keyboard.press('Escape');
  await p.waitForTimeout(1000);
  const closed = await p.evaluate(() => !document.getElementById('mz-dlg').open && document.documentElement.style.overflow === '');
  return { letters: moved && home && calm, mosaic: grid && whole && color && opened && closed, mosaicParts: { moved, home, calm, grid, whole, color, opened, closed } };
}

async function themeCheck(p) {
      // T key: flips the theme, and does nothing while typing in a field
      const before = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
      await p.keyboard.press('t');
      const after = await p.evaluate(() => getComputedStyle(document.body).backgroundColor);
      await p.evaluate(() => { const i = document.createElement('input'); i.id = 'probe'; document.body.prepend(i); i.focus(); });
      await p.keyboard.press('t');
      const typed = await p.evaluate(() => [getComputedStyle(document.body).backgroundColor, document.getElementById('probe').value]);
      await p.evaluate(() => { document.getElementById('probe').remove(); document.documentElement.removeAttribute('data-theme'); });
      return { tFlips: before !== after, tIgnoredInField: typed[0] === after && typed[1] === 't' };
}

