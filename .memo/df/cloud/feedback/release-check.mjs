// Exercise the candidate through Cloudflare before replacing the public document.
import {spawnSync} from 'node:child_process';
import {randomBytes} from 'node:crypto';
import {existsSync, mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {feedbackOf} from './feedback-name.mjs';

const {
  CLOUDFLARE_ACCOUNT_ID: account,
  CLOUDFLARE_API_TOKEN: token,
  FEEDBACK_SUPABASE_SECRET_KEY: storageKey,
  FEEDBACK_GITHUB_CLIENT_SECRET: githubSecret,
  ...browserEnv
} = process.env;
const [python, ...deployArgs] = process.argv.slice(2);
if (!account || !token || !storageKey || !python) throw Error('Configurazione della prova cloud incompleta.');

const prefix = feedbackOf(process.env).worker + '-check-';
const temporary = new RegExp('^' + prefix + '[0-9a-f]{18}$');
const worker = prefix + randomBytes(9).toString('hex');
const config = 'cloud/feedback/wrangler.toml';
const wrangler = 'cloud/feedback/node_modules/.bin/wrangler';
// The DF's scripts are in scripts/, or in tools/ in AIV.
const browserCheck = ['scripts','tools'].map(dir => dir + '/feedback-release-check.py').find(existsSync);
if (!browserCheck) throw Error('Prova del browser non trovata.');
const directory = mkdtempSync(join(tmpdir(), 'feedback-release-'));
const secrets = join(directory, 'secrets.json');
const sessionSecret = randomBytes(32).toString('hex');
const scripts = `https://api.cloudflare.com/client/v4/accounts/${account}/workers/scripts`;
const authorization = {Authorization:'Bearer '+token};
let deployed = false;

// Wrangler lets the process environment override the secrets file: none of these names may
// reach it, or a real value could replace the check's own.
const wranglerEnv = Object.fromEntries(Object.entries(process.env).filter(([name]) =>
  !['GITHUB_CLIENT_ID','GITHUB_CLIENT_SECRET','SUPABASE_SECRET_KEY','SESSION_SECRET','OWNER_ID'].includes(name)));

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {encoding:'utf8', stdio:'inherit', ...options});
  if (result.error) throw result.error;
  if (result.status !== 0) throw Error('Controllo del candidato interrotto: ' + command);
  return result.stdout;
}

async function remove(name) {
  const response = await fetch(`${scripts}/${name}`, {
    method:'DELETE', headers:authorization, signal:AbortSignal.timeout(15000),
  }).catch(() => null);
  return Boolean(response && (response.ok || response.status === 404));
}

// A run whose cleanup failed leaves its Worker online, holding the storage key: every run first
// removes those, and stops if one stays, so they can never pile up.
const listing = await fetch(scripts, {headers:authorization, signal:AbortSignal.timeout(15000)});
if (!listing.ok) throw Error('Impossibile elencare i Worker dell\'account.');
const {result:existing = [], success} = await listing.json();
if (!success) throw Error('Impossibile elencare i Worker dell\'account.');
for (const {id} of existing.filter(({id}) => temporary.test(id))) {
  if (!await remove(id)) throw Error('Worker di prova rimasto e non rimosso: ' + id);
  console.log('Rimosso il Worker di prova rimasto da una corsa precedente: ' + id);
}

try {
  // The candidate has a separate session key and can only open the synthetic owner's draft.
  // Nonexistent OAuth credentials prevent real users from signing in on the temporary host.
  writeFileSync(secrets, JSON.stringify({
    GITHUB_CLIENT_ID:'feedback-check',
    GITHUB_CLIENT_SECRET:'feedback-check',
    SUPABASE_SECRET_KEY:storageKey,
    SESSION_SECRET:sessionSecret,
  }), {mode:0o600});
  deployed = true;
  // deployArgs picks a document's environment (`--env android` in Aomidori); --name wins over it.
  run(wrangler, ['deploy','--config',config,...deployArgs,'--name',worker,'--var','OWNER_ID:0','--secrets-file',secrets], {env:wranglerEnv});
  const page = run(process.execPath, ['cloud/feedback/deploy-check.mjs',worker], {stdio:['ignore','pipe','inherit']}).trim();
  run(python, [browserCheck,page], {
    env:{...browserEnv, FEEDBACK_RELEASE_SESSION:sessionSecret},
  });
} finally {
  rmSync(directory, {recursive:true, force:true});
  if (deployed) {
    // The exact name was generated for this run, so cleanup cannot hit the public Worker.
    if (!await remove(worker)) {
      console.error('Rimozione del Worker temporaneo non confermata: ' + worker);
      process.exitCode = 1;
    }
  }
}
