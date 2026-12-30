"use strict";
/* Feedback document, data and saving. Loaded first of the four page scripts, which share
   one global scope in this order: feedback-data.js, feedback-ui.js, feedback-nav.js,
   feedback-start.js. Holds the page data (spec), the draft and its state, JSON
   validation, the text summary and the save queue (cloud or IndexedDB). It only calls
   the other files at run time, never while loading: alignDocumentVersion() uses
   syncAltroFields() from feedback-ui.js, save() lockForOtherRound() from feedback-start.js. */
// The two widths of the page, for the scripts in one place since 6.29 (H24 of the 6.25 review):
// the phone up to 720 px, the two columns from 1100 px. feedback.css writes the same two numbers
// in its @media blocks, and its note there names these constants.
const MOBILE_UI = window.matchMedia("(max-width: 720px)");
const DESKTOP_UI = window.matchMedia("(min-width: 1100px)");
const spec = JSON.parse(document.querySelector("#feedback-data").textContent);
if (!Array.isArray(spec.labels)) spec.labels = [];
if (!Array.isArray(spec.questions)) spec.questions = [];
// The outcome labels and the project come from the embedded data (feedback-build.py).
const outcomes = spec.outcomes.map((outcome) => outcome.label);
const maxFile = 8 * 1024 * 1024,
  maxTotal = 20 * 1024 * 1024;
// The longest text of a field the Worker saves (validDraft in worker.mjs). save() names the field
// that goes past it; a draft read from a file or from the browser may hold a longer one, up to the
// size of an attachment, or the page would refuse its own export and its own safety copy.
const maxText = 100000, maxReadText = maxFile;
// Attachments without a preview of their own, shown as a box with their extension: the type
// the page records, the extension that names it, and the formats its first bytes must show (none
// for the text formats). A CBR can also be a renamed ZIP. Since Scaffale (2026-11-08) EPUB, CBZ,
// CBR, RAR and Markdown join ZIP; since Bobina (2026-11-13) JSON, MP4 and plain text. The
// server's list, with the same types, is cloud/feedback/attachment-types.mjs.
const fileKinds = {
  "application/pdf": { ext: "pdf", signatures: ["pdf"] },
  "application/zip": { ext: "zip", signatures: ["zip"] },
  "application/epub+zip": { ext: "epub", signatures: ["zip"] },
  "application/vnd.comicbook+zip": { ext: "cbz", signatures: ["zip"] },
  "application/vnd.comicbook-rar": { ext: "cbr", signatures: ["rar", "zip"] },
  "application/vnd.rar": { ext: "rar", signatures: ["rar"] },
  "text/markdown": { ext: "md", signatures: [] },
  "application/json": { ext: "json", signatures: [] },
  "video/mp4": { ext: "mp4", signatures: ["mp4"] },
  "text/plain": { ext: "txt", signatures: [] },
};
const allowedMime = ["image/png", "image/jpeg", "image/webp", "image/gif", "image/svg+xml", ...Object.keys(fileKinds)];
// Preserve the historical images key in JSON drafts; it also holds ZIP files. In the page
// and in the browser's own store an attachment is {name, type, size, blob}: the original
// bytes as a file, never as text.
// `decisions` stays in schema 1 and holds the answers to the "Domande" block (from 2026-10-08;
// from 2026-10-03 to then the page asked none). Answers to questions no longer on the page are
// kept as they are: the Worker requires the key, and an import must give them back unchanged.
// The devices of the page, from the fields of its dialog (feedback-build.py's profile): `device`
// for the Mac or the phone, the key schema 1 has always had; a profile with more devices adds its
// own keys, as the `tablet` of the Android DFs.
const DEVICE_KEYS = [...document.querySelectorAll("#devices-dialog input")].map((field) => field.id);
const blank = () => ({
  schema: 1,
  project: spec.project,
  version: spec.version,
  installed: "",
  ...Object.fromEntries(DEVICE_KEYS.map((key) => [key, ""])),
  notes: "",
  extra: { images: [] },
  entries: {},
  decisions: {},
  labels: {},
  updated: null,
  completed: null,
});
let draft = blank(),
  db = null,
  revision = 0,
  loaded = false,
  saveQueue = Promise.resolve(),
  saveTimer = null,
  persistedRevision = 0,
  pendingSaves = 0,
  remoteReady = false,
  // The answers are being read, at the start or from the cloud: until then nothing joins them.
  syncing = false,
  answersRead = Promise.resolve(),
  // How many times Importa or Azzera put other answers in the place of these.
  replacements = 0;
const remote = window.feedbackRemote;
async function answersReady() {
  while (syncing) await answersRead;
}
// The save status line in the strip.
const saved = document.querySelector("#saved");
function entry(id) {
  return (
    draft.entries[id] ??
    (draft.entries[id] = { status: "", comment: "", images: [] })
  );
}
function usedAttachmentBytes() {
  return [draft.extra, ...Object.values(draft.entries)].reduce((sum, value) =>
    sum + value.images.reduce((bytes, file) => bytes + file.size, 0), 0);
}
function decision(id) {
  return draft.decisions[id] ?? (draft.decisions[id] = { choice: "", comment: "" });
}
function labelEntry(id) {
  return draft.labels[id] ?? (draft.labels[id] = { revision: "" });
}
// Empty revision keeps the proposal, which left as it is counts as approved. A cleared field says
// 'remove this text' (the user's choice), and is stored as a one-character sentinel.
const LABEL_CLEARED = "\u0001";
function labelById(id) {
  return (spec.labels || []).find((item) => item.id === id);
}
/* What a proposal of the source holds: the text to approve, and what helps to judge it, the text
   the app had before and the English one, which the page shows apart, read only. The source writes
   them in two forms:
   - a card of short texts, one per line, each with its note after three spaces:
     `Tema scuro   (prima: Modalità scura · en: Dark Mode)`, or `(nuovo · en: ...)`;
   - a long text, with the two under a line `---`, after `Prima: ` and `Inglese: `.
   A proposal in neither form is all text. */
const LABEL_NOTE = / {3}\((?:nuovo|prima: (.*?)) · en: (.*)\)$/;
const LABEL_TAIL = /\n---\n(Prima: ([\s\S]*?)\nInglese: ([\s\S]*))$/;
const labelPartsRead = new Map();
function labelParts(item) {
  if (labelPartsRead.has(item.id)) return labelPartsRead.get(item.id);
  const tail = LABEL_TAIL.exec(item.proposal);
  const parts = { text: item.proposal, notes: [], suffixes: [], tail: "" };
  if (tail) {
    parts.tail = tail[0].slice(1);
    parts.text = item.proposal.slice(0, tail.index).trimEnd();
    parts.notes = [{ was: tail[2] === "(testo nuovo)" ? "" : tail[2], en: tail[3] }];
  } else {
    parts.text = item.proposal.split("\n").map((line) => {
      const note = LABEL_NOTE.exec(line);
      if (!note) return line;
      const text = line.slice(0, note.index);
      parts.suffixes.push(note[0]);
      parts.notes.push({ text, was: note[1], en: note[2] });
      return text;
    }).join("\n");
  }
  labelPartsRead.set(item.id, parts);
  return parts;
}
/* A revision as its field shows it. The field takes plain text, and the text alone; a draft saved by
   an older page can hold the notes too, and lines its field rewrote as Markdown without anybody
   touching them (`a_1.jpg, a_2.jpg` as `a*1.jpg, a*2.jpg`). A line that is the proposal's, as that
   field rewrote it, is the proposal's again, and a note still as the source writes it leaves the
   text. A line edited by hand, or a note with an edit in it, shows as it was saved, letter by
   letter: nothing in it says which signs were typed. The draft changes only when the card is
   edited. */
function labelRevised(item, revision) {
  const parts = labelParts(item);
  const rewrite = window.feedbackFormatting?.asMarkdown;
  if (rewrite && !parts.rewritten) {
    const now = item.proposal.split("\n"), then = rewrite(item.proposal).split("\n");
    parts.rewritten = new Map(now.length === then.length
      ? then.map((line, index) => [line, now[index]]).filter(([line, own]) => line !== own) : []);
    parts.suffixes.push(...parts.suffixes.map(rewrite));
  }
  let text = revision.split("\n").map((line) => parts.rewritten?.get(line) ?? line).join("\n");
  if (parts.tail) return text.endsWith(parts.tail) ? text.slice(0, -parts.tail.length).trimEnd() : text;
  if (!parts.suffixes.length) return text;
  return text.split("\n").map((line) => {
    const note = parts.suffixes.find((suffix) => line.endsWith(suffix));
    return note ? line.slice(0, -note.length) : line;
  }).join("\n");
}
function labelShown(item) {
  const revision = labelEntry(item.id).revision;
  if (revision === LABEL_CLEARED) return "";
  if (revision === "") return labelParts(item).text;
  return labelRevised(item, revision);
}
function labelDirty(item) {
  return labelShown(item) !== labelParts(item).text;
}
function writeLabel(item, text) {
  const value = labelEntry(item.id);
  if (text === labelParts(item).text) value.revision = "";
  else if (!text.trim()) value.revision = LABEL_CLEARED;
  else value.revision = text;
}
function validate(raw) {
  if (
    !raw ||
    raw.schema !== 1 ||
    raw.project !== spec.project ||
    !raw.entries ||
    typeof raw.entries !== "object" ||
    Array.isArray(raw.entries) ||
    !raw.decisions ||
    typeof raw.decisions !== "object" ||
    Array.isArray(raw.decisions) ||
    (raw.labels !== undefined &&
      (typeof raw.labels !== "object" || Array.isArray(raw.labels)))
  )
    throw Error("Il file è incompleto o danneggiato.");
  const clean = blank();
  let total = 0;
  for (const key of ["version", "installed", "device", "notes"]) {
    if (typeof raw[key] !== "string" || raw[key].length > maxReadText)
      throw Error("Campo non valido: " + key);
    clean[key] = raw[key];
  }
  // A device other than `device` is optional, as the `tablet`: a draft from before it has none.
  for (const key of DEVICE_KEYS.filter((key) => key !== "device")) {
    if (raw[key] === undefined) continue;
    if (typeof raw[key] !== "string" || raw[key].length > maxReadText)
      throw Error("Campo non valido: " + key);
    clean[key] = raw[key];
  }
  for (const key of ["updated", "completed"]) {
    if (
      raw[key] !== undefined &&
      raw[key] !== null &&
      (typeof raw[key] !== "string" || !Number.isFinite(Date.parse(raw[key])))
    )
      throw Error("Data non valida.");
    clean[key] = raw[key] ?? null;
  }
  if (
    Object.keys(raw.entries).length > 500 ||
    Object.keys(raw.decisions).length > 100 ||
    Object.keys(raw.labels || {}).length > 200
  )
    throw Error("Troppe voci.");
  function cleanAttachments(images) {
    return images.map((img) => {
      if (
        !img ||
        typeof img.name !== "string" ||
        img.name.length > 500 ||
        !allowedMime.includes(img.type) ||
        !Number.isInteger(img.size) ||
        img.size < 1 ||
        img.size > maxFile
      )
        throw Error("Allegato non valido.");
      let blob;
      if (img.blob instanceof Blob) blob = img.blob;
      else if (typeof img.data === "string" && img.data.startsWith("data:" + img.type + ";base64,")) {
        // Drafts and JSON exports made before 2026-10-03 carry each file as base64 text.
        const encoded = img.data.split(",")[1];
        if (
          !/^[A-Za-z0-9+/]*={0,2}$/.test(encoded) ||
          encoded.length % 4 !== 0 ||
          encoded.length > Math.ceil(maxFile / 3) * 4
        )
          throw Error("Dati allegato non validi.");
        const binary = atob(encoded), bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        blob = new Blob([bytes], { type: img.type });
      } else throw Error("Allegato non valido.");
      if (blob.size !== img.size) throw Error("Dimensione allegato non valida.");
      total += blob.size;
      if (total > maxTotal) throw Error("Gli allegati superano 20 MB.");
      if (blob.type !== img.type) blob = new Blob([blob], { type: img.type });
      return { name: img.name, type: img.type, size: img.size, blob };
    });
  }
  if (raw.extra !== undefined) {
    if (!raw.extra || !Array.isArray(raw.extra.images) || raw.extra.images.length > 30)
      throw Error("Allegati delle osservazioni non validi.");
    clean.extra = { images: cleanAttachments(raw.extra.images) };
  }
  for (const [id, value] of Object.entries(raw.entries)) {
    if (
      !/^\d+\.\d+(?:\.\d+)?-\d+$/.test(id) ||
      !value ||
      typeof value.comment !== "string" ||
      value.comment.length > maxReadText ||
      !Array.isArray(value.images) ||
      value.images.length > 30
    )
      throw Error("Risposta non valida.");
    const status =
      // Labels of drafts older than the current outcomes, kept so those drafts still import.
      { OK: "Tutto OK", "Da correggere": "Non approvato", "Non provato": "" }[
        value.status
      ] ?? value.status;
    if (status !== "" && !outcomes.includes(status))
      throw Error("Esito non valido.");
    const images = cleanAttachments(value.images);
    clean.entries[id] = { status, comment: value.comment, images };
  }
  for (const [id, value] of Object.entries(raw.decisions)) {
    if (
      !/^d-[a-z0-9-]+$/.test(id) ||
      !value ||
      typeof value.choice !== "string" ||
      typeof value.comment !== "string" ||
      value.comment.length > maxReadText
    )
      throw Error("Decisione non valida.");
    clean.decisions[id] = { choice: value.choice, comment: value.comment };
  }
  for (const [id, value] of Object.entries(raw.labels || {})) {
    if (
      !/^e-[A-Za-z0-9._-]+$/.test(id) ||
      !value ||
      typeof value.revision !== "string" ||
      value.revision.length > maxReadText
    )
      throw Error("Etichetta non valida.");
    clean.labels[id] = { revision: value.revision };
  }
  return clean;
}
// The order of two rounds, negative when a comes first, as round_key of feedback-build.py: SlimVer
// as a decimal number, SemVer part by part, every SemVer after every SlimVer (AIV's `Ripartenza`).
// A document with `semverOnly` (Difform, which never used SlimVer) reads a version of two numbers
// as SemVer with the patch left out: 1.1 is 1.1.0, before 1.2.0. A version in neither scheme gives
// NaN, so a draft that has one never goes on with a round (Aomidori's guard, 2026-12-04).
function roundOrder(a, b) {
  const key = (v) => {
    if (!/^\d+\.\d+(?:\.\d+)?$/.test(v)) return null;
    const parts = String(v).split(".").map(Number);
    if (spec.semverOnly) return [1, ...parts, 0].slice(0, 4);
    return parts.length === 3 ? [1, ...parts] : [0, Number(v), 0, 0];
  };
  const x = key(a), y = key(b);
  if (!x || !y) return NaN;
  for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
  return 0;
}
// Whether this document goes on with the round of a draft (`spec.continues`): see below.
function continuesRound(version) {
  return Boolean(spec.continues) &&
    roundOrder(version, spec.continues) >= 0 &&
    roundOrder(version, spec.version) < 0;
}
// What a draft says, without the empty answers the page makes as it draws the cards: the answers
// that leave the draft at a new round, and with [all] the ones that stay too. Two drafts say the
// same when these are equal, whatever the order of their keys.
function answersOf(value, all = false) {
  const files = (images) => (images || []).map((file) => [file.name, file.type, file.size]);
  const said = [
    ["notes", (value.notes || "").trim()],
    ["extra", files(value.extra?.images)],
    ...Object.entries(value.entries || {}).map(([id, item]) => [id, item.status || "", item.comment.trim(), files(item.images)]),
    ...Object.entries(value.labels || {}).map(([id, item]) => [id, item.revision]),
  ];
  if (all) said.push(
    ["installed", value.installed || ""],
    ...DEVICE_KEYS.map((key) => [key, (value[key] || "").trim()]),
    ...Object.entries(value.decisions || {}).map(([id, item]) => [id, item.choice, item.comment.trim()]),
  );
  return said.filter((item) => item.slice(1).some((part) => part.length)).map((item) => JSON.stringify(item)).sort();
}
function alignDocumentVersion() {
  // A new release of the document clears the free fields (rounds 3.25-3.30, 3.37 note A).
  // Only a page of the round in force comes here in the cloud: any other leaves the draft alone
  // (roundInForce in feedback-start.js), and answers never sent are offered as a file first
  // (offerLeftRound).
  // The devices stay, and so do decisions. The 'I installed this version' confirmation resets: it
  // belongs to the new round.
  // A new round that does not go on with the previous one starts from scratch (the user's choice
  // B1 of 2026-10-16): the round he sent delivered every answer and label revision, so a test
  // proposed again after a fix starts from Non provato. Until then answers to tests still listed
  // stayed, and the 2.10 page showed the 2.01 verdicts on the two tests it proposed again.
  // Answers to tests no longer listed go, with their attachments, and so do label revisions
  // no longer listed (2026-10-03): their round was delivered and read, and kept they made
  // every export carry every round since 3.13. Decisions stay: old drafts keep them as they are.
  // A cumulative document (`spec.continues`, the user's rule of 2026-10-12) goes on with a round
  // he has not sent yet: a draft of that round keeps Altro and its attachments, because he is
  // still writing them, with the answers to tests still listed; only the 'installed'
  // confirmation resets, since there is a new
  // version to install. The round can go on for more releases in a row (6.20, 6.21 and 6.22,
  // the user's go-ahead of 2026-10-15), so a draft saved on any page of the series keeps them,
  // from the round named up to this one. Until 6.22 only a draft of the round named did, and a
  // draft saved on the 6.21 page lost Altro on the 6.22 one. Versions compare with roundOrder,
  // like round_key of feedback-build.py: as decimal numbers, `Number('1.3.0')` is NaN, and
  // Difform's 1.3.0 page dropped Altro and the answers of the 1.0 round it continues.
  if (draft.version === spec.version) return;
  const goesOn = continuesRound(draft.version);
  const listed = new Set(spec.items.map((item) => item.id));
  for (const id of Object.keys(draft.entries)) if (!goesOn || !listed.has(id)) delete draft.entries[id];
  const open = new Set(spec.labels.map((item) => item.id));
  for (const id of Object.keys(draft.labels)) if (!goesOn || !open.has(id)) delete draft.labels[id];
  if (!goesOn) {
    draft.notes = "";
    draft.extra = { images: [] };
  }
  draft.completed = null;
  draft.version = spec.version;
  draft.installed = "";
  syncAltroFields();
}
// --- The browser's safety copy of a cloud draft (R2, the user's choice of 2026-10-06) ---
// Before every cloud save the page keeps a copy, attachments included, in a store of its own;
// the copy is marked as arrived when the cloud confirms. A copy that never arrived (a session
// that expired, a lost connection) is offered back at the next load, if it is newer than the
// cloud's. Until then the edits lived only in memory, and a reload lost them.
// ⚠️ Since 6.29 (H19 and H20 of the 6.25 review) three things changed here:
// - one connection for the page, kept open; until 6.28 every write opened a new one;
// - the arrival is a small key of its own (`arrived`, the time of the copy that arrived), so the
//   copy with its attachments is written once per save and not twice;
// - the copy keeps the cloud revision it starts from (`from`), and is offered back when the cloud
//   is still at that revision. Until 6.28 the device's clock was compared with the server's, and a
//   phone a few seconds behind hid the very edit the copy was there to save.
// The copy also keeps the digests of the saves whose answer had not come (`sent`): when the cloud
// holds one of them, its new revision is this page's own.
// The product's first word, lowercase (`aiv`, `aomidori`, `difform`): it names what the page keeps
// in the browser and the Markdown it puts on the clipboard. Aomidori's Mac and Android pages live
// on two origins, so one name serves both.
const PRODUCT_KEY = spec.project.split(" ")[0].toLowerCase();
const BACKUP_NAME = PRODUCT_KEY + "-feedback-backup";
let backupBase = null;
function backupStore(mode) {
  if (!backupBase) backupBase = new Promise((resolve, reject) => {
    const request = indexedDB.open(BACKUP_NAME, 1);
    request.onupgradeneeded = () => request.result.createObjectStore("copies");
    request.onerror = () => { backupBase = null; reject(request.error); };
    request.onsuccess = () => {
      const base = request.result;
      base.onversionchange = () => { base.close(); backupBase = null; };
      resolve(base);
    };
  });
  return backupBase.then((base) => base.transaction("copies", mode).objectStore("copies"));
}
// The copies this page wrote or put back, by their time: an edit of the page takes their place. Any
// other copy that never arrived, of another tab or of an offer whose export failed, is set aside in
// `kept` before the page writes over it, and offered at the next opening.
const ownCopies = new Set();
async function writeBackup(copy) {
  try {
    const store = await backupStore("readwrite");
    ownCopies.add(copy.at);
    const old = store.get("cloud"), arrived = store.get("arrived"), kept = store.get("kept");
    kept.onsuccess = () => {
      const last = old.result;
      if (last && !last.arrived && arrived.result !== last.at && !ownCopies.has(last.at))
        store.put([...(kept.result || []), last], "kept");
      store.put(copy, "cloud");
    };
  } catch { /* A browser without storage keeps working on the cloud alone. */ }
}
// Drops the copies set aside that [gone] says are dealt with.
async function forgetKept(gone) {
  try {
    const store = await backupStore("readwrite"), kept = store.get("kept");
    kept.onsuccess = () => {
      const all = kept.result || [], rest = all.filter((copy) => !gone(copy));
      if (rest.length === all.length) return;
      if (rest.length) store.put(rest, "kept");
      else store.delete("kept");
    };
  } catch { /* They are offered once more, and can be declined. */ }
}
async function markBackupArrived(copy) {
  try {
    const store = await backupStore("readwrite");
    store.put(copy.at, "arrived");
  } catch { /* Without the mark the copy is offered once more, and can be declined. */ }
}
// Esci clears the copy: on a borrowed device nothing of the round stays behind.
async function dropBackup() {
  try {
    const store = await backupStore("readwrite");
    store.delete("cloud");
    store.delete("arrived");
    store.delete("left");
    store.delete("kept");
  } catch { /* Nothing to clear. */ }
}
async function readBackupKeys(...keys) {
  try {
    const store = await backupStore("readonly");
    return await Promise.all(keys.map((key) => new Promise((resolve) => {
      const request = store.get(key);
      request.onsuccess = () => resolve(request.result ?? null);
      request.onerror = () => resolve(null);
    })));
  } catch { return keys.map(() => null); }
}
async function readBackup() {
  const [copy, arrived] = await readBackupKeys("cloud", "arrived");
  return copy ? { ...copy, arrived: Boolean(copy.arrived) || arrived === copy.at } : null;
}
const readKept = async () => (await readBackupKeys("kept"))[0] || [];
// The round left without sending it whose answers this browser has already offered as a file
// (offerLeftRound in feedback-start.js): the round and what it said.
const readLeftRound = async () => (await readBackupKeys("left"))[0];
async function markLeftRound(mark) {
  try {
    const store = await backupStore("readwrite");
    store.put(mark, "left");
  } catch { /* Without the mark the offer comes back at the next opening. */ }
}
// --- The state line ---
/* One short line, always one (the user's request, 2026-12-26): the strip never changes height while
   the page works. It says that everything is saved, that the round is sent, or that something is
   wrong; why a save is refused goes to a notice (saveFailed), once. */
const SYNC_ERROR = "Errore di sincronizzazione: salva in locale per sicurezza";
// What to do when a save that failed under a command (Invia, Importa, Azzera tutto) arrives later,
// with the return of the network: that command is done only then. An edit forgets it.
let whenSaved = null;
function setState(text, error = false) {
  if (saved.textContent !== text) saved.textContent = text;
  saved.classList.toggle("error", error);
}
// The product and its platform as the tab names them: 'DF AIV', 'DF Aomidori macOS'.
const DOCUMENT_NAME = document.title.replace(/^DF /, "") || spec.project;
function sentLine(iso) {
  const sent = new Date(iso);
  const day = sent.toDateString() === new Date().toDateString() ? ""
    : " il " + sent.toLocaleDateString("it-IT", { day: "2-digit", month: "2-digit" });
  return "DF di " + DOCUMENT_NAME + " " + spec.version + " inviato" + day + " alle " +
    sent.toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" });
}
// Everything on the page is saved: that, or the round sent, which says it too.
function showSaved() {
  setState(!remote ? "Salvato in questo browser." : draft.completed ? sentLine(draft.completed) : "Salvato su cloud.");
}
const signedOutLine = "Sessione scaduta: accedi con GitHub";
/* A save or a check that failed. The line keeps to its words; a refusal of the Worker has a reason
   the user can act on, told once in a notice until a save arrives. */
let toldReason = "";
function saveFailed(error) {
  setState(error.status === 401 ? signedOutLine : remote ? SYNC_ERROR : "Non salvato: esporta le risposte prima di chiudere", true);
  if (!remote || error.status && error.status !== 401) tellReason(error.message);
  else toldReason = "";
}
function tellReason(reason) {
  if (toldReason === reason) return;
  toldReason = reason;
  report(reason, true);
}
// --- Saves the page does not send ---
// The round in force when it is not the page's: the page is an old one left open, or the page of a
// round published by mistake and taken back, and nothing of it goes to the cloud any more
// (lockForOtherRound in feedback-start.js).
let otherRound = "";
// A round left with answers never sent that the cloud showed to a page already open: the first save
// of the page's round takes its place, and offers it as a file first (offerLeftRound).
let leftRound = null;
function showOtherRound() {
  setState((roundOrder(otherRound, spec.version) < 0 ? "È tornato in vigore il giro " : "È uscito il giro ") + otherRound + ": ricarica la pagina", true);
  if (revision !== persistedRevision) tellReason("Le ultime modifiche non sono nel cloud: al ricaricamento potrai esportarle.");
}
// The field whose text is longer than the Worker saves: it would refuse the whole draft.
function longField() {
  const fields = [
    ...DEVICE_KEYS.map((key) => [draft[key], "il nome del dispositivo"]),
    [draft.notes, "il testo di Altro"],
    ...Object.entries(draft.entries).map(([id, value]) => [value.comment, "il commento della prova " + id]),
    ...Object.entries(draft.decisions).map(([id, value]) => [value.comment, "il commento della domanda " + id]),
    ...Object.entries(draft.labels).map(([id, value]) => [value.revision, "il testo dell'etichetta " + id]),
  ];
  return fields.find(([text]) => (text || "").length > maxText)?.[1] || "";
}
// Says why the page does not send this save, and returns whether it does not.
function refusedSave() {
  if (!remote) return false;
  if (otherRound) {
    showOtherRound();
    return true;
  }
  const field = longField();
  if (!field) return false;
  setState("Non salvato: un testo supera i 100.000 caratteri", true);
  tellReason("Non salvato: " + field + " supera i 100.000 caratteri. Accorcialo e allega il testo intero come file .txt.");
  return true;
}
function save() {
  clearTimeout(saveTimer);
  saveTimer = null;
  if (!loaded) return Promise.resolve(false);
  if (remote && !remoteReady) return Promise.resolve(false);
  const current = revision,
    snapshot = remote ? remote.snapshot(draft) : structuredClone(draft);
  snapshot.updated = new Date().toISOString();
  snapshot.version = spec.version;
  const copy = remote ? { draft: { ...structuredClone(draft), version: spec.version }, at: snapshot.updated, from: remote.revision(), sent: remote.unconfirmed() } : null;
  if (refusedSave()) {
    // The edits stay in the browser's copy, which the next opening offers.
    if (current !== persistedRevision) writeBackup(copy);
    return Promise.resolve(false);
  }
  pendingSaves++;
  setState("Salvataggio...");
  if (copy) writeBackup(copy);
  saveQueue = saveQueue
    .catch(() => {})
    .then(
      async () => {
        if (leftRound) {
          const left = leftRound;
          leftRound = null;
          if (!await offerLeftRound(left)) leftRound = left;
        }
        // A save queued behind another starts from the revision that one left, or from a save not
        // confirmed: the copy follows, or a failure after an arrival would leave a copy the reload
        // never offers.
        if (copy && (copy.from !== remote.revision() || copy.sent.length !== remote.unconfirmed().length)) {
          copy.from = remote.revision();
          copy.sent = remote.unconfirmed();
          writeBackup(copy);
        }
        return remote ? remote.save(snapshot) :
        new Promise((resolve, reject) => {
          if (!db) {
            reject(Error("Memoria del browser non disponibile."));
            return;
          }
          const transaction = db.transaction("drafts", "readwrite");
          transaction.objectStore("drafts").put(snapshot, "current");
          transaction.oncomplete = () => resolve();
          transaction.onerror = transaction.onabort = () =>
            reject(transaction.error ?? Error("Salvataggio interrotto."));
        });
      },
    )
    .then((result) => {
      if (result?.updated) snapshot.updated = result.updated;
      // Only when nothing changed since: a newer edit has its own copy, still on its way.
      if (copy && current === revision) markBackupArrived(copy);
      // What this page wrote before arrived with it, also where another tab set it aside.
      if (copy) forgetKept((old) => ownCopies.has(old.at) && old.at <= copy.at);
      persistedRevision = current;
      if (current === revision) {
        draft.updated = snapshot.updated;
        toldReason = "";
        showSaved();
        window.feedbackHoldEditingAfterSave?.();
        const done = whenSaved;
        whenSaved = null;
        done?.();
      }
      return true;
    })
    .catch((error) => {
      remote?.failed(error);
      // The round that took this one's place is told by its own line, below.
      if (!(error.status === 409 && error.round && lockForOtherRound(error.round))) saveFailed(error);
      return false;
    }).finally(() => { pendingSaves--; });
  return saveQueue;
}
function summary() {
  const lines = [
    `Feedback ${spec.project} ${spec.version}`,
    draft.installed === spec.version
      ? `Versione installata: ${spec.version} (confermata)`
      : `Versione installata: non confermata`,
    // Each device with its name as the header shows it: Mac, or the phone and the tablet.
    ...[...document.querySelectorAll(".device-row")].map((row) =>
      `${row.querySelector("strong").textContent}: ${draft[row.querySelector(".device-edit").dataset.field] || "Non indicato"}`),
    "",
  ];
  for (const item of spec.items) {
    const value = entry(item.id);
    lines.push(`${item.id} - ${item.title}: ${value.status || "Non provato"}`);
    if (value.comment) lines.push(value.comment);
    if (value.images.length)
      lines.push(
        `Allegati: ${value.images.map((i) => i.name).join(", ")} (nello ZIP esportato)`,
      );
    lines.push("");
  }
  if (spec.questions.length) {
    lines.push("", "Domande");
    for (const item of spec.questions) {
      const value = draft.decisions[item.id] || { choice: "", comment: "" };
      const choice = value.choice === "rimando" ? "rimando" : value.choice || "nessuna risposta";
      lines.push(`${item.id} - ${item.title}: ${choice}`);
      if (value.comment) lines.push(value.comment);
    }
  }
  if (spec.labels && spec.labels.length) {
    lines.push("", "Etichette testuali");
    for (const item of spec.labels) {
      const text = labelShown(item).trim(), proposal = labelParts(item).text;
      if (text === proposal.trim())
        lines.push(`${item.id}: (approvata)`);
      else {
        lines.push(`${item.id}: ${text || "(testo da togliere)"}`);
        lines.push("Proposta era: " + proposal);
      }
    }
  }
  lines.push(
    "",
    "Altro",
    draft.notes || "Nessuna osservazione.",
  );
  if (draft.extra.images.length)
    lines.push("Allegati alle osservazioni: " + draft.extra.images.map((file) => file.name).join(", ") + " (nello ZIP esportato)");
  return lines.join("\n");
}
