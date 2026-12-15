"use strict";
/* Feedback document, start. Last of the four page scripts (see feedback-data.js): every
   function is defined by now. Locks the controls, loads the draft (cloud or browser),
   then unlocks them and keeps the cloud draft in step with other devices. */
controls(true);
let restoredCopy = false;
(async () => {
  try {
    if (remote) {
      const existing = await remote.load(validate);
      if (existing) draft = existing;
      remoteReady = true;
      remote.account(true);
      saved.textContent = existing ? "Risposte ripristinate dal cloud." : "Nessuna risposta nel cloud: puoi iniziare.";
      // The browser's copy that never reached the cloud (R2): offered while the cloud is still at
      // the revision the copy started from (6.29, see backupStore); a copy written before 6.29 has
      // no revision, and keeps the comparison of the two times.
      const copy = await readBackup();
      const current = copy?.from ? copy.from === remote.revision()
        : Date.parse(copy?.at) > Date.parse(existing?.updated ?? 0);
      if (copy && !copy.arrived && copy.draft?.version === spec.version && current) {
        const when = new Date(copy.at).toLocaleString("it-IT");
        if (window.confirm("In questo browser ci sono risposte del " + when + " che non sono arrivate al cloud. Le ripristino?")) {
          draft = validate(copy.draft);
          restoredCopy = true;
          saved.textContent = "Risposte ripristinate da questo browser: le salvo nel cloud.";
        } else {
          await markBackupArrived(copy);
        }
      } else if (copy && !copy.arrived && copy.draft?.version && copy.draft.version !== spec.version) {
        // A copy of another round that never reached the cloud (DF-09 of the Vaglio review,
        // 2026-11-13): until then it was dropped without a word. It cannot join this round, so
        // the page offers to save it as a file before letting it go.
        const when = new Date(copy.at).toLocaleString("it-IT");
        if (window.confirm("In questo browser ci sono risposte del giro " + copy.draft.version + ", del " + when + ", che non sono arrivate al cloud. Le esporto in un file prima di scartarle?"))
          await exportZip(copy.draft, copy.draft.version);
        await markBackupArrived(copy);
      }
    } else {
      db = await new Promise((resolve, reject) => {
        const request = indexedDB.open(PRODUCT_KEY + "-feedback", 1);
        request.onupgradeneeded = () =>
          request.result.createObjectStore("drafts");
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
        request.onblocked = () =>
          reject(Error("Chiudi le altre schede del documento."));
      });
      db.onversionchange = () => {
        db.close();
        db = null;
        saved.textContent = "Memoria chiusa da un'altra scheda: esporta le risposte.";
      };
      const existing = await new Promise((resolve, reject) => {
        const request = db
          .transaction("drafts")
          .objectStore("drafts")
          .get("current");
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      if (existing) draft = validate(existing);
      saved.textContent = draft.updated
        ? "Risposte ripristinate dal browser."
        : "Nessuna risposta salvata: puoi iniziare.";
    }
  } catch (error) {
    remote?.failed(error);
    const needsLogin = remote && error.status === 401;
    saved.textContent = needsLogin
      ? "Accedi con GitHub per compilare il documento e importare le risposte."
      : (remote ? "Cloud non disponibile. " : "Memoria non disponibile o dati non leggibili. Esporta le risposte prima di chiudere. ") + error.message;
    saved.classList.toggle("error", !needsLogin);
  } finally {
    loaded = remote ? remoteReady : true;
    alignDocumentVersion();
    hydrate();
    controls(!loaded);
    refreshNavigation();
    // A restored copy goes to the cloud at once, as any other edit would.
    if (restoredCopy) {
      revision++;
      save();
    }
  }
})();

window.feedbackHasUnsaved = () => revision !== persistedRevision;
window.feedbackSaveForLogout = async () => {
  const done = await save() && revision === persistedRevision;
  if (done) await dropBackup();
  return done;
};
async function refreshRemote() {
  if (!remote || !remoteReady || syncing || pendingSaves || revision !== persistedRevision || document.hidden) return;
  const observed = revision;
  syncing = true;
  let locked = false;
  try {
    if (!await remote.hasUpdates() || observed !== revision || pendingSaves) return;
    controls(true);
    locked = true;
    const existing = await remote.load(validate);
    draft = existing || blank();
    alignDocumentVersion();
    revision++;
    persistedRevision = revision;
    hydrate();
    saved.textContent = "Risposte aggiornate dal cloud.";
    saved.classList.remove("error");
  } catch (error) {
    remote.failed(error);
    saved.textContent = "Sincronizzazione non riuscita. " + error.message;
    saved.classList.add("error");
  } finally {
    if (locked) { controls(false); refreshNavigation(); }
    syncing = false;
  }
}
if (remote) {
  setInterval(refreshRemote,15000);
  window.addEventListener("focus",refreshRemote);
  // Back online, after the saves still on their way: since Ricevuta (2026-11-13) a failed save may
  // still be reading the cloud for its lost answer, and an event that came meanwhile was dropped,
  // so the edit stayed unsaved until the next one.
  window.addEventListener("online",() => {
    if (!remoteReady) return;
    saveQueue.then(() => {
      if (revision !== persistedRevision) save();
      else refreshRemote();
    });
  });
  document.addEventListener("visibilitychange",() => { if (!document.hidden) refreshRemote(); });
  window.addEventListener("beforeunload",event => {
    if (revision !== persistedRevision) { event.preventDefault(); event.returnValue = ""; }
  });
}
