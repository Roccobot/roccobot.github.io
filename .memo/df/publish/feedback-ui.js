"use strict";
/* Feedback document, interface. Second of the four page scripts (see feedback-data.js).
   Theme, messages, counters, cards and attachments, the Altro fields and overlay, and the
   six Consegna commands. Uses the data and save() from feedback-data.js; refreshCounts()
   calls refreshNavigation() from feedback-nav.js at run time. */
/* DF theme: on load it follows the system; T (no modifiers, outside the fields)
   switches light and dark for this session only. Nothing is stored, so a reload
   goes back to the system theme. */
const toggleTheme = (function initFeedbackTheme() {
  let override = null;
  const mq = window.matchMedia("(prefers-color-scheme: dark)");
  function effective() {
    return override || (mq.matches ? "dark" : "light");
  }
  function apply() {
    document.documentElement.setAttribute("data-theme", effective());
  }
  function onSystemChange() {
    if (override === null) apply();
  }
  mq.addEventListener("change", onSystemChange);
  apply();
  return function toggleTheme() {
    override = effective() === "dark" ? "light" : "dark";
    apply();
  };
})();
// Messages of the commands, for screen readers; on the page they are notices (toast), so the strip
// keeps its height.
const message = document.querySelector("#action-message");
function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function attachmentEntry(card) {
  return card.classList.contains("extra") ? draft.extra : entry(card.dataset.id);
}
function strokeIcon(paths) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  for (const d of paths) {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", d);
    svg.append(path);
  }
  return svg;
}
function labelA11yIcon() {
  const svg = strokeIcon([
    "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z",
    "M12 8.2a1.15 1.15 0 1 0 0-2.3 1.15 1.15 0 0 0 0 2.3z",
    "M8.2 11.2h7.6",
    "M12 11.2v3.1",
    "M12 14.3 9.6 18.4",
    "M12 14.3l2.4 4.1",
  ]);
  svg.setAttribute("class", "label-a11y");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Solo lettore di schermo");
  return svg;
}
function report(text, error = false) {
  message.textContent = text;
  if (text) toast(text, error);
}
// What the page already shows, as a file added or a new name: said to screen readers only.
function say(text) {
  message.textContent = text;
}
const altroOpen = () => Boolean(altroOverlay && !altroOverlay.hidden);
// A notice that rises at the bottom of the page and fades after a few seconds, for the
// outcomes the user waits for after a tap (Invia, since 2026-10-04: there was no visible
// answer). The words of report() are also in #action-message, which screen readers hear; the notice
// speaks to them itself only where that cannot, with Altro's panel open, and when it holds a button.
// [action] is that button, {label, run, back}: what undoes the thing the notice tells, and what
// gives the focus back to where the thing was. A gesture made with the keys takes the focus to the
// button, which is at the end of the page and out of reach of the Tab key in the time it stays.
let toastTimer = null, toastTime = 0, toastBack = null;
function toast(text, error = false, action = null, keys = false) {
  let box = document.querySelector(".toast");
  if (!box) {
    box = el("div", undefined, "toast");
    box.setAttribute("role", "status");
    // The notice waits while the pointer or the focus is on it, and only then can it be reached:
    // without a button it lets every touch through.
    for (const name of ["pointerenter", "focusin"]) box.addEventListener(name, () => clearTimeout(toastTimer));
    for (const name of ["pointerleave", "focusout"]) box.addEventListener(name, () => fadeToast(box));
    // Escape closes the notice, and Tab leaves it, for the place the focus came from.
    box.addEventListener("keydown", (event) => {
      if (!["Escape", "Tab"].includes(event.key) || !toastBack) return;
      event.preventDefault();
      event.stopPropagation();
      const back = toastBack;
      if (event.key === "Escape") hideToast(box);
      back();
    });
    document.body.append(box);
  }
  box.setAttribute("aria-hidden", String(!action && !altroOpen()));
  box.inert = false;
  box.textContent = text;
  if (action) {
    const button = el("button", action.label, "toast-action");
    button.type = "button";
    button.addEventListener("click", (event) => {
      hideToast(box);
      action.run();
      if (event.detail === 0) action.back();
    });
    box.append(button);
  }
  toastBack = action?.back || null;
  box.classList.toggle("has-action", Boolean(action));
  box.classList.toggle("is-error", error);
  // Restart the entrance when a second notice replaces the first.
  box.classList.remove("is-visible");
  void box.offsetWidth;
  box.classList.add("is-visible");
  // A long message, as the list of the files refused, stays for the time it takes to read it, and
  // never longer than ten seconds: it covers a part of the page.
  toastTime = Math.min(10000, Math.max(action ? 7000 : TOAST_MS, text.length * 60));
  fadeToast(box);
  if (action && keys) box.querySelector(".toast-action").focus();
}
const TOAST_MS = 4000;
function fadeToast(box) {
  clearTimeout(toastTimer);
  if (!box.classList.contains("is-visible") || box.contains(document.activeElement)) return;
  toastTimer = setTimeout(() => hideToast(box), toastTime);
}
// Out of sight it is out of reach too, with the button it may hold.
function hideToast(box) {
  clearTimeout(toastTimer);
  box.classList.remove("is-visible");
  box.inert = true;
}
function countIcon(kind) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("class", "count-icon count-" + kind);
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  // Material-like: check / alert / cancel (no emoji).
  path.setAttribute("d", {
    ok: "M9.2 16.6 4.8 12.2l1.4-1.4 3 3 8-8 1.4 1.4z",
    warn: "M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z",
    bad: "M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm3.5 13.1-1.4 1.4L12 13.4l-2.1 2.1-1.4-1.4L10.6 12 8.5 9.9l1.4-1.4L12 10.6l2.1-2.1 1.4 1.4L13.4 12l2.1 2.1z",
  }[kind]);
  svg.append(path);
  return svg;
}
function countChip(kind, label, value) {
  const chip = el("span", undefined, "count-chip count-chip-" + kind);
  chip.append(countIcon(kind), el("span", String(value)));
  chip.title = label + ": " + value;
  // A name counts only on something with a role: on a bare span a screen reader may skip it.
  chip.setAttribute("role", "img");
  chip.setAttribute("aria-label", label + ": " + value);
  return chip;
}
// The tests with an outcome: what the counter at the top shows, and what Invia reminds of.
// Questions, labels and Altro do not count.
function answeredCount() {
  return spec.items.filter((item) => entry(item.id).status).length;
}
function refreshCounts() {
  for (const card of document.querySelectorAll(".test")) {
    const value = entry(card.dataset.id);
    card.dataset.outcome = value.status;
    card.dataset.outcomeKind = spec.outcomes.find((outcome) => outcome.label === value.status)?.kind || "";
    card.classList.toggle("has-response", Boolean(value.status || value.comment.trim() || value.images.length));
  }
  for (const card of document.querySelectorAll(".question")) {
    const value = draft.decisions[card.dataset.id];
    card.classList.toggle("has-response", Boolean(value && (value.choice || value.comment.trim())));
  }
  for (const card of document.querySelectorAll(".label-card")) {
    const item = labelById(card.dataset.id);
    const dirty = item ? labelDirty(item) : false;
    card.classList.toggle("has-response", dirty);
    const dot = card.querySelector(".label-modified");
    if (dot) dot.hidden = !dirty;
  }
  const counters = Object.fromEntries(outcomes.map((o) => [o, 0]));
  for (const item of spec.items) {
    const status = entry(item.id).status;
    if (status) counters[status]++;
  }
  const done = answeredCount();
  // The counters are rebuilt only when a number changes, since 6.29 (H15 of the 6.25 review):
  // this runs at every key pressed in a comment, and until 6.28 it rebuilt them every time.
  const shown = [done, ...outcomes.map((outcome) => counters[outcome])].join(",");
  if (shown !== countsShown) {
    countsShown = shown;
    const ratio = el("span", `${done}/${spec.items.length}`, "count-ratio");
    ratio.id = "count-answered";
    ratio.setAttribute("role", "img");
    ratio.setAttribute("aria-label", `Riscontri: ${done} su ${spec.items.length}`);
    document.querySelector("#counts").replaceChildren(
      ratio,
      ...spec.outcomes.map((outcome) => countChip(outcome.kind, outcome.label, counters[outcome.label])),
    );
    document.querySelector("#progress").value = done;
  }
  refreshNavigation();
}
let countsShown = null;

function hydrate() {
  for (const card of document.querySelectorAll(".test")) {
    const value = entry(card.dataset.id);
    card.querySelector(".comment").value = value.comment;
    for (const b of card.querySelectorAll(".outcome"))
      b.setAttribute("aria-pressed", String(b.dataset.status === value.status));
    drawAttachments(card);
  }
  for (const card of document.querySelectorAll(".question")) {
    const value = draft.decisions[card.dataset.id] || { choice: "", comment: "" };
    card.querySelector(".question-comment").value = value.comment;
    for (const b of card.querySelectorAll(".choice"))
      b.setAttribute("aria-pressed", String(b.dataset.choice === value.choice));
  }
  for (const card of document.querySelectorAll(".label-card")) {
    const item = labelById(card.dataset.id);
    if (!item) continue;
    card.querySelector("textarea").value = labelShown(item);
  }
  document.querySelector("#notes").value = draft.notes;
  syncDevices();
  syncInstalledConfirm();
  syncAltroFields();
  drawAttachments(document.querySelector(".extra"));
  window.feedbackFormatting?.refresh();
  refreshCounts();
  const lab = document.querySelector("#labels");
  if (lab) lab.hidden = !(spec.labels && spec.labels.length);
}
// The figure each attachment list shows for an attachment, with its object URL: a figure
// already on screen stays as it is when the list is drawn again, so adding, removing or renaming
// one attachment does not reload the others (the user's report, 2026-12-15: every change made
// all the thumbnails blank for a moment and the card shrink and grow back). An unreleased URL
// keeps its file in memory for as long as the page is open, so a figure's URL is released when
// its attachment leaves the list.
const shownFigures = new WeakMap();
/* Where a card's attachments are drawn: its own list, and for Altro also the one under the
   mobile overlay's field (the user's request, 2026-10-06: *voglio vedere gli allegati ad
   'Altro' nell'overlay mobile*). Each list makes its own object URLs. */
function attachmentLists(card) {
  const own = card.querySelector(".image-list");
  const overlay = card.classList.contains("extra") ? document.querySelector("#altro-overlay .image-list") : null;
  return overlay ? [own, overlay] : [own];
}
/* Rinomina and Elimina carry an icon and their words: on a phone only the icon shows, on a
   desktop the icon comes before the words (the user's requests, 2026-10-06), and the name stays
   the label a screen reader says. */
function attachmentButton(label, paths) {
  const button = el("button");
  button.type = "button";
  button.title = label;
  button.setAttribute("aria-label", label);
  const icon = strokeIcon(paths);
  icon.setAttribute("aria-hidden", "true");
  button.append(icon, el("span", label, "attachment-action-text"));
  return button;
}
function drawAttachments(card) {
  for (const list of attachmentLists(card)) drawAttachmentList(card, list);
}
function drawAttachmentList(card, list) {
  const images = attachmentEntry(card).images;
  const shown = shownFigures.get(list) || new Map();
  shownFigures.set(list, shown);
  for (const [img, view] of shown) {
    if (images.includes(img)) continue;
    URL.revokeObjectURL(view.url);
    view.figure.remove();
    shown.delete(img);
  }
  let previous = null;
  for (const img of images) {
    let view = shown.get(img);
    if (!view) {
      view = attachmentFigure(card, list, img);
      shown.set(img, view);
    }
    refreshAttachmentFigure(view.figure, img);
    // A new thumbnail joins the list once its picture is decoded: placed before, it would show
    // an empty box that grows when the picture arrives.
    if (!view.ready) continue;
    const place = previous ? previous.nextSibling : list.firstChild;
    if (place !== view.figure) list.insertBefore(view.figure, place);
    previous = view.figure;
  }
  for (const node of [...list.children]) {
    if (![...shown.values()].some((view) => view.figure === node)) node.remove();
  }
}
// The name an attachment shows, kept up to date on a figure that stays on screen: a rename
// being written is closed, as a full redraw used to close it.
function refreshAttachmentFigure(figure, img) {
  const editing = figure.querySelector(".attachment-rename");
  if (editing) editing.replaceWith(el("figcaption", img.name));
  const caption = figure.querySelector("figcaption");
  if (caption && caption.textContent !== img.name) caption.textContent = img.name;
  const image = figure.querySelector("img");
  if (image) image.alt = img.name;
  const download = figure.querySelector(".zip-download");
  if (download) download.download = img.name;
}
function attachmentFigure(card, list, img) {
  const inOverlay = Boolean(list.closest("#altro-overlay"));
  const figure = el("figure");
  const url = URL.createObjectURL(img.blob);
  const view = { figure, url, ready: true };
  if (fileKinds[img.type]) {
    const label = fileKinds[img.type].ext.toUpperCase();
    const download = el("a", "Scarica " + label, "zip-download");
    download.href = url;
    download.download = img.name;
    figure.append(el("span", label, "file-kind"), el("figcaption", img.name), download);
  } else {
    const image = el("img");
    image.src = url;
    image.alt = img.name;
    figure.append(image, el("figcaption", img.name));
    view.ready = false;
    // The load event, not decode(), which can stay pending in a page in the background; a
    // picture that fails, or takes longer than a moment, joins the list all the same.
    let timer = 0;
    const join = () => {
      if (view.ready) return;
      view.ready = true;
      clearTimeout(timer);
      if (shownFigures.get(list)?.get(img) === view) drawAttachmentList(card, list);
    };
    image.addEventListener("load", join, { once: true });
    image.addEventListener("error", join, { once: true });
    timer = setTimeout(join, 300);
  }
  /* While a field is being written in, a click on the attachment writes its name, with the
     extension, at the caret as inline code (the user's request, 2026-10-05, and as code and
     not between quotes since 2026-10-06). The press is held back so the field keeps the focus
     and the caret; the two buttons, the ZIP link and the rename field keep their own click.
     In the mobile overlay a tap with no field being written in copies the name to the
     clipboard, between backticks (the user's request, 2026-10-06): with the keyboard closed
     the field may have lost the caret. */
  figure.title = inOverlay
    ? "Un tocco inserisce il nome nel testo, o lo copia negli appunti"
    : "Mentre scrivi, un clic qui inserisce il nome nel testo";
  figure.addEventListener("pointerdown", (event) => {
    if (event.target.closest("button, a, input")) return;
    if (window.feedbackFormatting?.writing()) event.preventDefault();
  });
  figure.addEventListener("click", async (event) => {
    if (event.target.closest("button, a, input")) return;
    if (window.feedbackFormatting?.insertCodeAtCaret(img.name) || !inOverlay) return;
    try {
      await copyText("`" + img.name + "`");
      toast("Copiato negli appunti: " + img.name);
    } catch {
      toast("Copia non riuscita.", true);
    }
  });
  // Rinomina and Elimina, the user's words since 2026-10-06 ('Rimuovi' until that evening),
  // on one centred row. The figure outlives a change to the list, so they look up where their
  // attachment is now.
  const rename = attachmentButton("Rinomina", ["M12 20h9", "M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"]);
  rename.addEventListener("click", () => renameAttachment(card, attachmentEntry(card).images.indexOf(img), figure));
  const remove = attachmentButton("Elimina", ["M3 6h18", "M8 6V4h8v2", "M19 6l-1 14H6L5 6", "M10 11v6M14 11v6"]);
  remove.addEventListener("click", (event) => {
    const images = attachmentEntry(card).images, index = images.indexOf(img);
    if (index < 0) return;
    images.splice(index, 1);
    drawAttachments(card);
    changed();
    toast("Allegato eliminato: " + img.name, false, {
      label: "Annulla",
      run: () => putBack(card, images, index, img),
      back: () => focusAttachment(card, list, index),
    }, event.detail === 0);
  });
  const actions = el("div", "", "attachment-actions");
  actions.append(rename, remove);
  figure.append(actions);
  return view;
}
// The focus on the attachment at [index] of a list, or on the last one, or on the + when none is left.
function focusAttachment(card, list, index) {
  const figures = list.querySelectorAll("figure"), figure = figures[Math.min(index, figures.length - 1)];
  const inOverlay = Boolean(list.closest("#altro-overlay"));
  (figure?.querySelector(".attachment-actions button:last-child") ||
    imageInputs(card).find((input) => Boolean(input.closest("#altro-overlay")) === inOverlay))?.focus();
}
// Annulla after Elimina: the attachment goes back to its place, if the answers are still the ones
// it was taken from and there is still room for it.
function putBack(card, images, index, img) {
  if (attachmentEntry(card).images !== images) {
    toast("Le risposte sono state sostituite: allega di nuovo " + img.name + ".", true);
    return;
  }
  const refused = noRoomFor(img, images.length, usedAttachmentBytes());
  if (refused) {
    toast("Il file " + img.name + " " + refused.message, true);
    return;
  }
  images.splice(index, 0, img);
  drawAttachments(card);
  changed();
  toast("Allegato ripristinato: " + img.name);
}
/* Renames an attachment after it was loaded (the user's request, 2026-10-05). Only the name
   changes: the original bytes, and on the cloud their storageKey, stay as they are.
   Since 2026-10-06 (his request: *voglio digitare un nome e poi Invio, senza preoccuparmi delle
   estensioni*) the name is edited in place, in a field that holds the name alone, with the
   extension beside it and out of reach: Invio or leaving the field confirms, Esc cancels. */
function renameAttachment(card, index, figure) {
  const image = attachmentEntry(card).images[index];
  const caption = figure.querySelector("figcaption");
  if (!image || !caption) return;
  const dot = image.name.lastIndexOf(".");
  const extension = dot > 0 ? image.name.slice(dot) : "";
  const field = el("input", "", "attachment-rename-name");
  field.type = "text";
  field.value = extension ? image.name.slice(0, dot) : image.name;
  field.setAttribute("aria-label", "Nome dell'allegato, senza estensione");
  const editing = el("div", "", "attachment-rename");
  editing.append(field, el("span", extension, "attachment-rename-extension"));
  caption.replaceWith(editing);
  let done = false;
  const finish = (keep) => {
    if (done) return;
    done = true;
    let name = field.value.trim();
    // A name typed with its extension does not get a second one.
    if (extension && name.toLowerCase().endsWith(extension.toLowerCase())) name = name.slice(0, -extension.length).trim();
    if (!keep || name + extension === image.name) { drawAttachments(card); return; }
    if (!name || /[\\/\u0000-\u001f]/.test(name) || (name + extension).length > 500) {
      report("Il nome non può essere vuoto, contenere barre o superare i 500 caratteri.", true);
      drawAttachments(card);
      return;
    }
    image.name = name + extension;
    drawAttachments(card);
    changed();
    say("Allegato rinominato: " + image.name + ".");
  };
  field.addEventListener("keydown", (event) => {
    if (event.key === "Enter") { event.preventDefault(); finish(true); }
    else if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); finish(false); }
  });
  field.addEventListener("blur", () => finish(true));
  field.focus();
  field.select();
}
function changed() {
  revision++;
  draft.completed = null;
  // What the last command said may no longer be true: the state line says how things stand.
  whenSaved = null;
  report("");
  refreshCounts();
  clearTimeout(saveTimer);
  saveTimer = setTimeout(save, 350);
  setState("Salvataggio...");
}
// Copy a text to the clipboard, with the selection fallback for browsers that refuse the API.
// With [html], the rich copy goes along, for the apps that read it.
async function copyText(text, html) {
  try {
    if (html && window.ClipboardItem) {
      await navigator.clipboard.write([new ClipboardItem({
        "text/plain": new Blob([text], {type: "text/plain"}),
        "text/html": new Blob([html], {type: "text/html"}),
      })]);
    } else {
      await navigator.clipboard.writeText(text);
    }
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.setAttribute("aria-hidden", "true");
    area.tabIndex = -1;
    area.style.position = "fixed";
    area.style.top = "0";
    area.style.left = "0";
    area.style.opacity = "0";
    document.body.append(area);
    area.focus();
    area.select();
    try {
      if (!document.execCommand("copy")) throw Error("Copia non riuscita.");
    } finally {
      area.remove();
    }
  }
}
async function copy() {
  try {
    await copyText(summary());
    report("Riepilogo copiato. Incollalo in chat con gli eventuali allegati.");
  } catch {
    report("Il browser non ha permesso la copia negli appunti: esporta le risposte.", true);
  }
}
// A path on the user's computer in a test has a Copy button after it (the generator adds it): a link
// to a local file does not open from a web page, so the path goes to the clipboard and Finder takes
// it with ⌘⇧G (his request of 2026-10-27).
document.addEventListener("click", async (event) => {
  const button = event.target.closest?.("button.path-copy");
  if (!button) return;
  try {
    await copyText(button.dataset.path);
    report("Percorso copiato: " + button.dataset.path);
  } catch {
    report("Il browser non ha permesso la copia negli appunti: seleziona il percorso e copialo a mano.", true);
  }
});
/* The text of before and the English one, under the field, closed until asked for: they help to
   judge a proposal and are not part of it. A card of short texts lists them line by line, each
   under its Italian text. */
function labelNotes(notes) {
  const box = el("details", undefined, "label-notes"), revised = notes.some((note) => note.was);
  box.append(el("summary", revised ? "Testo di prima e testo inglese" : "Testo inglese"));
  for (const note of notes) {
    const list = el("dl");
    // One text alone is already in the field above.
    if (note.text && notes.length > 1) box.append(el("div", note.text, "label-note-text"));
    if (revised) list.append(el("dt", "Prima"), el("dd", note.was || "(testo nuovo)"));
    list.append(el("dt", "Inglese"), el("dd", note.en));
    box.append(list);
  }
  return box;
}
for (const item of spec.labels || []) {
  const card = el("article", undefined, "card label-card");
  card.dataset.id = item.id;
  const title = el("h3", item.title);
  const dot = el("span", undefined, "label-modified");
  dot.hidden = true;
  dot.setAttribute("role", "img");
  dot.setAttribute("aria-label", "modificato");
  title.append(dot);
  // The id is text, like the eyebrow of a test, since 6.29 (H16 of the 6.25 review): until 6.28
  // it was also a button that copied it as plain text, beside the symbol that copies it as code.
  card.append(el("p", String(item.id).toLowerCase(), "label-id"), title);
  if (item.a11y) card.append(labelA11yIcon());
  const label = el("label", item.title, "sr-only");
  const field = el("textarea");
  field.className = "label-revision";
  field.rows = 3;
  field.value = labelParts(item).text;
  // What an emptied field means.
  field.placeholder = "Testo da togliere";
  field.addEventListener("input", () => {
    writeLabel(item, field.value);
    changed();
  });
  label.append(field);
  card.append(label);
  if (labelParts(item).notes.length) card.append(labelNotes(labelParts(item).notes));
  document.querySelector("#label-list").append(card);
}
/* The copy mark at the top right of every card (the user's request, 2026-10-09, with his mockup
   and his icon): a tap copies the card's reference (`4.90-05`, `d-velo-pannello`,
   `e-draw_panel`), to quote it in another comment, lower case like the label ids.
   ⚠️ As inline code (his request of the same day, after the first version: *formattato come
   codice in linea e che appaia come tale quando lo incollo*): between backticks in the plain
   text, which the comment fields of this page paste as code, and as `<code>` in the rich copy,
   for the apps that read it. The icon is his file, viewBox and stroke as he drew them. */
const REF_ICON = [
  "M600,533.33c0,94.28,0,141.42-29.29,170.71-29.29,29.29-76.43,29.29-170.71,29.29h-100c-94.28,0-141.42,0-170.71-29.29-29.29-29.29-29.29-76.43-29.29-170.71v-166.67c0-94.28,0-141.42,29.29-170.71,29.29-29.29,76.43-29.29,170.71-29.29h100c94.28,0,141.42,0,170.71,29.29,29.29,29.29,29.29,76.43,29.29,170.71v166.67Z",
  "M200,166.67c0-55.23,44.77-100,100-100h133.33c125.71,0,188.56,0,227.61,39.05,39.05,39.05,39.05,101.91,39.05,227.61v200c0,55.23-44.77,100-100,100",
];
function refButton(id) {
  const ref = String(id || "").toLowerCase();
  const button = el("button", undefined, "card-ref");
  button.type = "button";
  button.title = "Copia il riferimento " + ref;
  button.setAttribute("aria-label", "Copia il riferimento " + ref);
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 800 800");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "50");
  svg.setAttribute("aria-hidden", "true");
  for (const d of REF_ICON) {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", d);
    svg.append(path);
  }
  button.append(svg);
  button.addEventListener("click", async () => {
    try {
      const safe = ref.replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
      await copyText("`" + ref + "`", "<code>" + safe + "</code>");
      report("Riferimento copiato: " + ref);
    } catch {
      toast("Il browser non ha permesso la copia negli appunti.", true);
    }
  });
  return button;
}
for (const card of document.querySelectorAll(".card.test, .card.question, .label-card"))
  card.append(refButton(card.dataset.id));
// The fields and the choices of the cards all have the same words, 'Commento' and 'Esito della
// prova': their name for a screen reader is those words and the card's title.
for (const card of document.querySelectorAll(".card.test, .card.question")) {
  const title = card.querySelector("h3"), legend = card.querySelector("legend");
  title.id = card.dataset.id + "-title";
  legend.id = card.dataset.id + "-choices";
  legend.closest("fieldset").setAttribute("aria-labelledby", legend.id + " " + title.id);
}
window.feedbackRestoreLabel = (area) => {
  const card = area.closest(".label-card");
  const item = card && labelById(card.dataset.id);
  if (!item) return;
  if (!window.confirm("Vuoi tornare alla proposta originale?")) return;
  area.value = labelParts(item).text;
  writeLabel(item, area.value);
  window.feedbackFormatting?.refresh();
  changed();
};
// File picker and drag-and-drop share validation and preserve the original bytes.
function imageInputs(card) {
  if (!card.classList.contains("extra")) return [card.querySelector(".images")].filter(Boolean);
  return Array.from(document.querySelectorAll("#altro-attach .images, #altro-overlay-attach .images"));
}
/* Why a file does not join: an error whose message ends the sentence that begins with its name,
   [many] the words that open the list of the files refused for the same reason, and [then] what
   follows the list. */
const refusal = (message, many, then = "") => Object.assign(Error(message), { many, then });
// The refusal of a file for a card that holds [count] attachments, in a draft of [used] bytes, or
// nothing. The room left is rounded down: more than there is would invite a file that cannot join.
function noRoomFor(file, count, used) {
  if (count >= 30)
    return refusal("non è stato allegato: ogni riquadro può contenere 30 allegati.", "Non allegati", "Ogni riquadro può contenere 30 allegati.");
  if (used + file.size <= maxTotal) return null;
  const left = Math.floor((maxTotal - used) / 1024 / 1024 * 10) / 10;
  const room = left ? "restano " + left.toLocaleString("it-IT") + " MB dei 20 MB complessivi."
    : "lo spazio per gli allegati, 20 MB complessivi, è esaurito.";
  return refusal("non è stato allegato: " + room, "Spazio insufficiente", room[0].toUpperCase() + room.slice(1));
}
const ALLOWED_FORMATS = "Usa immagini (PNG, JPG, WebP, GIF, SVG), PDF, ZIP, EPUB, CBZ, CBR, RAR, MD, JSON, MP4 o TXT.";
// The sentences for the files refused: one file has its own, more files with the same reason share
// one that names three of them, or a folder of pictures would cover half a phone.
function refusedWords(refused) {
  const reasons = new Map();
  for (const file of refused) reasons.set(file.error.many, [...(reasons.get(file.error.many) || []), file]);
  return [...reasons].flatMap(([many, files]) => {
    const { message, then } = files.at(-1).error;
    if (files.length === 1) return ["Il file " + files[0].name + " " + message, ...(many === WRONG_FORMAT ? [then] : [])];
    const names = files.slice(0, 3).map((file) => file.name), others = files.length - names.length;
    const list = others ? names.join(", ") + " e " + (others === 1 ? "un altro" : "altri " + others) : inWords(names);
    return [many + ": " + list + ".", ...(then ? [then] : [])];
  });
}
const WRONG_FORMAT = "Formato non ammesso";
const inWords = (list) => list.length > 1 ? list.slice(0, -1).join(", ") + " e " + list.at(-1) : list.join("");
// A file as the draft keeps it, or a refusal.
async function readAttachment(file) {
  // A file past the limit is told its own (since Bobina, 2026-11-13: a video clip is the
  // attachment most likely to go past it).
  if (file.size > maxFile)
    throw refusal("supera 8 MB: ogni allegato può arrivare a 8 MB, e tutti insieme a 20 MB.", "Più grandi di 8 MB",
      "Ogni allegato può arrivare a 8 MB, e tutti insieme a 20 MB.");
  let type = file.type;
  if (!type || type === "application/octet-stream") {
    if (/\.svg$/i.test(file.name)) type = "image/svg+xml";
  }
  if (type === "application/x-zip-compressed") type = "application/zip";
  // Browsers name these formats in many ways, or not at all: the extension decides.
  const extension = (/\.([a-z0-9]+)$/i.exec(file.name) || [])[1];
  const kind = Object.keys(fileKinds).find(mime => fileKinds[mime].ext === String(extension).toLowerCase());
  if (kind) type = kind;
  if (!allowedMime.includes(type)) throw refusal("ha un formato non ammesso.", WRONG_FORMAT, ALLOWED_FORMATS);
  if (file.size < 1) throw refusal("è vuoto.", "File vuoti");
  if (type === "image/svg+xml") {
    const svg = new DOMParser().parseFromString(await file.text(), "image/svg+xml");
    if (svg.querySelector("parsererror") || svg.documentElement.localName !== "svg" ||
        svg.documentElement.namespaceURI !== "http://www.w3.org/2000/svg")
      throw refusal("non è un SVG valido.", "File non validi");
  }
  if (fileKinds[type] && fileKinds[type].signatures.length) {
    const signature = new Uint8Array(await file.slice(0, 8).arrayBuffer());
    const zip = signature.length >= 4 && signature[0] === 80 && signature[1] === 75 &&
      [[3, 4], [5, 6], [7, 8]].some(([a, b]) => signature[2] === a && signature[3] === b);
    // RAR 4 and RAR 5 both open with "Rar!", 0x1A and 0x07.
    const rar = signature.length >= 6 && [82, 97, 114, 33, 26, 7].every((byte, i) => signature[i] === byte);
    // An MP4 names its first box in bytes 4 to 7: "ftyp".
    const mp4 = signature.length === 8 && [102, 116, 121, 112].every((byte, i) => signature[i + 4] === byte);
    const pdf = signature.length >= 5 && [37, 80, 68, 70, 45].every((byte, i) => signature[i] === byte);
    const seen = { zip, rar, mp4, pdf };
    if (!fileKinds[type].signatures.some(name => seen[name]))
      throw refusal("non è un " + fileKinds[type].ext.toUpperCase() + " valido.", "File non validi");
  }
  // A copy of the bytes: a picked File can stop being readable if it changes on disk.
  let bytes;
  try {
    bytes = await file.arrayBuffer();
  } catch {
    throw unreadable();
  }
  return {name: file.name, type, size: file.size, blob: new Blob([bytes], {type})};
}
const unreadable = () => refusal("non è leggibile.", "File non leggibili");
// The files that can join do, in their order; the message names the others and says why.
/* The files given to the page are taken one batch after the other, and wait while it reads the
   answers of another device: its controls are locked then, but the files of a picker come all the
   same, and on a phone the return from the picker is what makes the page look for those answers.
   They join the answers that are there afterwards. `files` can be a function that makes them when
   their turn comes. */
let filesTaken = Promise.resolve();
function attachFiles(card, files) {
  filesTaken = filesTaken.then(() => takeFiles(card, files));
  return filesTaken;
}
async function takeFiles(card, given) {
  const inputs = imageInputs(card);
  if (!inputs.length || Array.isArray(given) && !given.length) return;
  inputs.forEach(item => { item.disabled = true; });
  // A page that is not in force, or that could not read its answers, takes no files.
  const ready = async () => {
    await answersReady();
    if (!loaded || otherRound) throw Error("File non allegati: ricarica la pagina e allegali di nuovo.");
  };
  try {
    await ready();
    const before = replacements;
    const files = typeof given === "function" ? await given() : given;
    const read = await Promise.all(files.map(file => readAttachment(file).catch(error => ({ name: file.name, error: error.many ? error : unreadable() }))));
    await ready();
    if (replacements !== before) throw Error("Le risposte sono state sostituite: allega nuovamente i file.");
    const { images } = attachmentEntry(card);
    const refused = [];
    let added = 0;
    for (const file of read) {
      const error = file.error || noRoomFor(file, images.length, usedAttachmentBytes());
      if (error) {
        refused.push({ name: file.name, error });
        continue;
      }
      images.push(file);
      added++;
    }
    if (added) {
      drawAttachments(card);
      changed();
    }
    if (!refused.length) say("Allegati aggiunti interi.");
    else report([...(added ? [added === 1 ? "Un file allegato." : added + " file allegati."] : []), ...refusedWords(refused)].join(" "), true);
  } catch (error) {
    report(error.message, true);
  } finally {
    inputs.forEach(item => {
      item.disabled = !loaded || Boolean(otherRound);
      item.value = "";
    });
  }
}
async function decodeClipboardImage(source) {
  if (typeof createImageBitmap === "function") {
    try {
      return await createImageBitmap(source);
    } catch {
      // The Image fallback handles clipboard formats unsupported by createImageBitmap.
    }
  }
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(source);
    const image = new Image();
    image.onload = () => {
      URL.revokeObjectURL(url);
      resolve(image);
    };
    image.onerror = () => {
      URL.revokeObjectURL(url);
      reject(Error("Impossibile leggere l'immagine dagli appunti."));
    };
    image.src = url;
  });
}
/*
 * An image pasted into a card, since 6.29 (H14 of the 6.25 review): a file of a type the page takes
 * is attached as it is, so a JPEG stays light and a GIF keeps moving; only the other formats are
 * redrawn as PNG. Each one is named 'appunti-N' with the next number free in its card: until 6.28
 * all of them were 'clipboard.png', and a click on one wrote into the comment a name that was the
 * name of every other.
 */
function pastedImage(data) {
  const item = Array.from(data.items || []).find(candidate =>
    candidate.kind === "file" && /^image\//i.test(candidate.type));
  return item?.getAsFile?.() ||
    Array.from(data.files || []).find(file => /^image\//i.test(file.type));
}
async function clipboardImage(source, card) {
  const taken = attachmentEntry(card).images.map(image => /^appunti-(\d+)\./.exec(image.name)?.[1]).filter(Boolean).map(Number);
  const name = extension => `appunti-${Math.max(0, ...taken) + 1}.${extension}`;
  const kept = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp", "image/gif": "gif"}[source.type.toLowerCase()];
  if (kept) return new File([source], name(kept), {type: source.type.toLowerCase(), lastModified: Date.now()});
  const image = await decodeClipboardImage(source);
  const width = image.width || image.naturalWidth;
  const height = image.height || image.naturalHeight;
  if (!width || !height) throw Error("L'immagine dagli appunti non ha dimensioni valide.");
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) throw Error("Impossibile convertire l'immagine in PNG.");
  context.drawImage(image, 0, 0);
  image.close?.();
  const png = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
  if (!png) throw Error("Impossibile convertire l'immagine in PNG.");
  return new File([png], name("png"), {type: "image/png", lastModified: Date.now()});
}
function attachmentCardForPaste(target) {
  const card = target.closest?.(".test, .extra");
  if (card) return card;
  if (target.id === "notes-mobile-editor" || target.id === "notes-mobile" ||
      target.closest?.("#altro-overlay"))
    return document.querySelector(".extra");
  return null;
}
// A question and a label take no files: said where the gesture is made, or the file seems lost.
function noFilesHere() {
  report("Qui non si possono allegare file: usa Altro.", true);
}
window.feedbackPasteImage = (event, target) => {
  const card = attachmentCardForPaste(target);
  const data = event.clipboardData;
  const files = Array.from(data?.files || []);
  const hasImage = data && (Array.from(data.items || []).some(item =>
    item.kind === "file" && /^image\//i.test(item.type)) ||
    files.some(file => /^image\//i.test(file.type)));
  if (!hasImage && !files.length) return false;
  // A copy from another app can hold a text and its picture: a field without attachments takes the
  // text, as every field does with a file that is not a picture. The names of the files, which a
  // Mac puts beside them, are not a text.
  const text = data.getData("text/plain").split(/[\r\n]+/).filter(Boolean);
  if ((!card || !hasImage) && text.some(line => !files.some(file => file.name === line.trim()))) return false;
  event.preventDefault();
  if (!card) {
    noFilesHere();
    return true;
  }
  if (!hasImage) {
    attachFiles(card, files);
    return true;
  }
  // Read now, since the clipboard is empty after the event; named when its turn comes, or two
  // images pasted one after the other would take the same number.
  const source = pastedImage(data);
  if (source) attachFiles(card, async () => [await clipboardImage(source, card)]);
  else report("Impossibile leggere l'immagine dagli appunti.", true);
  return true;
};
document.addEventListener("paste", event => {
  const target = event.target;
  if (target.closest?.(".rich-editor")) return;
  if (target.matches?.("textarea:not([readonly])"))
    window.feedbackPasteImage(event, target);
});
// Keep file drops outside a response from replacing the document in this tab, and say that they go
// nowhere. In Altro's panel they join Altro, as the words of its + say.
for (const name of ["dragover", "drop"]) document.addEventListener(name, (event) => {
  if (!Array.from(event.dataTransfer.types).includes("Files")) return;
  event.preventDefault();
  if (name !== "drop") return;
  const card = attachmentCardForPaste(event.target);
  if (!card) noFilesHere();
  else if (!card.contains(event.target)) attachFiles(card, Array.from(event.dataTransfer.files));
});
for (const card of document.querySelectorAll(".test")) {
  for (const b of card.querySelectorAll(".outcome"))
    b.addEventListener("click", () => {
      const value = entry(card.dataset.id);
      value.status = value.status === b.dataset.status ? "" : b.dataset.status;
      for (const peer of card.querySelectorAll(".outcome"))
        peer.setAttribute(
          "aria-pressed",
          String(peer.dataset.status === value.status),
        );
      changed();
    });
  card.querySelector(".comment").addEventListener("input", (event) => {
    entry(card.dataset.id).comment = event.target.value;
    changed();
  });
}
// A question: one option at a time, a second tap clears it; `Rimando` is one more option.
for (const card of document.querySelectorAll(".question")) {
  for (const b of card.querySelectorAll(".choice"))
    b.addEventListener("click", () => {
      const value = decision(card.dataset.id);
      value.choice = value.choice === b.dataset.choice ? "" : b.dataset.choice;
      for (const peer of card.querySelectorAll(".choice"))
        peer.setAttribute("aria-pressed", String(peer.dataset.choice === value.choice));
      changed();
    });
  card.querySelector(".question-comment").addEventListener("input", (event) => {
    decision(card.dataset.id).comment = event.target.value;
    changed();
  });
}
for (const card of document.querySelectorAll(".test, .extra")) {
  const input = card.querySelector(".images");
  input.addEventListener("change", () => {
    attachFiles(card, Array.from(input.files));
  });
  let dragDepth = 0;
  card.addEventListener("dragenter", (event) => {
    if (!Array.from(event.dataTransfer.types).includes("Files")) return;
    event.preventDefault();
    dragDepth++;
    card.classList.add("drop-active");
  });
  card.addEventListener("dragover", (event) => {
    if (!Array.from(event.dataTransfer.types).includes("Files")) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
  });
  card.addEventListener("dragleave", () => {
    if (--dragDepth <= 0) {
      dragDepth = 0;
      card.classList.remove("drop-active");
    }
  });
  card.addEventListener("drop", (event) => {
    if (!Array.from(event.dataTransfer.types).includes("Files")) return;
    event.preventDefault();
    dragDepth = 0;
    card.classList.remove("drop-active");
    attachFiles(card, Array.from(event.dataTransfer.files));
  });
}
const altroOverlayImages = document.querySelector("#altro-overlay-attach .images");
if (altroOverlayImages) {
  altroOverlayImages.addEventListener("change", () => {
    const card = document.querySelector(".extra");
    if (card) attachFiles(card, Array.from(altroOverlayImages.files));
  });
}
/* The title row (Rocco's choices Titoli-03 and Pillola-01, 2026-11-02): the GitHub pill says
   Accedi con GitHub when the whole label fits with at least 16px between it and the title's end,
   measured on the page, and Accedi otherwise; a title with a short form (AIV's) takes it when the
   name does not fit, first with the whole label, then with Accedi. Without the pill (the page as
   a file) the limit is the row's right edge. */
const TITLE_ROOM = 16;
function fitTitleRow() {
  const row = document.querySelector(".intro-title-row");
  const title = row.querySelector("h1");
  const full = title.querySelector(".df-title");
  const short = title.querySelector(".df-title-short");
  const chip = row.querySelector(".cloud-account");
  const fits = (room) => {
    const range = document.createRange();
    range.selectNodeContents(title);
    const end = Math.max(...[...range.getClientRects()].map((rect) => rect.right));
    const limit = chip ? chip.getBoundingClientRect().left : row.getBoundingClientRect().right;
    return end + room <= limit;
  };
  const tryWith = (shortTitle) => {
    full.hidden = shortTitle;
    if (short) short.hidden = !shortTitle;
    if (!chip) return fits(0);
    chip.classList.remove("is-short");
    if (fits(TITLE_ROOM)) return true;
    chip.classList.add("is-short");
    return fits(0);
  };
  if (!tryWith(false) && short) tryWith(true);
}
fitTitleRow();
document.fonts.ready.then(fitTitleRow);
window.addEventListener("resize", fitTitleRow);

/* The download row (AIV's, the user's requests of 2026-11-02 and 2026-11-10): a label and the
   links, and Installata, on one line, measured on the page; where they do not fit, at any width,
   the label goes and the links stay. A row with one link has no label, and nothing changes. */
function fitInstallRow() {
  const row = document.querySelector(".intro-install");
  if (!row || !row.querySelector(".install-verb")) return;
  const first = row.firstElementChild;
  const last = row.lastElementChild;
  row.classList.remove("is-short");
  if (last.getBoundingClientRect().top >= first.getBoundingClientRect().bottom) row.classList.add("is-short");
}
fitInstallRow();
document.fonts.ready.then(fitInstallRow);
window.addEventListener("resize", fitInstallRow);

/* The devices (the Mac, or the devices of another profile) are shown on the download row and changed
   in a modal (as in AIV, where the user asked: *inutile lasciarli sempre compilabili: non cambio
   dispositivi ad ogni giro*). The fields write the draft only on OK; Annulla, Escape and the scrim
   leave it as it was. */
const devicesDialog = document.querySelector("#devices-dialog");
function syncDevices() {
  for (const key of DEVICE_KEYS) {
    document.querySelector("#" + key).value = draft[key] ?? "";
    document.querySelector("#" + key + "-shown").textContent = (draft[key] ?? "").trim() || "non indicato";
  }
}
document.querySelector("#devices-edit").addEventListener("click", () => {
  syncDevices();
  devicesDialog.showModal();
});
// On a phone each device row has its own edit icon (the user's mockup for AIV, 2026-10-06): the
// same dialog, with the caret already in that device's field.
for (const button of document.querySelectorAll(".device-edit")) {
  button.addEventListener("click", () => {
    syncDevices();
    devicesDialog.showModal();
    document.querySelector("#" + button.dataset.field).focus();
  });
}
document.querySelector("#devices-cancel").addEventListener("click", () => devicesDialog.close());
devicesDialog.addEventListener("click", (event) => {
  if (event.target === devicesDialog) devicesDialog.close();
});
document.querySelector("#devices-ok").addEventListener("click", (event) => {
  event.preventDefault();
  let edited = false;
  for (const key of DEVICE_KEYS) {
    const value = document.querySelector("#" + key).value;
    if (value !== (draft[key] ?? "")) {
      draft[key] = value;
      edited = true;
    }
  }
  devicesDialog.close();
  if (edited) changed();
});
devicesDialog.addEventListener("close", syncDevices);

function syncInstalledConfirm() {
  const box = document.querySelector("#installed-confirm");
  if (box) box.checked = draft.installed === spec.version;
}
document.querySelector("#installed-confirm")?.addEventListener("change", (event) => {
  draft.installed = event.target.checked ? spec.version : "";
  changed();
});

let altroSyncing = false;
function syncAltroFields(source) {
  if (altroSyncing) return;
  altroSyncing = true;
  const value = draft.notes || "";
  for (const id of ["notes", "notes-mobile"]) {
    const node = document.querySelector("#" + id);
    if (!node || node === source) continue;
    if (node.value !== value) node.value = value;
  }
  // Keep rich-editor mirrors in sync when format.js has wrapped #notes.
  window.feedbackFormatting?.refresh?.();
  altroSyncing = false;
}
function onAltroInput(event) {
  draft.notes = event.target.value;
  syncAltroFields(event.target);
  changed();
}
for (const id of ["notes", "notes-mobile"]) {
  const node = document.querySelector("#" + id);
  if (node) node.addEventListener("input", onAltroInput);
}

// --- Mobile Altro overlay (long press on the floating ⇥); same draft.notes as the page Altro ---
const altroOverlay = document.querySelector("#altro-overlay");
/* The overlay covers the whole screen with the page's ground (his note of 2026-10-11, with a
   screenshot: a strip of the cards showed between the keys and the keyboard), and the panel runs
   from the top of the visible area to the bottom of the screen. The overlay opens with the caret
   in the field, so on Android the keyboard opens with it and shrinks only the visual viewport;
   the part of the panel under it becomes scrollable room at its end (--altro-keyboard), so the
   last attachment can be scrolled above the keyboard (his note of 2026-10-10: measured with four
   attachments, the panel scrolled 213px while they were some 700px down).
   The panel is not cut at the visual viewport: with Chrome's address bar at the bottom the page
   is told some 29px less than it shows (370 against 341, his screenshot of 2026-10-11), and a
   panel that tall cut the second row of keys, then left an empty band under them once the field
   shrank to make room. Running to the bottom of the screen, the field keeps its 269px and both
   rows show whole, as before 2026-10-10 (his note of 2026-10-12). */
const altroPanel = document.querySelector(".altro-overlay-panel");
function fitAltroOverlay() {
  const view = window.visualViewport;
  if (!altroOverlay || altroOverlay.hidden || !view) return;
  const keyboard = altroOverlay.clientHeight - view.offsetTop - view.height;
  altroPanel.style.marginTop = view.offsetTop + "px";
  altroPanel.style.setProperty("--altro-keyboard", Math.max(0, keyboard) + "px");
}
window.visualViewport?.addEventListener("resize", fitAltroOverlay);
window.visualViewport?.addEventListener("scroll", fitAltroOverlay);
function setAltroOverlayOpen(open) {
  if (!altroOverlay) return;
  altroOverlay.hidden = !open;
  document.body.classList.toggle("altro-overlay-open", open);
  // The page under the panel is out of reach of the Tab key too. The notice at the bottom stays
  // out of this: it is over the panel, and speaks for it.
  for (const part of document.querySelectorAll("body > .intro, .dashboard, main, .floating-controls")) part.inert = open;
  altroPanel.style.marginTop = "";
  altroPanel.style.removeProperty("--altro-keyboard");
  fitAltroOverlay();
  // The strip of the page says what the notice said over the panel, unless it holds a button.
  const notice = document.querySelector(".toast.is-visible:not(.has-action)");
  if (!open && notice) hideToast(notice);
  if (open) {
    syncAltroFields();
    const editor =
      document.querySelector("#notes-mobile-editor") ||
      document.querySelector("#notes-mobile");
    editor?.focus?.();
    syncHistory();
  } else if (history.state?.df === "altro") {
    // Closed by Chiudi, Escape or the scrim: its history entry goes too, and the popstate
    // that follows finds the panel already closed.
    history.back();
  }
}
// The overlay has no header since 2026-10-06: its Chiudi key, in the row under the field, is
// made by feedback-format.js, which runs after this file.
window.feedbackCloseAltro = () => setAltroOverlayOpen(false);
altroOverlay?.addEventListener("click", (event) => {
  if (event.target === altroOverlay) setAltroOverlayOpen(false);
});

// --- Back: Altro's panel closes first, and the page asks before it is left ---
/* The user's request, 2026-10-16: on a phone Android's Back closes Altro's panel and stays on the
   page, and no Back leaves the document without a question that can be answered no. The page
   keeps a guard entry in the history ({df: "guard"}), and a second one while the panel is open
   ({df: "altro"}): Back takes them away inside the page, and reaching the first entry opens the
   question. Chrome's Back skips the entries added without a gesture of the user, so they are
   added only during one, and every touch or key puts back the one that is missing. */
const leaveDialog = document.querySelector("#leave-dialog");
let leaving = false;
function syncHistory() {
  if (leaving || leaveDialog.open || !(navigator.userActivation?.isActive ?? true)) return;
  if (!history.state?.df) history.pushState({ df: "guard" }, "");
  if (altroOverlay && !altroOverlay.hidden && history.state.df === "guard")
    history.pushState({ df: "altro" }, "");
}
for (const type of ["pointerdown", "pointerup", "keydown"])
  document.addEventListener(type, () => {
    leaving = false;
    syncHistory();
  }, true);
window.addEventListener("pageshow", () => { leaving = false; });
window.addEventListener("popstate", () => {
  if (altroOverlay && !altroOverlay.hidden && history.state?.df !== "altro") setAltroOverlayOpen(false);
  else if (!history.state?.df && !leaving && !leaveDialog.open) askLeave();
});
function askLeave() {
  document.querySelector("#leave-state").textContent = window.feedbackHasUnsaved?.()
    ? "Alcune modifiche non sono ancora salvate."
    : "Le risposte sono salvate.";
  // controls() may have disabled every button of the page while a draft was loading.
  for (const button of leaveDialog.querySelectorAll("button")) button.disabled = false;
  leaveDialog.returnValue = "";
  leaveDialog.showModal();
}
// Lascia goes back once more, out of the page; Resta, Escape and Android's Back keep it, and
// the guard entry comes back at once (Resta is a gesture) or at the next touch.
leaveDialog.addEventListener("close", () => {
  if (leaveDialog.returnValue === "leave") {
    leaving = true;
    history.back();
  } else syncHistory();
});

// --- Consegna commands: one row under Altro, copied into the mobile Altro overlay ---
// The page row keeps the ids (#save, #copy...); the copy is found through data-command.
const pageCommands = document.querySelector("#extra-section .altro-commands");
const overlayCommands = pageCommands.cloneNode(true);
for (const node of overlayCommands.querySelectorAll("[id]")) node.removeAttribute("id");
// Under the panel, not in its body: feedback-format.js rewraps the body around the field.
document.querySelector(".altro-overlay-panel").append(overlayCommands);

// One send at a time (DF-09 of the Vaglio review, 2026-11-13): until then two taps on Invia made
// two sends, each a save of its own.
let sending = false;
async function send() {
  if (sending) return;
  sending = true;
  try { await sendOnce(); } finally { sending = false; }
}
async function sendOnce() {
  draft.completed = new Date().toISOString();
  revision++;
  if (await saveThen(sent)) return;
  report("Invio non riuscito. " + (toldReason || "Riprova quando il salvataggio funziona."), true);
}
// Saves for a command, and says it is done only once the save has arrived: now, or later with the
// save the page makes when the network is back.
async function saveThen(done) {
  const asked = revision;
  whenSaved = null;
  if (await save()) {
    done();
    return true;
  }
  // An edit made meanwhile has taken the command's place in the next save.
  if (asked === revision) whenSaved = done;
  return false;
}
function sent() {
  // The state line says that the round is sent, and when.
  // With tests still without an outcome the round goes anyway, and the notice reminds of them
  // (the user's request, 2026-10-11: *non è vincolante: è solo un promemoria*).
  const done = answeredCount(), total = spec.items.length;
  if (done < total)
    report(`Hai dato riscontro a ${done} ${done === 1 ? "punto" : "punti"} su ${total}.\nCompleta la verifica prima di inviare.`);
  else report(remote ? "Giro inviato." : "Risposte pronte: esportale per inviarle.");
}
// A save asked by hand answers with a toast, like Invia (the user's request, 2026-10-05): the
// state line changes too, but while one writes it is out of sight. Ctrl/Cmd+S, the Salva command
// and the floating key all come here; the saves the page makes by itself stay silent.
async function saveByHand() {
  // A command that was waiting for this save says its own words.
  const waiting = Boolean(whenSaved);
  if (await save()) {
    if (!waiting) toast(remote ? "Salvato su cloud." : "Salvato in questo browser.");
  } else toast(toldReason || "Salvataggio non riuscito: esporta le risposte prima di chiudere.", true);
}
// The export is a ZIP: feedback.json with the answers, and the attachments next to it with
// short names, the test's position on two digits plus a letter (01a.png, 01b.jpg, 02a.webp),
// and 00 for Altro (00a.png). feedback.json keeps each original name next to the short one.
// Answers to tests no longer on the page use their identifier (3.40-02a.png).
const extensions = { "image/png": "png", "image/jpeg": "jpg", "image/webp": "webp",
  "image/gif": "gif", "image/svg+xml": "svg",
  ...Object.fromEntries(Object.entries(fileKinds).map(([mime, kind]) => [mime, kind.ext])) };
function letters(index) {
  let name = "";
  for (let n = index + 1; n > 0; n = Math.floor((n - 1) / 26))
    name = String.fromCharCode(97 + ((n - 1) % 26)) + name;
  return name;
}
// The answers of the page by default; the browser's copy of another round when the page offers to
// save it before letting it go (feedback-start.js).
async function exportZip(source = draft, version = spec.version) {
  try {
    const files = [];
    const position = new Map(spec.items.map((item, index) => [item.id, String(index + 1).padStart(2, "0")]));
    const describe = (images, prefix) => images.map((file, index) => {
      const name = prefix + letters(index) + "." + extensions[file.type];
      files.push({ name, blob: file.blob });
      return { name: file.name, type: file.type, size: file.size, file: name };
    });
    const data = {
      ...source,
      version,
      entries: Object.fromEntries(Object.entries(source.entries).map(([id, value]) =>
        [id, { ...value, images: describe(value.images, position.get(id) || id) }])),
      extra: { images: describe(source.extra?.images || [], "00") },
    };
    const json = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const zip = await feedbackZip.write([{ name: "feedback.json", blob: json }, ...files]);
    const url = URL.createObjectURL(zip), a = el("a");
    a.href = url;
    // Difform-feedback-1.0.zip, Aomidori-Android-feedback-1.0.0.zip.
    a.download = `${spec.project.replace(/ /g, "-")}-feedback-${version}.zip`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    report("Esportato lo ZIP, con risposte e allegati.");
    return true;
  } catch (error) {
    report("Esportazione non riuscita: " + error.message, true);
    return false;
  }
}
/* What an import would take away from the page, as the question before it lists it: the answers, the
   labels with an edit, Altro and the attachments. Nothing when the page holds no answer. */
function heldAnswers() {
  const count = (n, one, many) => n ? [n + " " + (n === 1 ? one : many)] : [];
  const entries = Object.values(draft.entries);
  const files = [draft.extra, ...entries].reduce((sum, value) => sum + value.images.length, 0);
  const answers = [
    ...count(entries.filter((value) => value.status || value.comment.trim() || value.images.length).length, "prova", "prove"),
    ...count(spec.questions.filter(({ id }) => draft.decisions[id]?.choice || draft.decisions[id]?.comment.trim()).length, "domanda", "domande"),
  ];
  return inWords([
    ...(answers.length ? ["le risposte a " + inWords(answers)] : []),
    ...count(spec.labels.filter(labelDirty).length, "etichetta corretta", "etichette corrette"),
    ...(draft.notes.trim() ? ["il testo di Altro"] : []),
    ...count(files, "allegato", "allegati"),
  ]);
}
function confirmImport(incoming) {
  const held = heldAnswers();
  if (!held || JSON.stringify(answersOf(draft, true)) === JSON.stringify(answersOf(incoming, true))) return true;
  const saved = incoming.updated && new Date(incoming.updated);
  const when = saved ? ", salvato il " + saved.toLocaleDateString("it-IT") + " alle " +
    saved.toLocaleTimeString("it-IT", { hour: "2-digit", minute: "2-digit" }) : "";
  return window.confirm("Vuoi davvero sostituire le risposte con quelle del file? Il file è del giro " + incoming.version + when +
    ".\n\nCosì eliminerai da " + (remote ? "tutti i dispositivi" : "questo browser") + " " + held +
    ". Per conservare tutto, annulla ed esporta prima le risposte.");
}
// Import takes the ZIP of the export, or a JSON exported before 2026-10-03 with base64 inside.
async function importFile(input) {
  const file = input.files[0];
  if (!file) return;
  try {
    if (file.size > 35 * 1024 * 1024) throw Error("Il file supera 35 MB.");
    const head = new Uint8Array(await file.slice(0, 2).arrayBuffer());
    const foreign = "Il file non è un'esportazione di questo documento.";
    // The browser's own words for a text that is not JSON are in English.
    const parse = (text) => { try { return JSON.parse(text); } catch { throw Error(foreign); } };
    let raw;
    if (head[0] === 0x50 && head[1] === 0x4b) {
      const files = await feedbackZip.read(file);
      const json = files.get("feedback.json");
      if (!json) throw Error(foreign);
      raw = parse(new TextDecoder().decode(json));
      const attach = (images) => Array.isArray(images) ? images.map((img) => {
        if (!img || typeof img.file !== "string") return img;
        const bytes = files.get(img.file);
        if (!bytes) throw Error("Nello ZIP manca " + img.file + ".");
        const { file: _, ...rest } = img;
        return { ...rest, blob: new Blob([bytes], { type: String(img.type) }) };
      }) : images;
      for (const value of Object.values(raw?.entries || {})) if (value) value.images = attach(value.images);
      if (raw?.extra) raw.extra.images = attach(raw.extra.images);
    } else raw = parse(await file.text());
    if (raw?.project !== spec.project) throw Error(foreign);
    const incoming = validate(raw);
    // Another device's answers, read meanwhile, would take the place of the file's.
    await answersReady();
    if (otherRound) throw Error("Ricarica la pagina e importa di nuovo il file.");
    if (!confirmImport(incoming)) return;
    draft = incoming;
    replacements++;
    // An import is a save, and a save alone never sends the round (6.29, H17): a JSON exported
    // right after 'Invia' would otherwise put a send in the history that nobody made.
    draft.completed = null;
    revision++;
    hydrate();
    // An answer shows only inside its test's card: say how many have no card on this page,
    // or an import of a closed round looks like it did nothing.
    const listed = new Set(spec.items.map((item) => item.id));
    const answers = Object.keys(draft.entries), closed = answers.filter((id) => !listed.has(id)).length;
    const done = () => report(!closed ? "Risposte importate e ripristinate."
      : closed === answers.length ? `Risposte importate (${answers.length}), tutte di prove chiuse: la pagina non le mostra.`
      : `Risposte importate (${answers.length}); ${closed} sono di prove chiuse e la pagina non le mostra.`);
    if (!await saveThen(done))
      report("Risposte importate solo in questa pagina: non sono ancora salvate " + (remote ? "nel cloud." : "in questo browser."), true);
  } catch (error) {
    report("Importazione non riuscita. " + error.message, true);
  } finally {
    input.value = "";
  }
}
async function reset() {
  if (
    !confirm(
      "Vuoi davvero azzerare la bozza? Le risposte e gli allegati saranno eliminati da " +
        (remote ? "tutti i dispositivi" : "questo browser") + ". Per conservarli, annulla ed esporta prima le risposte.",
    )
  )
    return;
  draft = blank();
  replacements++;
  revision++;
  hydrate();
  if (!await saveThen(() => report(remote ? "Bozza cloud azzerata." : "Risposte del browser azzerate.")))
    report("Risposte azzerate solo in questa pagina: " + (remote ? "nel cloud" : "in questo browser") + " ci sono ancora quelle di prima.", true);
}
const commands = { reset, copy, export: exportZip, save: saveByHand, send };
for (const row of [pageCommands, overlayCommands]) {
  for (const button of row.querySelectorAll("button[data-command]"))
    button.addEventListener("click", () => commands[button.dataset.command]());
  const picker = row.querySelector('[data-command="import"] input');
  picker.addEventListener("change", () => importFile(picker));
}
// The page's only keyboard handler: Ctrl/Cmd+S saves, Escape closes the Altro overlay,
// T switches the theme outside the fields, and Cmd+Up / Cmd+Down (Ctrl elsewhere) go to the
// top and the bottom of the page (the user's request, 2026-10-04). In a field those two keep
// moving the caret, which is what they do in any text. The format shortcuts belong to each
// editor.
function typing(target) {
  if (!(target instanceof Element)) return false;
  if (["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) return true;
  return Boolean(target.closest("[contenteditable]")?.isContentEditable);
}
document.addEventListener("keydown", (event) => {
  const modified = event.ctrlKey || event.metaKey || event.altKey || event.shiftKey;
  // With ⇧ or ⌥ the S is one of the editor's own keys: ⌘⇧S writes ⇧, ⌃⌘⌥S writes ⌘S.
  if ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === "s") {
    event.preventDefault();
    saveByHand();
  } else if (event.key === "Escape" && altroOverlay && !altroOverlay.hidden) {
    setAltroOverlayOpen(false);
  } else if ((event.metaKey || event.ctrlKey) && !event.altKey && !event.shiftKey &&
      (event.key === "ArrowUp" || event.key === "ArrowDown") && !typing(event.target)) {
    event.preventDefault();
    window.scrollTo({ top: event.key === "ArrowUp" ? 0 : document.documentElement.scrollHeight });
  } else if (event.key.toLowerCase() === "t" && !modified && !typing(event.target)) {
    event.preventDefault();
    toggleTheme();
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden" && saveTimer !== null) save();
});
function controls(disabled) {
  for (const control of document.querySelectorAll("button,input,textarea"))
    control.disabled = disabled;
  window.feedbackFormatting?.setDisabled(disabled);
}

// --- Desktop: a wheel over Altro never scrolls the page ---
// The user's request, 2026-10-06: with the pointer on Altro, the wheel and the touchpad move
// only Altro. overscroll-behavior stops the chain at the end of a scroll, but it does nothing
// where no box under the pointer can scroll, so there the event is stopped here.
(() => {
  const altro = document.querySelector("#extra-section");
  const wide = DESKTOP_UI;
  if (!altro) return;
  const canScroll = (box, dy) =>
    box.scrollHeight > box.clientHeight + 1 &&
    /(auto|scroll)/.test(getComputedStyle(box).overflowY) &&
    (dy < 0 ? box.scrollTop > 0 : box.scrollTop + box.clientHeight < box.scrollHeight - 1);
  altro.addEventListener("wheel", (event) => {
    if (!wide.matches || event.deltaY === 0) return;
    for (let box = event.target; box && box !== altro.parentElement; box = box.parentElement)
      if (box instanceof Element && canScroll(box, event.deltaY)) return;
    event.preventDefault();
  }, { passive: false });
  // Altro scrolls only when there is something to scroll (the user's note, 2026-10-06, with a
  // screenshot: a bar almost as long as Altro, about 1% of overflow, appeared at a scroll
  // attempt). Altro is a flex column, so at its maximum height its children shrink first and it
  // overflows only past their minimum heights; on his Mac that left a few pixels, all of them
  // inside the empty bottom padding. Scrolling them would show nothing, so while the overflow
  // stays within the padding Altro does not scroll at all.
  // scrollHeight counts the content with overflow hidden too, so the class is never lifted to
  // measure: lifting it would change the layout inside the observer that called this.
  const fit = () => {
    const room = parseFloat(getComputedStyle(altro).paddingBottom) || 0;
    altro.classList.toggle("fits", wide.matches && altro.scrollHeight <= altro.clientHeight + room + 1);
  };
  const watch = new ResizeObserver(fit);
  watch.observe(altro);
  for (const child of altro.children) watch.observe(child);
  new MutationObserver(() => {
    for (const child of altro.children) watch.observe(child);
    fit();
    // Only Altro's own children, since 6.29 (H15): their sizes are followed by the ResizeObserver
    // above, and with `subtree` every letter typed in Altro forced a layout here.
  }).observe(altro, { childList: true });
  wide.addEventListener("change", fit);
  fit();
  // Altro ends inside the window (the user's note, 2026-10-10, with a screenshot): it is sticky,
  // so until the page brings it to its top it starts lower down, and at 100vh minus 36px tall its
  // end was under the window's bottom edge. The wheel scrolled Altro to that hidden end and then
  // stopped, so the last attachment's Rinomina and Elimina could not be reached. Its height is
  // capped at what lies between its top and the window's bottom edge, minus its sticky gap.
  let reachFrame = 0;
  const reach = () => {
    reachFrame = 0;
    if (!wide.matches) {
      altro.style.removeProperty("--altro-max");
      return;
    }
    const style = getComputedStyle(altro);
    const gap = parseFloat(style.top) || 0;
    const top = Math.max(altro.getBoundingClientRect().top, gap);
    // At the end of the page (the user's note, 2026-10-25) the footer sits under the grid, and the
    // grid ends above the window's bottom edge by its height. A sticky box is held inside its
    // grid, so Altro, as tall as the window, was pushed up with the grid's end and its top, the
    // strip with it, went above the window. Its height also stops at the grid's end, minus its own
    // bottom margin, so that it ends there and its top stays where it is held.
    const grid = altro.parentElement.getBoundingClientRect().bottom - (parseFloat(style.marginBottom) || 0);
    altro.style.setProperty("--altro-max", Math.max(0, Math.min(window.innerHeight - gap, grid) - top) + "px");
  };
  const reachSoon = () => {
    if (!reachFrame) reachFrame = requestAnimationFrame(reach);
  };
  window.addEventListener("scroll", reachSoon, { passive: true });
  window.addEventListener("resize", reachSoon);
  wide.addEventListener("change", reach);
  new ResizeObserver(reachSoon).observe(document.body);
  reach();
})();

// --- Desktop: at the end of the page Prossimi passi ends where Altro does ---
// Altro is sticky, so at the end of the page its bottom edge is its sticky top plus its height;
// the room under the grid is set so that the last card ends there too (the user's request,
// 2026-10-04). Only where the two columns exist; elsewhere the variable is removed.
(() => {
  const columns = document.querySelector(".feedback-columns");
  const altro = document.querySelector("#extra-section");
  const wide = DESKTOP_UI;
  if (!columns || !altro) return;
  // Altro's height follows its position until it is held at the top (--altro-max, above), so the
  // height that counts here is the one it has there: its content, up to the window minus its gaps.
  const heldHeight = () => {
    const top = parseFloat(getComputedStyle(altro).top) || 0;
    const content = altro.scrollHeight + altro.offsetHeight - altro.clientHeight;
    return Math.min(content, window.innerHeight - 2 * top);
  };
  let lastHeld = -1;
  function align() {
    const last = columns.lastElementChild;
    if (!wide.matches || !last || last === altro) {
      columns.style.removeProperty("--df-tail");
      return;
    }
    lastHeld = heldHeight();
    columns.style.setProperty("--df-tail", "0px");
    const top = parseFloat(getComputedStyle(altro).top) || 0;
    const below = document.documentElement.scrollHeight - (last.getBoundingClientRect().bottom + window.scrollY);
    const wanted = window.innerHeight - (top + lastHeld);
    columns.style.setProperty("--df-tail", Math.max(0, Math.round(wanted - below)) + "px");
  }
  // While the page scrolls near its top Altro changes height at every frame: the tail is measured
  // again only when the height it will have at the top changes.
  new ResizeObserver(() => {
    if (heldHeight() !== lastHeld) align();
  }).observe(altro);
  const observer = new ResizeObserver(align);
  observer.observe(columns);
  window.addEventListener("resize", align);
  wide.addEventListener("change", align);
  align();
})();
