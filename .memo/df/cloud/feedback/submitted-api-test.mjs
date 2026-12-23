import assert from 'node:assert/strict';
import {createHash,randomBytes,randomUUID} from 'node:crypto';
import {FEEDBACKS,feedbackOf} from './feedback-name.mjs';
import worker from './worker.mjs';
import {readDirect,readUsage} from './read-direct.mjs';
import {READ_HEADER,READ_ROUND} from './submitted-api.mjs';
import {compareRounds} from './submitted-snapshot.mjs';
import {semverOnly} from './versions.mjs';

const original=globalThis.fetch;
const sha=data=>createHash('sha256').update(data).digest('hex');
for (const name of Object.keys(FEEDBACKS)) {
  const {worker:host,project,sql}=feedbackOf({FEEDBACK_NAME:name});
  const token=randomBytes(32).toString('hex'), revision=randomUUID(), bytes=Buffer.from('test');
  const env={FEEDBACK_NAME:name,OWNER_ID:'1',SUPABASE_URL:'https://test.supabase.co',
    SUPABASE_SECRET_KEY:randomUUID(),DF_READER_SHA256:sha(token)};
  const url='https://'+host+'.roccobot-b90.workers.dev/api/submitted';
  const plain={Authorization:'Bearer '+token}, headers={...plain,[READ_HEADER]:READ_ROUND};
  const get=(query='',options={headers})=>worker.fetch(new Request(url+query,options),env);
  let queries=0,empty=false,bad=false,proxy=false;
  globalThis.fetch=async (input,init)=>{
    const u=new URL(input);
    // The cloud proxy of Claude Code replaces the Authorization header with the network secret.
    if (proxy && u.origin===new URL(url).origin) init={...init,headers:{...init.headers,Authorization:'Bearer '+token}};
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
  /*
   * The credential alone does not open the round: a plain request, as the cloud proxy signs every
   * one, and the requests of a reader from before the header get the document's name and the reason,
   * without a question to the archive. Not a 200, or that reader would look for a round in it.
   */
  for (const query of ['','?version=1.00','?file='+sha(bytes)+'&revision='+revision]) {
    const refused=await get(query,{headers:plain});
    assert.equal(refused.status,428);
    const {document,error,...rest}=await refused.json();
    assert.equal(document,name);
    assert.match(error,/Nessun giro letto/);
    assert.deepEqual(rest,{});
  }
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
   * The space in Supabase, for the reader: the same credential, no header and no round in the
   * answer. A measure that does not succeed is told and not thrown, and a Worker from before it
   * answers with the name alone.
   */
  const folder='feedback/v1/1/files', asks=[];
  let broken=false,old=false;
  globalThis.fetch=async (input,init)=>{
    const u=new URL(input);
    if (u.origin===new URL(url).origin) {
      if (old) return Response.json({document:name});
      return worker.fetch(new Request(input,init),env);
    }
    asks.push(u.pathname);
    if (broken) return Response.json({message:'no'},{status:500});
    if (u.pathname==='/rest/v1/rpc/'+sql+'_usage') return Response.json({history_rows:2,history_bytes:10,database_bytes:300});
    if (u.pathname==='/storage/v1/bucket') return Response.json([{id:'uno-feedback'},{id:'due-feedback'},{id:'altro'}]);
    assert.equal(JSON.parse(init.body).prefix,folder);
    return Response.json([{name:'a',metadata:{size:u.pathname.endsWith('/uno-feedback') ? 5 : 7}}]);
  };
  assert.equal((await get('?verify=1&usage=1',{})).status,401);
  assert.equal(asks.length,0);
  assert.deepEqual(await readUsage(name),{database:{history_rows:2,history_bytes:10,database_bytes:300},buckets:2,files:2,bytes:12});
  assert(!asks.some(path=>path.includes('_history')),'the measure must not read a round');
  broken=true;
  assert.equal(await readUsage(name),null);
  old=true;
  assert.equal(await readUsage(name),undefined);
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
for (const [a,b,expected] of [['1.10.0','1.2.0',1],['1.0.0','8.81',semverOnly ? -1 : 1],['2.10','2.90',-1],['1.2.0','1.2.0',0],
  // Two numbers are SemVer without the patch where SlimVer was never used, SlimVer elsewhere.
  ['1.1','1.0.1',semverOnly ? 1 : -1],['1.17','1.16.0',semverOnly ? 1 : -1],['1.10','1.9',semverOnly ? 1 : -1],['1.1','1.1.0',semverOnly ? 0 : -1]])
  assert.equal(Math.sign(compareRounds(a,b)),expected,a+' '+b);
globalThis.fetch=original;
