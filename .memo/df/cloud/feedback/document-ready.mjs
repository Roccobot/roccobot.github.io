// A new deployment can answer API calls before its static assets are available.
// Only the page is public. Never read the body of an anonymous API response.
function documentData(html) {
  return html.includes('data-feedback="agent"') &&
    html.match(/<script id="feedback-data" type="application\/json">([\s\S]*?)<\/script>/)?.[1];
}

async function pause(reason) {
  // stdout is reserved for the URL passed to the browser check.
  console.error('In attesa del DF: ' + reason);
  await new Promise(resolve => setTimeout(resolve, 2500));
}

export async function waitForDocument(origin, source, request = fetch, retry = pause) {
  const expected = documentData(source);
  if (!expected) throw Error('Dati del DF mancanti nella pagina locale.');
  const options = () => ({redirect:'manual', signal:AbortSignal.timeout(8000),
    headers:{'Cache-Control':'no-cache','User-Agent':'Feedback-release-verification'}});
  let reason;
  for (let attempt = 0; attempt < 12; attempt++) {
    if (attempt) await retry(reason);
    const api = await request(origin + '/api/feedback', options());
    if (api.ok) throw Error('La bozza deve essere protetta prima di proseguire.');
    if (api.status !== 401) {
      reason = 'API: HTTP ' + api.status + ', atteso 401';
      continue;
    }
    const page = await request(origin + '/feedback', options());
    if (page.ok && documentData(await page.text()) === expected) return;
    reason = 'pagina: HTTP ' + page.status + (page.ok ? ', documento diverso da quello generato' : '');
  }
  throw Error('Documento non disponibile sul servizio cloud. ' + reason);
}
