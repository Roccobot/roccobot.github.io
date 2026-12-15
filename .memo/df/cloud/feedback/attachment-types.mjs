// The attachment types a feedback draft may record, each with the extension that names its file,
// for the Worker, for the transfer of a round and for the reader that opens it
// (feedback-read.mjs): the page's list (publish/feedback-data.js, fileKinds and
// allowedMime), repeated here because the server code cannot read the page's scripts. Since
// Scaffale (2026-11-08) EPUB, CBZ, CBR, RAR and Markdown join the images and ZIP; since Bobina
// (2026-11-13) JSON, MP4 and plain text. Files are always served back as downloads
// (octet-stream, attachment, nosniff), whatever their type.
// Author: Rocco Casadei, a.k.a. Roccobot
export const ATTACHMENT_EXTENSIONS = {
  'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif', 'image/svg+xml': 'svg',
  'application/pdf': 'pdf', 'application/zip': 'zip', 'application/epub+zip': 'epub', 'application/vnd.comicbook+zip': 'cbz',
  'application/vnd.comicbook-rar': 'cbr', 'application/vnd.rar': 'rar', 'text/markdown': 'md',
  'application/json': 'json', 'video/mp4': 'mp4', 'text/plain': 'txt',
};
export const ATTACHMENT_TYPES = Object.keys(ATTACHMENT_EXTENSIONS);
