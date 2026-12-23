// The agent can read submitted history only. Never accept a document or bucket from the request.
import {submittedSnapshot} from './submitted-snapshot.mjs';
import {feedbackOf} from './feedback-name.mjs';
import {versionPattern} from './versions.mjs';
import {SupabaseStore} from './supabase-store.mjs';
import {usage} from './usage-report.mjs';

const reply=(status,body=null,type='application/json')=>new Response(body,{
  status,headers:{'Cache-Control':'private, no-store','Content-Type':type}
});
/*
 * The round goes only to a request that says it wants it, with this header, which feedback-read.mjs
 * sends: in a cloud session the proxy adds the credential to every request to this address, so a
 * plain `curl` would open the owner's comments before he asks for the reading. A reader from before
 * the header stops on the 428, and never takes the answer for a round.
 */
export const READ_HEADER='X-DF-Read', READ_ROUND='round';
export async function readSubmitted(request,env) {
  const match=/^Bearer ([a-f0-9]{64})$/.exec(request.headers.get('Authorization') || '');
  const expected=env.DF_READER_SHA256;
  if (!match || !/^[a-f0-9]{64}$/.test(expected || '')) return reply(401);
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(match[1]));
  const hash=Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
  let difference=0;
  for (let i=0;i<64;i++) difference|=hash.charCodeAt(i)^expected.charCodeAt(i);
  if (difference) return reply(401);
  if (request.method!=='GET') return reply(405);
  const params=new URL(request.url).searchParams;
  const document=feedbackOf(env).name;
  if (params.get('verify')==='1') {
    if (params.get('usage')!=='1') return reply(200,JSON.stringify({document}));
    // The space taken in Supabase. It hangs from `verify` because a Worker from before it ignores
    // `usage`, and so answers with the name alone and not with the round.
    let measure=null;
    try { measure=await usage(new SupabaseStore(env)); } catch { /* Told as null: the reader says so. */ }
    return reply(200,JSON.stringify({document,usage:measure}));
  }
  if (request.headers.get(READ_HEADER)!==READ_ROUND) return reply(428,JSON.stringify({document,
    error:'Nessun giro letto: serve l\'intestazione '+READ_HEADER+': '+READ_ROUND+', che manda feedback-read.mjs. Se la risposta arriva a feedback-read.mjs, il clone è vecchio: allinealo a GitHub.'}));
  const version=params.get('version') || '';
  if (version && !versionPattern.test(version)) return reply(400);
  try {
    const snapshot=await submittedSnapshot(env,version);
    if (!snapshot) return reply(404);
    const {store,draft,revision,files}=snapshot;
    if (!params.has('file')) return reply(200,JSON.stringify({...draft,cloudRevision:revision}));
    // Do not mix revisions if the owner sends another round during the download.
    if (params.get('revision')!==revision) return reply(409);
    const file=files.find(f=>f.storageKey===params.get('file'));
    if (!file) return reply(404);
    const object=await store.get(store.prefix+'files/'+file.storageKey);
    return object ? reply(200,object.body,'application/octet-stream') : reply(404);
  } catch { return reply(503); }
}
