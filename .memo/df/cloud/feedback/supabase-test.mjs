import assert from 'node:assert/strict';
import {createHmac,createHash} from 'node:crypto';
import worker from './worker.mjs';
import {SupabaseStore} from './supabase-store.mjs';
import {testServer} from './supabase-test-server.mjs';
import {usage,report} from './usage-report.mjs';
import {feedbackOf,PRODUCT_KEY} from './feedback-name.mjs';
const names=feedbackOf();
const fixture=await testServer();
try {
  const env={SUPABASE_URL:fixture.url,SUPABASE_SECRET_KEY:'development-supabase-test-key',OWNER_ID:'10722164',SESSION_SECRET:'development-test-secret',GITHUB_CLIENT_ID:'test-id',GITHUB_CLIENT_SECRET:'test-secret'};
  const body=Buffer.from(JSON.stringify({kind:'session',owner:10722164,exp:Date.now()/1000+3600})).toString('base64url');
  const cookie=`__Host-${PRODUCT_KEY}-session=`+body+'.'+createHmac('sha256',env.SESSION_SECRET).update(body).digest('base64url');
  const origin='https://feedback.example';
  const request=(path,options={})=>new Request(origin+path,{...options,headers:{Cookie:cookie,Origin:origin,...options.headers}});
  const draft={schema:1,project:names.project,version:'3.24',installed:'3.24',device:'test',notes:'Riscontro originale',entries:{},decisions:{},extra:{images:[]}};
  const put=(etag,value=draft)=>worker.fetch(request('/api/feedback',{method:'PUT',headers:{'If-Match':etag},body:JSON.stringify(value)}),env);
  assert.throws(()=>new SupabaseStore({...env,SUPABASE_SECRET_KEY:'sb_secret_invalid_on_http'}));
  assert.equal((await worker.fetch(new Request(origin+'/api/feedback'),env)).status,401);
  const initial=await worker.fetch(request('/api/feedback'),env);
  assert.deepEqual(await initial.json(),{draft:null});
  assert.equal(initial.headers.get('ETag'),'"empty"');
  const created=await put('W/"empty"');assert.equal(created.status,200);
  const firstTag=created.headers.get('ETag');
  assert.equal((await put('W/"empty"')).status,412);
  const concurrent=await Promise.all([put('W/'+firstTag,{...draft,notes:'Dal primo browser'}),put(firstTag,{...draft,notes:'Dal computer'})]);
  assert.deepEqual(concurrent.map(result=>result.status).sort(),[200,412]);
  let latest=await worker.fetch(request('/api/feedback'),env);
  assert.equal((await latest.json()).notes,concurrent[0].status===200 ? 'Dal primo browser' : 'Dal computer');
  const currentTag=latest.headers.get('ETag');
  // 6.29 (H2): the check of the page every 15 seconds asks the database for the revision only.
  let asked=fixture.calls.length;
  const probe=await worker.fetch(request('/api/feedback',{method:'HEAD'}),env);
  assert.equal(probe.headers.get('ETag'),currentTag);
  assert.deepEqual(fixture.calls.slice(asked).map(call=>call.select),['revision']);
  assert.equal((await put(firstTag)).status,412);
  assert.equal((await put('W/'+firstTag)).status,412);
  // A save without attachments asks the storage nothing, and reads the round without the draft.
  asked=fixture.calls.length;
  const later=await put(currentTag,{...draft,version:'4.0.0',installed:''});
  assert.equal(later.status,200);
  assert.deepEqual(fixture.calls.slice(asked).map(call=>[call.path,call.select]),
    [['/rest/v1/'+names.sql+'_drafts','version:draft->>version'],['/rest/v1/rpc/'+names.sql+'_save',null]]);
  // A page of an earlier round left open does not save over the later one.
  assert.equal((await put(later.headers.get('ETag'))).status,409);
  latest=await worker.fetch(request('/api/feedback'),env);
  assert.equal((await latest.json()).version,'4.0.0');
  Object.assign(draft,{version:'4.0.0',installed:''});
  const files=[{name:'originale.svg',type:'image/svg+xml',bytes:Buffer.from('<svg xmlns="http://www.w3.org/2000/svg"><text>Originale</text></svg>')},
    {name:'originale.zip',type:'application/zip',bytes:Buffer.from([80,75,5,6,...Array(18).fill(0)])}];
  for(const file of files) {
    file.storageKey=createHash('sha256').update(file.bytes).digest('hex');
    const upload=()=>worker.fetch(request('/api/files/'+file.storageKey,{method:'PUT',body:file.bytes}),env);
    assert.equal((await upload()).status,204);assert.equal((await upload()).status,204);
    const response=await worker.fetch(request('/api/files/'+file.storageKey),env);
    assert.deepEqual(Buffer.from(await response.arrayBuffer()),file.bytes);
  }
  assert.equal(fixture.files.size,2);
  const withFiles={...draft,extra:{images:files.map(file=>({name:file.name,type:file.type,size:file.bytes.length,storageKey:file.storageKey}))}};
  assert.equal((await put(later.headers.get('ETag'),withFiles)).status,200);
  latest=await worker.fetch(request('/api/feedback'),env);
  const tag=latest.headers.get('ETag');
  assert.deepEqual((await latest.json()).extra.images,withFiles.extra.images);
  const missing=structuredClone(withFiles);missing.extra.images[0].storageKey='0'.repeat(64);
  assert.equal((await put(tag,missing)).status,400);
  const wrongSize=structuredClone(withFiles);wrongSize.extra.images[0].size++;
  assert.equal((await put(tag,wrongSize)).status,400);
  // 6.29 (H1): sixty attachments, one of them in two places, are checked with one listing and no
  // single request; Workers Free refuses the 51st outgoing request of a request.
  const many=[];
  for (let i=0;i<60;i++) {
    const bytes=Buffer.from('allegato '+i), storageKey=createHash('sha256').update(bytes).digest('hex');
    assert.equal((await worker.fetch(request('/api/files/'+storageKey,{method:'PUT',body:bytes}),env)).status,204);
    many.push({name:'schermata-'+i+'.png',type:'image/png',size:bytes.length,storageKey});
  }
  const crowded={...draft,entries:{'0.01-01':{status:'',comment:'',images:many.slice(0,30)},'0.01-02':{status:'',comment:'',images:[...many.slice(30,59),many[0]]}},extra:{images:[many[59]]}};
  let before=fixture.calls.length;
  let saved=await put(tag,crowded);
  assert.equal(saved.status,200);
  const checks=fixture.calls.slice(before).filter(call=>call.path.startsWith('/storage/'));
  assert.deepEqual(checks.map(call=>call.path),['/storage/v1/object/list/'+names.bucket],'one listing, no single checks');
  // A listing that answers in another shape costs the old single checks, never a refused draft.
  fixture.listing='broken';
  before=fixture.calls.length;
  assert.equal((await put(saved.headers.get('ETag'),{...crowded,notes:'ancora'})).status,200);
  assert.equal(fixture.calls.slice(before).filter(call=>call.path.startsWith('/storage/v1/object/info/')).length,60);
  fixture.listing='ok';
  // The measure of the space, with the function of the schema and without it.
  const store=new SupabaseStore(env);
  const measured=await usage(store);
  assert.equal(measured.files,62);
  assert.equal(measured.database.history_rows,Number((await fixture.db.query(`select count(*)::int as count from public.${names.sql}_history`)).rows[0].count));
  assert.deepEqual(report(measured).warnings,[]);
  assert.equal(report({database:{database_bytes:300*1024*1024,history_bytes:1,history_rows:1},buckets:1,files:0,bytes:0}).warnings.length,1);
  assert.equal(report({database:null,buckets:1,files:1,bytes:600*1024*1024}).warnings.length,1);
  // The DFs share the gigabyte of the project: 400 MB in each of two buckets are over half of it,
  // and a bucket that is not a DF's is left out.
  const heavy={length:400*1024*1024};
  fixture.others.set('altro-feedback',new Map([['feedback/v1/'+env.OWNER_ID+'/files/a',heavy]]));
  fixture.others.set('ancora-feedback',new Map([['feedback/v1/'+env.OWNER_ID+'/files/b',heavy]]));
  fixture.others.set('foto',new Map([['feedback/v1/'+env.OWNER_ID+'/files/c',heavy]]));
  const together=await usage(store);
  assert.equal(together.buckets,3);assert.equal(together.files,64);
  assert.equal(together.bytes,measured.bytes+2*heavy.length);
  assert.match(report(together).warnings[0],/oltre metà/);
  fixture.others.clear();
  fixture.usage='missing';
  const partial=await usage(store);
  assert.equal(partial.database,null);assert.equal(partial.files,62);
  assert.match(report(partial).lines[0],/rilancia/);
  fixture.usage='ok';
  assert.equal(fixture.calls.filter(call=>call.authorization!==undefined).length,0);
  assert.equal((await fixture.db.query(`select count(*)::int as count from public.${names.sql}_history`)).rows[0].count,6);
  assert.equal((await worker.fetch(request('/api/feedback'),{...env,SUPABASE_SECRET_KEY:'wrong-key'})).status,503);
  console.log('Supabase: Worker reale, HTTP e PostgreSQL, due scritture concorrenti, revisioni, SVG/ZIP identici, duplicati, riferimenti, chiave solo server ed errori verificati.');
} finally {await fixture.close();}
