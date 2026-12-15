// Verify the deployment without signing in or reading private feedback.
import {readFileSync} from 'node:fs';
import {feedbackOf} from './feedback-name.mjs';
import {waitForDocument} from './document-ready.mjs';
const {CLOUDFLARE_ACCOUNT_ID:account,CLOUDFLARE_API_TOKEN:token} = process.env;
const response = await fetch(`https://api.cloudflare.com/client/v4/accounts/${account}/workers/subdomain`,{headers:{Authorization:'Bearer '+token}});
if (!response.ok) throw Error('Impossibile verificare l\'indirizzo Workers dell\'account.');
const {result,success} = await response.json();
if (!success || !/^[a-z0-9-]+$/.test(result?.subdomain)) throw Error('Indirizzo Workers non configurato.');
const {worker:production, page} = feedbackOf(process.env);
const worker = process.argv[2] || production;
if (worker !== production &&
    (!worker.startsWith(production) || !/^-check-[0-9a-f]{18}$/.test(worker.slice(production.length)))) throw Error('Nome del Worker temporaneo non valido.');
const origin = `https://${worker}.${result.subdomain}.workers.dev`;
const source = readFileSync(new URL('../../publish/' + page + '.html', import.meta.url), 'utf8');
await waitForDocument(origin, source);
process.stdout.write(origin+'/feedback');
