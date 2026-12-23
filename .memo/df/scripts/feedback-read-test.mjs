// The recovery without the GitHub CLI (feedback-read.mjs --prepare and --open), on a synthetic
// round: the key stays in the private folder until the round is open, and goes after. Then the
// direct reading, with the measure of the space, against a Worker made up here.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync,readFileSync,writeFileSync,existsSync,statSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,dirname} from 'node:path';
import {fileURLToPath} from 'node:url';
import {seal} from '../cloud/feedback/feedback-transfer.mjs';
import {FEEDBACKS} from '../cloud/feedback/feedback-name.mjs';
import {READ_HEADER,READ_ROUND} from '../cloud/feedback/submitted-api.mjs';

const tool=join(dirname(fileURLToPath(import.meta.url)),'feedback-read.mjs');
// The product's first document, and its project as the rounds name it (feedback-name.mjs). The
// version is SemVer, which every DF's scheme accepts (versions.mjs).
const document=Object.keys(FEEDBACKS)[0],project=FEEDBACKS[document].project,version='1.0.0';
const base=mkdtempSync(join(tmpdir(),document+'-read-test-'));
try {
  const dir=join(base,'key'),output=join(base,'out','giro.json');
  const inputs=JSON.parse(execFileSync('node',[tool,'--prepare','--dir',dir,'--version',version],{encoding:'utf8'}));
  assert.match(inputs.request_id,/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.equal(inputs.version,version);
  // The workflow's `document` input: the product's DF.
  assert.equal(inputs.document,document);
  assert.equal(statSync(join(dir,'key.pem')).mode & 0o777,0o600);
  const pem=Buffer.from(inputs.public_key,'base64').toString('utf8');
  const payload={schema:1,project,version,completed:'2026-10-06T00:00:00Z',notes:'Nota di prova',
    extra:{images:[{name:'prova.svg',type:'image/svg+xml',data:'data:image/svg+xml;base64,'+Buffer.from('<svg/>').toString('base64')},
      // The types of Bobina (2026-11-13): each file is named by its own extension, `.txt` for text/plain.
      ...[['text/plain','riga'],['application/json','{}'],['video/mp4','mp4']].map(([type,text])=>
        ({name:'prova',type,data:'data:'+type+';base64,'+Buffer.from(text).toString('base64')}))]}};
  const envelope=join(base,'envelope.json');
  // A wrong file keeps the key, so the opening can be retried.
  writeFileSync(envelope,JSON.stringify(seal(payload,pem,'00000000-0000-4000-8000-000000000000')));
  assert.throws(()=>execFileSync('node',[tool,'--open',envelope,'--dir',dir,'--output',output],{stdio:'pipe'}));
  assert(existsSync(join(dir,'key.pem')),'a failed opening must keep the key');
  writeFileSync(envelope,JSON.stringify(seal(payload,pem,inputs.request_id)));
  // A round written inside the key folder would be deleted with it: refused, and the key stays.
  assert.throws(()=>execFileSync('node',[tool,'--open',envelope,'--dir',dir,'--output',join(dir,'giro.json')],{stdio:'pipe'}));
  assert(existsSync(join(dir,'key.pem')),'an output inside the key folder must keep the key');
  execFileSync('node',[tool,'--open',envelope,'--dir',dir,'--output',output],{stdio:'pipe'});
  const round=JSON.parse(readFileSync(output,'utf8'));
  assert.equal(round.notes,'Nota di prova');
  assert.equal(round.extra.images[0].data,'[file allegato-1.svg]');
  assert.equal(readFileSync(join(dirname(output),'allegato-1.svg'),'utf8'),'<svg/>');
  assert.deepEqual(round.extra.images.slice(1).map(image=>image.data),['[file allegato-2.txt]','[file allegato-3.json]','[file allegato-4.mp4]']);
  assert.equal(readFileSync(join(dirname(output),'allegato-2.txt'),'utf8'),'riga');
  assert(!existsSync(dir),'the key must go once the round is open');
  // A round of another project does not open, even after a successful decryption (in Aomidori's
  // repo, the tool once refused a round of its second document for the opposite reason).
  const otherDir=join(base,'other'),otherOutput=join(base,'out-other','giro.json');
  const otherInputs=JSON.parse(execFileSync('node',[tool,'--prepare','--dir',otherDir],{encoding:'utf8'}));
  const otherPem=Buffer.from(otherInputs.public_key,'base64').toString('utf8');
  writeFileSync(envelope,JSON.stringify(seal({...payload,project:project==='Difform'?'Aomidori':'Difform'},otherPem,otherInputs.request_id)));
  assert.throws(()=>execFileSync('node',[tool,'--open',envelope,'--dir',otherDir,'--output',otherOutput],{stdio:'pipe'}),
    'a round of another project must not open');
  assert(existsSync(join(otherDir,'key.pem')),'a refused round must keep the key');
  // A product with a second DF (Aomidori's Android, Quaderno) names its rounds after it: `--android`
  // asks for that document, which opens them and refuses a round of the first (until 2026-11-08 the
  // tool took only 'Aomidori', and Android's 0.10 round was refused after a successful decryption).
  const android=FEEDBACKS[document+'-android'];
  if (android) {
    const androidDir=join(base,'android'),androidOutput=join(base,'out-android','giro.json');
    const androidInputs=JSON.parse(execFileSync('node',[tool,'--prepare','--dir',androidDir,'--android'],{encoding:'utf8'}));
    assert.equal(androidInputs.document,document+'-android');
    const androidPem=Buffer.from(androidInputs.public_key,'base64').toString('utf8');
    writeFileSync(envelope,JSON.stringify(seal(payload,androidPem,androidInputs.request_id)));
    assert.throws(()=>execFileSync('node',[tool,'--open',envelope,'--dir',androidDir,'--output',androidOutput],{stdio:'pipe'}),
      'a round of the first document must not open as the second\'s');
    writeFileSync(envelope,JSON.stringify(seal({...payload,project:android.project},androidPem,androidInputs.request_id)));
    execFileSync('node',[tool,'--open',envelope,'--dir',androidDir,'--output',androidOutput],{stdio:'pipe'});
    assert.equal(JSON.parse(readFileSync(androidOutput,'utf8')).project,android.project);
  }
  // The direct reading: `online` is the Worker the reader finds. The round is written and the command
  // succeeds whatever the measure of the space does, and a Worker from before it is named as such.
  const direct=(online,...options)=>{
    const loaded=join(base,'online.mjs');
    writeFileSync(loaded,`const round=${JSON.stringify({schema:1,project,version,completed:'2026-10-06T00:00:00Z',cloudRevision:'r',entries:{},extra:{images:[]}})};
      const online=${JSON.stringify(online)};
      globalThis.fetch=async (url,{headers})=>{
        if (new URL(url).searchParams.get('verify')==='1') {
          if (online.fails && new URL(url).searchParams.get('usage')) throw Error('rete assente');
          return Response.json({document:'${document}',usage:online.usage});
        }
        return headers['${READ_HEADER}']==='${READ_ROUND}' || online.old ? Response.json(round) : Response.json({},{status:428});
      };`);
    return execFileSync('node',['--import',loaded,tool,...options],{encoding:'utf8',env:{...process.env,DF_READER_TOKEN:'0'.repeat(64)}});
  };
  const space=megabytes=>({database:{database_bytes:megabytes*1024*1024,history_bytes:1024*1024,history_rows:3},buckets:5,files:2,bytes:1024*1024});
  let reading=0;
  const read=online=>{
    const file=join(base,'direct-'+reading++,'giro.json'), text=direct(online,'--output',file);
    assert.equal(JSON.parse(readFileSync(file,'utf8')).version,version);
    return text;
  };
  assert.match(read({usage:space(10)}),/Database dei DF: 10,0 MB su 500 MB[^]*Allegati dei DF: 2, 1,0 MB su 1 GB \(contenitori sommati: 5\)/);
  assert.match(read({usage:space(300)}),/⚠️ Il database dei DF è oltre metà/);
  assert.match(read({usage:null}),/misura non riuscita/);
  assert.match(read({fails:true}),/misura non riuscita \(rete assente\)/);
  assert.match(read({old:true}),/il Worker online non lo misura ancora/);
  // After a publication, the measure alone; checking the access measures nothing.
  assert.match(direct({usage:space(10)},'--usage'),/^Database dei DF: 10,0 MB/);
  assert(!direct({usage:space(10)},'--verify-only').includes('Database'));
  console.log('Recupero senza gh: preparazione, apertura, allegati, chiave cancellata e giro di un altro progetto rifiutato'
    +(android?', giro di Android':'')+' verificati.');
} finally { rmSync(base,{recursive:true,force:true}); }
