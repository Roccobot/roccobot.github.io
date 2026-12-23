"use strict";
/* Feedback document, start. Last of the four page scripts (see feedback-data.js): every
   function is defined by now. Locks the controls, loads the draft (cloud or browser),
   then unlocks them and keeps the cloud draft in step with other devices. */
controls(true);
let restoredCopy = false;
/* The round in force when it is not the page's, or nothing. The page is an old one left open, or the
   page of a round published by mistake and taken back: its save would empty the answers of the
   round in force everywhere. When the page is the one the Worker serves now, its round is the one
   in force whatever the cloud holds, and the page goes on. The Worker applies the same rule. */
async function roundInForce(existing) {
  if (!existing || existing.version === spec.version) return "";
  const published = await remote.publishedRound();
  if (published === spec.version) return "";
  return roundOrder(existing.version, spec.version) > 0 || published && roundOrder(published, spec.version) < 0
    ? published || existing.version : "";
}
// A page that is not in force: its fields are locked and it says to reload. Esporta and Copia stay,
// for what is on the page, and so do the buttons of the dialog of the Back key.
let reloadingOld = false;
function lockForOtherRound(round) {
  otherRound = round;
  if (altroOverlay && !altroOverlay.hidden) setAltroOverlayOpen(false);
  devicesDialog.close();
  controls(true);
  for (const button of document.querySelectorAll('[data-command="export"], [data-command="copy"], #leave-dialog button'))
    button.disabled = false;
  refreshNavigation();
  saved.textContent = otherRoundNotice();
  saved.classList.add("error");
  report("");
  if (document.querySelector("#round-reload")) return;
  const reload = el("button", "Ricarica la pagina", "round-reload");
  reload.type = "button";
  reload.id = "round-reload";
  reload.addEventListener("click", async () => {
    // Edits the cloud does not have are in the browser's copy, offered after the reload: then the
    // browser has nothing to warn about.
    const copy = await readBackup();
    reloadingOld = Boolean(copy && !copy.arrived);
    location.reload();
  });
  saved.after(reload);
}
/* A round left with answers never sent: the page starts the new one from scratch, so it offers
   them as a file first. Once per round and per browser, unless they change: a round left on
   purpose is not asked about again. Nothing changes in the cloud until the first edit, so a page
   already open, which finds them while another device is still writing, asks at that edit
   (`leftRound`). Returns whether they are dealt with. */
const leavesAnswers = (existing) => Boolean(existing) && existing.version !== spec.version && !existing.completed &&
  !continuesRound(existing.version) && answersOf(existing).length > 0;
async function offerLeftRound(existing) {
  if (!leavesAnswers(existing)) return true;
  const mark = existing.version + " " + answersOf(existing).join(" ");
  if (await readLeftRound() === mark) return true;
  if (window.confirm("Il giro " + existing.version + " contiene risposte non inviate. Vuoi esportarle in un file prima di passare al giro " + spec.version + "?") &&
      !await exportZip(existing, existing.version)) return false;
  await markLeftRound(mark);
  return true;
}
// Whether a copy of this browser says what the cloud says.
const sameAnswers = (copy, existing) => copy.version === (existing || blank()).version &&
  JSON.stringify(answersOf(copy, true)) === JSON.stringify(answersOf(existing || blank(), true));
/* A copy that never reached the cloud and cannot go back on the page: of another round, or left
   behind by a later save, which to restore it would overwrite. The page says it is here and offers
   it as a file. A copy that says what the cloud says did arrive, and only its confirmation was
   lost. Returns whether it is dealt with: an export that fails is offered again. */
async function offerCopy({ draft: copy, at }, existing) {
  if (sameAnswers(copy, existing)) return true;
  const when = new Date(at).toLocaleString("it-IT");
  return !window.confirm(copy.version === spec.version
    ? "In questo browser ci sono risposte del " + when + " che non sono arrivate al cloud, dove nel frattempo ne sono state salvate altre. Vuoi esportare in un file quelle di questo browser?"
    : "In questo browser ci sono risposte del giro " + copy.version + ", del " + when + ", che non sono arrivate al cloud. Vuoi esportarle in un file prima di scartarle?") ||
    await exportZip(copy, copy.version);
}
(async () => {
  try {
    if (remote) {
      const existing = await remote.load(validate);
      remoteReady = true;
      remote.account(true);
      otherRound = await roundInForce(existing);
      if (otherRound) return;
      if (existing) draft = existing;
      if (!await offerLeftRound(existing)) leftRound = structuredClone(existing);
      saved.textContent = existing ? "Risposte ripristinate dal cloud." : "Nessuna risposta nel cloud: puoi iniziare.";
      // The browser's copy that never reached the cloud (R2): offered back while the cloud is still
      // at the revision the copy started from (6.29, see backupStore), or at one of the page's own
      // saves, whose answer was lost; a copy written before 6.29 has no revision, and keeps the
      // comparison of the two times.
      const copy = await readBackup();
      const current = copy?.from ? copy.from === remote.revision() || Boolean(copy.sent?.includes(remote.loaded()))
        : Date.parse(copy?.at) > Date.parse(existing?.updated ?? 0);
      if (copy && !copy.arrived && copy.draft?.version) {
        // A copy with the cloud's answers still counts when it holds an Invia the cloud does not have.
        const arrived = sameAnswers(copy.draft, existing) && (copy.draft.completed || null) === (existing?.completed || null);
        const when = new Date(copy.at).toLocaleString("it-IT");
        if (copy.draft.version !== spec.version || !current || arrived) {
          if (await offerCopy(copy, existing)) await markBackupArrived(copy);
        } else if (window.confirm("In questo browser ci sono risposte del " + when + " che non sono arrivate al cloud. Vuoi ripristinarle?")) {
          draft = validate(copy.draft);
          restoredCopy = true;
          ownCopies.add(copy.at);
          saved.textContent = "Risposte ripristinate da questo browser: salvataggio nel cloud in corso.";
        } else {
          await markBackupArrived(copy);
        }
      }
      for (const kept of await readKept())
        if (await offerCopy(kept, existing)) await forgetKept((other) => other.at === kept.at);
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
    if (otherRound) lockForOtherRound(otherRound);
    else {
      if (remoteReady && !restoredCopy && !saved.classList.contains("error")) saved.textContent += sendState();
      controls(!loaded);
      refreshNavigation();
    }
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
// The error of the last check of the cloud, and the state line it took the place of: when a check
// answers again and nothing changed, that line is still true and comes back.
let syncError = null;
function clearSyncError() {
  if (!syncError) return;
  if (saved.textContent === syncError.text) {
    saved.textContent = syncError.before;
    saved.classList.remove("error");
  }
  syncError = null;
}
async function refreshRemote() {
  if (!remote || !remoteReady || otherRound || syncing || pendingSaves || document.hidden) return;
  if (revision !== persistedRevision) {
    // Edits an expired session stopped leave as soon as it is valid again, also from another tab.
    if (!remote.signedOut() || saveTimer !== null) return;
    syncing = true;
    const back = await remote.readAccount();
    syncing = false;
    if (back && revision !== persistedRevision && !pendingSaves) save();
    return;
  }
  const observed = revision;
  syncing = true;
  let locked = false;
  try {
    const updated = await remote.hasUpdates();
    clearSyncError();
    if (!updated || observed !== revision || pendingSaves) return;
    controls(true);
    locked = true;
    const existing = await remote.load(validate);
    const round = await roundInForce(existing);
    if (round) {
      lockForOtherRound(round);
      return;
    }
    report("");
    if (existing?.version !== spec.version) leftRound = leavesAnswers(existing) ? structuredClone(existing) : null;
    draft = existing || blank();
    alignDocumentVersion();
    revision++;
    persistedRevision = revision;
    hydrate();
    saved.textContent = "Risposte aggiornate dal cloud." +
      (leftRound ? " Il giro " + leftRound.version + " contiene risposte non inviate." : sendState());
    saved.classList.remove("error");
  } catch (error) {
    remote.failed(error);
    const signedOut = error.status === 401;
    // The check is a HEAD, whose answer has no words of the Worker's: an expired session is told here.
    const text = signedOut ? "Sessione scaduta: accedi con GitHub." : "Sincronizzazione non riuscita. " + error.message;
    // An edit made while the check was on its way has written a line of its own.
    if (observed === revision) {
      const before = saved.textContent === syncError?.text ? syncError.before : saved.textContent;
      syncError = { text, before };
      saved.textContent = text;
      saved.classList.add("error");
    }
  } finally {
    if (locked && !otherRound) { controls(false); refreshNavigation(); }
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
    if (revision !== persistedRevision && !reloadingOld) { event.preventDefault(); event.returnValue = ""; }
  });
}
