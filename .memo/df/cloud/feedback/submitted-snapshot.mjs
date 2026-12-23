import {SupabaseStore} from './supabase-store.mjs';
import {ATTACHMENT_TYPES} from './attachment-types.mjs';
import {versionPattern,semverOnly} from './versions.mjs';

// The order of two rounds, like `roundOrder` of feedback-data.js: SemVer rounds follow every SlimVer
// one and compare number by number, SlimVer ones compare as decimal numbers. A product that never
// used SlimVer (`semverOnly`) reads two numbers as SemVer with the patch left out.
export function compareRounds(a,b) {
  const key=round=>{
    const parts=round.split('.').map(Number);
    if (semverOnly) return [1,...parts,0].slice(0,4);
    return parts.length===3 ? [1,...parts] : [0,Number(round),0,0];
  };
  const x=key(a), y=key(b), i=x.findIndex((value,index)=>value!==y[index]);
  return i<0 ? 0 : x[i]-y[i];
}
export async function submittedSnapshot(env,version='',notAfter='') {
  if (version && !versionPattern.test(version)) throw Error('Versione richiesta non valida.');
  const store=new SupabaseStore(env);
  const query=new URLSearchParams({owner_id:'eq.'+store.owner,'draft->>completed':'not.is.null',select:'draft,revision',order:'saved_at.desc',limit:'1'});
  if (notAfter) {
    if (!Number.isFinite(Date.parse(notAfter))) throw Error('Data della richiesta non valida.');
    query.set('saved_at','lte.'+new Date(notAfter).toISOString());
  }
  // Read only the last submitted snapshot, never subsequent edits in the current draft.
  const read=async () => (await store.request('/rest/v1/'+store.sql+'_history?'+query)).json();
  let rows=await read();
  /*
   * ⚠️ The version is not a filter of the first query: for a round nobody has sent, the database
   * would read every draft ever saved and stop at its 8 second limit, a 503 in place of the 404.
   * The rounds go forward, so one after the latest sent has not been sent. The exception is a round
   * sent and then taken back: once the round before is sent again, the later one is not read any more.
   */
  const latest=Array.isArray(rows) ? rows[0]?.draft?.version : null;
  if (version && typeof latest==='string' && latest!==version) {
    if (compareRounds(latest,version)<0) return null;
    query.set('draft->>version','eq.'+version);
    rows=await read();
  }
  if (Array.isArray(rows) && !rows.length) return null;
  if (!Array.isArray(rows) || rows.length!==1) throw Error('Nessun giro inviato disponibile. Premi Invia nel documento.');
  const {draft,revision}=rows[0];
  if (!draft || draft.schema!==1 || draft.project!==store.project || typeof draft.completed!=='string' || !Number.isFinite(Date.parse(draft.completed)) || !/^[a-f0-9-]{36}$/.test(revision))
    throw Error('Giro inviato non valido.');
  const files=[...Object.values(draft.entries || {}),draft.extra || {images:[]}].flatMap(entry=>entry.images || []);
  let total=0;
  for (const file of files) {
    if (!/^[a-f0-9]{64}$/.test(file.storageKey) || !Number.isInteger(file.size) || file.size<1 || file.size>8*1024*1024 ||
        !ATTACHMENT_TYPES.includes(file.type) || (total+=file.size)>20*1024*1024)
      throw Error('Allegati del giro non validi.');
  }
  return {store,draft,revision,files};
}
