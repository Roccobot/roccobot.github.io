// Run from cloud/feedback on the owner's Mac. Only the digest goes to Wrangler.
import {randomBytes,createHash} from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {feedbackOf} from './feedback-name.mjs';
import {fileURLToPath} from 'node:url';

const {worker,name}=feedbackOf({FEEDBACK_NAME:process.argv[2]});
const args=['-s','it.roccobot.df.reader','-a',worker];
const security=(...cmd)=>execFileSync('/usr/bin/security',cmd,{encoding:'utf8',stdio:['ignore','pipe','ignore']}).trim();
const read=()=>security('find-generic-password',...args,'-w');
try {
  let token;
  try { token=read(); }
  catch (error) {
    if (error.status!==44) throw error;
    token=randomBytes(32).toString('hex');
    // Interactive input avoids putting the credential in the process arguments.
    execFileSync('/usr/bin/security',['-i'],{input:'add-generic-password '+args.join(' ')+' -w '+token+'\n',stdio:['pipe','ignore','ignore']});
    if (read()!==token) throw Error();
  }
  if (!/^[a-f0-9]{64}$/.test(token)) throw Error();
  const env=name.endsWith('-android')?['--env','android']:[];
  execFileSync('./node_modules/.bin/wrangler',['secret','put','DF_READER_SHA256',...env],{
    cwd:fileURLToPath(new URL('.',import.meta.url)),input:createHash('sha256').update(token).digest('hex'),
    stdio:['pipe','inherit','inherit']
  });
} catch {
  console.error('Configurazione non riuscita per '+worker+'. Verifica Portachiavi e Wrangler.');
  process.exitCode=1;
}
