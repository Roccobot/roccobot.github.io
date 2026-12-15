// The feedback document's real lines, in WebKit with its fonts, at three phones' widths and a
// desktop's: no line ends with a word of one or two letters, nor with a number whose unit went to
// the next line (Legatura, Rocco's note on the 2.01 round; rule 3.89 of the house rules); no
// consequential sign opens or closes a line, and no title ends with a short word alone (DF-12 and
// DF-13 of the Vaglio review, 2026-11-13, as feedback-interactive-check.py in Chromium).
//
//   node scripts/js-tests/feedback-lines.js publish/feedback.html   (tools/ in AIV)
//
// Author: Rocco Casadei, a.k.a. Roccobot
const path = require('path');
const { webkit } = require('playwright-core');

const page_path = path.resolve(process.argv[2] || path.join(__dirname, '../../publish/feedback.html'));

(async () => {
  const browser = await webkit.launch();
  let problems = 0;
  for (const width of [360, 390, 412, 1280]) {
    const page = await browser.newPage({ viewport: { width, height: 900 } });
    await page.goto('file://' + page_path);
    await page.evaluate(() => document.fonts.ready);
    const found = await page.evaluate(() => {
      const out = [];
      for (const block of document.querySelectorAll('main p, main h3, main li, main button.choice')) {
        // Each word with the line it starts on; a non-breaking space joins two words into one.
        const words = [];
        const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const re = /[^ \t\n]+/g;
          let match;
          while ((match = re.exec(node.data))) {
            const range = document.createRange();
            range.setStart(node, match.index);
            range.setEnd(node, match.index + match[0].length);
            const rects = [...range.getClientRects()].filter(rect => rect.width > 0);
            if (rects.length) words.push({ text: match[0], top: Math.round(rects[rects.length - 1].top) });
          }
        }
        const lines = [];
        for (const word of words) {
          const last = lines[lines.length - 1];
          if (last && Math.abs(last.top - word.top) < 3) last.words.push(word.text);
          else lines.push({ top: word.top, words: [word.text] });
        }
        lines.slice(0, -1).forEach((line, index) => {
          const end = line.words[line.words.length - 1].split(' ').pop();
          const next = lines[index + 1].words[0];
          if (/^[\p{L}]{1,2}$/u.test(end)) out.push(`${block.textContent.slice(0, 50)} | line ${index + 1} ends with "${end}"`);
          if (/^\d+$/.test(end) && /^(pt|px|ms|s|min|h|%|KB|MB|GB|mm|cm|m|km|kg|g)\b/.test(next)) {
            out.push(`${block.textContent.slice(0, 50)} | line ${index + 1} ends with "${end}", its unit below`);
          }
          // A consequential sign at either end of a line (DF-12 of the Vaglio review, 2026-11-13).
          if (/[→›>]$/.test(end) || /^[→›>]/.test(next)) out.push(`${block.textContent.slice(0, 50)} | a consequential sign at a break after line ${index + 1}`);
        });
        // A title that ends with a short word alone on its line (DF-13 of the same review).
        const tail = lines[lines.length - 1];
        if (block.matches('h3') && lines.length > 1 && tail.words.length === 1 && tail.words[0].length < 10)
          out.push(`${block.textContent.slice(0, 50)} | the title ends with "${tail.words[0]}" alone`);
      }
      return out;
    });
    for (const line of found) { console.log(`FAIL ${width}px: ${line}`); problems++; }
    await page.close();
  }
  await browser.close();
  console.log(problems ? `${problems} lines to fix` : 'PASS feedback lines: no short word, number or consequential sign alone at a break, no short last word of a title alone');
  process.exit(problems ? 1 : 0);
})();
