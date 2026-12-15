import {createCipheriv,createDecipheriv,createHash,createPublicKey,publicEncrypt,privateDecrypt,randomBytes,constants} from 'node:crypto';
import {submittedSnapshot} from './submitted-snapshot.mjs';


const requestPattern=/^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
// The number of a round, from versions.mjs: one pattern for the Worker, the service and the reader.
import {versionPattern} from './versions.mjs';
import {PRODUCT} from './feedback-name.mjs';
export {versionPattern};
const aad=id=>Buffer.from(PRODUCT+' feedback transfer v1:'+id);
export function recipientKey(pem) {
  const key=createPublicKey(pem);
  if (key.asymmetricKeyType!=='rsa' || key.asymmetricKeyDetails.modulusLength<3072)
    throw Error('Chiave pubblica di trasferimento non valida.');
  return key;
}
export function seal(payload,pem,requestId) {
  if (!requestPattern.test(requestId)) throw Error('Richiesta di trasferimento non valida.');
  const key=randomBytes(32),nonce=randomBytes(12);
  const cipher=createCipheriv('aes-256-gcm',key,nonce);
  cipher.setAAD(aad(requestId));
  const ciphertext=Buffer.concat([cipher.update(JSON.stringify(payload),'utf8'),cipher.final()]);
  const wrappedKey=publicEncrypt({key:recipientKey(pem),padding:constants.RSA_PKCS1_OAEP_PADDING,oaepHash:'sha256'},key);
  return {schema:1,requestId,cipher:'AES-256-GCM',wrappedKey:wrappedKey.toString('base64'),nonce:nonce.toString('base64'),tag:cipher.getAuthTag().toString('base64'),ciphertext:ciphertext.toString('base64')};
}
export function open(envelope,privateKey,requestId) {
  if (envelope.schema!==1 || envelope.cipher!=='AES-256-GCM' || envelope.requestId!==requestId || !requestPattern.test(requestId))
    throw Error('Trasferimento non valido.');
  for (const field of ['wrappedKey','nonce','tag','ciphertext'])
    if (typeof envelope[field]!=='string' || !/^[A-Za-z0-9+/]+={0,2}$/.test(envelope[field])) throw Error('Trasferimento non valido.');
  const key=privateDecrypt({key:privateKey,padding:constants.RSA_PKCS1_OAEP_PADDING,oaepHash:'sha256'},Buffer.from(envelope.wrappedKey,'base64'));
  const decipher=createDecipheriv('aes-256-gcm',key,Buffer.from(envelope.nonce,'base64'));
  decipher.setAAD(aad(requestId));
  decipher.setAuthTag(Buffer.from(envelope.tag,'base64'));
  return JSON.parse(Buffer.concat([decipher.update(Buffer.from(envelope.ciphertext,'base64')),decipher.final()]).toString('utf8'));
}
export async function submittedFeedback(env,version='',notAfter='') {
  const snapshot=await submittedSnapshot(env,version,notAfter);
  if (!snapshot) throw Error('Nessun giro inviato disponibile. Premi Invia nel documento.');
  const {store,draft,revision,files}=snapshot;
  for (const file of files) {
    const object=await store.get(store.prefix+'files/'+file.storageKey);
    if (!object) throw Error('Allegato del giro non disponibile.');
    const bytes=Buffer.from(await new Response(object.body).arrayBuffer());
    if (bytes.length!==file.size || createHash('sha256').update(bytes).digest('hex')!==file.storageKey)
      throw Error('Allegato del giro incompleto.');
    file.data='data:'+file.type+';base64,'+bytes.toString('base64');
    delete file.storageKey;
  }
  return {...draft,cloudRevision:revision};
}
