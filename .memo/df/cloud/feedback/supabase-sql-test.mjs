import {PGlite} from '@electric-sql/pglite';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {FEEDBACKS,feedbackOf,setupFor} from './feedback-name.mjs';
const names=feedbackOf(),t=names.sql;
const db=new PGlite();
await db.exec('create role anon; create role authenticated; create role service_role bypassrls; create schema storage; create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);');
const sql=await readFile(process.argv[2] || new URL('./supabase-setup.sql',import.meta.url),'utf8');
await db.exec(sql);
assert.equal((await db.query(`select count(*)::int as count from pg_tables where tablename in ('${t}_drafts','${t}_history') and rowsecurity`)).rows[0].count,2);
for(const role of ['anon','authenticated']) {
  assert.equal((await db.query(`select has_function_privilege($1,'public.${t}_save(text,text,jsonb)','EXECUTE') as allowed`,[role])).rows[0].allowed,false);
  await db.exec('set role '+role);
  await assert.rejects(db.query(`select * from public.${t}_drafts`),error=>error.code==='42501');
  await assert.rejects(db.query(`select * from public.${t}_history`),error=>error.code==='42501');
  await assert.rejects(db.query(`select public.${t}_save('10722164','empty','{}')`),error=>error.code==='42501');
  await db.exec('reset role');
}
await db.exec('set role service_role');
const draft={schema:1,project:names.project,notes:'Riscontro da conservare',entries:{},decisions:{},extra:{images:[]}};
const save=async(revision,value=draft)=>(await db.query(`select public.${t}_save($1,$2,$3) as saved`,['10722164',revision,JSON.stringify(value)])).rows[0].saved;
const first=await save('empty');assert(first.revision);
assert.equal(await save('empty'),null);
const second=await save(first.revision,{...draft,notes:'Riscontro aggiornato'});assert(second.revision!==first.revision);
assert.equal(await save(first.revision),null);
assert.equal(await save(null),null);
await assert.rejects(save(second.revision,{...draft,schema:2}),error=>error.code==='22023');
const history=(await db.query(`select draft from public.${t}_history order by saved_at`)).rows;
assert.equal(history.length,2);assert.deepEqual(history[0].draft,draft);
assert.equal((await db.query(`select draft from public.${t}_drafts`)).rows[0].draft.notes,'Riscontro aggiornato');
// 6.29 (H7): the usage the deploy reads, for the server only, and the index of the round lookup.
const usage=(await db.query(`select public.${t}_usage() as usage`)).rows[0].usage;
assert.equal(usage.history_rows,2);assert(usage.history_bytes>0 && usage.database_bytes>=usage.history_bytes,JSON.stringify(usage));
await db.exec('reset role');
for(const role of ['anon','authenticated']) assert.equal((await db.query(`select has_function_privilege($1,'public.${t}_usage()','EXECUTE') as allowed`,[role])).rows[0].allowed,false);
assert.equal((await db.query(`select count(*)::int as count from pg_indexes where indexname='${t}_history_owner_saved'`)).rows[0].count,1);
await db.exec(sql);
assert.equal((await db.query(`select count(*)::int as count from public.${t}_history`)).rows[0].count,2);
const bucket=(await db.query('select * from storage.buckets')).rows[0];
assert.equal(bucket.public,false);assert.equal(bucket.file_size_limit,8388608);
assert.deepEqual(bucket.allowed_mime_types,['application/octet-stream']);
// Every other document of the product (Aomidori's Android): its script is the first one's with its
// own names, and it runs beside it in the same project without touching it.
const others=Object.keys(FEEDBACKS).filter(name=>name!==names.name);
for (const other of others) {
  const own=feedbackOf({FEEDBACK_NAME:other}),file='supabase-setup-'+other.slice(names.name.length+1)+'.sql';
  const script=await readFile(new URL('./'+file,import.meta.url),'utf8');
  assert.equal(script,setupFor(sql,other),file+' non è quello del primo documento coi suoi nomi: rigeneralo.');
  await db.exec(script);
  assert.equal((await db.query(`select count(*)::int as count from pg_tables where tablename in ('${own.sql}_drafts','${own.sql}_history') and rowsecurity`)).rows[0].count,2);
  for(const role of ['anon','authenticated']) assert.equal((await db.query(`select has_function_privilege($1,'public.${own.sql}_save(text,text,jsonb)','EXECUTE') as allowed`,[role])).rows[0].allowed,false);
  await db.exec('set role service_role');
  assert((await db.query(`select public.${own.sql}_save('10722164','empty',$1) as saved`,[JSON.stringify({...draft,project:own.project})])).rows[0].saved.revision);
  await db.exec('reset role');
}
assert.equal((await db.query(`select count(*)::int as count from public.${t}_history`)).rows[0].count,2);
assert.deepEqual((await db.query('select id from storage.buckets order by id')).rows.map(row=>row.id),[names.name,...others].map(name=>feedbackOf({FEEDBACK_NAME:name}).bucket).sort());
await db.close();
console.log('SQL: accesso privato, privilegi, salvataggio condizionale, revisioni conservate, riesecuzione senza perdita e bucket privato verificati in PostgreSQL.');
