// Every test of the DF's service, one after the other: the single list behind `npm test`,
// feedback-publish.sh and feedback-cloud.yml. The tests are found, not listed: the `*-test.mjs`
// files of this folder, and the reader's in the folder of the scripts, which is the one with
// feedback_profiles.py (`tools/` in AIV). A new test file runs in all three from the start.
// Use, from any folder: node cloud/feedback/test.mjs
// Author: Rocco Casadei, a.k.a. Roccobot
import {execFileSync} from 'node:child_process';
import {existsSync,readdirSync} from 'node:fs';
import {dirname,join,relative} from 'node:path';
import {fileURLToPath} from 'node:url';

const here = dirname(fileURLToPath(import.meta.url)), root = join(here,'..','..');
const scripts = readdirSync(root).find(folder => existsSync(join(root,folder,'feedback_profiles.py')));
if (!scripts) throw Error('Cartella degli script del DF non trovata.');
const tests = [...readdirSync(here).filter(file => file.endsWith('-test.mjs')).sort().map(file => join(here,file)),
  ...readdirSync(join(root,scripts)).filter(file => /^feedback.*-test\.mjs$/.test(file)).sort().map(file => join(root,scripts,file))];
for (const test of tests) {
  console.log('▶ '+relative(root,test));
  // The first failure stops the run, with the test's own output above.
  try { execFileSync(process.execPath,[test],{cwd:root,stdio:'inherit'}); }
  catch { console.error('Prova non superata: '+relative(root,test)); process.exit(1); }
}
console.log(tests.length+' file di prove superati.');
