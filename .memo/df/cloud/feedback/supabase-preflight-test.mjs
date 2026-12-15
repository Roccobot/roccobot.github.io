// The real supabase-preflight.mjs, run as the deploy runs it, against the local Supabase fixture of
// each document: in Aomidori's repo, the first deploy of a second document failed with HTTP 400
// 22023, because the synthetic draft named the other project and the save function refuses it.
// Author: Rocco Casadei, a.k.a. Roccobot
import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import {FEEDBACKS} from './feedback-name.mjs';
import {testServer} from './supabase-test-server.mjs';

const run = promisify(execFile);
const preflight = fileURLToPath(new URL('./supabase-preflight.mjs', import.meta.url));
for (const name of Object.keys(FEEDBACKS)) {
  const fixture = await testServer(0, name);
  try {
    // Asynchronous on purpose: the fixture answers from this same process.
    const {stdout} = await run('node', [preflight], {env: {...process.env, FEEDBACK_NAME: name,
      FEEDBACK_SUPABASE_URL: fixture.url, FEEDBACK_SUPABASE_SECRET_KEY: 'development-supabase-test-key'}});
    assert.match(stdout, /Supabase remoto: bucket privato/, name);
  } catch (error) {
    assert.fail(`${name}: ${error.stderr || error.message}`);
  } finally { await fixture.close(); }
}
console.log('Verifica preliminare: salvataggio, conflitto e allegato riusciti sul documento di ogni prodotto.');
