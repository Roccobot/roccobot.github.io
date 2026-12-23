"use strict";
(() => {
  const config = window.feedbackCloudConfig;
  if (!config) return;
  const uploads = new Map();
  /*
   * The attachments already verified, by storage key, since 6.29 (H3 of the 6.25 review). The key
   * is the hash of the content, so an attachment never changes: a reload of the draft takes the
   * ones it has from here, and asks the Worker only for the new ones. Until 6.28 every reload,
   * that is every save on the other device, downloaded them all again, up to 20 MB, and with
   * `no-store` even the browser's cache was skipped.
   */
  const verified = new Map();
  const files = draft => [...Object.values(draft.entries),draft.extra || {images:[]}].flatMap(entry => entry.images);
  // Strings are immutable: copy the mutable containers without duplicating attachment payloads.
  const snapshot = draft => ({...draft,
    entries:Object.fromEntries(Object.entries(draft.entries).map(([id,entry])=>[id,{...entry,images:entry.images.map(file=>({...file}))}])),
    decisions:Object.fromEntries(Object.entries(draft.decisions).map(([id,entry])=>[id,{...entry}])),
    extra:{images:(draft.extra?.images || []).map(file=>({...file}))}
  });
  let etag = null;
  /*
   * The digests of the saves sent and not confirmed (DF-07 of the Vaglio review, 2026-11-13): one of
   * them may have reached the cloud. All of them, because a later one that fails without a
   * connection says nothing of the first. The safety copy keeps them too: a reload after a lost
   * answer finds in the cloud a save of this page, not of another device.
   */
  const unconfirmed = new Set();
  // The digest of the draft the cloud held at the last load.
  let loaded = null;
  // Whether the session expired, from any answer that said it: the next good one reads the account.
  let signedOut = false;
  // How long a request may go without an answer (DF-08 of the same review): then it fails like a lost
  // connection, and the save queue moves on. Until 1.0.0 the state line could say
  // 'Salvataggio in corso...' for ever. An attachment is bigger, so it has longer.
  const limits = {document:30000,file:120000};
  // Compare the saved revision, independent of HTTP compression at the edge.
  const revisionTag = response => response.headers.get('ETag')?.replace(/^W\//,'') || null;
  // The answer comes back already read, so no caller meets the network or the time limit again.
  // The limit runs while the body comes too: until then the body was read outside this function,
  // and a body cut short by the limit reached the page as the browser's own 'signal timed out'
  // (the first run of Feedback cloud after the Vaglio fixes, 43480861373). HEAD and the statuses
  // with no body have nothing to read.
  async function request(path, options = {}) {
    const {limit = limits.document,...init} = options;
    let response;
    try {
      const answer = await fetch(path,{credentials:'same-origin',cache:'no-store',signal:AbortSignal.timeout(limit),...init});
      const empty = init.method === 'HEAD' || [204,205,304].includes(answer.status);
      const body = empty ? null : await answer.arrayBuffer();
      response = new Response(body,{status:answer.status,statusText:answer.statusText,headers:answer.headers});
    } catch (error) {
      // No status: the request may or may not have reached the server.
      throw Error(error.name === 'TimeoutError' ? 'Il cloud non risponde.' : 'Connessione assente o interrotta.');
    }
    if (!response.ok) {
      let answer = {};
      try { answer = await response.json() || {}; } catch { /* Preserve the fallback. */ }
      const error = Error(answer.error || 'Servizio cloud non disponibile.');
      error.status = response.status;
      // The round of the cloud's draft, when a save is refused because the page's comes before it.
      error.round = answer.round;
      throw error;
    }
    if (signedOut && path !== config.account) readAccount();
    return response;
  }
  async function parallel(values, callback) {
    let next = 0;
    await Promise.all(Array.from({length:Math.min(3,values.length)},async () => {
      while (next < values.length) await callback(values[next++]);
    }));
  }
  async function load(validate = value => value) {
    const response = await request(config.endpoint);
    const loadedEtag = revisionTag(response);
    const draft = await response.json();
    if (draft.draft === null) { etag = loadedEtag; loaded = null; return null; }
    const digest = await digestOf(draft);
    const kept = new Map();
    await parallel(files(draft),async file => {
      if (!/^[a-f0-9]{64}$/.test(file.storageKey)) throw Error('Riferimento allegato non valido.');
      let blob = verified.get(file.storageKey);
      if (!blob || blob.size !== file.size) {
        // The Worker answers attachments as private and immutable: the browser's cache may serve them.
        const response = await request(config.files+file.storageKey,{cache:'default',limit:limits.file});
        const bytes = await response.arrayBuffer();
        const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),byte => byte.toString(16).padStart(2,'0')).join('');
        if (digest !== file.storageKey || bytes.byteLength !== file.size) throw Error('Allegato cloud incompleto.');
        // The original bytes as a file; the page never turns them into text.
        blob = new Blob([bytes],{type:file.type});
      }
      kept.set(file.storageKey,blob);
      file.blob = blob;
      uploads.set(blob,Promise.resolve(file.storageKey));
      delete file.storageKey;
    });
    verified.clear();
    for (const [key,blob] of kept) verified.set(key,blob);
    const clean = validate(draft);
    etag = loadedEtag;
    loaded = digest;
    return clean;
  }
  async function upload(file) {
    // Uploads are keyed by the file object: the same attachment is sent once.
    if (!uploads.has(file.blob)) {
      const pending = (async () => {
        const bytes = await file.blob.arrayBuffer();
        const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),byte => byte.toString(16).padStart(2,'0')).join('');
        await request(config.files+digest,{method:'PUT',headers:{'Content-Type':'application/octet-stream'},body:bytes,limit:limits.file});
        verified.set(digest,file.blob);
        return digest;
      })();
      uploads.set(file.blob,pending);
      pending.catch(() => uploads.delete(file.blob));
    }
    return uploads.get(file.blob);
  }
  async function save(snapshot) {
    if (!etag) throw Error('Carica prima il documento cloud.');
    const wire = window.feedbackRemote.snapshot(snapshot);
    await parallel(files(wire),async file => {
      file.storageKey = await upload(file);
      delete file.blob;
    });
    const body = JSON.stringify(wire), digest = await digestOf(JSON.parse(body));
    unconfirmed.add(digest);
    const put = () => request(config.endpoint,{method:'PUT',headers:{
      'Content-Type':'application/json','If-Match':etag,'X-Feedback-Revision':etag
    },body});
    let result;
    try {
      const response = await put();
      etag = revisionTag(response);
      result = await response.json();
    } catch (error) {
      if (error.status === 412) {
        // The revision moved: if it moved because of a save whose answer was lost, the page goes on
        // from it; any other device's save is still a conflict.
        const found = await kept().catch(() => null);
        if (!unconfirmed.has(found?.digest)) { unconfirmed.delete(digest); throw error; }
        etag = found.tag;
        const response = await put();
        etag = revisionTag(response);
        result = await response.json();
      } else if (!error.status) {
        // No answer: the cloud may hold this very save.
        const found = await kept().catch(() => null);
        if (found?.digest !== digest) throw error;
        etag = found.tag;
        result = {updated:found.updated};
      } else {
        // Refused, so it is not in the cloud; a fault of the service may come after the write.
        if (error.status < 500) unconfirmed.delete(digest);
        throw error;
      }
    }
    unconfirmed.clear();
    const active = new Set(files(snapshot).map(file=>file.blob));
    for (const data of uploads.keys()) if (!active.has(data)) uploads.delete(data);
    return result;
  }
  /*
   * The digest of a draft as it travels. The Worker stores a save as it came, with its own
   * `updated`, which stays out; the database keeps JSON of its own, which does not keep the order of
   * the keys, so they are sorted. A save and the draft the cloud holds are the same when their
   * digests are.
   */
  const canonical = value => Array.isArray(value) ? value.map(canonical)
    : value && typeof value === 'object' ? Object.fromEntries(Object.keys(value).sort().map(key => [key,canonical(value[key])]))
    : value;
  async function digestOf({updated,...draft}) {
    const bytes = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(canonical(draft))));
    return Array.from(new Uint8Array(bytes),byte => byte.toString(16).padStart(2,'0')).join('');
  }
  // What the cloud holds now: its revision, its time and its digest, or null when it is empty.
  async function kept() {
    const response = await request(config.endpoint);
    const stored = await response.json();
    return stored.draft === null ? null : {tag:revisionTag(response),updated:stored.updated,digest:await digestOf(stored)};
  }
  async function hasUpdates() {
    return revisionTag(await request(config.endpoint,{method:'HEAD'})) !== etag;
  }
  // The round of the page the Worker serves now, or null when it cannot be read: a page left open
  // for days learns from it that it is an old one.
  async function publishedRound() {
    try {
      const html = await (await request(location.pathname)).text();
      const data = new DOMParser().parseFromString(html,'text/html').querySelector('#feedback-data');
      return JSON.parse(data.textContent).version;
    } catch { return null; }
  }
  const notice = document.createElement('section');
  notice.className = 'cloud-account';
  notice.setAttribute('aria-label','Account GitHub');
  const logo = document.createElement('img');
  logo.className = 'cloud-account-logo';
  logo.src = 'assets/github-mark.svg';
  logo.alt = 'GitHub';
  logo.hidden = true;
  const username = document.createElement('strong');
  username.className = 'cloud-account-user';
  username.hidden = true;
  // Signed out, the chip is a single pill on the right of the title row. ' con GitHub' has its own
  // node: where the whole label does not fit beside the title the pill says only Accedi
  // (fitTitleRow in feedback-ui.js), and the label keeps the whole name for a screen reader.
  const login = document.createElement('a');
  login.href = config.login;
  login.className = 'cloud-account-action';
  login.setAttribute('aria-label','Accedi con GitHub');
  const loginMore = document.createElement('span');
  loginMore.className = 'cloud-account-more';
  loginMore.textContent = ' con GitHub';
  const loginLabel = () => login.replaceChildren('Accedi',loginMore);
  loginLabel();
  const logout = document.createElement('button');
  logout.type = 'button';
  logout.className = 'cloud-account-action';
  logout.textContent = 'Esci';
  logout.hidden = true;
  logout.addEventListener('click',async () => {
    try {
      if (!await window.feedbackSaveForLogout?.()) return;
      await request(config.logout,{method:'POST'});
      location.reload();
    } catch (error) { report(error.message,true); }
  });
  notice.append(logo,username,login,logout);
  document.querySelector('.intro-title-row').append(notice);
  let accountUsername = '';
  const syncAccount = (signedIn, name) => {
    if (typeof name === 'string' && name.trim()) accountUsername = name.trim();
    if (!signedIn) accountUsername = '';
    const connected = Boolean(signedIn && accountUsername);
    notice.classList.toggle('is-connected',connected);
    logo.hidden = !connected;
    username.hidden = !connected;
    username.textContent = accountUsername;
    // ⚠️ Emptied as well as hidden: the hidden text is still in the chip's text, and a reader of
    // the chip (or the cloud check) would find 'Accedi' while signed in.
    if (connected) login.replaceChildren(); else loginLabel();
    login.hidden = connected;
    logout.hidden = !connected;
    // The chip's width changed: the title and the label are chosen again.
    window.fitTitleRow?.();
  };
  // Whether the session is valid; an error counts as no, and the document load reports it on its own.
  const readAccount = () => request(config.account).then(response => response.json()).then(account => {
    const signedIn = account.authenticated === true;
    syncAccount(signedIn,account.username);
    if (signedIn) signedOut = false;
    return signedIn;
  }).catch(() => false);
  readAccount();
  login.addEventListener('click',event => {
    if (window.feedbackHasUnsaved?.() && !confirm('Le modifiche non sono salvate. Vuoi accedere di nuovo senza esportarle?')) event.preventDefault();
  });
  window.feedbackRemote = {
    load,save,hasUpdates,publishedRound,readAccount,snapshot,limits,
    // The cloud revision the page holds: a save starts from it (the safety copy keeps it).
    revision: () => etag,
    unconfirmed: () => [...unconfirmed],
    loaded: () => loaded,
    signedOut: () => signedOut,
    account: syncAccount,
    failed: error => {
      if (error.status === 401) {
        signedOut = true;
        syncAccount(false);
      }
    }
  };
})();
