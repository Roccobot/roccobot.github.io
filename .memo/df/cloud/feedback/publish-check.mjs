// Verify a deployment made from the Mac (scripts/feedback-publish.sh), without a Cloudflare token:
// the page online carries the generated data, the draft stays protected, and every script and
// style the page loads with `?v=` is online with the bytes of the local file.
// deploy-check.mjs does the same first part for the GitHub workflow, where it reads the Workers
// subdomain with the API token; here the subdomain is the account's public one.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {feedbackOf} from './feedback-name.mjs';
import {waitForDocument} from './document-ready.mjs';

const subdomain = process.env.FEEDBACK_WORKERS_SUBDOMAIN || 'roccobot-b90';
if (!/^[a-z0-9-]+$/.test(subdomain)) throw Error('Sottodominio Workers non valido.');
const {worker, page} = feedbackOf(process.env);
const origin = `https://${worker}.${subdomain}.workers.dev`;
const publish = new URL('../../publish/', import.meta.url);
const source = readFileSync(new URL(page + '.html', publish), 'utf8');
await waitForDocument(origin, source);

const assets = [...source.matchAll(/(?:src|href)="([\w./-]+)\?v=([0-9a-f]{10})"/g)].map(([, path, hash]) => ({path, hash}));
if (!assets.length) throw Error('La pagina locale non carica file con la loro impronta.');
for (const {path, hash} of assets) {
  const local = createHash('sha256').update(readFileSync(new URL(path, publish))).digest('hex').slice(0, 10);
  if (local !== hash) throw Error(`${path}: la pagina non è stata rigenerata dopo l'ultima modifica.`);
  let found = '';
  for (let attempt = 0; attempt < 12 && found !== hash; attempt++) {
    if (attempt) await new Promise(resolve => setTimeout(resolve, 2500));
    const response = await fetch(`${origin}/${path}?v=${hash}`, {redirect: 'manual', signal: AbortSignal.timeout(8000),
      headers: {'Cache-Control': 'no-cache', 'User-Agent': 'Feedback-release-verification'}});
    // The Worker answers feedback-cloud-config.js with its own configuration, by design: that
    // file only has to be there.
    if (response.ok && path === 'feedback-cloud-config.js') { found = hash; break; }
    found = response.ok ? createHash('sha256').update(Buffer.from(await response.arrayBuffer())).digest('hex').slice(0, 10) : 'HTTP ' + response.status;
  }
  if (found !== hash) throw Error(`${path} online non corrisponde al file locale (${found}).`);
}
process.stdout.write(`${origin}/feedback (${assets.length} file verificati)`);
