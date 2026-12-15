import {SupabaseStore} from './supabase-store.mjs';
import {ATTACHMENT_TYPES} from './attachment-types.mjs';
import {versionPattern} from './versions.mjs';

export async function submittedSnapshot(env,version='',notAfter='') {
  if (version && !versionPattern.test(version)) throw Error('Versione richiesta non valida.');
  const store=new SupabaseStore(env);
  const query=new URLSearchParams({owner_id:'eq.'+store.owner,'draft->>completed':'not.is.null',select:'draft,revision',order:'saved_at.desc',limit:'1'});
  if (version) query.set('draft->>version','eq.'+version);
  if (notAfter) {
    if (!Number.isFinite(Date.parse(notAfter))) throw Error('Data della richiesta non valida.');
    query.set('saved_at','lte.'+new Date(notAfter).toISOString());
  }
  // Read only the last submitted snapshot, never subsequent edits in the current draft.
  const rows=await (await store.request('/rest/v1/'+store.sql+'_history?'+query)).json();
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
