import {readSubmitted} from './submitted-api.mjs';
import {compareRounds} from './submitted-snapshot.mjs';
import {documentData} from './document-ready.mjs';
// Private single-owner feedback storage; GitHub OAuth requests only the public profile.
import {SupabaseStore} from './supabase-store.mjs';
import {ATTACHMENT_TYPES} from './attachment-types.mjs';
import {versionPattern,testIdPattern} from './versions.mjs';
import {FEEDBACKS,feedbackOf,PRODUCT,PRODUCT_KEY} from './feedback-name.mjs';
const MAX_FILE = 8 * 1024 * 1024, MAX_TOTAL = 20 * 1024 * 1024;
const SESSION = `__Host-${PRODUCT_KEY}-session`, STATE = `__Host-${PRODUCT_KEY}-state`;
const json = (body, status = 200, extra = {}) => new Response(JSON.stringify(body), {status, headers: {'Content-Type':'application/json', 'Cache-Control':'no-store', ...extra}});
const cookie = (name, value, age) => `${name}=${value}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${age}`;
const encoder = new TextEncoder();
const b64 = bytes => btoa(String.fromCharCode(...bytes)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
const un64 = text => Uint8Array.from(atob(text.replace(/-/g,'+').replace(/_/g,'/')), c => c.charCodeAt(0));
const cookies = request => Object.fromEntries((request.headers.get('Cookie') || '').split(';').map(part => part.trim().split('=')));
async function key(env) {
  return crypto.subtle.importKey('raw',encoder.encode(env.SESSION_SECRET),{name:'HMAC',hash:'SHA-256'},false,['sign','verify']);
}
async function sign(env, data) {
  const body = b64(encoder.encode(JSON.stringify(data)));
  return body + '.' + b64(new Uint8Array(await crypto.subtle.sign('HMAC',await key(env),encoder.encode(body))));
}
async function verified(env, value) {
  try {
    const [body, signature, extra] = (value || '').split('.');
    if (extra || !body || !signature || !await crypto.subtle.verify('HMAC',await key(env),un64(signature),encoder.encode(body))) return null;
    const data = JSON.parse(new TextDecoder().decode(un64(body)));
    return data.exp > Date.now()/1000 ? data : null;
  } catch { return null; }
}
async function sessionData(request, env) {
  const data = await verified(env,cookies(request)[SESSION]);
  return data?.kind === 'session' && String(data.owner) === String(env.OWNER_ID) ? data : null;
}
async function authorized(request, env) {
  return Boolean(await sessionData(request,env));
}
/*
 * The session renews itself while it is used, since 2026-10-06 (the owner's draft was lost the
 * day a seven-day session expired in the middle of a round). A request at least a day after the
 * last renewal gets a fresh week, that never goes past the cap from the GitHub login: there the
 * owner signs in again.
 */
const SESSION_DAYS = 7, RENEW_AFTER = 86400, SESSION_CAP = 60*86400;
async function renewal(request, env) {
  try {
    const session = await sessionData(request,env);
    if (!session) return null;
    const now = Date.now()/1000, since = session.since ?? now;
    const exp = Math.min(now+SESSION_DAYS*86400,since+SESSION_CAP);
    // In the last week before the cap there is nothing to add.
    if (session.exp - now > SESSION_DAYS*86400 - RENEW_AFTER || exp <= session.exp) return null;
    return cookie(SESSION,await sign(env,{...session,since,exp}),Math.floor(exp-now));
  } catch { return null; }
}
const root = env => `feedback/v1/${env.OWNER_ID}/`;
const redirect = (location, setCookie) => new Response(null,{status:302,headers:{Location:location,'Set-Cookie':setCookie,'Cache-Control':'no-store'}});
function storageKey(value) { return typeof value === 'string' && /^[a-f0-9]{64}$/.test(value); }
function draftFiles(draft) {
  return [...Object.values(draft.entries || {}),draft.extra || {images:[]}].flatMap(entry => entry.images || []);
}
function validDraft(draft, project) {
  if (!draft || draft.schema !== 1 || draft.project !== project || typeof draft.version !== 'string' || !draft.entries || !draft.decisions || !draft.extra) return false;
  // Plain objects with keys of a known shape and bounded fields, since 6.29 (H5): until 6.28
  // `entries: 5` passed, because Object.values(5) is empty, and a choice had no length cap.
  const record = value => value && typeof value === 'object' && !Array.isArray(value);
  if (!record(draft.entries) || !record(draft.decisions) || !record(draft.extra)) return false;
  // The ids of the tests and the round, in the product's scheme (versions.mjs). `installed` is
  // empty until the user confirms the round.
  if (!Object.keys(draft.entries).every(id => testIdPattern.test(id))) return false;
  if (!versionPattern.test(draft.version) || (draft.installed !== '' && !versionPattern.test(draft.installed))) return false;
  if (!Object.keys(draft.decisions).every(id => /^d-[a-z0-9-]+$/.test(id))) return false;
  for (const field of ['version','installed','device','notes']) if (typeof draft[field] !== 'string' || draft[field].length > 100000) return false;
  // The tablet, optional: only a DF with one names it, and drafts from before it have none.
  if (draft.tablet !== undefined && (typeof draft.tablet !== 'string' || draft.tablet.length > 100000)) return false;
  for (const entry of Object.values(draft.entries)) {
    if (!entry || !['','Tutto OK','Accettabile','Non approvato'].includes(entry.status) || typeof entry.comment !== 'string' || entry.comment.length > 100000 || !Array.isArray(entry.images) || entry.images.length > 30) return false;
  }
  for (const entry of Object.values(draft.decisions)) if (!entry || typeof entry.choice !== 'string' || entry.choice.length > 100 || typeof entry.comment !== 'string' || entry.comment.length > 100000) return false;
  if (draft.labels !== undefined) {
    if (!draft.labels || typeof draft.labels !== 'object' || Array.isArray(draft.labels) || Object.keys(draft.labels).length > 200) return false;
    for (const [id, entry] of Object.entries(draft.labels)) {
      if (!/^e-[A-Za-z0-9._-]+$/.test(id) || !entry || typeof entry.revision !== 'string' || entry.revision.length > 100000) return false;
    }
  }
  if (!Array.isArray(draft.extra.images) || draft.extra.images.length > 30) return false;
  const files = draftFiles(draft);
  return files.every(file => file && storageKey(file.storageKey) && typeof file.name === 'string' && file.name.length <= 1000 && ATTACHMENT_TYPES.includes(file.type) && Number.isInteger(file.size) && file.size > 0 && file.size <= MAX_FILE && !('data' in file)) && files.reduce((sum,file) => sum+file.size,0) <= MAX_TOTAL;
}
/*
 * The round of the page this Worker serves. A draft goes back to an earlier round only from there:
 * that is a document published by mistake and taken back, while any other page of an earlier round
 * is an old one left open.
 */
async function publishedRound(url, env) {
  try {
    const page = await env.ASSETS.fetch(new Request(new URL('/'+feedbackOf(env).page,url)));
    return JSON.parse(documentData(await page.text())).version;
  } catch { return null; }
}
async function handle(request, env) {
  const url = new URL(request.url), path = url.pathname;
  if (path === '/api/submitted') return readSubmitted(request,env);
  const ready = env.SESSION_SECRET && env.GITHUB_CLIENT_ID && env.GITHUB_CLIENT_SECRET && env.OWNER_ID
    && (env.FEEDBACK || env.SUPABASE_URL && env.SUPABASE_SECRET_KEY);
  if (path === '/feedback-cloud-config.js') return new Response('window.feedbackCloudConfig = '+JSON.stringify({endpoint:'/api/feedback',files:'/api/files/',login:'/auth/login',logout:'/auth/logout',account:'/auth/me'})+';', {headers:{'Content-Type':'application/javascript','Cache-Control':'no-store'}});
  if (!path.startsWith('/auth/') && !path.startsWith('/api/')) {
    // /feedback is the document's own page (feedback-name.mjs), in publish/.
    const {name, page} = feedbackOf(env);
    // Another document's page (the Android DF on the Mac's Worker) is not served: its drafts would
    // be refused here, so it answers 404 and the reader goes to that document's own Worker.
    if (path !== '/feedback' && Object.entries(FEEDBACKS).some(([other, feedback]) => other !== name
        && (path === '/' + feedback.page || path === '/' + feedback.page + '.html')))
      return new Response('Pagina non trovata.', {status:404, headers:{'Content-Type':'text/plain; charset=utf-8'}});
    const asset = await env.ASSETS.fetch(path === '/feedback' ? new Request(new URL('/'+page+url.search,url),request) : request);
    // Since 6.29 (H23 of the 6.25 review): a `?v=` is the start of the file's own hash, so that
    // address never changes content. Until 6.28 every opening asked for some twenty files again.
    // ⚠️ Only when the hash is the content's: while a deployment spreads, a location can still answer
    // the new address with the old file, and the browser would keep it for a year.
    const version = url.searchParams.get('v');
    if (version === null || request.method !== 'GET' || asset.status !== 200) return asset;
    const bytes = await asset.arrayBuffer();
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),byte => byte.toString(16).padStart(2,'0')).join('');
    const checked = new Response(bytes,asset);
    checked.headers.set('Cache-Control',/^[0-9a-f]{10,64}$/.test(version) && hash.startsWith(version) ? 'public, max-age=31536000, immutable' : 'no-store');
    return checked;
  }
  if (!ready) return json({error:'Servizio cloud non configurato.'},503);
  const store = env.FEEDBACK || new SupabaseStore(env);
  if (path === '/auth/login' && request.method === 'GET') {
    const state = await sign(env,{kind:'state',nonce:crypto.randomUUID(),exp:Date.now()/1000+600});
    const destination = new URL('https://github.com/login/oauth/authorize');
    destination.search = new URLSearchParams({client_id:env.GITHUB_CLIENT_ID,redirect_uri:url.origin+'/auth/callback',state});
    return redirect(destination.href,cookie(STATE,state,600));
  }
  if (path === '/auth/callback' && request.method === 'GET') {
    const state = url.searchParams.get('state'), signed = await verified(env,state);
    if (!state || state !== cookies(request)[STATE] || signed?.kind !== 'state' || !url.searchParams.get('code')) return json({error:'Accesso scaduto o non valido. Riprova.'},400);
    const tokenResponse = await fetch('https://github.com/login/oauth/access_token',{method:'POST',headers:{Accept:'application/json','Content-Type':'application/json'},body:JSON.stringify({client_id:env.GITHUB_CLIENT_ID,client_secret:env.GITHUB_CLIENT_SECRET,code:url.searchParams.get('code'),redirect_uri:url.origin+'/auth/callback'})});
    if (!tokenResponse.ok) return json({error:'Accesso GitHub non disponibile.'},502);
    const token = await tokenResponse.json();
    if (!token.access_token) return json({error:'Accesso GitHub non riuscito.'},401);
    const profileResponse = await fetch('https://api.github.com/user',{headers:{Authorization:'Bearer '+token.access_token,'User-Agent':PRODUCT+'-feedback',Accept:'application/vnd.github+json'}});
    if (!profileResponse.ok) return json({error:'Identità GitHub non verificabile.'},502);
    const profile = await profileResponse.json();
    if (String(profile.id) !== String(env.OWNER_ID)) return json({error:'Questo documento è riservato al proprietario.'},403);
    if (typeof profile.login !== 'string' || !/^[A-Za-z0-9-]{1,39}$/.test(profile.login)) return json({error:'Nome utente GitHub non verificabile.'},502);
    const session = await sign(env,{kind:'session',owner:profile.id,username:profile.login,since:Date.now()/1000,exp:Date.now()/1000+SESSION_DAYS*86400});
    const response = redirect('/feedback',cookie(SESSION,session,SESSION_DAYS*86400));
    response.headers.append('Set-Cookie',cookie(STATE,'',0));
    return response;
  }
  if (path === '/auth/me' && request.method === 'GET') {
    const session = await sessionData(request,env);
    return json({authenticated:Boolean(session),username:session?.username || null});
  }
  if (!await authorized(request,env)) return json({error:'Accedi con GitHub per usare il salvataggio cloud.'},401);
  if (!['GET','HEAD'].includes(request.method) && request.headers.get('Origin') !== url.origin) return json({error:'Origine non autorizzata.'},403);
  if (path === '/auth/logout' && request.method === 'POST') return new Response(null,{status:204,headers:{'Set-Cookie':cookie(SESSION,'',0),'Cache-Control':'no-store'}});
  if (path === '/api/feedback') {
    if (['GET','HEAD'].includes(request.method)) {
      // A HEAD asks only for the revision, since 6.29: see SupabaseStore.revision.
      const object = request.method === 'HEAD' ? await store.head(root(env)+'current.json') : await store.get(root(env)+'current.json');
      if (!object) return json({draft:null},200,{ETag:'"empty"'});
      const headers = {'Content-Type':'application/json','Cache-Control':'no-store',ETag:object.httpEtag};
      return new Response(request.method === 'HEAD' ? null : object.body,{headers});
    }
    if (request.method === 'PUT') {
      const length = Number(request.headers.get('Content-Length') || 0);
      if (length > 8*1024*1024) return json({error:'Documento troppo grande.'},413);
      const text = await request.text();
      if (encoder.encode(text).length > 8*1024*1024) return json({error:'Documento troppo grande.'},413);
      let draft;
      try { draft = JSON.parse(text); } catch { return json({error:'JSON non valido.'},400); }
      if (!validDraft(draft,feedbackOf(env).project)) return json({error:'Documento non valido.'},400);
      // A draft references only fully uploaded immutable files belonging to this owner. Since 6.29
      // the keys are checked once each and together (`sizes`): see SupabaseStore.sizes.
      const files = draftFiles(draft), keys = [...new Set(files.map(file => root(env)+'files/'+file.storageKey))];
      const sizes = await store.sizes(keys);
      if (files.some(file => sizes.get(root(env)+'files/'+file.storageKey) !== file.size)) return json({error:'Allegato non ancora salvato.'},400);
      // The app also sends its revision in a header that intermediaries can pass through unchanged.
      const match = request.headers.get('If-Match') || request.headers.get('X-Feedback-Revision');
      if (!match) return json({error:'Versione del documento obbligatoria.'},428);
      // A page of an earlier round left open would empty the later round's answers on every device.
      // The page loads the later draft and saves over its very revision, so the revision alone
      // cannot stop it. A page of a round published by mistake and taken back does the same to the
      // round before, which is in force again. Read before the conditional write: a draft that
      // changes in between fails there.
      const kept = await store.round(root(env)+'current.json');
      if (kept && kept !== draft.version) {
        const served = await publishedRound(url,env), behind = compareRounds(draft.version,kept) < 0;
        const takenBack = Boolean(served) && compareRounds(served,draft.version) < 0;
        if (served !== draft.version && (behind || takenBack)) {
          const round = served || kept;
          return json({error:(takenBack ? 'È tornato in vigore il giro ' : 'È uscito il giro ')+round+': ricarica la pagina.',round},409);
        }
      }
      // Compression may weaken an HTTP ETag without changing the database revision.
      const revisionTag = match.replace(/^W\//,'');
      draft.updated = new Date().toISOString();
      const object = await store.put(root(env)+'current.json',JSON.stringify(draft),{onlyIf:revisionTag === '"empty"' ? {etagDoesNotMatch:'*'} : {etagMatches:revisionTag.replace(/^"|"$/g,'')},httpMetadata:{contentType:'application/json'}});
      if (!object) return json({error:'La versione salvata nel cloud è cambiata. Esporta le risposte prima di ricaricare.'},412);
      return json({updated:draft.updated},200,{ETag:object.httpEtag});
    }
    return json({error:'Metodo non consentito.'},405);
  }
  const fileKey = path.startsWith('/api/files/') ? path.slice('/api/files/'.length) : '';
  if (storageKey(fileKey)) {
    if (request.method === 'GET') {
      const object = await store.get(root(env)+'files/'+fileKey);
      return object ? new Response(object.body,{headers:{'Content-Type':'application/octet-stream','Content-Disposition':'attachment','Cache-Control':'private, max-age=86400','X-Content-Type-Options':'nosniff'}}) : json({error:'Allegato non trovato.'},404);
    }
    if (request.method === 'PUT') {
      if (Number(request.headers.get('Content-Length') || 0) > MAX_FILE) return json({error:'Allegato troppo grande.'},413);
      const bytes = await request.arrayBuffer();
      if (!bytes.byteLength || bytes.byteLength > MAX_FILE) return json({error:'Dimensione allegato non valida.'},413);
      const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),byte => byte.toString(16).padStart(2,'0')).join('');
      if (digest !== fileKey) return json({error:'Allegato incompleto o non valido.'},400);
      await store.put(root(env)+'files/'+fileKey,bytes,{onlyIf:{etagDoesNotMatch:'*'},httpMetadata:{contentType:'application/octet-stream'}});
      return new Response(null,{status:204,headers:{'Cache-Control':'no-store'}});
    }
  }
  return json({error:'Percorso non trovato.'},404);
}
const CONTENT_SECURITY_POLICY = ["default-src 'none'","script-src 'self'","style-src 'self'","img-src 'self' blob:","font-src 'self'","connect-src 'self'","manifest-src 'self'","base-uri 'none'","form-action 'none'","frame-ancestors 'none'"].join('; ');
export default {
  async fetch(request,env) {
    let response;
    try { response = await handle(request,env); }
    catch (error) {
      // Since 6.29 (H4 of the 6.25 review) the log keeps name, message, status and code, and
      // nothing of the draft: until 6.28 a 503 in production left no trace at all.
      console.error(JSON.stringify({name:error?.name,message:error?.message,status:error?.status,code:error?.code}));
      response = json({error:'Servizio cloud temporaneamente non disponibile. Le modifiche non sono state confermate.'},503);
    }
    const protectedResponse = new Response(response.body,response);
    // Every answered call of the page renews a session that is in use; logout clears it instead.
    const path = new URL(request.url).pathname;
    if (path !== '/api/submitted' && (path.startsWith('/api/') || path === '/auth/me') && response.status < 400) {
      const renewed = await renewal(request,env);
      if (renewed) protectedResponse.headers.append('Set-Cookie',renewed);
    }
    protectedResponse.headers.set('X-Content-Type-Options','nosniff');
    protectedResponse.headers.set('Referrer-Policy','same-origin');
    // Second line of defence for the page: only its own scripts, styles, fonts and API, and
    // images only from itself or from the attachments the page holds in memory (blob:).
    if ((protectedResponse.headers.get('Content-Type') || '').startsWith('text/html'))
      protectedResponse.headers.set('Content-Security-Policy',CONTENT_SECURITY_POLICY);
    return protectedResponse;
  }
};
