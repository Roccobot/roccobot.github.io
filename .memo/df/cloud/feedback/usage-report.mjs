// The space the feedback documents (DF) take in Supabase, and how it is told. The Worker measures
// it at every reading of a round (submitted-api.mjs), with the key it already has, and
// supabase-usage.mjs in the two workflows that hold that key. The free plan turns the project read
// only past 500 MB of database, and from there no save succeeds; files have a gigabyte. Every DF
// shares one project, so both limits are common: the database is measured whole, and the
// attachments in every DF's bucket. Sizes and counts only, never the content.
// No Node module here: the Worker loads this file.
// Author: Rocco Casadei, a.k.a. Roccobot
export const DATABASE_LIMIT = 500*1024*1024, FILES_LIMIT = 1024*1024*1024;
const megabytes = bytes => (bytes/1024/1024).toFixed(1).replace('.',',')+' MB';
async function databaseOf(store) {
  try {
    const response = await store.request('/rest/v1/rpc/'+store.sql+'_usage',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    return await response.json();
  } catch (error) {
    // PostgREST answers 404 for a function the database does not have yet.
    if (error.status !== 404) throw error;
    return null;
  }
}
async function filesOf(store) {
  // The buckets are found, not listed: every document's is named `<document>-feedback`
  // (feedback-name.mjs), and a repo knows only its own documents.
  const listed = await (await store.request('/storage/v1/bucket')).json();
  if (!Array.isArray(listed)) throw Error('Elenco dei contenitori non valido.');
  const buckets = listed.map(item => item?.id).filter(id => /^[a-z0-9-]+-feedback$/.test(id || ''));
  const sums = await Promise.all(buckets.map(async bucket => {
    let files = 0, bytes = 0;
    // The same store on another bucket: the owner's folder has the same path in all of them.
    for await (const item of Object.assign(Object.create(store),{bucket}).attachments()) { files++; bytes += item.size; }
    return {files,bytes};
  }));
  return {buckets:buckets.length,files:sums.reduce((sum,item) => sum+item.files,0),bytes:sums.reduce((sum,item) => sum+item.bytes,0)};
}
export async function usage(store) {
  const [database,files] = await Promise.all([databaseOf(store),filesOf(store)]);
  return {database,...files};
}
export function report({database,buckets,files,bytes}) {
  const lines = [], warnings = [];
  if (database) {
    lines.push(`Database dei DF: ${megabytes(database.database_bytes)} su 500 MB, di cui ${megabytes(database.history_bytes)} per le ${database.history_rows} revisioni di questo documento.`);
    if (database.database_bytes > DATABASE_LIMIT/2) warnings.push(`Il database dei DF è oltre metà del limite gratuito (${megabytes(database.database_bytes)} su 500 MB): oltre il limite nessun DF salva più. Dillo al titolare, che decide se potare le revisioni.`);
  } else {
    lines.push('Database: misura non disponibile, rilancia `cloud/feedback/supabase-setup.sql` nell\'editor SQL di Supabase.');
  }
  lines.push(`Allegati dei DF: ${files}, ${megabytes(bytes)} su 1 GB (contenitori sommati: ${buckets}).`);
  if (bytes > FILES_LIMIT/2) warnings.push(`Gli allegati dei DF sono oltre metà del limite gratuito (${megabytes(bytes)} su 1 GB). Dillo al titolare.`);
  return {lines,warnings};
}
