// The measure of usage-report.mjs in the two workflows that hold the secret key: a reading through
// Actions (feedback-read.yml) and a deploy from Actions (feedback-cloud.yml). The direct reading
// asks the Worker for the same measure. It warns above half of a limit, and never stops the run.
import {appendFileSync, readFileSync} from 'node:fs';
import {SupabaseStore} from './supabase-store.mjs';
import {usage,report} from './usage-report.mjs';
try {
  const settings = readFileSync(new URL('./wrangler.toml',import.meta.url),'utf8');
  const url = process.env.FEEDBACK_SUPABASE_URL || settings.match(/^SUPABASE_URL = "([^"]+)"/m)?.[1];
  const owner = settings.match(/^OWNER_ID = "([^"]+)"/m)?.[1];
  const store = new SupabaseStore({SUPABASE_URL:url,SUPABASE_SECRET_KEY:process.env.FEEDBACK_SUPABASE_SECRET_KEY,OWNER_ID:owner,FEEDBACK_NAME:process.env.FEEDBACK_NAME});
  const {lines,warnings} = report(await usage(store));
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY,'\n'+lines.map(line => '- '+line).join('\n')+'\n');
  lines.forEach(line => console.log(line));
  warnings.forEach(warning => console.log('::warning title=Spazio dei DF::'+warning));
} catch (error) {
  const status = Number.isInteger(error.status) ? ` HTTP ${error.status}` : '';
  console.log('::warning title=Spazio dei DF::Misura non riuscita.'+status);
}
