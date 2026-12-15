"use strict";
// Neutral configuration for a page opened outside the Worker (a local file, the
// checks in `tools/`): the page then works without the cloud. The private Worker
// replaces this response with its same-origin API configuration, without secrets.
// The product's public site does not carry the feedback document.
window.feedbackCloudConfig = null;
