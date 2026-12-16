import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import worker from './worker.mjs';
import {waitForDocument} from './document-ready.mjs';
import {FEEDBACKS,feedbackOf,setupFor,PRODUCT,PRODUCT_KEY} from './feedback-name.mjs';
import {roundExamples} from './versions.mjs';
class Bucket {
  objects = new Map();
  async head(key) { const value=this.objects.get(key); return value ? {size:value.bytes.length,etag:value.etag,httpEtag:'"'+value.etag+'"'} : null; }
  async sizes(keys) { const found=new Map(); for (const key of keys) { const value=await this.head(key); if (value) found.set(key,value.size); } return found; }
  async get(key) { const value=this.objects.get(key); return value ? {...await this.head(key),body:new Response(value.bytes).body} : null; }
  async put(key,body,options={}) {
    const existing=await this.head(key), condition=options.onlyIf;
    if (condition?.etagDoesNotMatch === '*' && existing || condition?.etagMatches && existing?.etag !== condition.etagMatches) return null;
    const bytes=typeof body==='string' ? Buffer.from(body) : Buffer.from(body);
    const etag=createHash('sha256').update(bytes).digest('hex');
    this.objects.set(key,{bytes,etag});return this.head(key);
  }
}
const env={FEEDBACK:new Bucket(),OWNER_ID:'10722164',SESSION_SECRET:'unit-test-secret-never-used-in-production',GITHUB_CLIENT_ID:'test-id',GITHUB_CLIENT_SECRET:'test-secret',ASSETS:{fetch:async()=>new Response('public page')}};
const origin='https://feedback.example';
const request=(path,options={})=>new Request(origin+path,options);
// The private API can be ready before the static page at the same address.
const pageHTML = readFileSync(new URL('../../publish/' + feedbackOf().page + '.html', import.meta.url), 'utf8');
const stale = pageHTML.replace('"version":', '"older-version":');
assert.notEqual(stale, pageHTML);
const instant = async () => {};
const pagesToServe = [new Response(null, {status:404}), new Response('unrelated page'),
                      new Response(stale), new Response(pageHTML)];
let privateChecks = 0;
await waitForDocument(origin, pageHTML, async url => {
  if (url === origin + '/api/feedback') {
    privateChecks++;
    return new Response(null, {status:401});
  }
  assert.equal(url, origin + '/feedback');
  return pagesToServe.shift();
}, instant);
assert.equal(privateChecks, 4);
assert.equal(pagesToServe.length, 0);
await assert.rejects(waitForDocument(origin, pageHTML, async () => new Response(null, {status:200}), instant),
                     /bozza deve essere protetta/);
await assert.rejects(waitForDocument(origin, pageHTML, async url => new Response(null,
  {status:url.endsWith('/api/feedback') ? 401 : 503}), instant), /HTTP 503/);
await assert.rejects(waitForDocument(origin, pageHTML, async url => url.endsWith('/api/feedback')
  ? new Response(null, {status:401}) : new Response(stale), instant), /documento diverso/);

await assert.rejects(waitForDocument(origin, pageHTML, async () => new Response(null, {status:403}), instant),
                     /atteso 401/);
// The pauses grow with the attempts, so a slow deployment has minutes, not seconds.
const waits = [];
await assert.rejects(waitForDocument(origin, pageHTML, async () => new Response(null, {status:503}),
                                     async (reason, attempt) => { waits.push(attempt); }), /HTTP 503/);
assert.deepEqual(waits, Array.from({length:23}, (_, index) => index + 1));
const realFetch=globalThis.fetch;
let profileId=10722164;
let profileLogin='Roccobot';
globalThis.fetch=async url=> {
  if (url==='https://github.com/login/oauth/access_token') return Response.json({access_token:'test-token'});
  if (url==='https://api.github.com/user') return Response.json({id:profileId,login:profileLogin});
  throw Error('Unexpected external request');
};
try {
  assert.equal((await worker.fetch(request('/api/feedback'),env)).status,401);
  assert.equal((await worker.fetch(request('/feedback'),env)).status,200);
  // 6.29 (H23): a file with `?v=` never changes, the page itself is asked again every time.
  assert.equal((await worker.fetch(request('/feedback.css?v=0123456789'),env)).headers.get('Cache-Control'),'public, max-age=31536000, immutable');
  assert.equal((await worker.fetch(request('/feedback'),env)).headers.get('Cache-Control'),null);
  const config=await (await worker.fetch(request('/feedback-cloud-config.js'),env)).text();
  assert(!config.includes('test-secret') && config.includes('/api/feedback'));
  assert.equal((await worker.fetch(request('/api/feedback'),{...env,SESSION_SECRET:null})).status,503);
  const login=await worker.fetch(request('/auth/login'),env);
  const state=new URL(login.headers.get('Location')).searchParams.get('state');
  const stateCookie=login.headers.get('Set-Cookie').split(';')[0];
  assert.equal((await worker.fetch(request('/auth/callback?state=invalid&code=test',{headers:{Cookie:stateCookie}}),env)).status,400);
  profileId=999;
  assert.equal((await worker.fetch(request('/auth/callback?state='+state+'&code=test',{headers:{Cookie:stateCookie}}),env)).status,403);
  profileId=10722164;
  const callback=await worker.fetch(request('/auth/callback?state='+state+'&code=test',{headers:{Cookie:stateCookie}}),env);
  assert.equal(callback.status,302);
  const signedCookie=callback.headers.getSetCookie().find(value=>value.startsWith(`__Host-${PRODUCT_KEY}-session=`));
  assert(signedCookie.includes('HttpOnly') && signedCookie.includes('Secure') && signedCookie.includes('SameSite=Lax'));
  const sessionCookie=signedCookie.split(';')[0];
  const authenticated=(path,options={})=>request(path,{...options,headers:{Cookie:sessionCookie,Origin:origin,...options.headers}});
  assert.deepEqual(await (await worker.fetch(authenticated('/auth/me'),env)).json(),{authenticated:true,username:'Roccobot'});
  assert.deepEqual(await (await worker.fetch(request('/auth/me'),env)).json(),{authenticated:false,username:null});
  assert.equal((await worker.fetch(request('/api/feedback',{headers:{Cookie:sessionCookie+'tampered'}}),env)).status,401);
  const realNow=Date.now;
  try {
    Date.now=()=>realNow()+8*86400*1000;
    assert.equal((await worker.fetch(authenticated('/api/feedback'),env)).status,401);
    // A session in use renews itself (2026-10-06): not within a day of the last renewal, then
    // with a fresh week, until the cap from the login.
    Date.now=()=>realNow()+3600*1000;
    assert(!(await worker.fetch(authenticated('/api/feedback'),env)).headers.getSetCookie().length);
    Date.now=()=>realNow()+6*86400*1000;
    const renewed=(await worker.fetch(authenticated('/api/feedback'),env)).headers.getSetCookie().find(value=>value.startsWith(`__Host-${PRODUCT_KEY}-session=`));
    assert(renewed && renewed.includes('HttpOnly') && renewed.includes('Max-Age=604800'));
    const renewedCookie=renewed.split(';')[0];
    Date.now=()=>realNow()+12*86400*1000;
    assert.equal((await worker.fetch(request('/api/feedback',{headers:{Cookie:renewedCookie}}),env)).status,200);
    assert.equal((await worker.fetch(request('/api/feedback',{headers:{Cookie:sessionCookie}}),env)).status,401);
    let rolling=renewedCookie;
    for (let day=12; day<=66; day+=5) {
      Date.now=()=>realNow()+day*86400*1000;
      const next=(await worker.fetch(request('/api/feedback',{headers:{Cookie:rolling}}),env)).headers.getSetCookie().find(value=>value.startsWith(`__Host-${PRODUCT_KEY}-session=`));
      if (next) rolling=next.split(';')[0];
    }
    Date.now=()=>realNow()+70*86400*1000;
    assert.equal((await worker.fetch(request('/api/feedback',{headers:{Cookie:rolling}}),env)).status,401,'the session must end at the cap from the login');
  } finally { Date.now=realNow; }
  const initial=await worker.fetch(authenticated('/api/feedback'),env);
  assert.equal(initial.headers.get('ETag'),'"empty"');
  assert.deepEqual(await initial.json(),{draft:null});
  const draft={schema:1,project:feedbackOf().project,version:'3.24',installed:'3.24',device:'test',notes:'**note**',entries:{'3.14-03':{status:'',comment:'*commento*',images:[]}},decisions:{},extra:{images:[]}};
  const put=(etag,value=draft)=>worker.fetch(authenticated('/api/feedback',{method:'PUT',headers:{'If-Match':etag,'Content-Type':'application/json'},body:JSON.stringify(value)}),env);
  assert.equal((await worker.fetch(authenticated('/api/feedback',{method:'PUT',headers:{Origin:'https://other.example','If-Match':'"empty"'},body:JSON.stringify(draft)}),env)).status,403);
  assert.equal((await worker.fetch(authenticated('/api/feedback',{method:'PUT',body:JSON.stringify(draft)}),env)).status,428);
  const created=await put('"empty"');assert.equal(created.status,200);
  const firstTag=created.headers.get('ETag');
  assert.equal((await put('"empty"')).status,412);
  // The write must keep its precondition even if the request arrives without If-Match.
  const putWithoutIfMatch=etag=>worker.fetch(authenticated('/api/feedback',{method:'PUT',
    headers:{'X-Feedback-Revision':etag,'Content-Type':'application/json'},
    body:JSON.stringify({...draft,notes:'**nuove note**'})}),env);
  assert.equal((await putWithoutIfMatch(firstTag)).status,200);
  assert.equal((await putWithoutIfMatch(firstTag)).status,412);
  assert.equal((await put(firstTag)).status,412);
  // 6.29 (H5): containers that are not objects, keys of another shape and a choice past its cap.
  for (const broken of [{...draft,entries:5},{...draft,decisions:true},{...draft,entries:{x:draft.entries['3.14-03']}},
    {...draft,decisions:{'d-prova':{choice:'A'.repeat(101),comment:''}}},{...draft,decisions:{prova:{choice:'A1',comment:''}}},
    {...draft,version:'abc'},{...draft,installed:roundExamples.invalid[0]},{...draft,entries:{[roundExamples.invalid[0]+'-01']:draft.entries['3.14-03']}}])
    assert.equal((await put(firstTag,broken)).status,400,JSON.stringify(broken).slice(0,80));
  // A SemVer round and its tests are saved, and so is a round not yet confirmed.
  const semver={...draft,version:'1.0.0',installed:'',notes:'**nuove note**',entries:{'1.0.0-01':draft.entries['3.14-03']}};
  const current=(await worker.fetch(authenticated('/api/feedback'),env)).headers.get('ETag');
  const saved=await put(current,semver);assert.equal(saved.status,200,'Una bozza del giro 1.0.0 è rifiutata');
  const back={...draft,notes:'**nuove note**'};
  assert.equal((await put(saved.headers.get('ETag'),back)).status,200);
  let latest=await worker.fetch(authenticated('/api/feedback'),env);
  let etag=latest.headers.get('ETag');assert.equal((await latest.json()).notes,'**nuove note**');
  const bytes=Buffer.from('Original ZIP/SVG bytes for storage integrity');
  const digest=createHash('sha256').update(bytes).digest('hex');
  assert.equal((await worker.fetch(authenticated('/api/files/'+digest,{method:'PUT',body:bytes}),env)).status,204);
  assert.equal((await worker.fetch(authenticated('/api/files/'+digest,{method:'PUT',body:bytes}),env)).status,204);
  assert.equal((await worker.fetch(authenticated('/api/files/'+digest,{method:'PUT',body:'changed'}),env)).status,400);
  assert.equal((await worker.fetch(authenticated('/api/files/'+digest,{method:'PUT',body:Buffer.alloc(8*1024*1024+1)}),env)).status,413);
  const downloaded=await worker.fetch(authenticated('/api/files/'+digest),env);
  assert.equal(downloaded.headers.get('Content-Type'),'application/octet-stream');
  assert.deepEqual(Buffer.from(await downloaded.arrayBuffer()),bytes);
  const withFiles=structuredClone(draft);withFiles.extra.images.push({name:'originale.zip',type:'application/zip',size:bytes.length,storageKey:digest});
  assert.equal((await put(etag,withFiles)).status,200);
  latest=await worker.fetch(authenticated('/api/feedback'),env);etag=latest.headers.get('ETag');
  assert.equal((await put(etag,{...withFiles,extra:{images:[{...withFiles.extra.images[0],storageKey:'0'.repeat(64)}]}})).status,400);
  assert.equal((await put(etag,{...withFiles,extra:{images:[{...withFiles.extra.images[0],data:'data:application/zip;base64,AA=='}]}})).status,400);
  // Scaffale (2026-11-08): EPUB, CBZ, CBR, RAR and Markdown are saved like a ZIP; Bobina (2026-11-13):
  // JSON, MP4 and plain text too. A type outside the list is refused.
  for (const type of ['application/epub+zip','application/vnd.comicbook+zip','application/vnd.comicbook-rar','application/vnd.rar','text/markdown',
    'application/json','video/mp4','text/plain','application/pdf']) {
    assert.equal((await put(etag,{...withFiles,extra:{images:[{...withFiles.extra.images[0],type}]}})).status,200,type);
    latest=await worker.fetch(authenticated('/api/feedback'),env);etag=latest.headers.get('ETag');
  }
  assert.equal((await put(etag,{...withFiles,extra:{images:[{...withFiles.extra.images[0],type:'video/quicktime'}]}})).status,400);
  // Every name of the service comes from feedback-name.mjs. They are the names the Worker is
  // deployed with and the ones the setup script creates; the page /feedback serves is the
  // document's own; a draft of another project is refused, and an unknown document stops the
  // service. The project's first word is the product: the page derives its own names from it.
  const names=feedbackOf();
  assert.equal(names.name,Object.keys(FEEDBACKS)[0]);
  assert.equal(names.project.split(' ')[0].toLowerCase(),PRODUCT_KEY);
  assert.equal(PRODUCT_KEY,PRODUCT.toLowerCase());
  assert.deepEqual([names.worker,names.bucket,names.sql,names.page],[names.name+'-feedback',names.name+'-feedback',names.name.replace(/-/g,'_')+'_feedback','feedback']);
  assert.equal(readFileSync(new URL('./wrangler.toml',import.meta.url),'utf8').match(/^name = "([^"]+)"/m)?.[1],names.worker);
  const setup=readFileSync(new URL('./supabase-setup.sql',import.meta.url),'utf8');
  for (const created of [`public.${names.sql}_drafts`,`public.${names.sql}_history`,`public.${names.sql}_save(`,`public.${names.sql}_usage(`,`'${names.bucket}'`])
    assert(setup.includes(created),created);
  assert.equal(setupFor(setup,names.name),setup);
  const pages=[];
  const pageAssets={fetch:async asked=>{pages.push(new URL(asked.url).pathname);return new Response('public page');}};
  await worker.fetch(request('/feedback'),{...env,ASSETS:pageAssets});
  assert.deepEqual(pages,['/feedback']);
  latest=await worker.fetch(authenticated('/api/feedback'),env);etag=latest.headers.get('ETag');
  assert.equal((await put(etag,{...draft,project:'Altro progetto'})).status,400);
  assert.equal((await worker.fetch(request('/feedback'),{...env,FEEDBACK_NAME:'altro'})).status,503);
  // Every other document of the product (Aomidori's Android): the same Worker with FEEDBACK_NAME
  // serves its own page at /feedback, and takes only drafts of its own project.
  for (const other of Object.keys(FEEDBACKS).filter(name=>name!==names.name)) {
    const own=feedbackOf({FEEDBACK_NAME:other});
    pages.length=0;
    const second={...env,FEEDBACK:new Bucket(),FEEDBACK_NAME:other,ASSETS:pageAssets};
    await worker.fetch(request('/feedback'),second);
    await worker.fetch(request('/feedback'),{...env,ASSETS:pageAssets});
    assert.deepEqual(pages,['/'+own.page,'/feedback']);
    // Each Worker answers 404 to the other document's page, which only its own Worker can save.
    for (const path of ['/'+own.page,'/'+own.page+'.html'])
      assert.equal((await worker.fetch(request(path),{...env,ASSETS:pageAssets})).status,404,path);
    assert.equal((await worker.fetch(request('/'+names.page+'.html'),second)).status,404);
    assert.equal((await worker.fetch(request('/feedback'),second)).status,200);
    pages.length=0;
    const secondPut=(value,tag='"empty"')=>worker.fetch(authenticated('/api/feedback',{method:'PUT',headers:{'If-Match':tag,'Content-Type':'application/json'},body:JSON.stringify(value)}),second);
    assert.equal((await secondPut(draft)).status,400);
    // The tablet is an optional string: refused when it is anything else.
    assert.equal((await secondPut({...draft,project:own.project,tablet:5})).status,400);
    const round=roundExamples.valid[0];
    const previous={...draft,project:own.project,version:round,installed:round,tablet:'Pixel Tablet, Android 17',
      entries:{[round+'-01']:draft.entries['3.14-03']}};
    const previousSave=await secondPut(previous);
    assert.equal(previousSave.status,200);
    const currentRound={...previous,version:'1.0.0',installed:'',entries:{...previous.entries,
      '1.0.0-01':{status:'Tutto OK',comment:'Prova SemVer',images:[]}}};
    const currentSave=await secondPut(currentRound,previousSave.headers.get('ETag'));
    assert.equal(currentSave.status,200,other+' 1.0.0 must save SemVer test IDs');
    const freshHead=await worker.fetch(authenticated('/api/feedback',{method:'HEAD'}),second);
    assert.notEqual(freshHead.headers.get('ETag'),previousSave.headers.get('ETag'));
    assert.equal(freshHead.headers.get('ETag'),currentSave.headers.get('ETag'));
    const synchronized=await worker.fetch(authenticated('/api/feedback'),second);
    assert.deepEqual((await synchronized.json()).entries,currentRound.entries);
    assert.equal((await worker.fetch(request('/feedback'),{...second,FEEDBACK_NAME:'altro'})).status,503);
  }
  assert.equal((await worker.fetch(authenticated('/auth/logout',{method:'POST'}),env)).status,204);
  console.log('Worker: OAuth del proprietario, cookie riservati, origini, versione atomica, conflitti, allegati identici, limiti e configurazione verificati.');
} finally { globalThis.fetch=realFetch; }
