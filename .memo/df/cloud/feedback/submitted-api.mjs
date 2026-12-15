// The agent can read submitted history only. Never accept a document or bucket from the request.
import {submittedSnapshot} from './submitted-snapshot.mjs';
import {feedbackOf} from './feedback-name.mjs';
import {versionPattern} from './versions.mjs';

const reply=(status,body=null,type='application/json')=>new Response(body,{
  status,headers:{'Cache-Control':'private, no-store','Content-Type':type}
});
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
  if (params.get('verify')==='1') return reply(200,JSON.stringify({document:feedbackOf(env).name}));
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
