// A new deployment can answer API calls before its static assets are available.
// Only the page is public. Never read the body of an anonymous API response.
export function documentData(html) {
  return html.includes('data-feedback="agent"') &&
    html.match(/<script id="feedback-data" type="application\/json">([\s\S]*?)<\/script>/)?.[1];
}

// A fresh deployment can take minutes to reach every Cloudflare location: the pause grows by
// 2.5 s at each attempt up to 10 s, for about three and a half minutes in all.
const ATTEMPTS = 24;
async function pause(reason, attempt) {
  // stdout is reserved for the URL passed to the browser check.
  console.error('In attesa del DF: ' + reason);
  await new Promise(resolve => setTimeout(resolve, Math.min(2500 * attempt, 10000)));
}

// A request that gets no answer, for the time limit or the connection, is one more reason to wait: the
// deployment is still on its way.
async function answered(ask) {
  try { return {value:await ask()}; }
  catch (error) { return {reason:'nessuna risposta (' + (error.cause?.code || error.name) + ')'}; }
}

export async function waitForDocument(origin, source, request = fetch, retry = pause) {
  const expected = documentData(source);
  if (!expected) throw Error('Dati del DF mancanti nella pagina locale.');
  const options = () => ({redirect:'manual', signal:AbortSignal.timeout(8000),
    headers:{'Cache-Control':'no-cache','User-Agent':'Feedback-release-verification'}});
  let reason;
  for (let attempt = 0; attempt < ATTEMPTS; attempt++) {
    if (attempt) await retry(reason, attempt);
    const {value:api, reason:silent} = await answered(() => request(origin + '/api/feedback', options()));
    if (silent) {
      reason = 'API: ' + silent;
      continue;
    }
    if (api.ok) throw Error('La bozza deve essere protetta prima di proseguire.');
    if (api.status !== 401) {
      reason = 'API: HTTP ' + api.status + ', atteso 401';
      continue;
    }
    const page = await answered(async () => {
      const response = await request(origin + '/feedback', options());
      return {ok:response.ok, status:response.status, data:response.ok && documentData(await response.text())};
    });
    if (page.value?.ok && page.value.data === expected) return;
    reason = 'pagina: ' + (page.reason || 'HTTP ' + page.value.status + (page.value.ok ? ', documento diverso da quello generato' : ''));
  }
  throw Error('Documento non disponibile sul servizio cloud. ' + reason);
}

/*
 * Waits until [url] answers with the file whose SHA-256 starts with [hash], and returns what it
 * found at the end: the hash, or why not. With [any], the file only has to be there.
 */
export async function waitForAsset(url, hash, any = false, request = fetch, retry = () => new Promise(resolve => setTimeout(resolve, 2500))) {
  let found = '';
  for (let attempt = 0; attempt < 12 && found !== hash; attempt++) {
    if (attempt) await retry();
    const {value, reason} = await answered(async () => {
      const response = await request(url, {redirect:'manual', signal:AbortSignal.timeout(8000),
        headers:{'Cache-Control':'no-cache','User-Agent':'Feedback-release-verification'}});
      if (!response.ok) return 'HTTP ' + response.status;
      if (any) return hash;
      const digest = await crypto.subtle.digest('SHA-256', await response.arrayBuffer());
      return Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, '0')).join('').slice(0, hash.length);
    });
    found = value || reason;
  }
  return found;
}
