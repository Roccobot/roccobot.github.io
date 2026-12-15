"""Save a synthetic answer in the candidate browser and read it from a second session."""
import base64
import hashlib
import hmac
import importlib.util
import json
import os
import pathlib
import re
import sys
import time
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import Error as PlaywrightError, expect, sync_playwright

import hub

# The browser as every check of the DF finds it (`browser.py`, in the hub).
_spec = importlib.util.spec_from_file_location('browser', hub.script('browser.py'))
_browser = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_browser)

page_url = sys.argv[1]
url = urlsplit(page_url)
temporary_host = re.fullmatch(r"[a-z0-9-]+-feedback-check-[0-9a-f]{18}\.[a-z0-9-]+\.workers\.dev", url.netloc)
local_host = re.fullmatch(r"127\.0\.0\.1:[0-9]+", url.netloc)
if (url.path != "/feedback" or url.query or url.fragment
        or not ((url.scheme == "https" and temporary_host) or (url.scheme == "http" and local_host))):
    sys.exit("Indirizzo non valido per la prova di salvataggio.")
origin = f"{url.scheme}://{url.netloc}"
secret = os.environ.pop("FEEDBACK_RELEASE_SESSION", "")
if not re.fullmatch(r"[0-9a-f]{64}", secret) and not (local_host and secret == "development-test-secret"):
    sys.exit("Chiave della prova di salvataggio assente.")


def encode(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode()


body = encode(json.dumps({
    "kind": "session", "owner": "0", "username": "Prova", "exp": int(time.time()) + 300,
}).encode())
signature = encode(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
# The Worker's cookie carries the product's name, `PRODUCT` of the repo's own feedback-name.mjs in
# lowercase, so this file is identical in every DF (and in a second clone with another folder name).
product = re.search(r"^export const PRODUCT = '([^']+)';$", (pathlib.Path(__file__).resolve().parent.parent
                    / 'cloud/feedback/feedback-name.mjs').read_text(), re.M)[1].lower()
cookie = {
    "name": f"__Host-{product}-session", "value": body + "." + signature,
    "url": f"https://{url.hostname}/", "httpOnly": True, "secure": True, "sameSite": "Lax",
}
# A Worker published a moment ago is not served by every Cloudflare location at once: a request
# can land on one that answers with its placeholder page ('There is nothing here yet'), and the
# page's own API calls can too, so the page stays on its loading text. The deploy check has
# already seen the Worker answer; here the whole round (save, then read from a second browser)
# is tried again a few times, each with a new marker, before the check gives up. A real fault
# fails every attempt.
ATTEMPTS = 4
PAUSE = 15


def open_document(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    context.add_cookies([cookie])
    page = context.new_page()
    page.goto(page_url)
    expect(page.locator("#floating-save")).to_be_enabled(timeout=15000)
    return page


def editor(page):
    first_card = page.locator(".test").first
    if first_card.count():
        return first_card.locator(".rich-editor")
    return page.locator("#notes-editor, #notes-mobile-editor").locator("visible=true").first


def save_and_read(browser):
    marker = "Prova di salvataggio " + uuid4().hex
    first = open_document(browser)
    try:
        with first.expect_response(lambda response: response.url == origin + "/api/feedback"
                                   and response.request.method == "PUT", timeout=35000) as saving:
            editor(first).fill(marker)
            first.locator("#floating-save").click()
        if not saving.value.ok:
            raise RuntimeError(f"Salvataggio non riuscito: HTTP {saving.value.status}.")
        expect(first.locator("#saved")).to_contain_text("Salvato nel cloud")
    finally:
        first.context.close()
    second = open_document(browser)
    try:
        expect(editor(second)).to_have_text(marker, timeout=15000)
    finally:
        second.context.close()


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=_browser.percorso(playwright), args=['--no-sandbox'])
    try:
        for attempt in range(1, ATTEMPTS + 1):
            try:
                save_and_read(browser)
                break
            except (AssertionError, PlaywrightError, RuntimeError) as error:
                if attempt == ATTEMPTS:
                    raise
                first_line = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
                print(f"Tentativo {attempt} di {ATTEMPTS} non riuscito ({first_line}): riprovo fra {PAUSE} secondi.",
                      file=sys.stderr)
                time.sleep(PAUSE)
    finally:
        browser.close()

print("Salvataggio e rilettura dal secondo browser verificati sul proprietario di prova.")
