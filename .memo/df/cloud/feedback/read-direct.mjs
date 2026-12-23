import {execFileSync,spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {feedbackOf} from './feedback-name.mjs';
import {READ_HEADER,READ_ROUND} from './submitted-api.mjs';

// The credential of the document's Worker, and its requests: `get(fields)` asks for the round or a
// part of it, `ask(fields, ...)` for anything else.
function connect(document) {
  const {worker,project}=feedbackOf({FEEDBACK_NAME:document});
  let token=process.env.DF_READER_TOKEN;
  // In a Claude Code session in the cloud the credential is a network secret of the environment:
  // the session's proxy writes it into the Authorization header of every request to the Worker,
  // so it never enters the container. The reader sends a placeholder that the proxy replaces.
  const viaProxy=!token && process.env.CLAUDE_CODE_REMOTE==='true';
  if (viaProxy && process.env.NODE_USE_ENV_PROXY!=='1') {
    // Node's fetch ignores HTTPS_PROXY unless NODE_USE_ENV_PROXY is set when the process starts:
    // without it the request skips the session proxy, which then cannot add the credential.
    // The same command runs again with the variable set.
    const run=spawnSync(process.execPath,[...process.execArgv,...process.argv.slice(1)],
      {stdio:'inherit',env:{...process.env,NODE_USE_ENV_PROXY:'1',NODE_NO_WARNINGS:'1'}});
    process.exit(run.status ?? 1);
  }
  if (viaProxy) token='0'.repeat(64);
  else if (!token && process.platform==='darwin') {
    try {
      token=execFileSync('/usr/bin/security',['find-generic-password','-s','it.roccobot.df.reader','-a',worker,'-w'],
        {encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();
    } catch { /* No implicit Actions fallback. */ }
  }
  if (!/^[a-f0-9]{64}$/.test(token || '')) throw Error('Accesso diretto non configurato per '+worker+'. Nessuna Action avviata.');
  async function ask(fields,headers={},timeout=30000) {
    const url=new URL('https://'+worker+'.roccobot-b90.workers.dev/api/submitted');
    url.search=new URLSearchParams(fields);
    const response=await fetch(url,{headers:{Authorization:'Bearer '+token,...headers},redirect:'error',signal:AbortSignal.timeout(timeout)});
    if (response.status===404) throw Error('Giro inviato o allegato non disponibile.');
    if (response.status===409) throw Error('Il giro è cambiato durante la lettura. Riprova.');
    if (viaProxy && response.status===401)
      throw Error('Nessuna credenziale di rete per '+url.host+' in questo ambiente cloud. Nessuna Action avviata.');
    if (!response.ok) throw Error('Lettura diretta non riuscita (HTTP '+response.status+').');
    return response;
  }
  return {project,ask,get:fields=>ask(fields,{[READ_HEADER]:READ_ROUND})};
}
/*
 * The space the DFs take in Supabase, as the Worker measures it (usage-report.mjs): null when the
 * measure did not succeed, undefined when the Worker online does not make it yet.
 */
export async function readUsage(document) {
  const answer=await (await connect(document).ask({verify:'1',usage:'1'},{},15000)).json();
  if (answer.document!==document) throw Error('Documento inatteso.');
  return answer.usage;
}
export async function readDirect(document,version,verifyOnly) {
  const {project,ask,get}=connect(document);
  if (verifyOnly) {
    if ((await (await ask({verify:'1'})).json()).document!==document) throw Error('Documento inatteso.');
    return;
  }
  const payload=await (await get({version})).json();
  if (payload.schema!==1 || payload.project!==project || !payload.completed || !payload.cloudRevision ||
      (version && version!==payload.version)) throw Error('Giro recuperato non valido.');
  for (const entry of [...Object.values(payload.entries || {}),payload.extra]) {
    for (const file of entry?.images || []) {
      const response=await get({version,file:file.storageKey,revision:payload.cloudRevision});
      const bytes=Buffer.from(await response.arrayBuffer());
      if (bytes.length!==file.size || createHash('sha256').update(bytes).digest('hex')!==file.storageKey)
        throw Error('Allegato del giro incompleto.');
      file.data='data:'+file.type+';base64,'+bytes.toString('base64');
      delete file.storageKey;
    }
  }
  return payload;
}
