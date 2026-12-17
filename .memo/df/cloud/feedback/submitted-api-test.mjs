import assert from 'node:assert/strict';
import {createHash,randomBytes,randomUUID} from 'node:crypto';
import {FEEDBACKS,feedbackOf} from './feedback-name.mjs';
import worker from './worker.mjs';
import {readDirect} from './read-direct.mjs';
import {compareRounds} from './submitted-snapshot.mjs';

const original=globalThis.fetch;
const sha=data=>createHash('sha256').update(data).digest('hex');
for (const name of Object.keys(FEEDBACKS)) {
  const {worker:host,project,sql}=feedbackOf({FEEDBACK_NAME:name});
  const token=randomBytes(32).toString('hex'), revision=randomUUID(), bytes=Buffer.from('test');
  const env={FEEDBACK_NAME:name,OWNER_ID:'1',SUPABASE_URL:'https://test.supabase.co',
    SUPABASE_SECRET_KEY:randomUUID(),DF_READER_SHA256:sha(token)};
  const url='https://'+host+'.roccobot-b90.workers.dev/api/submitted';
  const headers={Authorization:'Bearer '+token};
  const get=(query='',options={headers})=>worker.fetch(new Request(url+query,options),env);
  let queries=0,empty=false,bad=false,proxy=false;
  globalThis.fetch=async (input,init)=>{
    const u=new URL(input);
    // The cloud proxy of Claude Code replaces the Authorization header with the network secret.
    if (proxy && u.origin===new URL(url).origin) init={...init,headers:{Authorization:'Bearer '+token}};
    if (u.origin===new URL(url).origin) return worker.fetch(new Request(input,init),env);
    queries++;
    if (u.pathname.startsWith('/storage/')) return new Response(bad?'oops':bytes);
    assert.equal(u.pathname,'/rest/v1/'+sql+'_history');
    assert.equal(u.searchParams.get('draft->>completed'),'not.is.null');
    assert.equal(u.searchParams.get('owner_id'),'eq.1');
    return Response.json(empty?[]:[{revision,draft:{project,schema:1,version:'1.00',completed:new Date().toISOString(),
      entries:{a:{images:[{storageKey:sha(bytes),type:'image/png',size:bytes.length}]}}}}]);
  };
  assert.equal((await get('',{})).status,401);
  assert.equal((await get('',{headers:{Authorization:'Bearer '+sha(token)}})).status,401);
  assert.equal((await get('',{headers,method:'POST'})).status,405);
  assert.equal((await get('?version=bad')).status,400);
  process.env.DF_READER_TOKEN=token;
  await readDirect(name,'',true);
  assert.equal(queries,0);
  assert.equal((await get('?file='+sha(bytes))).status,409);
  assert.equal((await get('?file='+sha(token)+'&revision='+revision)).status,404);
  const payload=await readDirect(name,'',false);
  assert.equal(payload.cloudRevision,revision);
  assert.equal(payload.entries.a.images[0].data,'data:image/png;base64,dGVzdA==');
  // Claude Code in the cloud: no token in the container, the proxy injects it.
  delete process.env.DF_READER_TOKEN;
  process.env.CLAUDE_CODE_REMOTE='true';
  process.env.NODE_USE_ENV_PROXY='1';
  await assert.rejects(readDirect(name,'',true),/credenziale di rete/);
  proxy=true;
  assert.equal((await readDirect(name,'',false)).cloudRevision,revision);
  proxy=false;
  delete process.env.CLAUDE_CODE_REMOTE;
  delete process.env.NODE_USE_ENV_PROXY;
  process.env.DF_READER_TOKEN=token;
  bad=true;
  await assert.rejects(readDirect(name,'',false),/incompleto/);
  empty=true;
  assert.equal((await get()).status,404);
  /*
   * A round nobody has sent. Filtering the history by version reads every draft ever saved, and the
   * database stops a statement after 8 seconds: the answer was 503 or 404 depending on the day. The
   * round after the latest one sent must be told without that query; one before it still needs it.
   */
  const latest={schema:1,project,version:'2.50',completed:new Date().toISOString(),entries:{},extra:{images:[]}};
  const asked=[];
  globalThis.fetch=async input=>{
    const version=new URL(input).searchParams.get('draft->>version');
    asked.push(version);
    if (!version) return Response.json([{revision,draft:latest}]);
    if (version==='eq.1.40') return Response.json([{revision,draft:{...latest,version:'1.40'}}]);
    return Response.json({code:'57014',message:'canceling statement due to statement timeout'},{status:500});
  };
  for (const later of ['2.51','10.00','3.0.0']) assert.equal((await get('?version='+later)).status,404,later);
  assert.deepEqual(asked,[null,null,null]);
  assert.equal((await (await get('?version=2.50')).json()).version,'2.50');
  assert.equal((await (await get('?version=1.40')).json()).version,'1.40');
  assert.equal((await get('?version=1.30')).status,503);
  // SemVer rounds follow every SlimVer one, and compare number by number.
  latest.version='1.9.0';
  assert.equal((await get('?version=1.10.0')).status,404);
  console.log(name+' OK');
}
for (const [a,b,expected] of [['1.10.0','1.2.0',1],['1.0.0','8.81',1],['2.10','2.90',-1],['1.2.0','1.2.0',0],['1.1','1.0.1',-1]])
  assert.equal(Math.sign(compareRounds(a,b)),expected,a+' '+b);
globalThis.fetch=original;
