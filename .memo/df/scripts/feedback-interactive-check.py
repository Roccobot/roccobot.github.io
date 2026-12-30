#!/usr/bin/env python3
"""Validate and exercise the actual agent feedback page, including persistence and import."""
import base64
import colorsys
import concurrent.futures
import contextlib
import functools
import sys
import html
import importlib.util
import http.server
import io
import json
from pathlib import Path
import re
import tempfile
import threading
import zipfile


import hub

# Il browser come lo cercano tutti gli strumenti (`browser.py`, dalla `6.30`, rilievo H31; nell'hub
# dalla `Attrezzi`, 2026-11-07).
_spec = importlib.util.spec_from_file_location('browser', hub.script('browser.py'))
_browser = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_browser)

# A layout size can come back a hair under its CSS value: a 48 px button measured 47.99994 px on
# one DF build of AIV, by a rounding that depends on the length of the page (card Centesimo,
# 2026-11-21). A minimum size is checked with a tolerance of a hundredth of a pixel, which no real
# shortfall fits in. The same tolerance lives in the omologous check of AIV.
SUBPIXEL = 0.01

# The generator next to this file, and the expectations of each product (feedback_profiles.py, CHECKS).
BUILD = Path(__file__).resolve().parent / 'feedback-build.py'
sys.path.insert(0, str(BUILD.parent))
from feedback_profiles import CHECKS  # noqa: E402


def at_least(size, minimum):
    return size >= minimum - SUBPIXEL


assert at_least(47.99994, 48) and at_least(48, 48) and not at_least(47.98, 48)


# A 1x1 PNG, enough for a thumbnail with its card and its buttons.
PIXEL_PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==')


def _settle_after_resize():
    """A new window size comes back before the page's resize event: the title and the download row
    fit themselves on that event, so a measure taken at once could see the layout of the old size
    (on 2026-11-02 the title's Android mark stuck out at 320px, once in two runs). Every resize in
    these checks now waits two frames, in one place."""
    from playwright.sync_api import Page
    resize = Page.set_viewport_size
    if getattr(resize, 'settles', False):
        return
    def settled(self, viewport_size):
        resize(self, viewport_size)
        self.evaluate('() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))')
    settled.settles = True
    Page.set_viewport_size = settled


def read_export(path):
    """The export ZIP -> (feedback.json as data, {name in the ZIP: bytes})."""
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None, 'CRC sbagliato nello ZIP esportato.'
        assert all(info.compress_type == zipfile.ZIP_STORED for info in archive.infolist()), 'ZIP compresso.'
        files = {name: archive.read(name) for name in archive.namelist()}
    return json.loads(files.pop('feedback.json')), files


def write_export(path, data, files, compression=zipfile.ZIP_STORED):
    with zipfile.ZipFile(path, 'w', compression) as archive:
        archive.writestr('feedback.json', json.dumps(data))
        for name, payload in files.items():
            archive.writestr(name, payload)


def to_legacy(data, files):
    """An export as the JSON of before 2026-10-03: every file inside, as base64 text."""
    legacy = json.loads(json.dumps(data))
    for value in [*legacy['entries'].values(), legacy['extra']]:
        for attached in value['images']:
            payload = files[attached.pop('file')]
            attached['data'] = 'data:' + attached['type'] + ';base64,' + base64.b64encode(payload).decode()
    return legacy


SYNTHETIC_TEST = '''
| 0.00-01 | prova di sintesi del controllo |

## 1. Prova di sintesi

Scheda generata dal controllo e mai pubblicata: serve a esercitare la pagina quando il giro non ha prove aperte.
'''


SYNTHETIC_BLOCKS = '''# Feedback Difform

Versione **0.01**: documento di sintesi, costruito dal controllo e mai pubblicato.

| Voce | Stato | Commento dell'utente | Azione successiva |
|---|---|---|---|
| 0.00-01 | Non provato | | Attendere il collaudo. |

## 1. Prova di sintesi

Scheda generata dal controllo.

## Domande

### d-sintesi · Domanda di sintesi

Quale strada si prende?

**A1**: la prima strada.

**A2**: la seconda strada.

Parere: **A1**, perché è la prima.

## Etichette testuali

### e-sintesi · Etichetta di sintesi
Testo proposto

## Prossimi passi

- **In collaudo**: la prova di sintesi.
'''


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def _launch(pw, missing):
    # Let Playwright select its matching headless shell when its browser is installed.
    if Path(pw.chromium.executable_path).is_file():
        return pw.chromium.launch(args=['--no-sandbox'])
    browser_path = _browser.percorso(pw)
    if not browser_path:
        raise AssertionError(missing)
    return pw.chromium.launch(executable_path=browser_path, args=['--no-sandbox'])


class _Shared:
    """One Playwright and one Chromium for every check of a run: starting them costs about half a
    second each time, and the checks open about twenty. Each check still gets contexts of its own,
    which share nothing (storage, permissions, viewport), and closes them when it is done."""
    playwright = None
    browser = None


@contextlib.contextmanager
def shared_playwright():
    """The Playwright of this run, started once and stopped by `check()` when it ends."""
    if _Shared.playwright is None:
        from playwright.sync_api import sync_playwright
        _Shared.playwright = sync_playwright().start()
    yield _Shared.playwright


def _stop_shared():
    if _Shared.browser is not None:
        _Shared.browser.close()
    if _Shared.playwright is not None:
        _Shared.playwright.stop()
    _Shared.playwright = _Shared.browser = None


class _Borrowed:
    """The shared Chromium as one check sees it: what it opens is closed by its close(), and the
    browser stays up for the next check."""
    def __init__(self, browser):
        self._browser = browser
        self._contexts = []

    def new_context(self, **options):
        context = self._browser.new_context(**options)
        self._contexts.append(context)
        return context

    def new_page(self, **options):
        return self.new_context(**options).new_page()

    def close(self):
        for context in self._contexts:
            try:
                context.close()
            except Exception:
                pass
        self._contexts = []

    def __getattr__(self, name):
        return getattr(self._browser, name)


def launch_chromium(pw, missing):
    """Chromium for every check, found where every tool looks for it (`browser.py`). Without it the
    check fails with `missing`, which says what could not be verified. With the shared Playwright
    it lends the run's one Chromium; with another (a thread of its own) it starts one."""
    if pw is not _Shared.playwright:
        return _launch(pw, missing)
    if _Shared.browser is None:
        _Shared.browser = _launch(pw, missing)
    return _Borrowed(_Shared.browser)


def check_attachment_buttons(path):
    """Rinomina and Elimina stay inside their attachment card at every width (his screenshot of
    2026-10-09: in the side column of Altro, on a desktop, the two rows ran out of their cards
    and over each other). Two images in Altro, measured at the widths of a desktop and a phone."""
    with tempfile.TemporaryDirectory() as temporary:
        files = []
        for name in ['etichetta.png', 'pillola.png']:
            file = Path(temporary) / name
            file.write_bytes(PIXEL_PNG)
            files.append(str(file))
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: tasti degli allegati non verificati.')
            for width in [390, 800, 1024, 1280, 1440, 1920]:
                page = engine.new_page(viewport={'width': width, 'height': 900})
                page.goto(Path(path).resolve().as_uri())
                page.locator('#extra-section input.images').set_input_files(files)
                page.wait_for_function("document.querySelectorAll('#extra-section .image-list figure button').length >= 4")
                out = page.evaluate("""() => [...document.querySelectorAll('#extra-section .image-list figure')]
                    .flatMap((card) => { const r = card.getBoundingClientRect();
                        return [...card.querySelectorAll('button')].filter((b) => { const q = b.getBoundingClientRect();
                            return q.left < r.left - 0.5 || q.right > r.right + 0.5; }).map((b) => b.textContent.trim()); })""")
                assert not out, f'A {width}px escono dal riquadro dell\'allegato: {out}'
                page.close()
            engine.close()
    print('Allegati: Rinomina ed Elimina dentro il loro riquadro da 390 a 1920px verificati.')


def check_altro_reaches_last_attachment(path):
    """On a desktop the wheel over Altro brings the last attachment, buttons included, into view,
    and the page does not move (his screenshot of 2026-10-10: with the page at the top, Altro's end
    was under the bottom edge of the window, so Rinomina and Elimina could not be reached)."""
    measure = """() => { const altro = document.querySelector('#extra-section');
        const figures = altro.querySelectorAll('.image-list figure');
        const last = figures[figures.length - 1].getBoundingClientRect();
        const box = altro.getBoundingClientRect();
        return { last: last.bottom, altro: box.bottom, window: innerHeight, page: scrollY }; }"""
    with tempfile.TemporaryDirectory() as temporary:
        files = []
        for name in ['barra.png', 'clipboard.png', 'terzo.png']:
            file = Path(temporary) / name
            file.write_bytes(PIXEL_PNG)
            files.append(str(file))
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: scorrimento di Altro non verificato.')
            for width, height in [(1280, 800), (1440, 900), (1920, 1080)]:
                page = engine.new_page(viewport={'width': width, 'height': height})
                page.goto(Path(path).resolve().as_uri())
                page.locator('#extra-section input.images').set_input_files(files)
                page.wait_for_function("document.querySelectorAll('#extra-section .image-list figure').length >= 3")
                # At the top of the page, and halfway down, where Altro is held at the top.
                for start in [0, 400]:
                    page.evaluate(f'window.scrollTo(0, {start})')
                    page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')
                    page.evaluate("document.querySelector('#extra-section').scrollTop = 0")
                    before = page.evaluate(measure)
                    box = page.locator('#extra-section').bounding_box()
                    page.mouse.move(box['x'] + box['width'] / 2, (box['y'] + min(box['y'] + box['height'], height)) / 2)
                    for _ in range(12):
                        page.mouse.wheel(0, 400)
                        page.wait_for_timeout(60)
                    page.wait_for_timeout(300)
                    after = page.evaluate(measure)
                    where = f'{width}x{height}, pagina a {start}px'
                    assert after['page'] == before['page'], f'{where}: la rotella sopra Altro scorre la pagina ({after}).'
                    assert after['altro'] <= after['window'] + 0.5, f'{where}: la fine di Altro è sotto la finestra ({after}).'
                    assert after['last'] <= after['altro'] + 0.5, f'{where}: l\'ultimo allegato resta sotto la fine di Altro ({after}).'
                page.close()
            engine.close()
    print('Altro: la rotella porta all\'ultimo allegato senza muovere la pagina, verificato a tre misure.')


def check_attachment_kinds(path):
    """Every attachment field offers the same files, and a test takes the files of Scaffale (EPUB,
    CBZ, CBR, RAR, Markdown) and of Bobina (JSON, MP4, plain text) as Altro does, each shown as a
    box with its extension (DF-15 of the Vaglio review, 2026-11-13: a test's field offered only
    images and ZIP, while Altro's offered them all; check_attachments tries the files of Scaffale
    in Altro only, where the field set no limit). A JSON and a text file come with no type, as a
    browser may give them, and the extension decides. A file past 8 MB is refused with a message
    that names it and the limits, and a file named MP4 that is not one is refused."""
    from playwright.sync_api import expect
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, 'w') as container:
        container.writestr('pagina.txt', 'ciao')
    mp4 = b'\0\0\0\x18ftypmp42' + b'\0' * 32
    files = [dict(name=name, mimeType=kind, buffer=payload) for name, kind, payload in [
        ('libro.epub', 'application/epub+zip', zipped.getvalue()), ('fumetto.cbz', '', zipped.getvalue()),
        ('fumetto.cbr', '', b'Rar!\x1a\x07\x01\x00' + b'\0' * 32), ('archivio.rar', '', b'Rar!\x1a\x07\x00' + b'\0' * 32),
        ('nota.md', 'text/markdown', b'# Nota\n'), ('dati.json', '', b'{"a": 1}\n'),
        ('clip.mp4', 'video/mp4', mp4), ('registro.txt', '', b'riga\n'),
        ('schema.PDF', '', b'%PDF-1.7\n%%EOF\n')]]
    with shared_playwright() as pw:
        engine = launch_chromium(pw, 'Chromium non disponibile: tipi di allegato non verificati.')
        page = engine.new_page(viewport={'width': 1280, 'height': 900})
        page.goto(Path(path).resolve().as_uri())
        offers = page.evaluate("[...document.querySelectorAll('input.images')].map(input => input.accept)")
        extensions = ['.epub', '.cbz', '.cbr', '.rar', '.md', '.json', '.mp4', '.txt', '.pdf']
        assert len(set(offers)) == 1 and all(ext in offers[0] for ext in extensions), offers
        card = page.locator('.test').first
        card.locator('input.images').set_input_files(files)
        card.locator('.file-kind').nth(len(files) - 1).wait_for()
        kinds = card.locator('.file-kind').all_inner_texts()
        assert kinds == ['EPUB', 'CBZ', 'CBR', 'RAR', 'MD', 'JSON', 'MP4', 'TXT', 'PDF'], kinds
        types = page.evaluate("draft.entries[document.querySelector('.test').dataset.id].images.map(file => file.type)")
        assert types[-4:] == ['application/json', 'video/mp4', 'text/plain', 'application/pdf'], types
        message = page.locator('#action-message')
        card.locator('input.images').set_input_files([dict(name='lunga.mp4', mimeType='video/mp4', buffer=mp4 + b'\0' * (8 * 1024 * 1024))])
        expect(message).to_have_text('Il file lunga.mp4 supera 8 MB: ogni allegato può arrivare a 8 MB, e tutti insieme a 20 MB.')
        card.locator('input.images').set_input_files([dict(name='finta.mp4', mimeType='video/mp4', buffer=b'non sono un video')])
        expect(message).to_have_text('Il file finta.mp4 non è un MP4 valido.')
        card.locator('input.images').set_input_files([dict(name='finto.pdf', mimeType='application/pdf', buffer=b'non sono un PDF')])
        expect(message).to_have_text('Il file finto.pdf non è un PDF valido.')
        assert card.locator('.file-kind').count() == len(files)
        page.close()
        engine.close()
    print('Allegati: ogni campo offre gli stessi file, una prova prende EPUB, CBZ, CBR, RAR, MD, JSON, MP4, TXT e PDF col loro riquadro, e un file oltre 8 MB o un MP4 finto sono rifiutati con un messaggio chiaro.')


def check_id_contrast(path):
    """The id above a label and a question reads at 4.5:1 on its card in both themes, empty and
    with a response (the owner's choices Sigle-02 and Sigle-03 of 2026-11-13, made on AIV's DF and
    measured again on these colours: until then 0.4 of opacity gave 1.9:1 in the light theme, and
    0.82 and 0.64 gave 4.1:1 and 4.0:1 on the grey-blue card of a response). The response is a
    real one, an option and a revised label, so the card takes its class from the page's code. The
    color, the card's ground and the opacity are read from the page and blended. The Mac's page may
    have no labels or questions, so the check builds a synthetic page with both, with the real
    generator, template and style."""
    from playwright.sync_api import expect
    import subprocess
    import sys
    folder = Path(path).resolve().parent
    root = Path(__file__).resolve().parents[1]
    numbers = lambda value: [float(x) for x in re.findall(r'[\d.]+', value)[:3]]
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for entry in folder.iterdir():
            if entry.name != Path(path).name:
                (stage / entry.name).symlink_to(entry)
        source = stage / 'Feedback.md'
        source.write_text(SYNTHETIC_BLOCKS, encoding='utf-8')
        page_copy = stage / Path(path).name
        subprocess.run([sys.executable, str(BUILD),
                        '--source', str(source), '--output', str(page_copy)], check=True, stdout=subprocess.DEVNULL)
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: contrasto delle sigle non verificato.')
            for scheme in ['light', 'dark']:
                page = engine.new_page(viewport={'width': 390, 'height': 900}, color_scheme=scheme)
                page.goto(page_copy.as_uri())
                expect(page.locator('#save')).to_be_enabled()
                for state in ['vuota', 'con risposta']:
                    if state == 'con risposta':
                        page.locator('#questions .question .choice').first.click()
                        page.locator('#labels .label-card .rich-editor').first.fill('Testo riveduto')
                        for card in ['#questions .question', '#labels .label-card']:
                            expect(page.locator(card).first).to_have_class(re.compile(r'\bhas-response\b'))
                    for selector in ['#labels .label-id', '#questions .question-id']:
                        ink, ground, opacity = page.evaluate("""(selector) => { const id = document.querySelector(selector);
                            const card = id.closest('.card'), style = getComputedStyle(id);
                            return [style.color, getComputedStyle(card).backgroundColor, style.opacity]; }""", selector)
                        ink, ground, opacity = numbers(ink), numbers(ground), float(opacity)
                        seen = [i * opacity + g * (1 - opacity) for i, g in zip(ink, ground)]
                        ratio = contrast(seen, ground)
                        assert ratio >= 4.5, f'{scheme}, scheda {state}: la sigla {selector} è a {ratio:.2f}:1.'
                page.close()
            engine.close()
    print('Sigle delle etichette e delle domande: almeno 4,5:1 sulla scheda vuota e su quella con una risposta, nel tema chiaro e nello scuro.')


# The pixels of a part of a real screenshot, decoded by the page's own canvas, as RGB triples.
SCREEN_PIXELS = '''async (data) => {
    const image = new Image();
    image.src = 'data:image/png;base64,' + data;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    const context = canvas.getContext('2d', {willReadFrequently: true});
    context.drawImage(image, 0, 0);
    return {width: image.width, rgba: Array.from(context.getImageData(0, 0, image.width, image.height).data)};
}'''

# A computed colour as sRGB bytes, through a canvas (color-mix() and light-dark() included).
COLOR_BYTES = '''(color) => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const context = canvas.getContext('2d', {willReadFrequently: true});
    context.fillStyle = color;
    context.fillRect(0, 0, 1, 1);
    return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
}'''


def screen_pixels(page, clip):
    """The pixels of `clip` on the screen, row by row, and the width of a row."""
    shot = base64.b64encode(page.screenshot(clip=clip)).decode()
    out = page.evaluate(SCREEN_PIXELS, shot)
    rgba = out['rgba']
    return out['width'], [tuple(rgba[i:i + 3]) for i in range(0, len(rgba), 4)]


def check_selection_colors(path):
    """Selected text in a field is the pair of a pressed button, --accent under --accent-on, at 4.5:1
    or more (the owner's choice Selezione-01, 2026-11-13; until then the browser's own blue, with the
    page's ink on it). Measured on the pixels of a real selection, in a test's field and in the
    device's text field, in the theme of the system and in the one T turns the page to: an early
    preview gave light text on the dark page. The expected pair is read from a pressed outcome."""
    from playwright.sync_api import expect
    from collections import Counter
    with shared_playwright() as pw:
        engine = launch_chromium(pw, 'Chromium non disponibile: colori della selezione non verificati.')
        for system, flip in [('light', False), ('dark', False), ('light', True), ('dark', True)]:
            page = engine.new_page(viewport={'width': 1280, 'height': 900}, color_scheme=system, device_scale_factor=2)
            page.goto(Path(path).resolve().as_uri())
            expect(page.locator('#save')).to_be_enabled()
            if flip:
                page.locator('h1').click()
                page.keyboard.press('t')
                flipped = page.evaluate('document.documentElement.dataset.theme')
                assert flipped == {'light': 'dark', 'dark': 'light'}[system], (system, flipped)
            outcome = page.locator('.card.test').first.locator('[data-status="Tutto OK"]')
            outcome.click()
            expect(outcome).to_have_attribute('aria-pressed', 'true')
            ground, ink = (page.evaluate(COLOR_BYTES, value) for value in outcome.evaluate(
                '(el) => [getComputedStyle(el).backgroundColor, getComputedStyle(el).color]'))
            outcome.click()
            where = f"tema {'scuro' if (system == 'dark') != flip else 'chiaro'}{' col tasto T' if flip else ''}"
            for kind in ['commento', 'dispositivo']:
                if kind == 'commento':
                    field = page.locator('.card.test .rich-editor').first
                    field.click()
                    page.keyboard.type('MMMM WWWW selezione')
                else:
                    page.locator('#devices-edit').click()
                    field = page.locator('#device')
                    field.fill('MMMM WWWW selezione')
                    field.focus()
                page.keyboard.press('ControlOrMeta+a')
                box = field.bounding_box()
                # Inside the first line of text, past the field's border and padding.
                clip = {'x': box['x'] + 14, 'y': box['y'] + box['height'] / 2 - 8, 'width': 120, 'height': 16}
                if kind == 'commento':
                    clip['y'] = box['y'] + 16
                _, pixels = screen_pixels(page, clip)
                counts = Counter(pixels)
                seen_ground = counts.most_common(1)[0][0]
                assert seen_ground == tuple(ground), f'{where}, campo {kind}: la selezione ha il fondo {seen_ground}, non {tuple(ground)}.'
                assert counts[tuple(ink)] >= 40, f'{where}, campo {kind}: il testo selezionato non è {tuple(ink)} ({counts.most_common(4)}).'
                ratio = contrast(seen_ground, ink)
                assert ratio >= 4.5, f'{where}, campo {kind}: testo selezionato a {ratio:.2f}:1.'
                if kind == 'commento':
                    field.fill('')
                else:
                    page.locator('#devices-cancel').click()
            page.close()
        engine.close()
    print('Selezione nei campi: fondo e testo di un tasto premuto, almeno 4,5:1, nel commento e nel campo del dispositivo, nei due temi e col tema rovesciato dal tasto T.')


def check_keyboard_focus(path):
    """No ring around a control reached with Tab, and every control looks different from its rest
    (the owner's choice Tastiera-04, 2026-11-13, and the rule 'La navigazione con la tastiera non si
    vede' of Roccobot.md): until then a 3px ring in the accent, and on a desktop, since 2026-10-06,
    no sign at all. Real Tab presses through the whole page, at a desktop's and a phone's width, in
    both themes, with a pressed outcome, attachments in a test and in Altro (their buttons and
    links), and the questions' choices where the page has them. Each control is read focused and
    again after blur(): no outline, and no shadow that focus adds. Its pixels are shot both ways,
    once for each kind of control (the same name, state and card: Android's page repeats the same
    four format keys on 55 labels): the band around its box keeps its pixels (no ring), and the
    pixels inside change, fields excepted, where the caret is the sign."""
    from playwright.sync_api import expect
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, 'w') as container:
        container.writestr('pagina.txt', 'ciao')
    files = [dict(name='schermata.png', mimeType='image/png', buffer=PIXEL_PNG),
             dict(name='archivio.zip', mimeType='application/zip', buffer=zipped.getvalue())]
    # The control Tab reached: marked as seen and brought to the middle of its scroll area.
    reach = """() => { const el = document.activeElement;
        if (el === document.body || el.dataset.tabSeen === '1') return null;
        el.dataset.tabSeen = '1';
        el.scrollIntoView({block: 'center', inline: 'nearest'});
        const label = (el.getAttribute('aria-label') || el.textContent || '').trim().slice(0, 24);
        const card = el.closest('.card, section');
        return {name: el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + ' ' + JSON.stringify(label),
                kind: [el.tagName, el.className, label, el.getAttribute('aria-pressed'), el.dataset.kind,
                       card ? card.className : ''].join('|')}; }"""
    state = """(el) => { const shown = el.closest('.file-button, .altro-attach, .altro-format-cluster > .attachment') || el;
        const box = shown.getBoundingClientRect();
        const ring = [el, shown].some((node) => { const style = getComputedStyle(node);
            return style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) > 0; });
        const field = el.isContentEditable || el.tagName === 'TEXTAREA'
            || (el.tagName === 'INPUT' && !['checkbox', 'radio', 'file', 'button', 'submit'].includes(el.type));
        return {box: [box.left, box.top, box.width, box.height], ring, shadow: getComputedStyle(shown).boxShadow,
                field, visible: el.matches(':focus-visible')}; }"""
    settle = """async (el) => { const frames = () => new Promise((done) =>
            requestAnimationFrame(() => requestAnimationFrame(done)));
        await frames();
        for (let turn = 0, last = null; turn < 10; turn += 1) {
            el.scrollIntoView({block: 'nearest', inline: 'nearest'});
            await frames();
            const top = el.getBoundingClientRect().top;
            if (top === last) return;
            last = top;
        } }"""
    margin = 8

    def walk(scheme, width):
        # A thread of its own needs a Playwright of its own: the shared one is bound to the
        # thread that started it.
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            engine = _launch(pw, 'Chromium non disponibile: navigazione con la tastiera non verificata.')
            page = engine.new_page(viewport={'width': width, 'height': 900}, color_scheme=scheme)
            page.goto(Path(path).resolve().as_uri())
            expect(page.locator('#save')).to_be_enabled()
            first = page.locator('.card.test').first
            first.locator('input.images').set_input_files(files)
            expect(first.locator('.image-list figure')).to_have_count(2)
            page.locator('#extra-section input.images').set_input_files(files[:1])
            expect(page.locator('#extra-section .image-list figure')).to_have_count(1)
            first.locator('[data-status="Tutto OK"]').click()
            if page.locator('#questions .choice').count():
                page.locator('#questions .choice').first.click()
            page.mouse.move(0, 0)
            page.evaluate('document.activeElement.blur(); window.scrollTo(0, 0)')
            problems, walked, shot = [], 0, set()
            for _ in range(2000):
                page.keyboard.press('Tab')
                reached = page.evaluate(reach)
                if not reached:
                    break
                walked += 1
                name = reached['name']
                focused = page.evaluate_handle('document.activeElement')
                # The page answers a scroll on the next frame (Altro's height, the keys of the
                # pill): two frames, or the two shots below catch it moving. Near the end of a short
                # page Altro gets shorter and can leave the control under its edge, so the control
                # is brought back until it holds still.
                focused.evaluate(settle)
                now = focused.evaluate(state)
                if not now['visible']:
                    problems.append(f'{name}: raggiunto col Tab ma senza :focus-visible')
                if now['ring']:
                    problems.append(f'{name}: ha un contorno')
                left, top, w, h = now['box']
                clip_left, clip_top = max(0, left - margin), max(0, top - margin)
                clip = {'x': clip_left, 'y': clip_top,
                        'width': min(width, left + w + margin) - clip_left,
                        'height': min(900, top + h + margin) - clip_top}
                if clip['width'] < 2 or clip['height'] < 2:
                    problems.append(f'{name}: raggiunto col Tab ma fuori dalla finestra')
                    continue
                measure = not now['field'] and reached['kind'] not in shot
                shot.add(reached['kind'])
                # A screenshot waits for a new frame of its own; without one, blur(), the
                # reading at rest and the focus back are one call.
                if measure:
                    row, on_focus = screen_pixels(page, clip)
                    focused.evaluate('(el) => el.blur()')
                    _, at_rest = screen_pixels(page, clip)
                rest = focused.evaluate(f'(el) => {{ el.blur(); const rest = ({state})(el); el.focus({{preventScroll: true}}); return rest; }}')
                if rest['shadow'] != now['shadow']:
                    problems.append(f"{name}: ombra aggiunta dal fuoco ({now['shadow']})")
                if not measure:
                    continue
                inside = band = 0
                for index, (a, b) in enumerate(zip(on_focus, at_rest)):
                    if max(abs(x - y) for x, y in zip(a, b)) <= 8:
                        continue
                    x, y = clip_left + index % row, clip_top + index // row
                    if left + 0.5 <= x < left + w - 0.5 and top + 0.5 <= y < top + h - 0.5:
                        inside += 1
                    elif not (left - 2 <= x < left + w + 2 and top - 2 <= y < top + h + 2):
                        band += 1
                if band:
                    problems.append(f'{name}: {band} pixel cambiati attorno al riquadro, cioè un anello')
                if inside < 8:
                    problems.append(f'{name}: col fuoco uguale a riposo ({inside} pixel diversi)')
            assert walked >= 20, f'{scheme}, {width}px: il Tab ha raggiunto solo {walked} comandi.'
            assert not problems, f'{scheme}, {width}px: ' + '; '.join(problems)

            page.close()
            engine.close()

    # The four walks share nothing and take most of the time of the page's checks: each runs in a
    # thread with its own Chromium, and the first failure is raised.
    walks = [(scheme, width) for scheme in ['light', 'dark'] for width in [1280, 390]]
    with concurrent.futures.ThreadPoolExecutor(len(walks)) as pool:
        for future in [pool.submit(walk, *pair) for pair in walks]:
            future.result()
    print('Tastiera: col Tab nessun anello e ogni comando diverso dal riposo, campi esclusi, a 1280 e 390px nei due temi.')


def check_altro_strip_and_zip(path):
    """On a desktop the strip of counts stays at the top of Altro while the attachments scroll
    under it (his request of 2026-10-24), and a ZIP is drawn as a rounded rectangle with its word
    in the middle, where an image would show its picture (same request)."""
    measure = """() => { const altro = document.querySelector('#extra-section');
        const counts = document.querySelector('#counts').getBoundingClientRect();
        const strip = document.querySelector('.dashboard').getBoundingClientRect();
        const box = altro.getBoundingClientRect();
        return { counts: counts.top - box.top, strip: strip.top - box.top, scroll: altro.scrollTop,
                 room: altro.scrollHeight - altro.clientHeight }; }"""
    with tempfile.TemporaryDirectory() as temporary:
        files = []
        for name in ['barra.png', 'clipboard.png', 'terzo.png', 'quarto.png']:
            file = Path(temporary) / name
            file.write_bytes(PIXEL_PNG)
            files.append(str(file))
        archive = Path(temporary) / 'registro.zip'
        write_export(archive, {}, {'nota.txt': b'ciao'})
        files.append(str(archive))
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: barra di Altro e anteprima ZIP non verificate.')
            for width, height in [(1280, 600), (1440, 700)]:
                page = engine.new_page(viewport={'width': width, 'height': height})
                page.goto(Path(path).resolve().as_uri())
                rest = page.evaluate(measure)
                page.locator('#extra-section input.images').set_input_files(files)
                page.wait_for_function("document.querySelectorAll('#extra-section .image-list figure').length >= 5")
                page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')
                where = f'{width}x{height}'
                first = page.evaluate(measure)
                assert first['room'] > 40, f'{where}: gli allegati non fanno scorrere Altro ({first}).'
                assert abs(first['counts'] - rest['counts']) < 0.5, f'{where}: allegando, la barra si muove ({rest}, {first}).'
                page.evaluate("document.querySelector('#extra-section').scrollTop = 1e6")
                page.wait_for_timeout(150)
                last = page.evaluate(measure)
                assert last['scroll'] > 40, f'{where}: Altro non è scorso ({last}).'
                assert abs(last['counts'] - rest['counts']) < 0.5, f'{where}: scorrendo, la barra non resta in cima ({rest}, {last}).'
                assert abs(last['strip'] - 1) < 1.5, f'{where}: la barra non è contro il bordo di Altro ({last}).'
                # At rest the counts sit where they did before the strip was sticky: the card's
                # border and padding, 25px under its top.
                assert abs(rest['counts'] - 25) < 1.5, f'{where}: a riposo la barra non è dov\'era ({rest}).'
                # What scrolls under the strip is hidden by it, never drawn over it.
                covered = page.evaluate("""() => { const strip = document.querySelector('.dashboard').getBoundingClientRect();
                    const hit = document.elementFromPoint(strip.left + strip.width / 2, strip.top + strip.height - 4);
                    return !hit || hit.closest('.dashboard') !== null; }""")
                assert covered, f'{where}: sotto la barra si vede il contenuto che scorre.'
                kind = page.locator('#extra-section .file-kind')
                assert kind.count() == 1 and kind.inner_text() == 'ZIP', f'{where}: l\'anteprima del ZIP non c\'è.'
                shown = kind.evaluate("""(node) => { const box = node.getBoundingClientRect(), style = getComputedStyle(node);
                    return { width: box.width, height: box.height, radius: style.borderTopLeftRadius,
                             ground: style.backgroundColor }; }""")
                assert shown['width'] > 60 and 80 <= shown['height'] <= 140, f'{where}: misure dell\'anteprima ZIP ({shown}).'
                assert shown['radius'] == '12px' and shown['ground'] != 'rgba(0, 0, 0, 0)', f'{where}: l\'anteprima ZIP non è un rettangolo arrotondato ({shown}).'
                # At the end of the page (his note of 2026-10-25) the footer under the grid pushes
                # the sticky Altro up with it, unless its height follows what is left of the grid:
                # the strip went above the window's edge. The page is lengthened so that it scrolls
                # as the real one does, and the strip and the whole of Altro must stay in view.
                page.evaluate("""() => { const pad = document.createElement('div'); pad.style.height = '3000px';
                    document.querySelector('.feedback-primary').appendChild(pad); }""")
                page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                page.wait_for_timeout(300)
                end = page.evaluate("""() => { const altro = document.querySelector('#extra-section').getBoundingClientRect();
                    const strip = document.querySelector('.dashboard').getBoundingClientRect();
                    return { altroTop: altro.top, altroBottom: altro.bottom, stripTop: strip.top,
                             stripBottom: strip.bottom, view: window.innerHeight,
                             page: document.documentElement.scrollHeight - window.innerHeight - window.scrollY }; }""")
                assert end['page'] < 1, f'{where}: la pagina non è arrivata in fondo ({end}).'
                assert end['altroTop'] >= -0.5 and end['altroBottom'] <= end['view'] + 0.5, f'{where}: in fondo alla pagina Altro esce dalla finestra ({end}).'
                assert end['stripTop'] >= -0.5 and end['stripBottom'] <= end['view'], f'{where}: in fondo alla pagina la barra esce dalla finestra ({end}).'
                page.close()
            engine.close()
    print('Altro: la barra resta in cima mentre gli allegati scorrono, anche in fondo alla pagina, e lo ZIP ha la sua anteprima arrotondata, verificato a due misure.')


# Each word of a block with the line it ends on: a non-breaking space joins two words into one.
LINE_ENDS = r'''() => {
    const out = [];
    for (const block of document.querySelectorAll('main p, main h3, main li, main button.choice')) {
        const words = [];
        const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const re = /[^ \t\n]+/g;
            let match;
            while ((match = re.exec(node.data))) {
                const range = document.createRange();
                range.setStart(node, match.index);
                range.setEnd(node, match.index + match[0].length);
                const rects = [...range.getClientRects()].filter(rect => rect.width > 0);
                if (rects.length) words.push({text: match[0], top: Math.round(rects[rects.length - 1].top)});
            }
        }
        const lines = [];
        for (const word of words) {
            const last = lines[lines.length - 1];
            if (last && Math.abs(last.top - word.top) < 3) last.words.push(word.text);
            else lines.push({top: word.top, words: [word.text]});
        }
        lines.slice(0, -1).forEach((line, index) => {
            const end = line.words[line.words.length - 1].split(' ').pop();
            const next = lines[index + 1].words[0];
            if (/^[\p{L}]{1,2}$/u.test(end)) out.push(block.textContent.slice(0, 50) + ' | riga ' + (index + 1) + ' finisce con "' + end + '"');
            if (/^\d+$/.test(end) && /^(pt|px|ms|s|min|h|%|KB|MB|GB|mm|cm|m|km|kg|g)\b/.test(next)) {
                out.push(block.textContent.slice(0, 50) + ' | riga ' + (index + 1) + ' finisce con "' + end + '", e la sua unità va a capo');
            }
            // A consequential sign at either end of a line (DF-12 of the Vaglio review).
            if (/[→›>]$/.test(end) || /^[→›>]/.test(next)) out.push(block.textContent.slice(0, 50) + ' | segno consequenziale a capo dopo la riga ' + (index + 1));
        });
        // A title that ends with a short word alone on its line (DF-13 of the same review).
        const tail = lines[lines.length - 1];
        if (block.matches('h3') && lines.length > 1 && tail.words.length === 1 && tail.words[0].length < 10)
            out.push(block.textContent.slice(0, 50) + ' | il titolo finisce con "' + tail.words[0] + '" da solo');
    }
    return out;
}'''


def check_line_ends(path):
    """The page's real lines, with its fonts, at a phone's width and a desktop's: no line ends with
    a word of one or two letters, nor with a number whose unit went to the next line (Legatura, the
    user's note on Aomidori's round 2.01, the same here). In Chromium, the engine of the document
    on AIV's phone. Since 2026-10-17 (Gemella) it runs here too, in the check that gates the deploy;
    `scripts/js-tests/feedback-lines.js` measures the same lines in WebKit, Safari's engine."""
    handler = functools.partial(Quiet, directory=str(Path(path).resolve().parent))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{Path(path).name}'
    problems = []
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: righe del DF non verificate.')
            for width in [360, 390, 412, 1280]:
                page = engine.new_page(viewport={'width': width, 'height': 900})
                page.goto(url)
                page.evaluate('document.fonts.ready')
                problems += [f'{width}px: {line}' for line in page.evaluate(LINE_ENDS)]
                page.close()
            engine.close()
    finally:
        server.shutdown()
    assert not problems, 'Righe che finiscono con una parola corta, un numero senza unità o un segno consequenziale:\n' + '\n'.join(problems)
    print('Righe: nessuna parola di una o due lettere, numero senza la sua unità o segno consequenziale a un capo della riga, nessun titolo con l\'ultima parola corta da sola, a 360, 390, 412 e 1280px.')


CHIP_ROOM = '''() => {
  const title = document.querySelector('.intro-title-row h1'), chip = document.querySelector('.cloud-account');
  const range = document.createRange();
  range.selectNodeContents(title);
  const text = [...range.getClientRects()].reduce((right, rect) => Math.max(right, rect.right), 0);
  const box = chip.getBoundingClientRect();
  return {text, chip: box.left, end: box.right, width: innerWidth, label: chip.querySelector('a.cloud-account-action:not([hidden])')?.innerText ?? null};
}'''


def check_account_chip(path):
    """The GitHub chip and the title share a line on a phone, signed out and signed in, without the
    chip lying over the title's end (Rocco's note on Android's DF, 2026-11-02: with Accedi con
    GitHub it covered the end of Feedback Aomidori Android). The chip exists only with the Worker's
    configuration, so the page gets it here, with the account answered signed out, then signed in;
    a page opened as a file, as in the other checks, never shows it."""
    handler = functools.partial(Quiet, directory=str(Path(path).resolve().parent))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{Path(path).name}'
    config = ('window.feedbackCloudConfig = {"endpoint":"/api/feedback","files":"/api/files/",'
              '"login":"/auth/login","logout":"/auth/logout","account":"/auth/me"};')
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: pillola di GitHub non verificata.')
            for signed_in in (False, True):
                account = {'authenticated': signed_in, 'username': 'Roccobot' if signed_in else None}
                for width in (360, 390, 412):
                    page = engine.new_page(viewport={'width': width, 'height': 800})
                    page.route('**/feedback-cloud-config.js*', lambda route: route.fulfill(
                        content_type='application/javascript', body=config))
                    page.route('**/auth/me', (lambda a: lambda route: route.fulfill(json=a))(account))
                    page.route('**/api/feedback*', lambda route: route.fulfill(json={'draft': None}, headers={'ETag': '"empty"'}))
                    page.goto(url)
                    page.wait_for_selector('.cloud-account')
                    page.evaluate('document.fonts.ready')
                    page.wait_for_timeout(300)
                    room = page.evaluate(CHIP_ROOM)
                    state = 'con accesso' if signed_in else 'senza accesso'
                    # 1.5px of slack: the text's box ends with the last letter's side bearing, which
                    # has no ink; the Mac's signed-in chip at 360px touches it by 1px, as before this
                    # check, with no ink under it. The pill of Accedi con GitHub covered 23 to 44px.
                    assert room['text'] - 1.5 <= room['chip'], (f'{width}px, {state}: la pillola copre il titolo', room)
                    assert room['end'] <= room['width'], (f'{width}px, {state}: la pillola esce dallo schermo', room)
                    # The icon's square is the Mac's on every page (Rocco's request, 2026-11-02):
                    # 1.1167 times the Mac's title size, clamp(22px, 7vw, 40px); the file's
                    # transparent margin, if any, is the CSS's --df-icon-inset (zero for Difform's
                    # icon, 100 of 1024 per side for Aomidori's).
                    side = page.evaluate("(()=>{const i=document.querySelector('.df-icon-light');const inset=parseFloat(getComputedStyle(i).getPropertyValue('--df-icon-inset'))||0;return i.getBoundingClientRect().width*(1-2*inset)})()")
                    assert abs(side - 1.1167 * min(max(22, 0.07 * width), 40)) <= 0.1, (f"{width}px: il lato dell'icona non è quello del Mac", side)
                    if not signed_in:
                        # Pillola-01: the whole label with at least 16px from the title, Accedi
                        # only where the whole one would leave less.
                        assert room['label'] in ('Accedi', 'Accedi\n con GitHub'), room
                        if room['label'] == 'Accedi':
                            page.evaluate("document.querySelector('.cloud-account').classList.remove('is-short')")
                            whole = page.evaluate(CHIP_ROOM)
                            assert whole['chip'] - whole['text'] < 16, (f'{width}px: Accedi con GitHub ci stava', whole)
                        else:
                            assert room['chip'] - room['text'] >= 16, room
                        assert page.get_attribute('a.cloud-account-action', 'aria-label') == 'Accedi con GitHub'
                    page.close()
            engine.close()
    finally:
        server.shutdown()
    print('Pillola di GitHub accanto al titolo senza coprirlo, senza e con accesso, e icona grande come quella del Mac, a 360, 390 e 412px.')


MARK_CENTRES = '''async (every) => {
  // One more group in the title with every mark the page ships, so a mark no title uses yet
  // (the phone, Rocco's iOS) is measured too, at the title's size and with the page's CSS.
  const all = document.createElement('span');
  all.className = 'df-platform';
  for (const name of every) {
    const mark = document.createElement('span');
    mark.className = `df-mark df-mark-${name}`;
    all.append(mark);
  }
  document.querySelector('h1').append(all);
  const out = [];
  for (const group of document.querySelectorAll('.df-platform')) {
    const marks = [];
    for (const mark of group.querySelectorAll('.df-mark')) {
      const name = [...mark.classList].find(c => c.startsWith('df-mark-')).slice('df-mark-'.length);
      const svg = new DOMParser().parseFromString(await (await fetch(`assets/${name}.svg`)).text(), 'image/svg+xml');
      const [, vy, , vh] = svg.documentElement.getAttribute('viewBox').split(/\\s+/).map(Number);
      // What reads as the shape: the apple's body is its first subpath, the leaf the second.
      const d = [...svg.querySelectorAll('path')].map(p => p.getAttribute('d')).join(' ');
      const shape = name === 'os-apple' ? d.split(/(?=M)/)[0] : d;
      const host = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', shape);
      host.append(path);
      document.body.append(host);
      const box = path.getBBox();
      host.remove();
      const rect = mark.getBoundingClientRect();
      const middle = (box.y + box.height / 2 - vy) / vh;
      // Rocco's optical correction (--mark-nudge, in em) is wanted, so it is taken out.
      const style = getComputedStyle(mark);
      const nudge = (parseFloat(style.getPropertyValue('--mark-nudge')) || 0) * parseFloat(style.fontSize);
      marks.push({name, centre: rect.top + middle * rect.height - nudge});
    }
    out.push(marks);
  }
  return out;
}'''


def check_platform_marks(path):
    """The platform marks next to the title share one centre line, counting what reads as each
    shape (Rocco's note, 2026-11-02: the apple and the laptop were not aligned, and for the apple
    only its body counts, not the leaf; and again on the previews of a smaller phone, which sat on
    the top edge of the row). The shapes' bounds come from the SVG files the page uses, and their
    position from the page's own CSS, at the phone's and the desktop's title size; besides the
    title's own marks, every mark in assets/ is measured in one row."""
    assets = Path(path).resolve().parent / 'assets'
    every = sorted(p.stem for pattern in ('os-*.svg', 'device-*.svg') for p in assets.glob(pattern))
    handler = functools.partial(Quiet, directory=str(Path(path).resolve().parent))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{Path(path).name}'
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: segni dei sistemi non verificati.')
            for width in (390, 1280):
                page = engine.new_page(viewport={'width': width, 'height': 800})
                page.goto(url)
                for marks in page.evaluate(MARK_CENTRES, every):
                    centres = [m['centre'] for m in marks]
                    # A quarter of a pixel: below that the masks' antialiasing decides.
                    assert max(centres) - min(centres) <= 0.25, (f'{width}px: i segni non sono allineati', marks)
                page.close()
            engine.close()
    finally:
        server.shutdown()
    print(f'Segni dei sistemi sullo stesso centro, contando la sola forma, quelli del titolo e quelli della cartella ({len(every)}), a 390 e 1280px.')


MAC_MARKS = '''async () => {
  const h1 = document.querySelector('.intro-title-row h1');
  const marks = [...h1.querySelectorAll('.df-mark-os-apple, .df-mark-device-laptop')];
  if (!marks.length) return null;
  const title = [...h1.querySelectorAll('.df-title, .df-title-short')].find(t => t.getClientRects().length);
  const style = getComputedStyle(title);
  const ctx = document.createElement('canvas').getContext('2d');
  ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const probe = document.createElement('span');
  probe.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline';
  title.append(probe);
  const base = probe.getBoundingClientRect().top;
  probe.remove();
  const out = [];
  for (const mark of marks) {
    const name = mark.classList.contains('df-mark-os-apple') ? 'os-apple' : 'device-laptop';
    const svg = new DOMParser().parseFromString(await (await fetch(`assets/${name}.svg`)).text(), 'image/svg+xml');
    const [, vy, , vh] = svg.documentElement.getAttribute('viewBox').split(/\\s+/).map(Number);
    let d = svg.querySelector('path').getAttribute('d');
    // For the apple only the body counts: the leaf is its second subpath, and sticks out above
    // the x-height as Android's antennas do.
    if (name === 'os-apple') d = d.slice(0, d.search(/[zZ]/) + 1);
    const host = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', d);
    host.append(path);
    document.body.append(host);
    const box = path.getBBox();
    host.remove();
    const rect = mark.getBoundingClientRect();
    out.push({
      name,
      inkTop: rect.top + (box.y - vy) / vh * rect.height,
      inkBottom: rect.top + (box.y + box.height - vy) / vh * rect.height,
      inkLeft: rect.left + box.x / vh * rect.width,
      box: rect.width,
    });
  }
  return {
    size: parseFloat(style.fontSize),
    xTop: base - ctx.measureText('m').actualBoundingBoxAscent,
    base,
    end: title.getBoundingClientRect().left + ctx.measureText(title.textContent).actualBoundingBoxRight,
    marks: out,
    opacity: getComputedStyle(h1.querySelector('.df-platform')).opacity,
  };
}'''


def check_mac_marks(path):
    """The apple and the laptop are small on purpose, 85% of the 0.62em box (card Mele,
    2026-11-30, Rocco's choice Mele-04), with the apple's body and the laptop's flat bottom on the title's baseline, and
    the marks at 70% opacity. Over HTTP, at the phone's and the desktop's title size, with Roboto
    loaded; a page without the marks passes."""
    handler = functools.partial(Quiet, directory=str(Path(path).resolve().parent))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{Path(path).name}'
    measured = False
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: misura dei segni di macOS non verificata.')
            for width in (390, 1280):
                page = engine.new_page(viewport={'width': width, 'height': 800})
                page.goto(url)
                page.evaluate('document.fonts.ready')
                page.wait_for_timeout(300)
                m = page.evaluate(MAC_MARKS)
                page.close()
                if m is None:
                    continue
                measured = True
                # One pixel, as for Android's head: Chromium rounds the text's ascent to whole
                # pixels and the marks are not rounded.
                for mark in m['marks']:
                    assert abs(mark['box'] - 0.527 * m['size']) <= 0.5, (f"{width}px: {mark['name']} non è all'85% della misura di prima", m)
                    assert abs(mark['inkBottom'] - m['base']) <= 1, (f"{width}px: {mark['name']} non poggia sulla linea di base", m)
                assert m['opacity'] == '0.7', (f'{width}px: i segni non sono al 70% di opacità', m)
            engine.close()
    finally:
        server.shutdown()
    if measured:
        print("Mela e portatile all'85% della misura di prima, sulla linea di base e al 70% di opacità, a 390 e 1280px.")


ANDROID_MARK = '''async () => {
  const h1 = document.querySelector('.intro-title-row h1');
  const mark = h1.querySelector('.df-mark-os-android');
  if (!mark) return null;
  const title = [...h1.querySelectorAll('.df-title, .df-title-short')].find(t => t.getClientRects().length);
  const svg = new DOMParser().parseFromString(await (await fetch('assets/os-android.svg')).text(), 'image/svg+xml');
  const [, vy, , vh] = svg.documentElement.getAttribute('viewBox').split(/\\s+/).map(Number);
  const host = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', svg.querySelector('path').getAttribute('d'));
  host.append(path);
  document.body.append(host);
  const box = path.getBBox();
  host.remove();
  const style = getComputedStyle(title);
  const ctx = document.createElement('canvas').getContext('2d');
  ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const probe = document.createElement('span');
  probe.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline';
  title.append(probe);
  const base = probe.getBoundingClientRect().top;
  probe.remove();
  const rect = mark.getBoundingClientRect();
  return {
    size: parseFloat(style.fontSize),
    inkTop: rect.top + (box.y - vy) / vh * rect.height,
    inkBottom: rect.top + (box.y + box.height - vy) / vh * rect.height,
    xTop: base - ctx.measureText('m').actualBoundingBoxAscent,
    base,
    gap: rect.left + box.x / vh * rect.width - (title.getBoundingClientRect().left + ctx.measureText(title.textContent).actualBoundingBoxRight),
    opacity: getComputedStyle(h1.querySelector('.df-platform')).opacity,
  };
}'''


def check_android_mark(path):
    """Android's head, antennas included, is as tall as an m of the title, from its x-height to its
    baseline, with 0.283em of ink from the title's last letter (Rocco's mockup, 2026-11-03, measured
    at 60px) plus 7.5px, and at 70% opacity (card Mele, 2026-11-30). Over HTTP, at the phone's and the desktop's title size, with Roboto loaded; a page
    without the mark passes."""
    handler = functools.partial(Quiet, directory=str(Path(path).resolve().parent))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{Path(path).name}'
    measured = False
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: misura della testa di Android non verificata.')
            for width in (390, 1280):
                page = engine.new_page(viewport={'width': width, 'height': 800})
                page.goto(url)
                page.evaluate('document.fonts.ready')
                page.wait_for_timeout(300)
                m = page.evaluate(ANDROID_MARK)
                page.close()
                if m is None:
                    continue
                measured = True
                # One pixel: Chromium rounds the text's ascent to whole pixels and the mark is not
                # rounded, so between the sizes of the title the head moves by up to 0.8px against
                # the letters (measured 2026-11-03 from 360 to 1280px; zero at 60px, the desktop's).
                assert abs(m['inkTop'] - m['xTop']) <= 1, (f"{width}px: la testa di Android non arriva all'altezza della m", m)
                assert abs(m['inkBottom'] - m['base']) <= 1, (f'{width}px: la testa di Android non poggia sulla linea di base', m)
                assert abs(m['gap'] - (0.283 * m['size'] + 7.5)) <= 1, (f'{width}px: la distanza fra titolo e testa di Android non è 0,283 em più 7,5 px', m)
                assert m['opacity'] == '0.7', (f'{width}px: la testa di Android non è al 70% di opacità', m)
            engine.close()
    finally:
        server.shutdown()
    if measured:
        print("Testa di Android alta quanto una m, sulla linea di base, a 0,283 em più 7,5 px dal titolo e al 70% di opacità, a 390 e 1280px.")


MAC_MARKS = '''async () => {
  const h1 = document.querySelector('.intro-title-row h1');
  const marks = [...h1.querySelectorAll('.df-mark-os-apple, .df-mark-device-laptop')];
  if (!marks.length) return null;
  const title = [...h1.querySelectorAll('.df-title, .df-title-short')].find(t => t.getClientRects().length);
  const style = getComputedStyle(title);
  const ctx = document.createElement('canvas').getContext('2d');
  ctx.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const probe = document.createElement('span');
  probe.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline';
  title.append(probe);
  const base = probe.getBoundingClientRect().top;
  probe.remove();
  const out = [];
  for (const mark of marks) {
    const name = mark.classList.contains('df-mark-os-apple') ? 'os-apple' : 'device-laptop';
    const svg = new DOMParser().parseFromString(await (await fetch(`assets/${name}.svg`)).text(), 'image/svg+xml');
    const [, vy, , vh] = svg.documentElement.getAttribute('viewBox').split(/\\s+/).map(Number);
    let d = svg.querySelector('path').getAttribute('d');
    // For the apple only the body counts: the leaf is its second subpath, and sticks out above
    // the x-height as Android's antennas do.
    if (name === 'os-apple') d = d.slice(0, d.search(/[zZ]/) + 1);
    const host = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', d);
    host.append(path);
    document.body.append(host);
    const box = path.getBBox();
    host.remove();
    const rect = mark.getBoundingClientRect();
    out.push({
      name,
      inkTop: rect.top + (box.y - vy) / vh * rect.height,
      inkBottom: rect.top + (box.y + box.height - vy) / vh * rect.height,
      inkLeft: rect.left + box.x / vh * rect.width,
      box: rect.width,
    });
  }
  return {
    size: parseFloat(style.fontSize),
    xTop: base - ctx.measureText('m').actualBoundingBoxAscent,
    base,
    end: title.getBoundingClientRect().left + ctx.measureText(title.textContent).actualBoundingBoxRight,
    marks: out,
    opacity: getComputedStyle(h1.querySelector('.df-platform')).opacity,
  };
}'''


def check_back_button(path):
    """Back closes Altro's panel and stays on the page, and leaving asks first (the user's request,
    2026-10-16: on Android the Back of the phone left the document). On a phone, with real touches,
    because the guard entries are added only during a gesture; then once with a mouse."""
    from playwright.sync_api import expect
    before = 'data:text/html,<title>prima</title>'
    url = Path(path).resolve().as_uri()
    state = "() => history.state && history.state.df"
    with shared_playwright() as pw:
        engine = launch_chromium(pw, 'Chromium non disponibile: tasto Indietro non verificato.')
        context = engine.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
        page = context.new_page()
        page.goto(before)
        page.goto(url)
        expect(page.locator('#save')).to_be_enabled()
        overlay, dialog = page.locator('#altro-overlay'), page.locator('#leave-dialog')
        page.locator('h1').tap()
        assert page.evaluate(state) == 'guard', 'Nessuna voce di guardia dopo il primo tocco.'

        def open_altro():
            hold(page, page.locator('#floating-save'))
            expect(overlay).to_be_visible()
            page.locator('#notes-mobile-editor').tap()
            page.wait_for_function(state + " === 'altro'")

        # Back with the panel open closes it, and the page stays.
        open_altro()
        page.go_back()
        expect(overlay).to_be_hidden()
        assert page.url == url and not dialog.evaluate('(d) => d.open'), 'Indietro col pannello aperto lascia la pagina.'
        # Back again asks; Resta keeps the page and puts the guard back.
        page.go_back()
        expect(dialog).to_be_visible()
        expect(page.locator('#leave-state')).to_have_text('Le risposte sono salvate.')
        dialog.get_by_role('button', name='Resta').tap()
        expect(dialog).to_be_hidden()
        page.wait_for_function(state + " === 'guard'")
        # Chiudi takes the panel's entry away too: one Back after it asks, it does not reopen.
        open_altro()
        page.locator('#altro-overlay-close').tap()
        expect(overlay).to_be_hidden()
        page.wait_for_function(state + " === 'guard'")
        page.go_back()
        expect(dialog).to_be_visible()
        expect(overlay).to_be_hidden()
        # Lascia leaves.
        dialog.get_by_role('button', name='Lascia').tap()
        page.wait_for_url(before)
        context.close()
        # On a desktop the same question, after a click.
        page = engine.new_page(viewport={'width': 1280, 'height': 900})
        page.goto(before)
        page.goto(url)
        expect(page.locator('#save')).to_be_enabled()
        page.locator('h1').click()
        page.go_back()
        expect(page.locator('#leave-dialog')).to_be_visible()
        assert page.url == url, 'Indietro su desktop lascia la pagina senza chiedere.'
        page.keyboard.press('Escape')
        expect(page.locator('#leave-dialog')).to_be_hidden()
        assert page.url == url
        engine.close()
    print('Indietro: chiude il pannello di Altro, e lasciare la pagina chiede conferma, verificato.')


def check_declared_round(path):
    """The round of the page is the one its source declares, since 6.29 (H34): a source of round
    0.01 builds a page of round 0.01 whatever versionName says, with the download of that round,
    and a source whose round is past versionName is refused."""
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as temporary:
        source, page = Path(temporary) / 'Feedback.md', Path(temporary) / 'feedback.html'
        # With one row of 'Aggiornamenti recenti' (6.29, H28 and the owner's K1): request,
        # feedback and outcome in three labelled parts, the identifier as code.
        recent = ('## Aggiornamenti recenti\n\n| Funzione | Versione | Stato | Riscontro dell\'utente | Azione successiva |\n'
                  '|---|---|---|---|---|\n| La prova di sintesi | 0.01-01 | Richiesta del 2026-10-16 | Il tuo A1. | Fatto nella 0.01. |\n\n')
        source.write_text(SYNTHETIC_BLOCKS.replace('## Prossimi passi', recent + '## Prossimi passi', 1), encoding='utf-8')
        subprocess.run([sys.executable, str(BUILD), '--profile', P['profile'], '--source', str(source),
                        '--output', str(page)], check=True, stdout=subprocess.DEVNULL)
        built = page.read_text(encoding='utf-8')
        data = json.loads(re.search(r'<script id="feedback-data" type="application/json">(.*?)</script>', built, re.S)[1])
        assert data['version'] == '0.01', data['version']
        # 6.29 (H10): of a test the embedded data keep id, version and title, and the steps stay
        # in the card.
        assert data['items'] == [{'id': '0.00-01', 'version': '0.00', 'title': 'Prova di sintesi'}], data['items']
        # 6.29 (H13): the tests have their level of heading, for screen readers only.
        assert '<h2 id="tests-title" class="sr-only">Prove del giro 0.01</h2>' in built, 'Manca il titolo delle prove.'
        assert install_html('0.01') in built, 'L\'intestazione non nomina la build del giro dichiarato.'
        # Read with plain spaces: since Legatura (2026-10-17) the short words are tied with
        # non-breaking ones, which the line check measures.
        sentence = re.sub(r'<[^>]+>', '', re.search(r'<section class="card archive">.*?</section>', built, re.S)[0]).replace(' ', ' ')
        assert ('Giro 0.01: La prova di sintesi (0.01-01). Richiesta del 2026-10-16. Riscontro: il tuo A1. '
                'Esito: fatto nella 0.01.') in sentence, sentence
        assert '<code>0.01-01</code>' in built, 'L\'identificatore non è scritto come codice.'
        # A round beyond the app's version is refused: the next major one, in the app's scheme.
        # Since AIV's 1.0.0 (`Ripartenza`) every SemVer comes after every SlimVer, so 999.00 is not
        # beyond a SemVer app, and a SlimVer round like AIV's 8.81 is not beyond it either: with
        # plain tuples it was, and the build stopped. Difform never used SlimVer (`semver_only`).
        major = int(app_version().split('.')[0]) + 1
        source.write_text(SYNTHETIC_BLOCKS.replace('Versione **0.01**', f'Versione **{major}.0.0**'), encoding='utf-8')
        refused = subprocess.run([sys.executable, str(BUILD), '--profile', P['profile'], '--source', str(source),
                                  '--output', str(page)], capture_output=True, text=True)
        assert refused.returncode != 0 and 'supera la versione' in refused.stderr, refused.stderr
        if not P.get('semver_only'):
            source.write_text(SYNTHETIC_BLOCKS.replace('Versione **0.01**', 'Versione **8.81**'), encoding='utf-8')
            slim = subprocess.run([sys.executable, str(BUILD), '--profile', P['profile'], '--source', str(source),
                                   '--output', str(page)], capture_output=True, text=True)
            assert 'supera la versione' not in slim.stderr, slim.stderr
    print('Giro della pagina: quello dichiarato nella fonte, mai oltre la versione dell\'app, verificato.')


def check_round_identifiers(path):
    """Contrassegno (2026-11-14): a card takes its identifier from the table by position, so the
    generator refuses a table with more rows than numbered blocks, and a block whose text names
    another identifier of the round (AIV's 1.1.0 round, where a block held 06 and 07 and the
    identifiers written from the seventh card on were one ahead of the cards). An identifier of an
    earlier round in the text is allowed."""
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]

    def build(text):
        with tempfile.TemporaryDirectory() as temporary:
            source, page = Path(temporary) / 'Feedback.md', Path(temporary) / 'feedback.html'
            source.write_text(text, encoding='utf-8')
            return subprocess.run([sys.executable, str(BUILD), '--source', str(source),
                                   '--output', str(page)], capture_output=True, text=True)

    row = '| 0.00-01 | Non provato | | Attendere il collaudo. |\n'
    second_row = row + '| 0.00-02 | Non provato | | Attendere il collaudo. |\n'
    second_block = '## 2. Seconda prova di sintesi\n\nScheda generata dal controllo.\n\n## Domande'
    extra_row = SYNTHETIC_BLOCKS.replace(row, second_row)
    refused = build(extra_row)
    assert refused.returncode != 0 and 'Contrassegno' in refused.stderr, refused.stderr
    two_ids = extra_row.replace('Scheda generata dal controllo.\n\n## Domande',
                                '- **0.00-01**: la prima.\n- **0.00-02**: la seconda.\n\n' + second_block, 1)
    refused = build(two_ids)
    assert refused.returncode != 0 and 'il blocco 1' in refused.stderr and '0.00-02' in refused.stderr, refused.stderr
    aligned = extra_row.replace('Scheda generata dal controllo.\n\n## Domande',
                                '- **0.00-01**: come nella prova 0.00-01 del giro, e nella 9.99-03 di prima.\n\n' + second_block, 1)
    built = build(aligned)
    assert built.returncode == 0, built.stderr
    print('Contrassegno: una voce per blocco, e nel testo di un blocco la sola sigla della sua scheda, verificato.')


def check_gone_keys(path):
    """Rocco's request of 2026-11-14: a key the app no longer has does not stay in the registry
    of the approved texts. On a copy of the real registry with a key the app has never had,
    `--check` stops and names it without writing, and a build takes it out and keeps the rest."""
    import subprocess
    import sys
    root = Path(__file__).resolve().parents[1]
    gone_key = 'chiave_tolta_dal_controllo'
    real = json.loads((root / P['approved']).read_text(encoding='utf-8'))
    # A key the app has, kept as it is.
    kept = next(iter(real))
    with tempfile.TemporaryDirectory() as temporary:
        source, page = Path(temporary) / 'Feedback.md', Path(temporary) / 'feedback.html'
        registry = Path(temporary) / 'Labels-approved.json'
        source.write_text(SYNTHETIC_BLOCKS, encoding='utf-8')
        registry.write_text(json.dumps(dict(real, **{gone_key: 'testo'}), ensure_ascii=False), encoding='utf-8')

        def build(*extra):
            return subprocess.run([sys.executable, str(BUILD), '--profile', P['profile'], '--source', str(source),
                                   '--output', str(page), '--approved', str(registry), *extra],
                                  capture_output=True, text=True)

        refused = build('--check')
        assert refused.returncode != 0 and gone_key in refused.stderr, refused.stderr
        assert gone_key in json.loads(registry.read_text(encoding='utf-8')), '--check ha scritto il registro.'
        built = build()
        assert built.returncode == 0, built.stderr
        after = json.loads(registry.read_text(encoding='utf-8'))
        assert gone_key not in after, 'La chiave che l\'app non ha è rimasta nel registro.'
        assert after.get(kept) == real[kept], 'Una chiave che l\'app ha è stata tolta o cambiata.'
        clean = build('--check')
        assert clean.returncode == 0, 'Il registro pulito non passa --check: ' + clean.stderr
    print('Registro delle etichette: una chiave che l\'app non ha più esce alla costruzione, e --check la ferma, verificato.')


def check_scroll_writes(path):
    """Scrolling writes only what changes, since 6.29 (H11): on a desktop the offset of the cards
    is fixed, so ten frames of scroll write neither the variable on the root nor the labels of
    the floating buttons."""
    folder = Path(path).resolve().parent
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: scorrimento non verificato.')
            page = engine.new_page(viewport={'width': 1400, 'height': 800})
            page.goto(f'http://127.0.0.1:{server.server_port}/{Path(path).name}')
            page.wait_for_function('typeof refreshNavigation === "function"')
            page.evaluate('refreshNavigation()')
            writes = page.evaluate('''async () => {
                let count = 0;
                const style = document.documentElement.style, setProperty = style.setProperty.bind(style);
                style.setProperty = (...args) => { count++; return setProperty(...args); };
                const buttons = [document.querySelector('#first-empty'), document.querySelector('#floating-save')];
                for (const button of buttons) {
                    const setAttribute = button.setAttribute.bind(button);
                    button.setAttribute = (...args) => { count++; return setAttribute(...args); };
                }
                for (let i = 0; i < 10; i++) {
                    window.scrollBy(0, 40);
                    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                }
                return count;
            }''')
            assert writes == 0, f'Scorrendo la pagina ha riscritto {writes} valori uguali.'
            # 6.29 (H15): typing in a comment leaves the counters as they are, since no number
            # changes; until 6.28 every key rebuilt them.
            page.evaluate('window.ratioBefore = document.querySelector("#count-answered")')
            editor = page.locator('.test .rich-editor').first
            editor.click()
            page.keyboard.type('prova')
            assert page.evaluate('window.ratioBefore === document.querySelector("#count-answered")'), \
                'Scrivendo un commento i contatori sono stati ricostruiti.'
            engine.close()
    finally:
        server.shutdown()
        server.server_close()
    print('Scorrimento e scrittura: nessun valore uguale riscritto, contatori fermi, verificato.')


def check_emoji_pieces(path):
    """The emoji font comes in pieces by Unicode range, and the browser downloads each piece whose
    range holds a character of the page. Since 6.29 (H22) the keys over Altro show no U+FE0F, which
    falls in eight pieces: until 6.28 the warning key alone made every opening download 1.3 MB.
    The pieces downloaded at opening are exactly those the page's characters ask for."""
    folder = Path(path).resolve().parent
    ranges = {}
    for block in re.findall(r'@font-face\s*{[^}]*"Noto Color Emoji"[^}]*}', (folder / 'feedback.css').read_text(encoding='utf-8')):
        piece = re.search(r'noto-emoji/([^")]+)', block).group(1)
        spans = []
        for part in re.search(r'unicode-range:\s*([^;]+);', block).group(1).split(','):
            low, _, high = part.strip()[2:].partition('-')
            spans.append((int(low, 16), int(high or low, 16)))
        ranges[piece] = spans
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with shared_playwright() as pw:
            engine = launch_chromium(pw, 'Chromium non disponibile: carattere delle emoji non verificato.')
            page = engine.new_page(viewport={'width': 1400, 'height': 800})
            pieces = set()
            page.on('requestfinished', lambda request: pieces.add(request.url.rsplit('/', 1)[-1]) if '/noto-emoji/' in request.url else None)
            page.goto(f'http://127.0.0.1:{server.server_port}/{Path(path).name}')
            page.wait_for_load_state('networkidle')
            row = page.locator('#extra-section > .symbol-keys').text_content()
            assert '️' not in row, 'Un tasto sopra Altro mostra U+FE0F.'
            # The drawn text whose font stack holds the emoji font: textContent would add the
            # page's data, which is never drawn, and a sign inside code is drawn with the
            # monospace stack, which never asks for a piece (2026-11-22, card Puntini: a sign
            # written only in code made the check expect pieces the browser rightly skipped).
            shown = {ord(character) for character in page.evaluate('''() => {
                const parts = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                    const element = node.parentElement;
                    if (element && element.checkVisibility()
                            && getComputedStyle(element).fontFamily.includes('Noto Color Emoji')) {
                        parts.push(node.data);
                    }
                }
                return parts.join('');
            }''')}
            def asked(codes):
                return {piece for piece, spans in ranges.items()
                        if any(low <= code <= high for code in codes for low, high in spans)}
            # ⚠️ U+FE0F written in the round's own text (a `⚠️` in a test of Aomidori's 2.10)
            # makes the browser fetch some of the eight pieces it falls in, not all of them
            # (2026-10-17, Gemella): the pieces fetched lie between those of the other characters
            # and those of every character. Without U+FE0F the two bounds are the same.
            needed, allowed = asked(shown - {0xFE0F}), asked(shown)
            assert needed <= pieces <= allowed, f'Pezzi scaricati {sorted(pieces)}, attesi da {sorted(needed)} a {sorted(allowed)}.'
            engine.close()
    finally:
        server.shutdown()
        server.server_close()
    print(f'Emoji: pezzi del carattere scaricati all\'apertura {len(pieces)}, quelli che il testo chiede, verificato.')


def check_path_copy(path):
    """A path on the user's computer in a test comes with a Copy button (his request of 2026-10-27: a
    link to a local file does not open from a web page). The generator adds it after a code that
    starts like a path, a tap puts the path in the clipboard, spaces included, and the toast says
    so; a code that is no path gets no button. Built from a synthetic source with the real
    generator and template."""
    from playwright.sync_api import expect
    import subprocess
    import sys
    folder = Path(path).resolve().parent
    root = Path(__file__).resolve().parents[1]
    local = '~/Library/Application Support/Prova/Alice.epub'
    # A long path with no spaces, wider than a 320px phone in the code's font: it must wrap at its
    # slashes and leave the page as wide as the screen (Difform's 1.3.0 round, 2026-11-30: such a
    # path made the page 408px wide, and the floating keys could not be tapped).
    long_path = '~/Developer/_TestFiles/Progetto/Cartella-di-prova/Alice-in-Wonderland.epub'
    errors = []
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for entry in folder.iterdir():
            if entry.name != Path(path).name:
                (stage / entry.name).symlink_to(entry)
        source = stage / 'Feedback.md'
        source.write_text(SYNTHETIC_BLOCKS.replace('Scheda generata dal controllo.', f'Apri `{local}` e poi `Sample.md`, o `{long_path}`.', 1), encoding='utf-8')
        page_copy = stage / Path(path).name
        subprocess.run([sys.executable, str(BUILD),
                        '--source', str(source), '--output', str(page_copy)], check=True, stdout=subprocess.DEVNULL)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(stage)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/{page_copy.name}'
        try:
            with shared_playwright() as pw:
                engine = launch_chromium(pw, 'Chromium non disponibile: tasto Copia dei percorsi non verificato.')
                page = engine.new_context(permissions=['clipboard-read', 'clipboard-write']).new_page()
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(url)
                expect(page.locator('#save')).to_be_enabled()
                assert page.locator('.card.test p code').count() == 3, 'La scheda di sintesi deve avere tre codici.'
                expect(page.locator('.card.test p button.path-copy')).to_have_count(2)
                button = page.locator('.card.test p button.path-copy').first
                expect(button).to_have_text('Copia')
                assert button.evaluate('(b) => b.previousElementSibling.tagName') == 'CODE', 'Il tasto va subito dopo il percorso.'
                button.click()
                expect(page.locator('.toast')).to_contain_text('Percorso copiato')
                expect(page.locator('#action-message')).to_contain_text('Percorso copiato')
                copied = page.evaluate('navigator.clipboard.readText()')
                assert copied == local, copied
                long_code = page.locator('.card.test p code').nth(2)
                assert long_code.text_content() == long_path, long_code.text_content()
                page.set_viewport_size({'width': 320, 'height': 800})
                wide = page.evaluate('document.documentElement.scrollWidth')
                assert wide <= 320, f'Un percorso lungo allarga la pagina a {wide}px su un telefono da 320.'
                page.locator('.card.test p button.path-copy').nth(1).click()
                assert page.evaluate('navigator.clipboard.readText()') == long_path, 'Copia del percorso lungo.'
                engine.close()
        finally:
            server.shutdown()
            server.server_close()
    assert not errors, 'Errori nella pagina: ' + str(errors)
    print('Percorsi: il tasto Copia segue un percorso del computer, copia il percorso intero e non compare dopo un codice qualunque; un percorso lungo va a capo alle barre e non allarga la pagina a 320px.')


def check_questions_and_labels(path):
    """The blocks after the tests (the user's rule of 2026-10-08), on a page built from a
    synthetic source with the real generator and template: the questions come after the tests and
    before the labels, carry no number, take one option at a time (a second tap clears it,
    Rimando is one more option), and their choice and comment survive a reload and reach the
    summary; a label revision is saved and reaches the summary too."""
    from playwright.sync_api import expect
    import subprocess
    import sys
    folder = Path(path).resolve().parent
    root = Path(__file__).resolve().parents[1]
    errors = []
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for entry in folder.iterdir():
            if entry.name != Path(path).name:
                (stage / entry.name).symlink_to(entry)
        source = stage / 'Feedback.md'
        source.write_text(SYNTHETIC_BLOCKS, encoding='utf-8')
        page_copy = stage / Path(path).name
        subprocess.run([sys.executable, str(BUILD),
                        '--source', str(source), '--output', str(page_copy)], check=True, stdout=subprocess.DEVNULL)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(stage)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/{page_copy.name}'
        try:
            with shared_playwright() as pw:
                engine = launch_chromium(pw, 'Chromium non disponibile: blocchi dopo le prove non verificati.')
                page = engine.new_context(permissions=['clipboard-read', 'clipboard-write']).new_page()
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(url)
                expect(page.locator('#save')).to_be_enabled()
                # The copy mark (his request of 2026-10-09): one per card, test, question or
                # label, in the top right corner, and a tap copies the card's reference.
                cards = page.locator('.card.test, .card.question, .label-card')
                expect(cards).to_have_count(3)
                for index in range(3):
                    card = cards.nth(index)
                    mark = card.locator(':scope > .card-ref')
                    expect(mark).to_have_count(1)
                    card_box, mark_box = card.bounding_box(), mark.bounding_box()
                    assert card_box['x'] + card_box['width'] - (mark_box['x'] + mark_box['width']) < 48, (index, card_box, mark_box)
                    assert mark_box['y'] - card_box['y'] < 16, (index, card_box, mark_box)
                    mark.click()
                    # The rich copy is written asynchronously: the toast says when it is done.
                    expect(page.locator('.toast')).to_contain_text(card.get_attribute('data-id').lower())
                    copied = page.evaluate('navigator.clipboard.readText()')
                    assert copied == '`' + card.get_attribute('data-id').lower() + '`', (copied, card.get_attribute('data-id'))
                # Pasted in a comment, a reference between backticks is inline code (2026-10-09),
                # and a text with backticks inside it stays plain.
                field = page.locator('.test .rich-editor').first
                for pasted, code in [('`4.91-01`', '4.91-01'), ('vedi `a` e `b`', None)]:
                    field.evaluate('''(box, text) => { box.focus(); const data = new DataTransfer();
                        data.setData('text/plain', text);
                        box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data})); }''', pasted)
                    found = field.evaluate("(box) => [...box.querySelectorAll('code')].map((c) => c.textContent)")
                    assert found == ([code] if code else []), (pasted, found)
                    field.evaluate("(box) => { box.textContent = ''; box.dispatchEvent(new Event('input', {bubbles: true})); }")
                # A code pasted with the caret inside a code joins it, with no code in the code:
                # that one took the 92% twice and showed smaller (his note of 2026-10-15).
                field.evaluate('''(box) => { box.focus(); const code = document.createElement('code');
                    code.textContent = 'dentro'; box.replaceChildren(code);
                    const caret = document.createRange(); caret.setStart(code.firstChild, 3); caret.collapse(true);
                    getSelection().removeAllRanges(); getSelection().addRange(caret);
                    const data = new DataTransfer(); data.setData('text/plain', '`4.91-01`');
                    box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data})); }''')
                nested = field.evaluate("(box) => ({inner: box.querySelectorAll('code code').length, codes: [...box.querySelectorAll('code')].map((c) => c.textContent)})")
                assert nested == {'inner': 0, 'codes': ['den4.91-01tro']}, nested
                field.evaluate("(box) => { box.textContent = ''; box.dispatchEvent(new Event('input', {bubbles: true})); }")
                order = page.evaluate("""() => [...document.querySelectorAll('.test, #questions, #labels')]
                    .map((node) => node.classList.contains('test') ? 'prova' : node.id)""")
                assert order == ['prova', 'questions', 'labels'], 'Ordine dei blocchi: ' + str(order)
                question = page.locator('#questions .question')
                expect(question).to_have_count(1)
                assert question.locator('.check-position').count() == 0, 'Una domanda non è numerata.'
                expect(page.locator('.test .check-position')).to_have_text('Verifica 1/1')
                expect(question.locator('.choice[data-choice="A1"] .advised')).to_have_count(1)
                expect(question.locator('.advised')).to_have_count(1)
                first, second = question.locator('.choice[data-choice="A1"]'), question.locator('.choice[data-choice="A2"]')
                later = question.locator('.choice[data-choice="rimando"]')
                first.click()
                expect(first).to_have_attribute('aria-pressed', 'true')
                expect(question).to_have_class(re.compile(r'\bhas-response\b'))
                second.click()
                expect(second).to_have_attribute('aria-pressed', 'true')
                expect(first).to_have_attribute('aria-pressed', 'false')
                second.click()
                expect(second).to_have_attribute('aria-pressed', 'false')
                expect(question).not_to_have_class(re.compile(r'\bhas-response\b'))
                later.click()
                expect(later).to_have_attribute('aria-pressed', 'true')
                question.locator('.rich-editor').fill('Commento di sintesi')
                page.locator('#labels .label-card .rich-editor').fill('Testo riveduto')
                page.locator('#save').click()
                expect(page.locator('#saved')).to_contain_text('Salvato in questo browser')
                summary = page.evaluate('summary()')
                assert 'd-sintesi - Domanda di sintesi: rimando' in summary, summary
                assert 'Commento di sintesi' in summary, summary
                assert 'e-sintesi: Testo riveduto' in summary, summary
                assert summary.index('Domande') < summary.index('Etichette testuali'), summary
                page.reload()
                expect(page.locator('#save')).to_be_enabled()
                expect(later).to_have_attribute('aria-pressed', 'true')
                kept = page.evaluate('draft.decisions')
                assert kept == {'d-sintesi': {'choice': 'rimando', 'comment': 'Commento di sintesi'}}, str(kept)
                expect(question.locator('.rich-editor')).to_have_text('Commento di sintesi')
                for width in [320, 390, 800, 1280]:
                    page.set_viewport_size({'width': width, 'height': 900})
                    # One frame first: since AIV's Frontespizio (2026-11-02) the title picks the short
                    # name or the whole one on the window's resize event, which the browser delivers
                    # before the next frame; measured in the same instant, the old title was there.
                    assert page.evaluate('new Promise(done => requestAnimationFrame(() => done(document.documentElement.scrollWidth <= innerWidth)))'), f'Scorrimento orizzontale a {width}px.'
                engine.close()
        finally:
            server.shutdown()
            server.server_close()
    assert not errors, 'Errori nella pagina di sintesi: ' + str(errors)
    print('Domande ed etichette: ordine, opzioni, Rimando, commento, ricarica, riepilogo e copia dei riferimenti verificati.')


# A page of labels in the two forms the sources write them in: short texts with a note on each line,
# and a long text with the text of before and the English one under a line `---`.
SYNTHETIC_LABELS = SYNTHETIC_BLOCKS.replace("""### e-sintesi · Etichetta di sintesi
Testo proposto
""", """### e-righe · Testi brevi
Cambia tema   (nuovo · en: Change Theme)
Tema scuro   (prima: Modalità scura · en: Dark Mode)

### e-lungo · Testo lungo
Se i nomi sono a_1.jpg, a_2.jpg e a_3.jpg, Nami passa al primo libero.
Esempio: .*modified\\.[^.]+$ trova i file 'modified'.

---
Prima: I nomi sono a_1.jpg, a_2.jpg.

Seconda parte.
Inglese: The names are a_1.jpg, a_2.jpg.

### e-semplice · Testo semplice
Ignora .nomedia

### e-uno · Un testo solo
Tema scuro   (nuovo · en: Dark Mode)
""")
assert 'e-lungo' in SYNTHETIC_LABELS


@contextlib.contextmanager
def staged(path, source_text, missing):
    """A page built from a synthetic source with the real generator and template, next to the real
    files of the document, and the shared Chromium: (address, browser)."""
    import subprocess
    folder = Path(path).resolve().parent
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for entry in folder.iterdir():
            if entry.name != Path(path).name:
                (stage / entry.name).symlink_to(entry)
        source, page_copy = stage / 'Feedback.md', stage / Path(path).name
        source.write_text(source_text, encoding='utf-8')
        subprocess.run([sys.executable, str(BUILD),
                        '--source', str(source), '--output', str(page_copy)], check=True, stdout=subprocess.DEVNULL)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(stage)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with shared_playwright() as pw:
                engine = launch_chromium(pw, missing)
                yield f'http://127.0.0.1:{server.server_port}/{page_copy.name}', engine
                engine.close()
        finally:
            server.shutdown()
            server.server_close()


def staged_page(engine, url, errors, **options):
    """A page of a staged document, ready to be used. A phone has a touch screen."""
    from playwright.sync_api import expect
    options.setdefault('viewport', {'width': 1280, 'height': 900})
    if options['viewport']['width'] <= 720:
        options.update(is_mobile=True, has_touch=True)
    page = engine.new_context(locale='it-IT', permissions=['clipboard-read', 'clipboard-write'], **options).new_page()
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.locator('#save')).to_be_enabled()
    return page


def check_labels(path):
    """A label's field holds the text to approve and nothing else, letter by letter: `_` and `*` are
    signs of the app's text, not styles, and the text of before and the English one are under the
    field, read only and closed. A proposal touched and put back is not a revision; an emptied field
    says that the text goes, on the page and in the summary. A draft an older page saved, with the
    notes in the revision and the lines rewritten as Markdown, keeps what was written by hand and
    shows no edit where nobody made one."""
    from playwright.sync_api import expect
    errors = []
    lungo = "Se i nomi sono a_1.jpg, a_2.jpg e a_3.jpg, Nami passa al primo libero.\nEsempio: .*modified\\.[^.]+$ trova i file 'modified'."
    with staged(path, SYNTHETIC_LABELS, 'Chromium non disponibile: etichette non verificate.') as (url, engine):
        page = staged_page(engine, url, errors)
        card = lambda name: page.locator(f'.label-card[data-id="{name}"]')
        text = lambda name: card(name).locator('.rich-editor').evaluate('(box) => box.innerText')
        dirty = lambda: page.evaluate('spec.labels.filter(labelDirty).map((item) => item.id)')
        saved_as = lambda name: page.evaluate('(id) => draft.labels[id]?.revision ?? ""', name)
        assert text('e-righe') == 'Cambia tema\nTema scuro', text('e-righe')
        assert text('e-lungo') == lungo, text('e-lungo')
        assert card('e-lungo').locator('.rich-editor :is(em, strong, code)').count() == 0
        expect(page.locator('.label-card .format-toolbar')).to_have_count(0)
        assert dirty() == [], dirty()
        # The notes: closed, and whole once opened.
        expect(page.locator('.label-notes')).to_have_count(3)
        for name, words in [('e-righe', ['Cambia tema', 'Prima', '(testo nuovo)', 'Inglese', 'Change Theme', 'Tema scuro', 'Prima', 'Modalità scura', 'Inglese', 'Dark Mode']),
                            ('e-lungo', ['Prima', 'I nomi sono a_1.jpg, a_2.jpg.\n\nSeconda parte.', 'Inglese', 'The names are a_1.jpg, a_2.jpg.']),
                            ('e-uno', ['Inglese', 'Dark Mode'])]:
            notes = card(name).locator('.label-notes')
            assert not notes.evaluate('(box) => box.open'), name
            notes.locator('summary').click()
            assert notes.locator('.label-note-text, dt, dd').all_text_contents() == words, notes.locator('.label-note-text, dt, dd').all_text_contents()
            expect(notes.locator('dd').last).to_be_visible()
            assert notes.locator('textarea, input, [contenteditable]').count() == 0
        # Touched and put back, by keys: no revision.
        for name in ['e-righe', 'e-lungo']:
            card(name).locator('.rich-editor').click()
            page.keyboard.press('ControlOrMeta+End')
            page.keyboard.type('x')
            assert dirty() == [name], dirty()
            page.keyboard.press('Backspace')
            assert dirty() == [] and saved_as(name) == '', (dirty(), saved_as(name))
        # An edit is saved as it reads, with the signs around it; the keys of the styles do nothing,
        # and what is pasted goes in as text.
        field = card('e-lungo').locator('.rich-editor')
        select(field, 0, 2)
        page.keyboard.type('Quando')
        page.keyboard.press('ControlOrMeta+a')
        page.keyboard.press('ControlOrMeta+b')
        page.keyboard.press('ControlOrMeta+m')
        assert saved_as('e-lungo') == 'Quando' + lungo[2:], saved_as('e-lungo')
        page.keyboard.press('ArrowLeft')
        field.evaluate("""(box) => { const data = new DataTransfer(); data.setData('text/plain', '`c_3_d`');
            box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data})); }""")
        assert saved_as('e-lungo').startswith('`c_3_d`Quando'), saved_as('e-lungo')
        # Copied into a comment it stays the text it is, not styles made of its signs.
        page.keyboard.press('ControlOrMeta+a')
        page.keyboard.press('ControlOrMeta+c')
        comment = page.locator('.test .rich-editor').first
        comment.click()
        page.keyboard.press('ControlOrMeta+v')
        assert 'a_1.jpg, a_2.jpg' in comment.inner_text() and comment.locator('em, strong, code').count() == 0, comment.inner_html()
        # Its own way back, with a question.
        asked = []
        page.once('dialog', lambda dialog: (asked.append(dialog.message), dialog.accept()))
        card('e-lungo').locator('.label-reset').click()
        assert asked == ['Vuoi tornare alla proposta originale?'] and dirty() == [], (asked, dirty())
        assert text('e-lungo') == lungo
        # Emptied: the text goes.
        empty = card('e-semplice').locator('.rich-editor')
        empty.click()
        page.keyboard.press('ControlOrMeta+a')
        page.keyboard.press('Backspace')
        shown = lambda: empty.evaluate("(box) => getComputedStyle(box, '::before').content")
        assert shown() == '"Testo da togliere"', shown()
        expect(card('e-semplice').locator('.label-modified')).to_be_visible()
        assert saved_as('e-semplice') == '\x01'
        # A space left in the field is not a text.
        page.keyboard.type(' ')
        assert saved_as('e-semplice') == '\x01', repr(saved_as('e-semplice'))
        page.keyboard.press('Backspace')
        summary = page.evaluate('summary()')
        assert 'e-semplice: (testo da togliere)\nProposta era: Ignora .nomedia' in summary, summary
        assert 'e-righe: (approvata)' in summary, summary
        page.locator('#save').click()
        expect(page.locator('#saved')).to_contain_text('Salvato in questo browser')
        page.reload()
        expect(page.locator('#save')).to_be_enabled()
        assert dirty() == ['e-semplice'] and shown() == '"Testo da togliere"'
        # The draft of an older page: every string below is what that page saved.
        old = {
            'e-righe': 'Cambia aspetto   (nuovo · en: Change Theme)\nTema scuro   (prima: Modalità scura · en: Dark Mode)',
            'e-lungo': "Se i nomi sono a*1.jpg, a*2.jpg e a*3.jpg, Nami passa al primo libero.\nEsempio: .\\*modified\\\\.\\[^.\\]+$ trova i file 'modified'.\n\n---\n"
                       "Prima: I nomi sono a*1.jpg, a*2.jpg.\n\nSeconda parte.\nInglese: The names are a*1.jpg, a\\_2.jpg.",
        }
        rewritten = page.evaluate("feedbackFormatting.asMarkdown(spec.labels.find((item) => item.id === 'e-lungo').proposal)")
        assert rewritten == old['e-lungo'], 'La pagina di prima riscriveva la proposta così: ' + rewritten
        put = """(labels) => { draft.labels = Object.fromEntries(Object.entries(labels).map(([id, revision]) => [id, {revision}]));
            hydrate(); return JSON.stringify(Object.fromEntries(Object.keys(labels).map((id) => [id, draft.labels[id].revision]))); }"""
        assert json.loads(page.evaluate(put, old)) == old, 'Aprire una bozza la riscrive.'
        assert dirty() == ['e-righe'], dirty()
        assert text('e-righe') == 'Cambia aspetto\nTema scuro' and text('e-lungo') == lungo, (text('e-righe'), text('e-lungo'))
        # A line edited by hand and a note with an edit in it stay as they were saved.
        by_hand = {'e-lungo': old['e-lungo'].replace('Se i nomi', 'Se i titoli'),
                   'e-righe': old['e-righe'].replace('en: Dark Mode', 'en: Dark theme')}
        page.evaluate(put, by_hand)
        assert dirty() == ['e-righe', 'e-lungo'], dirty()
        assert text('e-lungo') == "Se i titoli sono a*1.jpg, a*2.jpg e a*3.jpg, Nami passa al primo libero.\n" + lungo.split('\n')[1], text('e-lungo')
        assert text('e-righe') == 'Cambia aspetto\nTema scuro   (prima: Modalità scura · en: Dark theme)', text('e-righe')
    assert not errors, 'Errori nella pagina delle etichette: ' + str(errors)
    print('Etichette: solo il testo da approvare nel campo, lettera per lettera, note richiudibili, testo da togliere e bozze di prima verificati.')


def check_keys_and_questions(path):
    """The keys of the pill reach the questions, which wait for a choice, and not the labels: next
    and previous stop on them, and a question without an answer is the first card not filled in once
    the tests are. Then the card's title in the name of its field and of its choices."""
    from playwright.sync_api import expect
    errors = []
    with staged(path, SYNTHETIC_BLOCKS, 'Chromium non disponibile: domande nella navigazione non verificate.') as (url, engine):
        for width in [390, 1280]:
            page = staged_page(engine, url, errors, viewport={'width': width, 'height': 700})
            press = lambda name: (page.locator(name).tap() if width == 390 else page.locator(name).click())
            question = page.locator('.question')
            press('#next-card')
            aligned(page, page.locator('.test').first)
            press('#next-card')
            aligned(page, question)
            if width == 390:
                press('#next-card')
                torna(page, page.evaluate('scrollY'))
            else:
                # From the labels, back to the question.
                torna(page, page.evaluate("document.querySelector('.label-card').getBoundingClientRect().top + scrollY"))
            press('#previous-card')
            aligned(page, question)
            page.locator('.test [data-status="Tutto OK"]').click()
            torna(page, 0)
            press('#first-empty')
            aligned(page, question)
            question.locator('.choice').first.click()
            torna(page, 0)
            if width == 390:
                expect(page.locator('#first-empty')).to_have_attribute('title', 'Tieni premuto per Altro')
            else:
                expect(page.locator('#first-empty')).to_be_hidden()
            for block, title, choices in [('.test', 'Prova di sintesi', 'Esito della prova'), ('.question', 'Domanda di sintesi', 'Risposta')]:
                expect(page.locator(block).get_by_role('textbox', name='Commento ' + title, exact=True)).to_have_count(1)
                expect(page.locator(block).get_by_role('group', name=choices + ' ' + title, exact=True)).to_have_count(1)
            expect(page.get_by_role('img', name='Riscontri: 1 su 1')).to_have_count(1)
            expect(page.get_by_role('img', name='Tutto OK: 1')).to_have_count(1)
    assert not errors, 'Errori nella pagina delle domande: ' + str(errors)
    print('Navigazione: la pillola passa dalle domande e non dalle etichette, e ogni campo si chiama col titolo della sua scheda, verificato.')


def check_pill_contrast(path):
    """The glyphs of the floating pill at 3:1 or more over what the screen shows under them, in the
    two themes and at two widths, and in the dark one under the mouse too. Measured on the pixels: the fill
    lets the page through, so no computed colour says it."""
    from collections import Counter
    from playwright.sync_api import expect
    lowest = {}
    with shared_playwright() as pw:
        engine = launch_chromium(pw, 'Chromium non disponibile: contrasto della pillola non verificato.')
        for theme in ['light', 'dark']:
            for width, height in [(390, 844), (1440, 900)]:
                page = engine.new_page(viewport={'width': width, 'height': height}, color_scheme=theme, device_scale_factor=2)
                page.goto(Path(path).resolve().as_uri())
                expect(page.locator('#save')).to_be_enabled()
                button = page.locator('#floating-save')
                for state in ['a riposo', 'sotto il mouse'][:1 if theme == 'light' else 2]:
                    if state != 'a riposo':
                        button.hover()
                    box = button.bounding_box()
                    _, pixels = screen_pixels(page, {'x': box['x'] + 12, 'y': box['y'] + 12, 'width': 24, 'height': 24})
                    ground = Counter(pixels).most_common(1)[0][0]
                    ratio = max(contrast(ground, pixel) for pixel in set(pixels))
                    assert ratio >= 3, f'{theme}, {width} px, {state}: icone della pillola a {ratio:.2f}:1 su {ground}.'
                    lowest[theme] = min(ratio, lowest.get(theme, 99))
                page.close()
        engine.close()
    print('Pillola: icone ad almeno 3:1 sui pixel nei due temi (minimo %s).' % ', '.join(f"{ratio:.2f}:1 nel tema {'chiaro' if theme == 'light' else 'scuro'}" for theme, ratio in lowest.items()))


def touch_hold(page, locator, wait=700):
    """A real long press on a touch screen, through the browser's own input."""
    box = locator.bounding_box()
    point = {'x': box['x'] + box['width'] / 2, 'y': box['y'] + box['height'] / 2}
    session = page.context.new_cdp_session(page)
    session.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [point]})
    page.wait_for_timeout(wait)
    session.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    session.detach()


def check_notices(path):
    """What the page answers to a gesture is where the eye is. On a phone with Altro's panel open,
    which covers the strip, the outcome of its commands comes up in the notice over the panel, and
    the page under it is out of reach of the Tab key. A file refused is named, and does not stop
    the others; one brought where no file can go is told so; one deleted can be put back. Invia's
    reminder takes two lines on every phone. A long press on an icon key says its name and does
    nothing else."""
    from playwright.sync_api import expect
    errors = []
    pixel = dict(name='foto.png', mimeType='image/png', buffer=PIXEL_PNG)
    word = dict(name='relazione.docx', mimeType='application/vnd.openxmlformats-officedocument.wordprocessingml.document', buffer=b'PK')
    paste = """(box, text) => { box.focus(); const data = new DataTransfer();
        data.items.add(new File([new Uint8Array([1])], 'x.png', {type: 'image/png'})); if (text) data.setData('text/plain', text);
        box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data})); }"""
    drop = """(box) => { const data = new DataTransfer(); data.items.add(new File(['ciao'], 'nota.txt', {type: 'text/plain'}));
        box.dispatchEvent(new DragEvent('drop', {bubbles: true, cancelable: true, dataTransfer: data})); }"""
    nowhere = 'Qui non si possono allegare file: usa Altro.'
    two_tests = SYNTHETIC_BLOCKS.replace('| 0.00-01 | Non provato | | Attendere il collaudo. |', '| 0.00-01 | Non provato | | Attendere il collaudo. |\n| 0.00-02 | Non provato | | Attendere il collaudo. |') \
        .replace('## Domande', '## 2. Seconda prova\n\nScheda generata dal controllo.\n\n## Domande')
    with staged(path, two_tests, 'Chromium non disponibile: avvisi non verificati.') as (url, engine):
        page = staged_page(engine, url, errors, viewport={'width': 390, 'height': 844})
        notice, line = page.locator('.toast.is-visible'), page.locator('#action-message')
        # The reminder of Invia, on two lines at each width.
        page.locator('.test [data-status="Tutto OK"]').first.tap()
        for width in [320, 360, 390, 412]:
            page.set_viewport_size({'width': width, 'height': 844})
            page.evaluate("document.querySelector('#send').click()")
            expect(notice).to_have_text('Hai dato riscontro a 1 punto su 2.\nCompleta la verifica prima di inviare.')
            box, height = notice.bounding_box(), notice.evaluate("(el) => el.clientHeight / parseFloat(getComputedStyle(el).lineHeight)")
            assert height < 3.5 and box['x'] >= 0 and box['x'] + box['width'] <= width, (width, box, height)
        page.set_viewport_size({'width': 390, 'height': 844})
        # Files brought where none can go: a question, a label.
        for selector in ['.question .rich-editor', '.label-card .rich-editor']:
            for script in [paste, drop]:
                page.evaluate("report('')")
                page.locator(selector).evaluate(script)
                expect(notice).to_have_text(nowhere)
                expect(line).to_have_text(nowhere)
        page.evaluate("report('')")
        page.locator('.question .rich-editor').evaluate(paste, 'testo copiato')
        expect(page.locator('.question .rich-editor')).to_have_text('testo copiato')
        expect(line).to_have_text('')
        # A file copied in the Finder comes with its name as text, and is not a picture: a question
        # says so, a comment attaches it. A text copied with a file is a text.
        paste_file = """(box, text) => { box.focus(); const data = new DataTransfer();
            data.items.add(new File(['%PDF-1'], 'guida.pdf', {type: 'application/pdf'})); if (text) data.setData('text/plain', text);
            box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data})); }"""
        for text in ['', 'guida.pdf']:
            page.evaluate("report('')")
            page.locator('.question .rich-editor').evaluate(paste_file, text)
            expect(line).to_have_text(nowhere)
        page.evaluate("report('')")
        second = page.locator('.test').nth(1)
        second.locator('.rich-editor').evaluate(paste_file, 'guida.pdf')
        expect(second.locator('figcaption')).to_have_text('guida.pdf')
        expect(second.locator('.rich-editor')).to_have_text('')
        second.locator('.rich-editor').evaluate(paste_file, 'un testo')
        expect(second.locator('.rich-editor')).to_have_text('un testo')
        expect(second.locator('figure')).to_have_count(1)
        second.get_by_role('button', name='Elimina').tap()
        second.locator('.rich-editor').fill('')
        # Two files that can join and one that cannot.
        card = page.locator('.test').first
        card.locator('input.images').set_input_files([pixel, word, dict(pixel, name='vista.png')])
        expect(line).to_contain_text('2 file allegati. Il file relazione.docx ha un formato non ammesso. Usa immagini')
        expect(card.locator('figure')).to_have_count(2)
        big = [dict(name=f'video-{n}.mp4', mimeType='video/mp4', buffer=b'\0\0\0\x18ftypmp42' + b'\0' * (7 * 1024 * 1024)) for n in range(3)]
        card.locator('input.images').set_input_files(big)
        expect(line).to_have_text('2 file allegati. Il file video-2.mp4 non è stato allegato: restano 5,9 MB dei 20 MB complessivi.')
        # Many files refused for the same reason: three names and how many others, for ten seconds
        # at most.
        card.locator('input.images').set_input_files([dict(word, name=f'foto-{n}.heic', mimeType='image/heic') for n in range(12)] + big[:2])
        expect(line).to_have_text('Formato non ammesso: foto-0.heic, foto-1.heic, foto-2.heic e altri 9. Usa immagini (PNG, JPG, WebP, GIF, SVG), PDF, ZIP, EPUB, CBZ, CBR, RAR, MD, JSON, MP4 o TXT. '
                                  'Spazio insufficiente: video-0.mp4 e video-1.mp4. Restano 5,9 MB dei 20 MB complessivi.')
        page.evaluate("toast('parola '.repeat(200))")
        assert page.evaluate('toastTime') == 10000, page.evaluate('toastTime')
        assert page.evaluate("noRoomFor({size: 100}, 0, maxTotal - 50).message") == 'non è stato allegato: lo spazio per gli allegati, 20 MB complessivi, è esaurito.'
        assert page.evaluate("noRoomFor({size: 100}, 30, 0).message") == 'non è stato allegato: ogni riquadro può contenere 30 allegati.'
        # Elimina, and back in its place.
        names = lambda: page.evaluate("draft.entries[document.querySelector('.test').dataset.id].images.map((file) => file.name)")
        before = names()
        card.locator('figure').nth(1).get_by_role('button', name='Elimina').tap()
        expect(notice).to_contain_text('Allegato eliminato: vista.png')
        assert names() == [name for name in before if name != 'vista.png'], names()
        expect(card.locator('figure')).to_have_count(3)
        notice.get_by_role('button', name='Annulla').tap()
        expect(card.locator('figure')).to_have_count(4)
        assert names() == before, names()
        assert page.evaluate("document.querySelector('.toast').textContent") == 'Allegato ripristinato: vista.png'
        # With the answers replaced meanwhile there is nothing to put it back in.
        card.locator('figure').nth(1).get_by_role('button', name='Elimina').tap()
        page.evaluate('draft = validate(draft)')
        notice.get_by_role('button', name='Annulla').tap()
        expect(notice).to_have_text('Le risposte sono state sostituite: allega di nuovo vista.png.')
        # With the keys Elimina takes the focus to Annulla, which waits for it, and the focus comes
        # back to the attachments: after Annulla, and with Escape or Tab without it.
        focused = lambda: page.evaluate("[document.activeElement.textContent, document.activeElement.closest('figure')?.querySelector('figcaption')?.textContent || '']")
        page.evaluate('hydrate()')
        names_now = names()
        for key, kept in [('Enter', names_now), ('Escape', names_now[1:]), ('Tab', names_now[2:])]:
            # A picture put back joins the list once it is decoded.
            expect(card.locator('figcaption')).to_have_text(names())
            figure = card.locator('figure').first
            figure.get_by_role('button', name='Elimina').focus()
            page.keyboard.press('Enter')
            assert focused() == ['Annulla', ''], focused()
            page.evaluate('toastTime = 1; document.activeElement.dispatchEvent(new FocusEvent("focusin", {bubbles: true}))')
            page.wait_for_timeout(60)
            expect(notice).to_contain_text('Allegato eliminato')
            page.keyboard.press(key)
            assert names() == kept, (key, names())
            assert page.evaluate("Boolean(document.activeElement.closest('.test'))"), (key, focused())
        left = names()
        # The name of an icon key, at a long press; its action, at a tap.
        tip = page.locator('.key-tip')
        page.evaluate("document.querySelector('.test').scrollIntoView()")
        bold = card.locator('[data-format="bold"]')
        bold.scroll_into_view_if_needed()
        for key, name in [(bold, 'Grassetto'), (card.locator('.card-ref'), 'Copia il riferimento 0.00-01'),
                          (card.locator('figure').first.locator('button').nth(1), 'Elimina')]:
            key.scroll_into_view_if_needed()
            touch_hold(page, key)
            assert tip.text_content() == name and 'is-visible' in tip.get_attribute('class'), (name, tip.text_content())
            box = tip.bounding_box()
            assert box['x'] >= 0 and box['x'] + box['width'] <= 390, (name, box)
            expect(tip).not_to_have_class(re.compile('is-visible'))
        assert names() == left, 'La pressione lunga elimina l\'allegato.'
        # Salva keeps its own long press: it opens Altro, with no name.
        touch_hold(page, page.locator('#floating-save'))
        overlay = page.locator('#altro-overlay')
        expect(overlay).to_be_visible()
        assert 'is-visible' not in tip.get_attribute('class')
        # With the panel open the outcomes come up over it, and are said to a screen reader.
        overlay.locator('[data-command="copy"]').tap()
        expect(notice).to_have_text('Riepilogo copiato. Incollalo in chat con gli eventuali allegati.')
        assert notice.get_attribute('aria-hidden') == 'false'
        overlay.locator('input.images').set_input_files([dict(name='film.mp4', mimeType='video/mp4', buffer=b'\0' * (9 * 1024 * 1024))])
        expect(notice).to_contain_text('Il file film.mp4 supera 8 MB')
        seen = notice.evaluate("(el) => { const r = el.getBoundingClientRect(); el.style.pointerEvents = 'auto'; const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); el.style.pointerEvents = ''; return el.contains(top); }")
        assert seen, 'L\'avviso è sotto il pannello di Altro.'
        overlay.locator('[data-command="import"] input').set_input_files([dict(name='appunti.json', mimeType='application/json', buffer=b'ciao')])
        expect(notice).to_have_text("Importazione non riuscita. Il file non è un'esportazione di questo documento.")
        overlay.locator('.altro-overlay-body, .image-list').first.evaluate(drop)
        expect(page.locator('.extra figcaption')).to_have_text('nota.txt')
        # The Tab key stays in the panel: outside it there is only the browser.
        for _ in range(40):
            page.keyboard.press('Tab')
            inside = page.evaluate("document.activeElement === document.body || Boolean(document.activeElement.closest('#altro-overlay, .toast'))")
            assert inside, page.evaluate('document.activeElement.outerHTML.slice(0, 120)')
        overlay.locator('.altro-row-close').tap()
        expect(overlay).to_be_hidden()
        assert page.locator('[inert]:not(.toast)').count() == 0, 'La pagina resta fuori dalla portata dei tasti.'
        page.evaluate("toast('Prova')")
        assert page.locator('.toast').get_attribute('aria-hidden') == 'true'
    assert not errors, 'Errori nella pagina degli avvisi: ' + str(errors)
    print('Avvisi: sopra il pannello di Altro, file rifiutati per nome, Annulla dopo Elimina, promemoria di Invia su due righe e nome dei tasti alla pressione lunga verificati.')


def check_state_line(path):
    """The state line is one line, whole, whatever it says and at every width, and the strip keeps
    its height (the owner's request of 2026-12-26); what the commands say never takes a second one."""
    errors = []
    with staged(path, SYNTHETIC_BLOCKS, 'Chromium non disponibile: riga di stato non verificata.') as (url, engine):
        page = staged_page(engine, url, errors)
        for width in [320, 360, 390, 768, 1100, 1440]:
            page.set_viewport_size({'width': width, 'height': 844})
            heights, cut = page.evaluate("""() => {
                const strip = document.querySelector('.dashboard'), heights = new Set(), cut = [];
                const before = new Date(Date.now() - 3 * 864e5).toISOString();
                for (const words of ['Salvato su cloud.', 'Salvataggio...', sentLine(before), sentLine(new Date().toISOString()),
                    SYNC_ERROR, signedOutLine, 'Non salvato: un testo supera i 100.000 caratteri',
                    'Accedi con GitHub per compilare il documento', 'Cloud non disponibile: ricarica la pagina',
                    'È tornato in vigore il giro ' + spec.version + ': ricarica la pagina']) {
                    setState(words, true);
                    report('Un messaggio dei comandi.');
                    heights.add(strip.offsetHeight);
                    if (saved.scrollWidth > saved.clientWidth) cut.push(words);
                }
                return [[...heights], cut];
            }""")
            assert len(heights) == 1 and not cut, (width, heights, cut)
        assert not errors, errors
    print('Riga di stato: una riga sola e intera per ogni messaggio, da 320 a 1440 px, e riquadro sempre alto uguale.')


def check_import_asks(path):
    """Importa asks before it puts the answers of a file in the place of those on the page, says
    what goes and which round the file is of, and asks nothing when nothing would be lost. A file
    that is not an export is refused in Italian. ⌘⇧S and ⌃⌘⌥S write their signs and save nothing."""
    from playwright.sync_api import expect
    errors, asked = [], []
    with staged(path, SYNTHETIC_BLOCKS, 'Chromium non disponibile: Importa non verificato.') as (url, engine):
        page = staged_page(engine, url, errors)
        line = page.locator('#action-message')
        load = lambda data: page.locator('#import').set_input_files([dict(name='risposte.json', mimeType='application/json', buffer=data if isinstance(data, bytes) else json.dumps(data).encode())])
        def questions(count):
            # The file is read before the question, so the question comes a moment after the choice.
            for _ in range(100):
                if len(asked) >= count:
                    break
                page.wait_for_timeout(50)
            assert len(asked) == count, asked
        blank = page.evaluate('blank()')
        field = page.locator('.test .rich-editor')
        # Nothing on the page: nothing to ask.
        page.on('dialog', lambda dialog: (asked.append(dialog.message), dialog.dismiss() if answer['no'] else dialog.accept()))
        answer = {'no': True}
        load(dict(blank, notes='Dal file'))
        expect(line).to_have_text('Risposte importate e ripristinate.')
        assert asked == [], asked
        # The same answers again: nothing to lose.
        page.evaluate("report('')")
        load(page.evaluate('({...draft, extra: {images: []}})'))
        expect(line).to_have_text('Risposte importate e ripristinate.')
        assert asked == [], asked
        field.fill('Commento della pagina')
        page.locator('.question .choice').first.click()
        page.locator('.label-card .rich-editor').fill('Testo mio')
        page.locator('.test input.images').set_input_files([dict(name='foto.png', mimeType='image/png', buffer=PIXEL_PNG)])
        expect(page.locator('.test figure')).to_have_count(1)
        other = dict(blank, version='0.00', updated='2026-12-20T14:34:10.000Z', notes='Giro vecchio')
        load(other)
        questions(1)
        expect(page.locator('.test figure')).to_have_count(1)
        assert re.fullmatch('Vuoi davvero sostituire le risposte con quelle del file\\? Il file è del giro 0.00, salvato il 20/12/2026 alle [0-9]{2}:34\\.\n\n'
                            'Così eliminerai da questo browser le risposte a 1 prova e 1 domanda, 1 etichetta corretta, il testo di Altro e 1 allegato\\. '
                            'Per conservare tutto, annulla ed esporta prima le risposte\\.', asked[0]), asked
        expect(field).to_have_text('Commento della pagina')
        answer['no'] = False
        load(other)
        questions(2)
        expect(page.locator('#notes')).to_have_value('Giro vecchio')
        expect(field).to_have_text('')
        for wrong in [b'ciao', json.dumps(dict(blank, project='Un altro')).encode()]:
            page.evaluate("report('')")
            load(wrong)
            expect(line).to_have_text("Importazione non riuscita. Il file non è un'esportazione di questo documento.")
        load(dict(project=blank['project']))
        expect(line).to_have_text('Importazione non riuscita. Il file è incompleto o danneggiato.')
        # The two shortcuts with an S that belong to the editor.
        page.evaluate('window.byHand = 0; const toasted = toast; toast = (...words) => { window.byHand++; return toasted(...words); }; 0')
        field.click()
        page.keyboard.press('Meta+Shift+S')
        page.keyboard.press('Control+Meta+Alt+S')
        assert field.inner_text().strip() == '⇧⌘S', field.inner_text()
        assert page.evaluate('window.byHand') == 0, 'Una scorciatoia di simbolo salva.'
        page.keyboard.press('Meta+S')
        page.wait_for_function('window.byHand === 1')
    assert not errors, 'Errori nella pagina di Importa: ' + str(errors)
    print('Importa: chiede prima di sostituire, dice che cosa va perso e rifiuta in italiano un file estraneo; i simboli con la S non salvano, verificato.')


def check_without_tests(path):
    """A round with every test closed publishes a page with no cards, and the exercise below
    needs at least one: it used to time out waiting for `.test`, so the check failed on a
    correct page. Two steps instead. The real page must start clean and draw no card; then
    the same generator and template build a throwaway copy with one synthetic test, served
    next to the real assets, and the whole exercise runs on it."""
    from playwright.sync_api import expect
    folder = Path(path).resolve().parent
    root = Path(__file__).resolve().parents[1]
    errors = []
    with shared_playwright() as pw:
        engine = launch_chromium(pw, 'Chromium non disponibile: resa non verificata.')
        page = engine.new_page()
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(Path(path).resolve().as_uri())
        expect(page.locator('#save')).to_be_enabled()
        assert page.locator('.test').count() == 0, 'Schede di prova disegnate senza prove nei dati.'
        for width in [320, 390, 800, 1280]:
            page.set_viewport_size({'width': width, 'height': 900})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Scorrimento orizzontale a {width}px.'
        engine.close()
    assert not errors, 'Errori nella pagina senza prove: ' + str(errors)
    print('Pagina senza prove: parte senza errori e non disegna schede.')
    with tempfile.TemporaryDirectory() as temporary:
        stage = Path(temporary)
        for entry in folder.iterdir():
            if entry.name != Path(path).name:
                (stage / entry.name).symlink_to(entry)
        source = stage / 'Feedback.md'
        source.write_text((root / P['source']).read_text(encoding='utf-8') + SYNTHETIC_TEST, encoding='utf-8')
        page_copy = stage / Path(path).name
        import subprocess
        import sys
        subprocess.run([sys.executable, str(BUILD), '--profile', P['profile'],
                        '--source', str(source), '--output', str(page_copy)], check=True, stdout=subprocess.DEVNULL)
        check(str(page_copy))


# What the checks expect of each product (CHECKS in feedback_profiles.py): the page's data name the
# project, and the checks read the rest from there. CHECKS repeats the generator's profiles on
# purpose, since a check that read them from the generator would agree with any mistake there.
P = next(iter(CHECKS.values()))


def app_version():
    """The app's version, from the file the product's expectations name (`app_version`)."""
    kind, name = P['app_version']
    text = (Path(__file__).resolve().parents[1] / name).read_text(encoding='utf-8')
    if kind == 'plist':
        return re.search(r'<key>CFBundleShortVersionString</key>\s*<string>([^<]+)</string>', text)[1]
    if kind == 'pbxproj':
        return re.search(r'MARKETING_VERSION\s*=\s*"?([^";]+)"?;', text)[1]
    return re.search(r'versionName\s*=\s*"([^"]+)"', text)[1]


def install_html(version):
    """The install row's markup the generator writes for a round, from the expectations."""
    if P.get('links'):
        return ('<span class="install-source"><span class="install-verb">' + html.escape(P['verb']) + '</span>'
                + ''.join('<a target="_blank" rel="noopener noreferrer" href="' + html.escape(href.format(version=version))
                          + '">' + html.escape(text) + '</a>' for text, href in P['links']) + '</span>')
    text = html.escape(P['install'].format(version=version))
    if P.get('href'):
        return text + '</a>'
    return '<span class="install-source">' + text + '</span>'


def check_page_data(path):
    """The data embedded in the page are complete and well formed: project, round, tests with their
    steps in the card, labels and questions. Returns them."""
    text = Path(path).read_text(encoding='utf-8')
    match = re.search(r'<script id="feedback-data" type="application/json">(.*?)</script>', text, re.S)
    if not match:
        raise AssertionError('Mancano i dati del documento.')
    data = json.loads(match[1])
    global P
    assert data.get('project') in CHECKS and data.get('version'), 'Progetto o versione mancanti.'
    P = CHECKS[data['project']]
    title = re.search(r'<title>(.*?)</title>', text, re.S)
    assert title and html.unescape(title[1]) == P['page_title'], \
        'Titolo della pagina: %r invece di %r.' % (title and title[1], P['page_title'])
    other = re.search(r'<a class="df-other-platform"[^>]+href="([^"]+)"', text)
    if P.get('other'):
        assert other and html.unescape(other[1]) == P['other'][1], 'Manca il collegamento al DF dell\'altra piattaforma.'
    else:
        assert not other, 'Un collegamento a un DF di un\'altra piattaforma che il prodotto non ha.'
    ids = set()
    for item in data['items']:
        assert all(item.get(k) for k in ['id', 'version', 'title']), 'Voce incompleta.'
        # The steps are read from the card, where they live since 6.29 (H10).
        card = re.search(r'<article class="card test" id="' + re.escape(item['id']) + r'".*?</h3>(.*?)<fieldset', text, re.S)
        assert card and re.search(r'<p>\s*\S', card[1]), 'Passi mancanti.'
        assert item['id'] not in ids, 'Identificatore duplicato.'
        ids.add(item['id'])
    assert isinstance(data.get('labels', []), list), 'labels deve essere una lista.'
    for label in data.get('labels', []):
        assert all(label.get(k) for k in ['id', 'title', 'proposal']), 'Etichetta incompleta.'
        assert label['id'].startswith('e-'), 'id etichetta deve iniziare con e-.'
    assert 'decisions' not in data, 'Le domande vivono in `questions`, le risposte in `decisions` della bozza.'
    for question in data.get('questions', []):
        assert re.fullmatch(r'd-[a-z0-9-]+', question.get('id', '')), 'Chiave di domanda non valida.'
        assert question.get('title') and question.get('paragraphs'), 'Domanda incompleta.'
    return data


def hold(page, button):
    """A long press, as the page reads it: down, 600 ms held, up, then the click that follows."""
    button.dispatch_event('pointerdown', {'button': 0})
    page.wait_for_timeout(600)
    button.dispatch_event('pointerup', {'button': 0})
    button.dispatch_event('click')


def torna(page, posizione):
    """Scrolls the page to a position and waits for the keys to follow."""
    # ⚠️ The page refreshes its keys on the frame after a scroll, so a check read at
    # once sees the keys of the position before (found on the DF of AIV 4.40).
    page.evaluate(f'window.scrollTo(0, {posizione})')
    page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')


def aligned(page, card):
    """The card a navigation key went to sits where the keys put it: at Altro's height on a
    desktop, under the sticky dashboard elsewhere."""
    from playwright.sync_api import expect
    box = card.bounding_box()
    # Since 2026-10-06 the desktop has no fixed strip (the counts live in Altro), so a
    # card lands 18px from the top, at Altro's height; elsewhere under the strip.
    if page.viewport_size['width'] >= 1100:
        assert abs(box['y'] - 18) < 3, f"Card not at Altro's top: {box['y']}"
        expect(page.locator('#extra-section .dashboard')).to_have_count(1)
        return
    dashboard = page.locator('.dashboard').bounding_box()
    assert abs(box['y'] - dashboard['height'] - 12) < 3, 'Card hidden beneath the sticky dashboard.'


def fill_plain(field, text):
    # Clear first so a new scenario does not inherit the previous selection's style.
    field.fill('')
    field.fill(text)


def select(field, start, end):
    """Selects the text of a rich field between two offsets, counted on its characters."""
    field.evaluate("""(box, offsets) => {
        box.focus();
        const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
        const points = [];
        let offset = 0, node;
        while ((node = walker.nextNode())) {
            for (const [index, target] of offsets.entries()) {
                if (!points[index] && target <= offset + node.length)
                    points[index] = [node, target - offset];
            }
            offset += node.length;
        }
        const range = document.createRange();
        range.setStart(...points[0]); range.setEnd(...points[1]);
        getSelection().removeAllRanges(); getSelection().addRange(range);
    }""", [start,end])


def check_numbering(navigation, data):
    """Every test card carries 'Verifica n/N', with the number in bold and the rest regular."""
    from playwright.sync_api import expect
    numbered = navigation.locator('.test .check-position')
    assert numbered.count() == len(data['items'])
    for index, counter in enumerate(numbered.all(), 1):
        expect(counter).to_have_text(f'Verifica {index}/{len(data["items"])}')
        expect(counter.locator('strong')).to_have_text(str(index))
        assert counter.evaluate('(el)=>getComputedStyle(el).fontWeight') == '400'
        assert int(counter.locator('strong').evaluate('(el)=>getComputedStyle(el).fontWeight')) >= 700


def check_navigation_keys(navigation):
    """At four widths, the floating keys go from card to card, hide when they cannot act, live in
    one pill above Salva, and the pill has its fill, its blur and no footer under it."""
    from playwright.sync_api import expect
    for width in [320,390,800,1280]:
        navigation.set_viewport_size({'width':width,'height':900})
        navigation.evaluate('window.scrollTo(0,0)')
        expect(navigation.locator('#previous-card')).to_be_disabled()
        navigation.locator('#next-card').tap()
        aligned(navigation, navigation.locator('.test').nth(0))
        if navigation.locator('.test').count() > 1:
            navigation.locator('#next-card').tap()
            aligned(navigation, navigation.locator('.test').nth(1))
            navigation.locator('#previous-card').tap()
            aligned(navigation, navigation.locator('.test').nth(0))
            navigation.locator('#next-card').tap()
        elif width <= 720:
            # Una prova sola: su mobile Avanti arriva ad Altro, così ⇥ resta visibile.
            navigation.locator('#next-card').tap()
        else:
            # Su desktop, dal 2026-10-05, dopo l'ultima prova Avanti non c'è (sua
            # richiesta: Altro è la colonna laterale, e andarci faceva oscillare la
            # pagina). Allora ⇥ si rende visibile tornando in cima, fuori dalla prova.
            expect(navigation.locator('#next-card')).to_be_hidden()
            navigation.evaluate('window.scrollTo(0,0)')
        expect(navigation.locator('#first-empty')).to_be_visible()
        navigation.locator('#first-empty').tap()
        aligned(navigation, navigation.locator('.test').nth(0))
        # Mobile keeps ⇥ visible for long-press Altro; desktop hides when on the empty card.
        if width <= 720:
            expect(navigation.locator('#first-empty')).to_be_visible()
            expect(navigation.locator('#menu-toggle')).to_have_count(0)
            expect(navigation.locator('#jump-altro')).to_have_count(0)
        else:
            expect(navigation.locator('#first-empty')).to_be_hidden()
        expect(navigation.locator('#extra-section .altro-commands')).to_be_visible()
        save_box = navigation.locator('#floating-save').bounding_box()
        pill = navigation.locator('.floating-controls')
        pill_box = pill.bounding_box()
        for ident in ['first-empty','previous-card','next-card']:
            button = navigation.locator('#'+ident)
            if not button.is_visible():
                continue
            box = button.bounding_box()
            assert box['y']+box['height'] <= save_box['y']+0.5
            assert at_least(box['width'], 48) and at_least(box['height'], 48), (ident, box)
            # Every visible button lives inside the one pill.
            assert box['x'] >= pill_box['x'] and box['x']+box['width'] <= pill_box['x']+pill_box['width']+0.5
        # A button that cannot act is not shown: at the first card there is no 'previous'.
        expect(navigation.locator('#previous-card')).to_be_hidden()
        assert pill.evaluate('(el)=>getComputedStyle(el).borderRadius') == '28px'
        # The fill is 70% opaque in the light theme, where white glyphs need it, and 25%
        # in the dark one; the glyphs are not faded with it.
        previous_theme = navigation.evaluate("document.documentElement.getAttribute('data-theme')")
        for theme, alpha in [('light', r'0?\.7'), ('dark', r'0?\.25')]:
            navigation.evaluate(f"document.documentElement.dataset.theme = '{theme}'")
            fill = pill.evaluate('(el)=>getComputedStyle(el).backgroundColor')
            assert re.search(r'(?:/|,)\s*' + alpha + r'\)$', fill), (theme, fill)
        navigation.evaluate("(theme)=>theme ? document.documentElement.setAttribute('data-theme', theme) : document.documentElement.removeAttribute('data-theme')", previous_theme)
        assert navigation.locator('#floating-save').evaluate('(el)=>getComputedStyle(el).opacity') == '1'
        # Under the fill the page is blurred, like frosted glass (the user's request).
        frost = pill.evaluate('(el)=>getComputedStyle(el).backdropFilter')
        assert 'blur(8px)' in frost and 'saturate(' in frost, frost
        # The pill is anchored at the bottom and holds the save button last.
        assert abs((pill_box['y']+pill_box['height']) - (save_box['y']+save_box['height']) - 4) < 1
        # The footer is gone.
        expect(navigation.locator('footer')).to_have_count(0)


def check_navigation_with_answers(navigation, data):
    """With some cards answered, ⇥ goes to the first empty one, Avanti stops at the bottom, and on
    a desktop every press of Avanti moves the page down until the key leaves."""
    from playwright.sync_api import expect
    navigation.evaluate('''() => {
        const previous = document.querySelector('#tests .test:last-child').getBoundingClientRect();
        // The next in-flow primary card, whichever block comes after the tests (the
        // questions, the labels or the archive, which a round may not have); .extra is a
        // side column on desktop.
        let nextNode = document.querySelector('.feedback-primary .tests').nextElementSibling;
        while (nextNode && !nextNode.getBoundingClientRect().height) nextNode = nextNode.nextElementSibling;
        // A product's first rounds have no archive and may have nothing after the tests
        // (Aomidori's Android DF, Quaderno; AIV's 1.8.4): then the gap is a card's margin under the
        // last test, and the null here was a crash, not a finding.
        const next = nextNode ? nextNode.getBoundingClientRect() : { top: previous.bottom + 24 };
        window.scrollTo(0, window.scrollY + (previous.bottom + next.top)/2 - navigationOffset());
    }''')
    navigation.locator('#previous-card').tap()
    aligned(navigation, navigation.locator('.test').last)
    # Con 4 o più prove: 0 e l'ultima compilate, la 1 con esito, buco all'indice 2.
    # Con 2 o 3 prove non c'è quel buco: l'esito sulla 1 resta, e lo si toglie più sotto.
    # Con una prova sola esito e commento sono sulla stessa carta.
    outcome = 1 if len(data['items']) >= 2 else 0
    # ⚠️ `fill` and `click` scroll the field into view, which no navigation key did, so the
    # page goes back where the keys left it after each of them. The position is taken
    # right after the last key that moved the page: taken after a `fill` it is already
    # Playwright's (found on the DF of AIV 4.44, 12 px off; on the DF of AIV 4.41, 16 px).
    fermo = navigation.evaluate('scrollY')
    navigation.locator('.test').nth(0).locator('.rich-editor').fill('Solo commento')
    navigation.locator('.test').nth(outcome).locator('[data-status="Non approvato"]').click()
    torna(navigation, fermo)
    if len(data['items']) >= 4:
        navigation.locator('.test').nth(len(data['items']) - 1).locator('.rich-editor').fill('Più in basso')
        navigation.locator('#first-empty').tap()
        aligned(navigation, navigation.locator('.test').nth(2))
        fermo = navigation.evaluate('scrollY')
    # Fill through normal input handlers; navigation must update without a reload. The questions
    # too: one without an answer is a card not filled in.
    for field in navigation.locator('.test .rich-editor, .question .rich-editor').all():
        field.fill('Risposta di verifica')
    torna(navigation, fermo)
    # Desktop hides ⇥ when nothing is empty; mobile keeps it for long-press Altro.
    if navigation.viewport_size['width'] <= 720:
        expect(navigation.locator('#first-empty')).to_be_visible()
    else:
        expect(navigation.locator('#first-empty')).to_be_hidden()
    navigation.locator('.test').nth(outcome).locator('[data-status="Non approvato"]').click()
    navigation.locator('.test').nth(outcome).locator('.rich-editor').fill('')
    torna(navigation, fermo)
    # Con poche prove si è già sulla carta vuota: ⇥ è nascosto e Avanti è fermo.
    if navigation.locator('#next-card').is_enabled():
        navigation.locator('#next-card').tap()
    if navigation.locator('#first-empty').is_visible():
        navigation.locator('#first-empty').tap()
    aligned(navigation, navigation.locator('.test').nth(outcome))
    last = navigation.locator('.extra')
    last.scroll_into_view_if_needed()
    navigation.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    expect(navigation.locator('#next-card')).to_be_disabled()
    navigation.locator('#previous-card').tap()
    # The cards of the keys end at .extra: previous from the bottom lands on the last question, or on
    # the last test when the round asks nothing.
    aligned(navigation, navigation.locator('.test, .question').last)
    # Desktop: past the last proof the next key leaves, and every press moves the page
    # down. It used to aim at the sticky Altro column and rock the page by 3px (2026-10-05).
    navigation.set_viewport_size({'width':1280,'height':900})
    navigation.evaluate('window.scrollTo(0,0)')
    # The page refreshes the keys on the next frame after a scroll: wait for it.
    expect(navigation.locator('#next-card')).to_be_visible()
    seen = [navigation.evaluate('scrollY')]
    for _ in range(len(data['items']) + len(data.get('questions', [])) + 3):
        if navigation.locator('#next-card').is_hidden():
            break
        navigation.locator('#next-card').tap()
        seen.append(navigation.evaluate('scrollY'))
    expect(navigation.locator('#next-card')).to_be_hidden()
    assert all(b > a for a, b in zip(seen, seen[1:])), seen


def check_navigation(browser, url, data, errors):
    """The mobile navigation, on a phone with real taps."""
    from playwright.sync_api import expect
    navigation_context = browser.new_context(locale='it-IT', viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
    navigation = navigation_context.new_page()
    navigation.on('pageerror', lambda e: errors.append(str(e)))
    navigation.goto(url)
    expect(navigation.locator('#save')).to_be_enabled()
    check_numbering(navigation, data)
    check_navigation_keys(navigation)
    check_navigation_with_answers(navigation, data)
    navigation_context.close()


def check_bold_italic_and_links(formatting, destination, data, temporary):
    """Bold, italic and links from the keys and the toolbar, unsafe links refused, typed Markdown
    kept literal, and the formatting saved, copied, exported and imported again."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    expect(formatting.locator('.markdown-preview,.preview-caption')).to_have_count(0)
    expect(stored).to_be_hidden()
    fill_plain(field, 'prima abc dopo')
    select(field,6,9)
    field.press('Meta+b')
    expect(stored).to_have_value('prima **abc** dopo')
    expect(field.locator('b,strong')).to_have_text('abc')
    field.press('Meta+i')
    expect(stored).to_have_value('prima ***abc*** dopo')
    expect(field.locator('i,em')).to_have_text('abc')
    field.press('Meta+i')
    expect(stored).to_have_value('prima **abc** dopo')
    field.press('Meta+b')
    expect(stored).to_have_value('prima abc dopo')
    fill_plain(field, 'abc')
    select(field,0,3)
    card.locator('[data-format="bold"]').click()
    expect(stored).to_have_value('**abc**')
    field.press('Control+z')
    expect(stored).to_have_value('abc')
    select(field,0,3)
    field.press('Control+b')
    expect(stored).to_have_value('**abc**')
    field.press('Control+b')
    expect(stored).to_have_value('abc')
    select(field,0,3)
    formatting.once('dialog',lambda dialog:dialog.accept(destination))
    field.press('Meta+k')
    expected_comment = '[abc]('+destination+')'
    expect(stored).to_have_value(expected_comment)
    link = field.locator('a')
    expect(link).to_have_text('abc')
    assert link.get_attribute('target')=='_blank' and 'noopener' in link.get_attribute('rel')
    with formatting.expect_popup() as pending:
        link.click()
    linked = pending.value
    linked.wait_for_load_state()
    assert linked.url==destination
    assert linked.evaluate('window.opener === null')
    linked.close()
    fill_plain(field, 'abc')
    select(field,0,3)
    formatting.once('dialog',lambda dialog:dialog.dismiss())
    field.press('Control+k')
    expect(stored).to_have_value('abc')
    formatting.once('dialog',lambda dialog:dialog.accept('javascript:alert(1)'))
    field.press('Control+k')
    expect(stored).to_have_value('abc')
    expect(formatting.locator('#action-message')).to_contain_text('http:// o https:// valido')
    # Literal typed text stays literal; imported Markdown restores visual formatting.
    literal = '**<img src=x onerror="window.injected=true">** [pericoloso](javascript:alert(1))'
    fill_plain(field, literal)
    expect(field.locator('img,script,a,b,strong')).to_have_count(0)
    assert formatting.evaluate('window.injected === undefined')
    fill_plain(field, 'abc')
    select(field,0,3)
    formatting.once('dialog',lambda dialog:dialog.accept(destination))
    card.locator('[data-format="link"]').click()
    expect(stored).to_have_value(expected_comment)
    notes_field = formatting.locator('.extra .rich-editor')
    fill_plain(notes_field, 'note')
    select(notes_field,0,4)
    formatting.locator('.extra [data-format="bold"]').click()
    expect(formatting.locator('#notes')).to_have_value('**note**')
    formatting.locator('.extra [data-format="bold"]').click()
    expect(formatting.locator('#notes')).to_have_value('note')
    formatting.locator('.extra [data-format="italic"]').click()
    expect(formatting.locator('#notes')).to_have_value('*note*')
    formatting.locator('#floating-save').click()
    expect(formatting.locator('#saved')).to_contain_text('Salvato in questo browser')
    formatting.reload()
    expect(formatting.locator('#save')).to_be_enabled()
    expect(stored).to_have_value(expected_comment)
    expect(field.locator('a')).to_have_text('abc')
    expect(notes_field.locator('em')).to_have_text('note')
    formatting.locator('#copy').click()
    expect(formatting.locator('#action-message')).to_contain_text('Riepilogo copiato')
    formatted_summary = formatting.evaluate('navigator.clipboard.readText()')
    expected_bits = [expected_comment, '*note*']
    assert all(value in formatted_summary for value in expected_bits)
    with formatting.expect_download() as pending:
        formatting.locator('#export').click()
    formatted_export=Path(temporary)/'formatted.zip'
    pending.value.save_as(str(formatted_export))
    formatted_data, formatted_files = read_export(formatted_export)
    assert formatted_data['entries'][data['items'][0]['id']]['comment']==expected_comment
    assert formatted_data['notes']=='*note*'
    # Old drafts containing formatted text, literal Markdown characters and line breaks.
    restored='**grassetto** e *corsivo*\n[link]('+destination+')\nPercorso C:\\foto, \\*letterale\\* <img src=x>'
    formatted_data['entries'][data['items'][0]['id']]['comment']=restored
    # Repacked with deflate, as another program or an agent would: the import still reads it.
    write_export(formatted_export, formatted_data, formatted_files, zipfile.ZIP_DEFLATED)
    # The page has answers: the import asks before it replaces them.
    formatting.once('dialog', lambda dialog: dialog.accept())
    formatting.locator('#import').set_input_files(str(formatted_export))
    expect(formatting.locator('#action-message')).to_contain_text('Risposte importate')
    expect(stored).to_have_value(restored)
    expect(field.locator('strong')).to_have_text('grassetto')
    expect(field.locator('em')).to_have_text('corsivo')
    expect(field.locator('a')).to_have_text('link')
    expect(field.locator('img')).to_have_count(0)
    expect(field).to_contain_text('*letterale* <img src=x>')
    expect(notes_field.locator('em')).to_have_text('note')


def check_line_breaks_and_paste(formatting, destination):
    """Enter and Shift+Enter, undo and redo, a style or a link at the caret, and a paste that keeps
    the text and drops the markup, all surviving a save."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    # Editing after import, Enter, undo/redo and safe paste remain in the same visible field.
    fill_plain(field, 'riga uno')
    field.press('End')
    field.press('Enter')
    field.press('Space')
    field.press('Backspace')
    field.press('x')
    expect(stored).to_have_value('riga uno\nx')
    field.press('Control+z')
    field.press('Control+Shift+z')
    expect(stored).to_have_value('riga uno\nx')
    fill_plain(field, 'riga')
    field.press('End')
    field.press('Shift+Enter')
    expect(stored).to_have_value('riga\n')
    field.press('Shift+Enter')
    expect(stored).to_have_value('riga\n\n')
    field.press('x')
    expect(stored).to_have_value('riga\n\nx')
    fill_plain(field, 'prima')
    field.press('End')
    field.press('Enter')
    field.press('Enter')
    field.press('Enter')
    field.press('x')
    expect(stored).to_have_value('prima\n\n\nx')
    formatting.locator('#floating-save').click()
    expect(formatting.locator('#saved')).to_contain_text('Salvato in questo browser')
    formatting.reload()
    expect(stored).to_have_value('prima\n\n\nx')
    expect(field).to_have_text('prima\n\n\nx')
    fill_plain(field, 'abc')
    select(field,3,3)
    card.locator('[data-format="bold"]').click()
    field.press('x')
    expect(stored).to_have_value('abc**x**')
    card.locator('[data-format="bold"]').click()
    field.press('y')
    expect(stored).to_have_value('abc**x**y')
    fill_plain(field, 'abc ')
    select(field,4,4)
    formatting.once('dialog',lambda dialog:dialog.accept(destination))
    field.press('Meta+k')
    expect(stored).to_have_value('abc [testo del link]('+destination+')')
    expect(field.locator('a')).to_have_text('testo del link')
    fill_plain(field, 'inizio ')
    field.press('End')
    field.evaluate("""box => {
        const clipboard = new DataTransfer();
        clipboard.setData('text/plain', 'testo <img src=x> *semplice*');
        clipboard.setData('text/html', '<img src=x onerror="window.injected=true"><b>testo</b>');
        box.dispatchEvent(new ClipboardEvent('paste', {bubbles:true, cancelable:true, clipboardData:clipboard}));
    }""")
    expect(field).to_have_text('inizio testo <img src=x> *semplice*')
    expect(field.locator('img,b,strong')).to_have_count(0)
    formatting.locator('#floating-save').click()
    expect(formatting.locator('#saved')).to_contain_text('Salvato in questo browser')
    formatting.reload()
    expect(field).to_have_text('inizio testo <img src=x> *semplice*')


def check_style_undo_and_code(formatting):
    """Every style is undone by ⌘Z, survives the save and travels with copy and paste, and inline
    code behaves like the other styles."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    notes_field = formatting.locator('.extra .rich-editor')
    # Every style is undone by ⌘Z, survives the save, and travels with copy and paste (his
    # note of 2026-10-10: ⌘Z after Codice undid the typing and left the code, and code with
    # bold lost the bold on the save and on a paste).
    fill_plain(field, 'prima abc dopo')
    select(field,6,9)
    field.press('Meta+m')
    expect(stored).to_have_value('prima `abc` dopo')
    field.press('Meta+z')
    expect(stored).to_have_value('prima abc dopo')
    expect(field.locator('code')).to_have_count(0)
    assert formatting.evaluate('getSelection().toString()') == 'abc', 'Annullato il codice, la selezione torna sul testo.'
    field.press('Meta+Shift+z')
    expect(stored).to_have_value('prima `abc` dopo')
    select(field,6,9)
    field.press('Meta+b')
    expect(stored).to_have_value('prima **`abc`** dopo')
    field.press('Meta+z')
    expect(stored).to_have_value('prima `abc` dopo')
    fill_plain(field, 'x abc y')
    select(field,2,5)
    field.press('Meta+b')
    select(field,2,5)
    field.press('Meta+m')
    expect(stored).to_have_value('x **`abc`** y')
    select(field,0,7)
    field.press('ControlOrMeta+c')
    fill_plain(notes_field, '')
    notes_field.click()
    notes_field.press('ControlOrMeta+v')
    expect(formatting.locator('#notes')).to_have_value('x **`abc`** y')
    expect(notes_field.locator('strong code')).to_have_text('abc')
    notes_field.press('Meta+z')
    expect(formatting.locator('#notes')).to_have_value('')
    formatting.locator('#floating-save').click()
    expect(formatting.locator('#saved')).to_contain_text('Salvato in questo browser')
    formatting.reload()
    expect(stored).to_have_value('x **`abc`** y')
    expect(field.locator('strong code')).to_have_text('abc')
    # Inline code behaves like the other styles (his note of 2026-10-13, with three faults):
    # an empty code left two backticks in the draft and came back as an empty pill that
    # could not be deleted; the key inside a code took the style off all of it; and with
    # the caret at the end of a code, ⌘M did not let the text go on plain.
    stored.evaluate("(area) => { area.value = 'a `` b'; area.dispatchEvent(new Event('input', {bubbles: true})); }")
    expect(field.locator('code')).to_have_count(0)
    expect(field).to_have_text('a  b')
    fill_plain(field, 'x abc y')
    select(field,2,5)
    field.press('Meta+m')
    select(field,2,5)
    field.press('Backspace')
    expect(field.locator('code')).to_have_count(0)
    assert '``' not in stored.input_value(), stored.input_value()
    fill_plain(field, 'prima abc def ghi dopo')
    select(field,6,17)
    field.press('Meta+m')
    expect(stored).to_have_value('prima `abc def ghi` dopo')
    select(field,10,13)
    field.press('Meta+m')
    expect(stored).to_have_value('prima `abc `def` ghi` dopo')
    assert formatting.evaluate('getSelection().toString()') == 'def', 'La parola tolta dal codice resta selezionata.'
    field.press('Meta+z')
    expect(stored).to_have_value('prima `abc def ghi` dopo')
    fill_plain(field, 'x abc')
    select(field,2,5)
    field.press('Meta+m')
    select(field,5,5)
    expect(card.locator('[data-format="code"]')).to_have_attribute('aria-pressed', 'true')
    field.press('Meta+m')
    expect(card.locator('[data-format="code"]')).to_have_attribute('aria-pressed', 'false')
    field.press_sequentially('yz')
    expect(stored).to_have_value('x `abc`yz')
    fill_plain(field, 'x abcdef')
    select(field,2,8)
    field.press('Meta+m')
    select(field,5,5)
    field.press('Meta+m')
    field.press_sequentially('-')
    expect(stored).to_have_value('x `abc`-`def`')
    # ⌘M a second time, before typing, gives the code back.
    fill_plain(field, 'x abc')
    select(field,2,5)
    field.press('Meta+m')
    select(field,5,5)
    field.press('Meta+m')
    field.press('Meta+m')
    field.press_sequentially('q')
    expect(stored).to_have_value('x `abcq`')


def check_code_inserted_leaves_plain(formatting):
    """A code that comes in, with the caret after it, lets the text that follows go on plain (his
    note of 2026-10-26): an attachment's name written by a click on it, a pasted reference and
    the code key with no selection took the first letters into the code. Two names in a row
    get a plain space between them, or markdown() would write them as one code."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    fill_plain(field, 'ciao ')
    formatting.evaluate("""() => { const box = document.querySelector('.test .rich-editor'); box.focus();
        const range = document.createRange(); range.selectNodeContents(box); range.collapse(false);
        getSelection().removeAllRanges(); getSelection().addRange(range); }""")
    formatting.evaluate("window.feedbackFormatting.insertCodeAtCaret('shot.png')")
    field.press_sequentially('abc')
    expect(stored).to_have_value('ciao `shot.png`abc')
    fill_plain(field, 'ciao mondo')
    select(field, 5, 5)
    formatting.evaluate("window.feedbackFormatting.insertCodeAtCaret('shot.png')")
    field.press_sequentially('X')
    expect(stored).to_have_value('ciao `shot.png`Xmondo')
    fill_plain(field, 'a ')
    formatting.evaluate("""() => { const box = document.querySelector('.test .rich-editor'); box.focus();
        const range = document.createRange(); range.selectNodeContents(box); range.collapse(false);
        getSelection().removeAllRanges(); getSelection().addRange(range); }""")
    formatting.evaluate("window.feedbackFormatting.insertCodeAtCaret('uno.png')")
    formatting.evaluate("window.feedbackFormatting.insertCodeAtCaret('due.png')")
    field.press_sequentially('z')
    expect(stored).to_have_value('a `uno.png` `due.png`z')
    # The code key with no selection puts the placeholder in, and the text after it is plain.
    fill_plain(field, 'x ')
    formatting.evaluate("""() => { const box = document.querySelector('.test .rich-editor'); box.focus();
        const range = document.createRange(); range.selectNodeContents(box); range.collapse(false);
        getSelection().removeAllRanges(); getSelection().addRange(range); }""")
    field.press('Meta+m')
    field.press_sequentially('Q')
    expect(stored).to_have_value('x `codice`Q')
    # A reference pasted between backticks.
    fill_plain(field, 'x ')
    formatting.evaluate("""() => { const box = document.querySelector('.test .rich-editor'); box.focus();
        const range = document.createRange(); range.selectNodeContents(box); range.collapse(false);
        getSelection().removeAllRanges(); getSelection().addRange(range); }""")
    formatting.evaluate("navigator.clipboard.writeText('`shot.png`')")
    field.press('ControlOrMeta+v')
    field.press_sequentially('Q')
    expect(stored).to_have_value('x `shot.png`Q')
    fill_plain(field, '')


def check_enter_leaves_code(formatting):
    """Enter in or at the end of inline code starts a new line of plain text (his note of
    2026-10-17: with the caret in a code the field sometimes did not go to a new line, and the
    new line must not keep the code)."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    for enter in ('Enter', 'Shift+Enter'):
        for text, (start, end), caret, typed, expected in (
            ('x abc', (2, 5), 5, 'y', 'x `abc`\ny'),
            ('x abc z', (2, 5), 5, 'y', 'x `abc`\ny z'),
            ('x abcdef', (2, 8), 5, 'y', 'x `abc`\ny`def`'),
        ):
            fill_plain(field, text)
            select(field, start, end)
            field.press('Meta+m')
            select(field, caret, caret)
            field.press(enter)
            # The lines the field shows (an empty line has no height and does not count), and
            # whether the caret is still in a code.
            shown = field.evaluate("""box => {
                const tops = new Set();
                const walker = document.createTreeWalker(box, NodeFilter.SHOW_ALL);
                for (let node; (node = walker.nextNode());) {
                    const range = document.createRange();
                    range.selectNode(node);
                    for (const rect of range.getClientRects()) if (rect.height) tops.add(Math.round(rect.top));
                }
                const caret = getSelection().getRangeAt(0).startContainer;
                const element = caret.nodeType === Node.ELEMENT_NODE ? caret : caret.parentElement;
                return {lines: tops.size, inCode: Boolean(element.closest('code'))};
            }""")
            assert shown['lines'] >= 2, f'{enter} su {text!r}: il campo non va a capo ({shown}).'
            assert not shown['inCode'], f'{enter} su {text!r}: la riga nuova è ancora codice.'
            field.press_sequentially(typed)
            expect(stored).to_have_value(expected)
            assert plain_letters(field, typed), f'{enter} su {text!r}: la riga nuova non ha il carattere del campo.'
            # ⌘A and Delete empty the field: the line the code was on goes with it.
            field.press('ControlOrMeta+a')
            field.press('Backspace')
            expect(stored).to_have_value('')
    # A browser can carry the code's look to the new line as a style of its own, not a code (his
    # note of 2026-10-18: the letters stayed in monospace, without the green, in Vivaldi). Chromium
    # does it when two lines are joined and split again: Backspace at the start of the new line
    # brings its letters next to the code, Enter splits them off, and the letters typed there get a
    # span and a font element with the code's font, size and green.
    fill_plain(field, 'x abc')
    select(field, 2, 5)
    field.press('Meta+m')
    select(field, 5, 5)
    field.press('Enter')
    field.press_sequentially('yy')
    # Back to the start of the line with the arrow: Home does not move the caret on macOS, where
    # the check runs on Rocco's Mac (it then deleted a letter instead of joining the lines).
    field.press('ArrowLeft')
    field.press('ArrowLeft')
    field.press('Backspace')
    field.press('Enter')
    field.press_sequentially('zz')
    expect(stored).to_have_value('x `abc`\nzzyy')
    expect(field.locator('font, span[style*="font-size"], span[style*="background"]')).to_have_count(0)
    assert plain_letters(field, 'zz'), 'Dopo due righe unite e divise le lettere nuove restano in monospazio.'
    # Another browser may leave the same style on an empty new line: the line is built here as
    # such a browser leaves it, and the next letters drop the style.
    fill_plain(field, 'x abc')
    select(field, 2, 5)
    field.press('Meta+m')
    select(field, 5, 5)
    field.press('Enter')
    field.evaluate("""box => {
        const span = document.createElement('span');
        span.style.fontFamily = getComputedStyle(box.querySelector('code')).fontFamily;
        span.style.fontSize = '92%';
        span.append(document.createElement('br'));
        box.lastElementChild.replaceChildren(span);
        const caret = document.createRange();
        caret.setStart(span, 0);
        getSelection().removeAllRanges();
        getSelection().addRange(caret);
    }""")
    field.press_sequentially('yy')
    expect(stored).to_have_value('x `abc`\nyy')
    expect(field.locator('span, font')).to_have_count(0)
    assert plain_letters(field, 'yy'), 'Lo stile portato dal codice resta sulle lettere nuove.'


def plain_letters(field, letters):
    """Whether the letters typed on a new line have the field's own font and size."""
    return field.evaluate("""(box, letters) => {
        const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
        for (let text; (text = walker.nextNode());) {
            if (!text.data.includes(letters)) continue;
            const own = getComputedStyle(box), shown = getComputedStyle(text.parentElement);
            return shown.fontFamily === own.fontFamily && shown.fontSize === own.fontSize;
        }
        return false;
    }""", letters)


def check_style_keeps_selection(formatting, destination):
    """A style key on a selection keeps it for half a second, then leaves the caret after it with
    the style the text had before the first key."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    # A style key on a selection keeps it for half a second, time for a second style, and
    # then leaves the caret after it with the style the text had there before the first key
    # (his requests of 2026-10-16 and 2026-10-17). Chromium types into the bold or the code
    # before the caret, which is what the check measures.
    def settled():
        formatting.wait_for_timeout(700)
    for key, mark in [('Meta+b', '**'), ('Meta+i', '*'), ('Meta+m', '`')]:
        fill_plain(field, 'prima abc dopo')
        select(field,6,9)
        field.press(key)
        assert formatting.evaluate('getSelection().toString()') == 'abc', 'Per mezzo secondo la selezione resta.'
        settled()
        assert formatting.evaluate('getSelection().isCollapsed'), 'Dopo ' + key + ' il cursore va dopo la selezione.'
        field.press_sequentially('Z')
        expect(stored).to_have_value('prima ' + mark + 'abc' + mark + 'Z dopo')
    fill_plain(field, 'prima abc dopo')
    select(field,6,9)
    formatting.once('dialog',lambda dialog:dialog.accept(destination))
    field.press('Meta+k')
    settled()
    field.press_sequentially('Z')
    expect(stored).to_have_value('prima [abc]('+destination+')Z dopo')
    fill_plain(field, 'prima abc dopo')
    select(field,6,9)
    card.locator('[data-format="bold"]').click()
    settled()
    field.press_sequentially('Z')
    expect(stored).to_have_value('prima **abc**Z dopo')
    # Two styles in a row on the same selection, and the caret back to plain text.
    fill_plain(field, 'prima abc dopo')
    select(field,6,9)
    field.press('Meta+b')
    field.press('Meta+i')
    settled()
    field.press_sequentially('Z')
    expect(stored).to_have_value('prima ***abc***Z dopo')
    # The starting style comes back: italic or code on bold leaves bold alone.
    for key, styled in [('Meta+i', '***abc***'), ('Meta+m', '**`abc`**')]:
        fill_plain(field, 'prima abc dopo')
        select(field,6,9)
        field.press('Meta+b')
        settled()
        select(field,6,9)
        field.press(key)
        settled()
        field.press_sequentially('Z')
        expect(stored).to_have_value('prima ' + styled + '**Z** dopo')
    # A letter typed in the half second replaces the selection, and the caret stays where
    # the typing left it.
    fill_plain(field, 'prima abc dopo')
    select(field,6,9)
    field.press('Meta+b')
    field.press_sequentially('Q')
    settled()
    field.press_sequentially('R')
    expect(stored).to_have_value('prima **QR** dopo')
    # A caret without a selection keeps the old way: the style is the typing state.
    fill_plain(field, 'abc')
    select(field,3,3)
    field.press('Meta+b')
    field.press_sequentially('Z')
    expect(stored).to_have_value('abc**Z**')


def check_symbol_shortcuts(formatting):
    """The keyboard shortcuts that write the Mac's key symbols and the outcome emoji, as text or as
    inline code, read by the place of the key on an Italian keyboard."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    # The Mac's key symbols and three outcome emoji from the keyboard, with the keys Rocco
    # assigned on 2026-10-13, in the row's order: ⌘⇧C ⌘, ⌘⇧M and ⌘⇧S ⇧, ⌘⇧O and ⌘⇧A ⌥,
    # ⌘⇧Ì ⌃ (the ì key, Equal by place), ⌘⇧T ⇥ (since 2026-10-24, in place of ⌘⇧Ù →), ⌘⇧⏎ ⏎,
    # ⌘⇧X ×, ⌘⇧K ✅, ⌘⇧N ❌, ⌘⇧P ⚠️. They go in as typed letters, so ⌘Z groups them like
    # typing.
    fill_plain(field, 'tasti ')
    field.press('End')
    for combo in ['Meta+Shift+c', 'Meta+Shift+m', 'Meta+Shift+s', 'Meta+Shift+o', 'Meta+Shift+a',
                  'Meta+Shift+Equal', 'Meta+Shift+t', 'Meta+Shift+Enter',
                  'Meta+Shift+x', 'Meta+Shift+k', 'Meta+Shift+n', 'Meta+Shift+p']:
        field.press(combo)
    expect(stored).to_have_value('tasti ⌘⇧⇧⌥⌥⌃⇥⏎×✅❌⚠️')
    # ⌘⌃C wrote ⌃ until that day, and no longer does; ⌘⇧E wrote ⏎ until the same evening,
    # and no longer does, because another utility on Rocco's Mac uses it. ⌘⇧Ù wrote → until
    # 2026-10-24, and no longer does.
    field.press('Meta+Control+c')
    field.press('Meta+Shift+e')
    field.press('Meta+Shift+Backslash')
    expect(stored).to_have_value('tasti ⌘⇧⇧⌥⌥⌃⇥⏎×✅❌⚠️')
    # ⌃⌘⌥ and a letter write ⌘ and the capital letter as inline code, then a plain space, so
    # what is typed next is plain (his request of 2026-10-14, choice B1).
    fill_plain(field, 'vedi ')
    field.press('End')
    field.press('Meta+Control+Alt+c')
    field.press('x')
    expect(stored).to_have_value('vedi `⌘C` x')
    # The space bar's symbol (his request of 2026-10-16): ⌘⇧␣ writes ␣ as text, ⌃⌘⇧␣ as
    # inline code followed by a plain space.
    fill_plain(field, 'tasto ')
    field.press('End')
    field.press('Meta+Shift+Space')
    expect(stored).to_have_value('tasto ␣')
    fill_plain(field, 'premi ')
    field.press('End')
    field.press('Control+Meta+Shift+Space')
    field.press('x')
    expect(stored).to_have_value('premi `␣` x')
    # The tab key's symbol (his request of the same day): ⌘⌥⇥ writes ⇥ as text.
    fill_plain(field, 'tasto ')
    field.press('End')
    field.press('Meta+Alt+Tab')
    expect(stored).to_have_value('tasto ⇥')
    # The other keys of an Italian ISO keyboard he asked for, read by place, and with ⇧ the
    # shortcut gets ⌘⇧ (his requests of the same day). The key left of 1 is \ under both
    # of the names macOS can report for it.
    italian = [('Quote', 'À'), ('BracketLeft', 'È'), ('Equal', 'Ì'), ('Semicolon', 'Ò'),
               ('Backslash', 'Ù'), ('Minus', "'"), ('BracketRight', '+'), ('Backquote', '\\'),
               ('IntlBackslash', '\\'), ('Comma', ','), ('Period', '.'), ('Slash', '-')]
    # Playwright has no IntlBackslash key: that one is a keydown dispatched on the field,
    # which goes through the same handler.
    dispatch = '''(field, shift) => field.dispatchEvent(new KeyboardEvent('keydown', {
        key: '<', code: 'IntlBackslash', metaKey: true, ctrlKey: true, altKey: true,
        shiftKey: shift, bubbles: true, cancelable: true}))'''
    # The digits write ⌘0 to ⌘9 (his request of 2026-10-16).
    digits = [('Digit' + digit, digit) for digit in '0123456789']
    for code, shown in italian + [('KeyC', 'C')] + digits:
        for shift, prefix in [('', '⌘'), ('Shift+', '⌘⇧')]:
            fill_plain(field, 'vedi ')
            field.press('End')
            if code == 'IntlBackslash':
                field.evaluate(dispatch, bool(shift))
            else:
                field.press('Meta+Control+Alt+' + shift + code)
            field.press('x')
            expect(stored).to_have_value('vedi `' + prefix + shown + '` x')


def check_symbol_row(formatting):
    """The row of symbols over Altro on a desktop: order, tooltips, square keys with their sizes
    and lifts, and a click that writes in the field being written in."""
    from playwright.sync_api import expect
    card = formatting.locator('.test').first
    field = card.locator('.rich-editor')
    stored = card.locator('.comment')
    # The row of symbols over Altro, on desktop (his mockup of 2026-10-13): ten keys in the
    # mockup's order, the tooltip only the shortcuts, four spaces apart, and a click
    # writes the symbol where the caret is, here a proof card's field and not Altro.
    row = formatting.locator('#extra-section > .symbol-keys button')
    expect(row).to_have_text(['⌘', '⇧', '⌥', '⌃', '⇥', '⏎', '×', '✅', '❌', '⚠'])
    gap = ' ' * 4
    assert [row.nth(index).get_attribute('title') for index in range(10)] == [
        '⌘⇧C', '⌘⇧M' + gap + '⌘⇧S', '⌘⇧O' + gap + '⌘⇧A', '⌘⇧Ì', '⌘⇧T', '⌘⇧⏎',
        '⌘⇧X', '⌘⇧K', '⌘⇧N', '⌘⇧P']
    # The keys are square (his request of the same evening). His requests of 2026-10-14: the
    # × is 28.8px, 20% larger than the others, with its box of text 1.55px above the key's
    # centre; the three emoji are 19.2px, 20% smaller, at 85% opacity on the symbol alone,
    # with their box of text 0.57px below, and the ❌ 15% smaller again, 16.32px, with its
    # box 0.64px below; the others' sit on the centre. The ink moves in whole-pixel steps,
    # and those lifts put the ink of the ×, ✅ and ⚠️ 0.36px below the centre and that of the
    # ❌ 0.48px below, as feedback.css says.
    sizes = ['24px'] * 6 + ['28.8px', '19.2px', '16.32px', '19.2px']
    lifts = [0] * 6 + [1.55, -0.57, -0.64, -0.57]
    for index in range(10):
        key_box = row.nth(index).evaluate("""(key) => {
            const box = key.getBoundingClientRect();
            const range = document.createRange();
            range.selectNodeContents(key);
            const text = range.getBoundingClientRect();
            return {width: box.width, height: box.height, size: getComputedStyle(key).fontSize,
                    opacity: key.firstElementChild && getComputedStyle(key.firstElementChild).opacity,
                    border: getComputedStyle(key).opacity,
                    lift: (box.top + box.height / 2) - (text.top + text.height / 2)};
        }""")
        assert abs(key_box['width'] - key_box['height']) < 0.5, key_box
        assert abs(key_box['lift'] - lifts[index]) < 0.05, (index, key_box)
        assert key_box['size'] == sizes[index], (index, key_box)
        assert key_box['opacity'] == ('0.85' if index >= 7 else '1'), (index, key_box)
        assert key_box['border'] == '1', (index, key_box)
    assert formatting.evaluate("document.querySelector('#extra-section > .symbol-keys').getBoundingClientRect().bottom <= document.querySelector('#notes-editor').getBoundingClientRect().top")
    fill_plain(field, 'ab')
    select(field, 1, 1)
    row.nth(6).click()
    expect(stored).to_have_value('a×b')
    assert field.evaluate('(box) => box === document.activeElement'), 'Il campo resta quello in cui si scriveva.'
    expect(formatting.locator('#notes')).not_to_have_value(re.compile('×'))


def check_editor_layout(formatting):
    """At four widths: no horizontal scroll, fields at least 200px tall and resizable, the format
    keys under each field, and pressed keys readable in both themes."""
    for width in [320,390,800,1280]:
        formatting.set_viewport_size({'width':width,'height':900})
        assert formatting.evaluate('document.documentElement.scrollWidth <= innerWidth')
        for editor in formatting.locator('.rich-editor').all():
            box = editor.bounding_box()
            if box is None:
                continue  # editors in the hidden Altro overlay
            assert box['height'] >= 200
            assert editor.evaluate('(el)=>getComputedStyle(el).resize') == 'vertical'
            # A label's field takes plain text: under it there is only the key that puts the
            # proposal back.
            if editor.evaluate("(el) => Boolean(el.closest('.label-card'))"):
                keys = editor.evaluate("(el) => [...el.parentElement.querySelectorAll('button')].map((key) => [key.className, key.getBoundingClientRect().top >= el.getBoundingClientRect().bottom - 1])")
                assert keys == [['label-reset', True]], (width, keys)
                continue
            # Format controls sit outside the field, bottom-right of its block, every width.
            place = editor.evaluate('''(el) => {
                const bar = el.parentElement.querySelector('.format-toolbar');
                const eb = el.getBoundingClientRect();
                const tb = bar.getBoundingClientRect();
                const overlap = tb.top < eb.bottom - 1 && tb.bottom > eb.top + 1 && tb.left < eb.right - 1 && tb.right > eb.left + 1;
                return {
                    below: tb.top >= eb.bottom - 1,
                    insetRight: Math.abs(eb.right - tb.right),
                    overlap,
                };
            }''')
            assert place['below'] and not place['overlap'] and place['insetRight'] < 8, (width, place)
        if width in (390, 1280):
            pressed = formatting.evaluate('''() => {
              const root = document.documentElement;
              const previous = root.getAttribute('data-theme');
              const bold = document.querySelector('article.test [data-format="bold"]');
              const italic = document.querySelector('article.test [data-format="italic"]');
              bold.setAttribute('aria-pressed', 'true');
              italic.setAttribute('aria-pressed', 'true');
              const lum = (c) => {
                const parts = c.match(/[\\d.]+/g).slice(0, 3).map(Number);
                const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
                const [r, g, b] = parts.map(f);
                return 0.2126 * r + 0.7152 * g + 0.0722 * b;
              };
              const ratio = (a, b) => {
                const hi = Math.max(lum(a), lum(b));
                const lo = Math.min(lum(a), lum(b));
                return (hi + 0.05) / (lo + 0.05);
              };
              const out = {};
              for (const theme of ['light', 'dark']) {
                root.setAttribute('data-theme', theme);
                const bcs = getComputedStyle(bold);
                const ics = getComputedStyle(italic);
                out[theme] = {
                  bold: ratio(bcs.color, bcs.backgroundColor),
                  italic: ratio(ics.color, ics.backgroundColor),
                };
              }
              if (previous) root.setAttribute('data-theme', previous);
              bold.removeAttribute('aria-pressed');
              italic.removeAttribute('aria-pressed');
              return out;
            }''')
            for theme, ratios in pressed.items():
                assert ratios['bold'] >= 4.5 and ratios['italic'] >= 4.5, (width, theme, ratios)


def check_touch_formatting(browser, url, errors):
    """On a phone the row of symbols is hidden, and a tap on Grassetto formats the selection."""
    from playwright.sync_api import expect
    touch_context = browser.new_context(is_mobile=True,has_touch=True,viewport={'width':390,'height':844})
    touch = touch_context.new_page()
    touch.on('pageerror', lambda e: errors.append(str(e)))
    touch.goto(url)
    expect(touch.locator('#save')).to_be_enabled()
    touch_field = touch.locator('.test .rich-editor').first
    # The row of symbols is a desktop row: a phone has no ⌘ to learn the shortcuts with.
    expect(touch.locator('#extra-section > .symbol-keys')).to_be_hidden()
    touch_field.fill('mobile')
    select(touch_field,0,6)
    touch.locator('.test').first.locator('[data-format="bold"]').tap()
    expect(touch.locator('.comment').first).to_have_value('**mobile**')
    expect(touch_field.locator('b,strong')).to_have_text('mobile')
    touch_context.close()


def check_formatting(browser, url, data, errors, temporary):
    """The comment fields: formatting, shortcuts, symbols, layout, and the same on a phone."""
    from playwright.sync_api import expect
    formatting_context = browser.new_context(permissions=['clipboard-read','clipboard-write'])
    formatting = formatting_context.new_page()
    formatting.on('pageerror', lambda e: errors.append(str(e)))
    formatting.goto(url)
    expect(formatting.locator('#save')).to_be_enabled()
    destination = url.rsplit('/',1)[0]+'/example.html'
    check_bold_italic_and_links(formatting, destination, data, temporary)
    check_line_breaks_and_paste(formatting, destination)
    check_style_undo_and_code(formatting)
    check_enter_leaves_code(formatting)
    check_code_inserted_leaves_plain(formatting)
    check_style_keeps_selection(formatting, destination)
    check_symbol_shortcuts(formatting)
    check_symbol_row(formatting)
    check_editor_layout(formatting)
    check_touch_formatting(browser, url, errors)
    formatting_context.close()


def check_intro_and_notes(page):
    """No summary line under the title, no focus ring, the system font after Roboto, the emoji font
    served by the page, and inline code in Altro split by the key."""
    from playwright.sync_api import expect
    # The download row follows the title: the line that repeated the round under it is gone from
    # the three DFs (Rocco's choice Riepilogo-01, 2026-11-08; docs/Removed.md).
    expect(page.locator('.intro-summary')).to_have_count(0)
    # No coloured ring around the field being written in.
    page.locator('#notes-editor').focus()
    assert page.locator('#notes-editor').evaluate('(el)=>getComputedStyle(el).outlineStyle') == 'none'
    # A symbol Roboto lacks (⏎, ◨) is drawn by the system font, the same in every field: with
    # Arial next, the Mac picked a font per neighbour, and one ⏎ had two shapes (his note of
    # 2026-10-13, choice A1).
    family = page.locator('#notes-editor').evaluate('(el)=>getComputedStyle(el).fontFamily')
    assert family.startswith('Roboto, "Noto Color Emoji", system-ui'), family
    # Emoji come from Google's Noto Color Emoji, served by the page (his request of
    # 2026-10-13): the slice with ✅ loads, and it is one of the files in assets/noto-emoji.
    page.locator('#notes-editor').evaluate("(el) => { el.textContent = '✅'; }")
    loaded = page.evaluate("async () => { await document.fonts.load('16px \"Noto Color Emoji\"', '✅'); return [...document.fonts].filter((f) => f.family.replace(/\"/g, '') === 'Noto Color Emoji' && f.status === 'loaded').length; }")
    assert loaded >= 1, loaded
    page.locator('#notes-editor').evaluate("(el) => { el.replaceChildren(); el.dispatchEvent(new Event('input', {bubbles: true})); }")
    # Inline code is rendered in the editor, like bold: a <code> node, and backticks in
    # what is saved.
    page.locator('#notes-editor').press('End')
    page.locator('#extra-section [data-format="code"]').click()
    expect(page.locator('#notes-editor code')).to_have_text('codice')
    assert page.locator('#notes').input_value().endswith('`codice`'), page.locator('#notes').input_value()
    # With the caret inside the code, the key splits it there, and what is typed next is
    # plain (until 2026-10-13 it took the code off the whole word: his note of that day).
    page.evaluate("""() => { const code = document.querySelector('#notes-editor code');
        const range = document.createRange(); range.setStart(code.firstChild, 2); range.collapse(true);
        const selection = window.getSelection(); selection.removeAllRanges(); selection.addRange(range); }""")
    page.locator('#extra-section [data-format="code"]').click()
    expect(page.locator('#notes-editor code')).to_have_text(['co', 'dice'])
    assert page.locator('#notes').input_value().endswith('`codice`'), page.locator('#notes').input_value()
    page.evaluate("() => { const box = document.querySelector('#notes-editor'); box.replaceChildren(); box.dispatchEvent(new Event('input', {bubbles: true})); }")


def check_desktop_columns_and_page_keys(page):
    """On a desktop Prossimi passi follows the last card and ends with Altro, and ⌘ or ⌃ with the
    arrows go to the top and the bottom of the page."""
    # Desktop: Prossimi passi follows the last card at the cards' own 18px, and at the
    # end of the page it ends where Altro ends.
    page.set_viewport_size({'width': 1280, 'height': 900})
    steps = page.locator('.feedback-columns > .next-steps')
    # The last one shown: without an archive (a product's first rounds) the hidden labels close
    # the column.
    last_card = page.locator('.feedback-primary > section:visible').last
    assert abs(steps.bounding_box()['y'] - (last_card.bounding_box()['y'] + last_card.bounding_box()['height']) - 18) < 1.5
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(200)
    altro_bottom = page.locator('#extra-section').evaluate('(el)=>el.getBoundingClientRect().bottom')
    steps_bottom = steps.evaluate('(el)=>el.getBoundingClientRect().bottom')
    assert abs(altro_bottom - steps_bottom) < 1.5, (altro_bottom, steps_bottom)
    # Cmd+Up and Cmd+Down go to the top and the bottom of the page, outside the fields.
    page.locator('h1').click()
    page.keyboard.press('Meta+ArrowUp')
    page.wait_for_function("window.scrollY === 0")
    page.keyboard.press('Meta+ArrowDown')
    page.wait_for_function("Math.abs(window.scrollY + innerHeight - document.documentElement.scrollHeight) < 2")
    page.keyboard.press('Control+ArrowUp')
    page.wait_for_function("window.scrollY === 0")


def check_altro_commands(page, data):
    """The row of Altro's six commands and the format row split in half, at four widths."""
    from playwright.sync_api import expect
    page.set_viewport_size({'width': 390, 'height': 900})
    assert page.locator('.test').count() == len(data['items'])
    assert page.locator('.decision, #decisions').count() == 0
    # Consegna lives in the Altro row: no overlay, no opener, no summary field.
    assert page.locator('#delivery-overlay, #open-delivery, #summary').count() == 0
    assert page.locator('.browse-label').count() == 0
    expected = ['Azzera tutto', 'Copia il riepilogo', 'Esporta', 'Importa', 'Salva', 'Invia']
    near = lambda a, b: abs(a - b) < 1
    for width in [320, 390, 800, 1280]:
        page.set_viewport_size({'width': width, 'height': 900})
        row = page.locator('#extra-section .altro-commands')
        controls = row.locator(':scope > .command')
        assert [c.get_attribute('title') for c in controls.all()] == expected, width
        row_box = row.bounding_box()
        boxes = [c.bounding_box() for c in controls.all()]
        # Six equal buttons fill the row, on one line.
        assert near(boxes[0]['x'], row_box['x']) and near(boxes[-1]['x'] + boxes[-1]['width'], row_box['x'] + row_box['width']), width
        assert all(near(b['width'], boxes[0]['width']) and near(b['y'], boxes[0]['y']) for b in boxes), width
        # The format row splits exactly in half: attach left, the four format buttons right.
        halves = page.locator('#extra-section .altro-halves')
        cluster_box = halves.bounding_box()
        attach = halves.locator('.altro-attach').bounding_box()
        tools = halves.locator('.format-toolbar').bounding_box()
        assert near(attach['width'], tools['width']) and near(attach['x'], cluster_box['x']), (width, attach, tools)
        assert near(tools['x'] + tools['width'], cluster_box['x'] + cluster_box['width']), width
        formats = [b.bounding_box() for b in halves.locator('.format-toolbar button').all()]
        assert len(formats) == 4 and all(near(b['width'], formats[0]['width']) for b in formats), width
        assert near(formats[-1]['x'] + formats[-1]['width'], tools['x'] + tools['width']), width
        # Every format glyph keeps its 24px: on a phone the italic, code and link icons
        # shrank to 16px in 38px keys, and only bold looked right (2026-10-05).
        glyphs = [s.bounding_box()['width'] for s in halves.locator('.format-toolbar svg').all()]
        assert all(near(g, 24) for g in glyphs), (width, glyphs)
        assert near(cluster_box['width'], row_box['width']), width


def key_row(row, frame, *selectors):
    """Six equal keys, 42px high, side by side in their order, filling the width of the frame."""
    boxes = [row.locator(selector).bounding_box() for selector in selectors]
    assert len(boxes) == 6 and all(boxes), boxes
    assert all(abs(b['y'] - boxes[0]['y']) < 1 and abs(b['width'] - boxes[0]['width']) < 1 and abs(b['height'] - 42) < 1 for b in boxes), boxes
    assert abs(boxes[0]['x'] - frame['x']) < 1 and abs(boxes[-1]['x'] + boxes[-1]['width'] - frame['x'] - frame['width']) < 1, (boxes, frame)
    assert all(boxes[i]['x'] < boxes[i + 1]['x'] for i in range(5)), boxes
    return boxes


def check_altro_overlay(page):
    """The long press on Salva: on a desktop it only saves, on a phone it opens Altro, whose panel
    fits above the keyboard with two rows of keys, holds the page still and works."""
    from playwright.sync_api import expect
    fab = page.locator('#floating-save')
    # Desktop: a long press on Salva only saves; the Consegna overlay is gone.
    page.set_viewport_size({'width': 1280, 'height': 900})
    hold(page, fab)
    expect(page.locator('#altro-overlay')).to_be_hidden()
    # Mobile: a long press on Salva or on the arrow opens Altro, with the six commands.
    page.set_viewport_size({'width': 390, 'height': 900})
    for button in [fab, page.locator('#first-empty')]:
        hold(page, button)
        expect(page.locator('#altro-overlay')).to_be_visible()
        expect(page.locator('#altro-overlay .altro-commands > .command')).to_have_count(6)
        assert page.locator('#altro-overlay [id="save"], #altro-overlay [id="import"]').count() == 0
        page.locator('#altro-overlay-close').click()
        expect(page.locator('#altro-overlay')).to_be_hidden()
    # Measured on the user's phone with its tall keyboard: about 368px stay visible above
    # it. Since 2026-10-06 (his request) the field starts at the top of the panel, with
    # no title, and the field and both rows of keys fit in those 368px.
    page.set_viewport_size({'width': 412, 'height': 800})
    hold(page, fab)
    assert page.locator('#altro-overlay h2').count() == 0
    panel_box = page.locator('.altro-overlay-panel').bounding_box()
    field_box = page.locator('#notes-mobile-editor').bounding_box()
    assert abs(field_box['y'] - panel_box['y']) < 1, (field_box, panel_box)
    assert abs(field_box['height'] - 269) < 1, field_box
    format_box = page.locator('.altro-overlay-panel .format-actions').bounding_box()
    assert format_box['y'] + format_box['height'] <= 368, format_box
    # Two rows of six equal keys over the whole width, both visible, 42px each, in his
    # order (2026-10-06): Invia, Link, Codice, Grassetto, Corsivo, Allega; then Azzera
    # tutto, Copia, Esporta, Importa, Salva, Chiudi.
    row = page.locator('.altro-overlay-panel .format-actions')
    assert row.locator('.altro-row-delivery, .altro-row-back').count() == 0
    first_row = key_row(row, format_box, '[data-command="send"]', '[data-format="link"]', '[data-format="code"]', '[data-format="bold"]', '[data-format="italic"]', '.altro-attach')
    second_row = key_row(row, format_box, '[data-command="reset"]', '[data-command="copy"]', '[data-command="export"]', '[data-command="import"]', '[data-command="save"]', '.altro-row-close')
    assert second_row[0]['y'] > first_row[0]['y'] + 40, (first_row, second_row)
    # Chiudi in the row replaces the old bottom close key.
    assert page.locator('.altro-overlay-close-thumb').count() == 0
    row.locator('.altro-row-close').click()
    expect(page.locator('#altro-overlay')).to_be_hidden()
    hold(page, fab)
    # Dragging on the overlay does not scroll the page under it.
    page.evaluate("window.scrollTo(0, 300)")
    before = page.evaluate("window.scrollY")
    page.mouse.move(200, 150)
    page.mouse.wheel(0, 400)
    page.wait_for_timeout(300)
    assert page.evaluate("window.scrollY") == before, (before, page.evaluate("window.scrollY"))
    # No focus ring around the field in the overlay.
    page.locator('#notes-mobile-editor').focus()
    assert page.locator('#notes-mobile-editor').evaluate('(el)=>getComputedStyle(el).outlineStyle') == 'none'
    page.locator('#altro-overlay-close').click()
    page.set_viewport_size({'width': 390, 'height': 900})
    # The service line is discreet on mobile: 12px, centred, at 70%.
    saved_style = page.locator('#saved').evaluate('(el)=>{const c=getComputedStyle(el);return [c.fontSize,c.textAlign,c.opacity]}')
    assert saved_style == ['12px', 'center', '0.7'], saved_style
    # Android paints no tap rectangle over what the finger touches.
    assert page.evaluate("getComputedStyle(document.documentElement).webkitTapHighlightColor") == 'rgba(0, 0, 0, 0)'
    # The overlay's copy of the commands is wired: its Copia reports, from an empty message.
    hold(page, fab)
    page.evaluate("document.querySelector('#action-message').textContent = ''")
    page.locator('#altro-overlay [data-command="copy"]').click()
    expect(page.locator('#action-message')).to_have_text(re.compile('Riepilogo copiato|appunti'))
    # One keyboard handler: Escape closes Altro, and T switches the theme outside the fields only
    # (check_theme_key_and_devices).
    page.keyboard.press('Escape')
    expect(page.locator('#altro-overlay')).to_be_hidden()


def check_theme_key_and_devices(page):
    """T switches the theme outside the fields only, and the devices are edited in their modal."""
    from playwright.sync_api import expect
    page.locator('h1').click()
    theme = page.evaluate("document.documentElement.dataset.theme")
    page.keyboard.press('t')
    assert page.evaluate("document.documentElement.dataset.theme") != theme, 'T non cambia il tema.'
    page.keyboard.press('t')
    assert page.evaluate("document.documentElement.dataset.theme") == theme
    # The devices live on the download row and change in a modal (the user's request for AIV,
    # 2026-10-06): OK writes them, Annulla leaves them as they were.
    expect(page.locator('#device')).to_be_hidden()
    # On a phone (his mockup, 2026-10-06) no modifica line: the device row is half
    # transparent, fades out on the right, and has its own icon, which opens the modal
    # with the caret in the field.
    expect(page.locator('#devices-edit')).to_be_hidden()
    # Since his request of the same evening: the text at 70%, the icons smaller (20px) and at
    # 22.5% of the row's muted ink, which over the page gives about #d4d8d2, and not clipped
    # by the buttons' rounded corners.
    row_style = page.locator('.device-row').first.evaluate("""(el)=>{const t=getComputedStyle(el.querySelector('.device-shown')),
      b=getComputedStyle(el.querySelector('button.device-edit'));
      return [getComputedStyle(el).opacity,t.opacity,(t.maskImage||t.webkitMaskImage).includes('linear-gradient'),
        b.opacity,b.width,b.borderTopLeftRadius,b.backgroundColor===getComputedStyle(el).color]}""")
    assert row_style == ['1','0.7',True,'0.225','20px','0px',True], row_style
    # A long device name fades before the icon and never pushes the row off the screen.
    page.evaluate("document.querySelector('#device-shown').textContent='Un nome molto lungo del primo dispositivo, con il modello, la versione del sistema e altro testo'")
    row_right = page.locator('.device-row').first.evaluate('(el)=>el.getBoundingClientRect().right')
    assert row_right <= 390 - 15, row_right
    page.evaluate("syncDevices()")
    # The icon moves right by the empty part of its canvas, so its ink ends where the row does.
    first_icon = page.locator(P['edit']).bounding_box()
    first_row = page.locator('.device-row').first.bounding_box()
    assert abs(first_icon['x'] + first_icon['width'] - P['ink'] * 20 - (first_row['x'] + first_row['width'])) <= 0.5, (first_icon, first_row)
    page.locator(P['edit']).click()
    expect(page.locator('#devices-dialog')).to_be_visible()
    expect(page.locator('#device')).to_be_focused()
    page.keyboard.press('t')
    assert page.evaluate("document.documentElement.dataset.theme") == theme, 'T cambia il tema mentre si scrive.'
    expect(page.locator('#device')).to_have_value(re.compile('t$'))
    page.locator('#device').fill('Dispositivo del modale')
    page.locator('#devices-cancel').click()
    expect(page.locator('#devices-dialog')).to_be_hidden()
    expect(page.locator('#device-shown')).to_have_text('non indicato')
    page.locator(P['edit']).click()
    expect(page.locator('#device')).to_have_value('')
    page.locator('#device').fill('Dispositivo del modale')
    page.locator('#devices-ok').click()
    expect(page.locator('#devices-dialog')).to_be_hidden()
    expect(page.locator('#device-shown')).to_have_text('Dispositivo del modale')
    assert page.evaluate('draft.device') == 'Dispositivo del modale'
    page.locator(P['edit']).click()
    page.locator('#device').fill('')
    page.locator('#devices-ok').click()
    if P.get('tablet'):
        check_tablet(page)


def check_tablet(page):
    """The second device of the Android DFs (AIV's tablet): its own row, an icon whose ink ends where the row
    does and that opens the dialog with the caret in its field, and the optional `tablet` key of
    the draft, written on OK only and kept apart from `device`."""
    from playwright.sync_api import expect
    edit, ink = P['tablet']
    assert page.locator('.device-row').count() == 2
    page.evaluate("document.querySelector('#tablet-shown').textContent='Xiaomi Pad 6 Tablet 11 pollici, Android 14 / HyperOS 2.0.16.0 e altro testo'")
    assert page.locator('.device-row').nth(1).evaluate('(el)=>el.getBoundingClientRect().right') <= 390 - 15
    page.evaluate("syncDevices()")
    icon = page.locator(edit).bounding_box()
    row = page.locator('.device-row').nth(1).bounding_box()
    assert abs(icon['x'] + icon['width'] - ink * 20 - (row['x'] + row['width'])) <= 0.5, (icon, row)
    page.locator(edit).click()
    expect(page.locator('#devices-dialog')).to_be_visible()
    expect(page.locator('#tablet')).to_be_focused()
    page.locator('#tablet').fill('Tablet del modale')
    page.locator('#devices-cancel').click()
    expect(page.locator('#tablet-shown')).to_have_text('non indicato')
    page.locator(edit).click()
    expect(page.locator('#tablet')).to_have_value('')
    page.locator('#tablet').fill('Tablet del modale')
    page.locator('#devices-ok').click()
    expect(page.locator('#tablet-shown')).to_have_text('Tablet del modale')
    assert page.evaluate('draft.tablet') == 'Tablet del modale' and page.evaluate('draft.device') == ''
    assert 'Tablet: Tablet del modale' in page.evaluate('summary()')
    page.locator(edit).click()
    page.locator('#tablet').fill('')
    page.locator('#devices-ok').click()


def check_download_row(page, data):
    """A row with a label and links (AIV's, the user's requests of 2026-11-02, Rimando, and of
    2026-11-10): one line on any screen, the label as plain text, then the links (AIV's GitHub
    straight to the round's APK, Play Store to AIV Play's page) and the checkbox. Where the row
    does not fit, the label goes and the links stay on the row. The row of links above Altro
    (2026-11-06) is gone, and on a desktop Altro starts level with the first card, measured with
    the boxes. A product with one link or a line of text has nothing to measure here."""
    from playwright.sync_api import expect
    if not P.get('links'):
        return
    assert page.locator('a[href^="https://roccobot.github.io/design"]').count() == 0, 'Il link al design system è ancora nella pagina.'
    assert 'Design System' not in page.locator('body').inner_text(), 'La pagina scrive ancora Design System.'
    assert page.locator('.release-links').count() == 0, 'La riga dei link sopra Altro è ancora nella pagina.'
    source = page.locator('.intro-install > .install-source')
    expect(source.locator('.install-verb')).to_have_text(P['verb'])
    assert source.locator('.install-verb a').count() == 0 and source.evaluate('(e) => e.firstElementChild.tagName') == 'SPAN', 'L\'etichetta della riga non è testo semplice.'
    links = source.locator(':scope > a')
    expect(links).to_have_text([text for text, _ in P['links']])
    for i, (_, href) in enumerate(P['links']):
        expect(links.nth(i)).to_have_attribute('href', href.format(version=data['version']))
    for i in range(len(P['links'])):
        expect(links.nth(i)).to_have_attribute('target', '_blank')
        expect(links.nth(i)).to_have_attribute('rel', 'noopener noreferrer')
    expect(page.locator('.installed-check')).to_have_text('installata')
    middle = lambda el: el.evaluate('(e) => Math.round(e.getBoundingClientRect().top + e.getBoundingClientRect().height / 2)')
    for width in [300, 360, 390, 412, 900, 1100, 1280, 1920]:
        page.set_viewport_size({'width': width, 'height': 900})
        page.evaluate('window.scrollTo(0, 0)')
        page.wait_for_timeout(100)
        # One line: the two links and the checkbox share their middle, at every width.
        check = middle(page.locator('.installed-check'))
        for i in range(len(P['links'])):
            assert abs(middle(links.nth(i)) - check) <= 2, (width, i, middle(links.nth(i)), check)
        # The whole text, measured with the label shown: it is cut only when it does not fit.
        fits = page.evaluate("""() => { const row = document.querySelector('.intro-install');
            const short = row.classList.contains('is-short'); row.classList.remove('is-short');
            const fits = row.lastElementChild.getBoundingClientRect().top < row.firstElementChild.getBoundingClientRect().bottom;
            row.classList.toggle('is-short', short); return fits; }""")
        shown = source.evaluate('(el) => el.innerText.replace(/\\s+/g, " ").trim()')
        names = ' '.join(text for text, _ in P['links'])
        assert shown == (P['verb'] + ' ' + names if fits else names), (width, shown)
        # AIV's whole row fits from about 340px: 300px still exercises the short one.
        if width <= 300:
            assert not fits, f'A {width}px la riga intera entra: la prova non esercita la riga corta.'
        if width >= P['fits_from']:
            assert fits, f'A {width}px la riga intera non entra.'
        if width >= 1100:
            # Altro level with the first card (his note of 2026-11-10: no step between the two).
            tops = page.evaluate("""() => [document.querySelector('#extra-section'), document.querySelector('.card.test')]
                .map((el) => el.getBoundingClientRect().top)""")
            assert abs(tops[0] - tops[1]) < 1, (width, tops)


def check_platform_switch(page, switch):
    """The link to the other platform's DF of the same product (Aomidori's, round 1.0.5): on a desktop
    it starts over the test column, on a phone it is hidden."""
    from playwright.sync_api import expect
    link_to_other = switch.locator('a.df-other-platform')
    expect(link_to_other).to_have_attribute('href', P['other'][1])
    expect(link_to_other).to_have_text(P['other'][0])
    expect(switch.locator(':scope > span[aria-hidden="true"]')).to_have_text('→')
    switch_box = switch.bounding_box()
    card_box = page.locator('.test').first.bounding_box()
    assert 0 <= switch_box['x'] - card_box['x'] <= 6, (switch_box, card_box)
    page.set_viewport_size({'width': 390, 'height': 850})
    expect(switch).to_be_hidden()
    page.set_viewport_size({'width': 1280, 'height': 900})


def check_desktop_intro(page, data):
    """On a desktop: the devices on the download row, the other platform's link when the product has
    one and no other link, the wheel over Altro, the download row, the first test right after the
    strip, and the theme's icon before the title."""
    from playwright.sync_api import expect
    # Desktop: the install row, the checkbox and the devices share one row, the devices on
    # the right; the page goes from the strip straight to the first test.
    page.set_viewport_size({'width': 1280, 'height': 900})
    # On a desktop the small modifica stays, and the row icons do not show.
    expect(page.locator('#devices-edit')).to_be_visible()
    expect(page.locator(P['edit'])).to_be_hidden()
    # Since 2026-11-06 no DF links to Aomidori Flex's changelog or to the design system (Rocco's
    # request, card 'Ritocco: aggiornamenti ai tre DF'). The only other link is to the opposite
    # platform's document of the same product (Aomidori's round 1.0.5).
    switch = page.locator('.intro-actions .df-platform-switch')
    if P.get('other'):
        check_platform_switch(page, switch)
    else:
        expect(switch).to_have_count(0)
    assert page.locator('.intro-actions a:not(.install-source, .install-source a, .df-other-platform)').count() == 0, 'La riga di download ha ancora un link.'
    gone = page.evaluate("""() => [...document.querySelectorAll('[href]')].map((el) => el.getAttribute('href'))
        .filter((href) => href.includes('aomidori_flex_changelog') || href.includes('roccobot.github.io/design'))""")
    assert not gone, ('Il DF ha ancora i link alla Flex o al Design System.', gone)
    # A wheel over Altro never scrolls the page (his request, 2026-10-06), not even
    # where Altro has nothing to scroll.
    page.evaluate('window.scrollTo(0, 300)')
    before = page.evaluate('window.scrollY')
    altro_box = page.locator('#extra-section').bounding_box()
    page.mouse.move(altro_box['x'] + altro_box['width'] / 2, altro_box['y'] + 40)
    page.mouse.wheel(0, 600)
    page.wait_for_timeout(300)
    assert page.evaluate('window.scrollY') == before, 'La rotella sopra Altro scorre la pagina.'
    page.evaluate('window.scrollTo(0, 0)')
    link = page.locator('.intro-install > .install-source').bounding_box()
    devices = page.locator('.devices').bounding_box()
    assert abs(link['y'] + link['height'] / 2 - devices['y'] - devices['height'] / 2) < 4, (link, devices)
    assert devices['x'] + devices['width'] > 1280 - 30, devices
    # The round's build: Difform's full version on its GitHub releases, AIV's APK and Play Store
    # (check_download_row), Aomidori Android's APK; the Mac's Aomidori is in TestFlight (Sportello,
    # 2026-10-19), which has no link to a build for an internal tester, so its header names it as text.
    source = page.locator('.intro-install > .install-source')
    if P.get('links'):
        expect(source.locator(':scope > a').first).to_have_attribute('href', P['links'][0][1].format(version=data['version']))
    else:
        expect(source).to_have_text(P['install'].format(version=data['version']))
    if P.get('href'):
        assert (source.get_attribute('href') or '').startswith(P['href']), source.get_attribute('href')
    elif not P.get('links'):
        assert page.locator('.intro-install a').count() == 0, 'L\'intestazione ha ancora un link di download.'
    # The tests come first in the main column. Since 6.29 (H13) their section opens with a
    # heading for screen readers only, so the first card is the first one of the list.
    assert page.evaluate("document.querySelector('.feedback-primary').firstElementChild.matches('section.tests') && document.querySelector('#tests').firstElementChild.classList.contains('test')")
    assert page.locator('text=Prove sui dispositivi').count() == 0 and page.locator('#answered').count() == 0
    # The title starts with the icon of the theme in use, as in his mockup of 2026-10-10:
    # a square 1.1167em wide, 1.5px left of the lines below, 24.5px from the ink of the F,
    # centred on the capitals, and the title's line no taller than without it.
    title = page.evaluate("""async()=>{await document.fonts.ready;const h=document.querySelector('h1');const c=getComputedStyle(h);const size=parseFloat(c.fontSize);
        const img=[...h.querySelectorAll('img')].find(i=>getComputedStyle(i).display!=='none');const inset=parseFloat(getComputedStyle(img).getPropertyValue('--df-icon-inset'))||0;
        const b=img.getBoundingClientRect();const pad=b.width*inset;const square={left:b.left+pad,right:b.right-pad,top:b.top+pad,bottom:b.bottom-pad};
        const x=document.createElement('canvas').getContext('2d');x.font=c.fontWeight+' '+c.fontSize+' '+c.fontFamily;const m=x.measureText(h.querySelector('.df-title').textContent[0]);
        const text=h.querySelector('.df-title:not([hidden]),.df-title-short:not([hidden])');const r=document.createRange();r.selectNodeContents(text);const t=r.getBoundingClientRect();
        const capCentre=t.top+m.fontBoundingBoxAscent-m.actualBoundingBoxAscent/2;
        return {size,theme:img.className,width:(square.right-square.left)/size,left:square.left-document.querySelector('.intro-install').getBoundingClientRect().left,
            gap:t.left+m.actualBoundingBoxLeft*-1-square.right,centre:(square.top+square.bottom)/2-capCentre,height:h.getBoundingClientRect().height/size}}""")
    assert 'df-icon-light' in title['theme'], title
    assert abs(title['width'] - 1.1167) < 0.01, title
    assert -2.25 <= title['left'] <= -0.75, title
    # 24.5px at the title's size, 60px at 1280px, to the ink of the name's first letter.
    assert abs(title['gap'] - 24.5 * title['size'] / 60) <= 1, title
    assert abs(title['centre']) <= 1.5, title
    assert abs(title['height'] - 1.08) < 0.01, title
    page.evaluate("document.documentElement.setAttribute('data-theme', 'dark')")
    # Which icon shows, whatever other class a profile adds.
    assert page.evaluate("[...document.querySelectorAll('h1 img')].filter(i=>getComputedStyle(i).display!=='none').map(i=>i.classList.contains('df-icon-dark') ? 'dark' : 'light').join()") == 'dark'
    page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")


def check_response_states(page):
    """Altro keeps its colours, the pill becomes a circle while writing on a phone, and an outcome
    or a comment marks a card as answered."""
    from playwright.sync_api import expect
    # Altro keeps its own colours when it has text: the response colours are the tests'.
    page.locator('.extra .rich-editor').fill('Testo in Altro')
    expect(page.locator('#extra-section')).not_to_have_class(re.compile(r'\bhas-response\b'))
    page.locator('.extra .rich-editor').fill('')
    # Writing on mobile leaves only Salva: the pill becomes a circle.
    page.set_viewport_size({'width': 390, 'height': 800})
    first_test = page.locator('.test').first
    assert first_test.bounding_box()['y'] < page.locator('#extra-section').bounding_box()['y']
    page.locator('.test .rich-editor').first.focus()
    expect(page.locator('#previous-card')).to_be_hidden()
    pill = page.locator('.floating-controls').bounding_box()
    assert abs(pill['width'] - pill['height']) < 1 and abs(pill['width'] - 56) < 1, pill
    page.locator('h1').click()
    page.set_viewport_size({'width': 1280, 'height': 900})
    first = page.locator('.test').first
    first.locator('[data-status="Tutto OK"]').click()
    expect(first.locator('.item-state')).to_have_count(0)
    expect(first).to_have_class(re.compile(r'\bhas-response\b'))
    first.locator('[data-status="Tutto OK"]').click()
    expect(first.locator('.item-state')).to_have_count(0)
    expect(first).not_to_have_class(re.compile(r'\bhas-response\b'))
    first.locator('.rich-editor').fill('Risposta senza esito')
    expect(first).to_have_class(re.compile(r'\bhas-response\b'))
    first.locator('.rich-editor').fill('')
    expect(first).not_to_have_class(re.compile(r'\bhas-response\b'))


# The dashed + box is a shade of its card's frame in every state (the user's request,
# 2026-10-14, with green dashes on a yellow card): nearer to the frame than to the
# green of an empty card, and 3:1 on the card's ground. Colors are read through a
# canvas, which turns color-mix() and light-dark() into the same sRGB bytes.
DASH_PROBE = '''card => {
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const context = canvas.getContext('2d', {willReadFrequently: true});
    const rgb = (color) => {
        context.clearRect(0, 0, 1, 1);
        context.fillStyle = color;
        context.fillRect(0, 0, 1, 1);
        return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
    };
    const probe = document.createElement('i');
    probe.style.color = 'var(--border-strong)';
    document.body.append(probe);
    const green = rgb(getComputedStyle(probe).color);
    probe.style.color = 'var(--border-field)';
    const fieldGrey = rgb(getComputedStyle(probe).color);
    probe.remove();
    const own = getComputedStyle(card);
    const box = card.querySelector('.attachment, .altro-attach');
    const field = getComputedStyle(card.querySelector('.rich-editor'));
    const key = card.querySelector('.format-toolbar button:not([aria-pressed="true"])');
    return {dash: rgb(getComputedStyle(box).borderTopColor), frame: rgb(own.borderTopColor),
            ground: rgb(own.backgroundColor), green, fieldGrey,
            field: rgb(field.borderTopColor), fieldGround: rgb(field.backgroundColor),
            key: rgb(getComputedStyle(key).borderTopColor)};
}'''


def luminance(rgb):
    """The relative luminance of WCAG, from sRGB bytes."""
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
    red, green, blue = (channel(value) for value in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first_color, second_color):
    """The contrast ratio of WCAG between two colours given as sRGB bytes."""
    high, low = sorted((luminance(first_color), luminance(second_color)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def color_distance(first_color, second_color):
    """How far apart two colours are, as the squared distance of their sRGB bytes."""
    return sum((x - y) ** 2 for x, y in zip(first_color, second_color))


def hue(rgb):
    """The hue of a computed CSS colour, `rgb(...)`, from 0 to 1."""
    values = [int(value)/255 for value in re.findall(r'\d+', rgb)[:3]]
    return colorsys.rgb_to_hsv(*values)[0]


def check_dash(card, state):
    """The dashed + box, the field and the format keys of a card take a shade of its frame."""
    colors = card.evaluate(DASH_PROBE)
    if state == 'vuota':
        assert colors['dash'] == colors['green'], ('Il tratteggio di una scheda vuota non è il verde.', colors)
        assert colors['field'] == colors['fieldGrey'], ('Il campo di una scheda vuota cambia bordo.', colors)
        assert colors['key'] == colors['green'], ('I tasti di una scheda vuota cambiano bordo.', colors)
        return
    assert color_distance(colors['dash'], colors['frame']) < color_distance(colors['dash'], colors['green']), (
        'Il tratteggio non è una variante della cornice.', state, colors)
    assert contrast(colors['dash'], colors['ground']) >= 3, ('Il tratteggio non arriva a 3:1.', state, colors)
    # The comment field and the format keys take the same shade (the user's request,
    # 2026-10-15: their grey-green belonged to the green frame of an empty card).
    assert colors['field'] == colors['dash'], ('Il bordo del campo non è la variante della cornice.', state, colors)
    assert colors['key'] == colors['dash'], ('Il bordo dei tasti non è la variante della cornice.', state, colors)
    assert contrast(colors['field'], colors['fieldGround']) >= 3, ('Il bordo del campo non arriva a 3:1.', state, colors)


def check_outcome_colors(page):
    """In both themes, each outcome gives its card a colour of its own, matching its key, and the
    dashed box, field and keys follow the frame."""
    first = page.locator('.test').first
    # The theme goes on the root: the page sets data-theme above, and once it is set the
    # emulated scheme alone no longer changes the colors (both rounds were light).
    for theme in ['light', 'dark']:
        page.evaluate("(theme)=>document.documentElement.setAttribute('data-theme', theme)", theme)
        check_dash(first, 'vuota')
        check_dash(page.locator('#extra-section'), 'vuota')
        first.locator('.rich-editor').fill('Solo commento, senza approvazione')
        check_dash(first, theme + ', risposta senza esito')
        neutral = first.evaluate('(el)=>getComputedStyle(el).backgroundColor')
        backgrounds = []
        for status in ['Tutto OK', 'Accettabile', 'Non approvato']:
            button = first.locator('[data-status="'+status+'"]')
            button.click()
            check_dash(first, theme + ', ' + status)
            border = first.evaluate('(el)=>getComputedStyle(el).borderTopColor')
            selected = button.evaluate('(el)=>getComputedStyle(el).backgroundColor')
            difference = abs(hue(border)-hue(selected))
            assert min(difference, 1-difference) < 0.07, 'The card color does not match its outcome.'
            background = first.evaluate('(el)=>getComputedStyle(el).backgroundColor')
            assert background != neutral
            backgrounds.append(background)
            button.click()
            assert first.evaluate('(el)=>getComputedStyle(el).backgroundColor') == neutral
        assert len(set(backgrounds)) == 3, 'The three outcomes use the same card color.'
        first.locator('.rich-editor').fill('')


def check_fields_and_links(page):
    """Fields in regular weight at 18px or more, and every link opening a new tab without access to
    this one."""
    page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
    page.emulate_media(color_scheme='light')
    for field in page.locator('.rich-editor,textarea:not([hidden]),input:not([type="file"])').all():
        assert field.evaluate('(el)=>getComputedStyle(el).fontWeight') == '400'
        assert field.evaluate('(el)=>parseFloat(getComputedStyle(el).fontSize)') >= 18
    for link in page.locator('a').all():
        assert link.get_attribute('target') == '_blank'
        assert 'noopener' in link.get_attribute('rel')


def check_attachments(page, temporary):
    """Original PNG, SVG and ZIP attached by picker, drop and paste, on the cards and in Altro,
    without transformations, with SVG unable to run scripts. Returns the three originals."""
    from playwright.sync_api import expect
    first = page.locator('.test').first
    first.locator('[data-status="Accettabile"]').click()
    first.locator('.rich-editor').fill('Commento di verifica: <script>test</script>')
    page.locator('.extra .rich-editor').fill('Osservazioni libere di verifica')
    page.locator('#devices-edit').click()
    page.locator('#device').fill('Dispositivo di verifica')
    page.locator('#devices-ok').click()
    image = Path(temporary) / 'feedback.png'
    # An original, complete PNG is attached without image transformations.
    image.write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aP9sAAAAASUVORK5CYII='))
    if page.locator('.test').count() > 1:
        attachment_only = page.locator('.test').nth(1)
    else:
        attachment_only = first
        attachment_only.locator('[data-status="Accettabile"]').click()
        attachment_only.locator('.rich-editor').fill('')
    attachment_only.locator('.images').set_input_files(str(image))
    expect(attachment_only.locator('.image-list img')).to_have_count(1)
    expect(attachment_only).to_have_class(re.compile(r'\bhas-response\b'))
    # Adding or removing an attachment leaves the thumbnails already shown as they are: the same
    # figure and the same picture, so none goes blank and the card does not shrink and grow back
    # (the user's report, 2026-12-15, of a flash at every change).
    mark_kept = '''card => {
        const figure = card.querySelector('.image-list figure');
        figure.dataset.kept = 'yes';
        return figure.querySelector('img').src;
    }'''
    still_kept = '''(card, source) => {
        const figure = card.querySelector('.image-list figure');
        return figure.dataset.kept === 'yes' && figure.querySelector('img').src === source;
    }'''
    kept_source = attachment_only.evaluate(mark_kept)
    attachment_only.locator('.images').set_input_files(str(image))
    expect(attachment_only.locator('.image-list img')).to_have_count(2)
    assert attachment_only.evaluate(still_kept, kept_source), 'An added attachment redrew the others.'
    attachment_only.locator('.image-list figure').nth(1).get_by_role('button', name='Elimina', exact=True).click()
    expect(attachment_only.locator('.image-list img')).to_have_count(1)
    assert attachment_only.evaluate(still_kept, kept_source), 'A removed attachment redrew the others.'
    # The + box dims only when its field stays disabled for a while: reading a file takes a few
    # milliseconds, and dimming it at once made it flash.
    dimming = attachment_only.evaluate('''card => {
        const input = card.querySelector('.attachment input');
        input.disabled = true;
        const style = getComputedStyle(card.querySelector('.attachment'));
        const out = {delay: style.transitionDelay, property: style.transitionProperty};
        input.disabled = false;
        return out;
    }''')
    assert dimming == {'delay': '0.4s', 'property': 'opacity'}, dimming
    attachment_only.get_by_role('button', name='Elimina', exact=True).click()
    expect(attachment_only).not_to_have_class(re.compile(r'\bhas-response\b'))
    if page.locator('.test').count() == 1:
        first.locator('[data-status="Accettabile"]').click()
        first.locator('.rich-editor').fill('Commento di verifica: <script>test</script>')
    first.locator('.images').set_input_files(str(image))
    expect(first.locator('.image-list img')).to_have_count(1)
    # SVG stays an image resource: scripts and external resources cannot execute.
    svg = Path(temporary) / 'original.svg'
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><script>parent.svgExecuted=true</script><image href="https://example.invalid/forbidden.png"/><rect width="32" height="32" fill="#43B59E"/></svg>'
    svg.write_bytes(svg_bytes)
    external = []
    page.on('request', lambda request: external.append(request.url) if 'example.invalid' in request.url else None)
    first.locator('.images').set_input_files(str(svg))
    expect(first.locator('.image-list img')).to_have_count(2)
    transfer = page.evaluate_handle('''text => {
        const transfer = new DataTransfer();
        transfer.items.add(new File([text], 'dropped.svg', {type:'application/octet-stream'}));
        return transfer;
    }''', svg_bytes.decode())
    first.dispatch_event('dragenter', {'dataTransfer': transfer})
    expect(first).to_have_class(re.compile(r'\bdrop-active\b'))
    # On a card with an outcome the + box takes a deeper shade of that outcome, not the
    # green of a card without one (his note of 2026-10-12, with a red card).
    assert first.get_attribute('data-outcome-kind') in ('ok', 'warn', 'bad')
    drop_box = first.evaluate('''card => {
        const probe = document.createElement('div');
        probe.style.background = 'var(--surface-drop)';
        document.body.append(probe);
        const neutral = getComputedStyle(probe).backgroundColor;
        probe.remove();
        const box = getComputedStyle(card.querySelector('.attachment'));
        const own = getComputedStyle(card);
        return {border: box.borderTopColor, cardBorder: own.borderTopColor,
                background: box.backgroundColor, card: own.backgroundColor, neutral};
    }''')
    assert drop_box['border'] == drop_box['cardBorder'], drop_box
    assert drop_box['background'] not in (drop_box['neutral'], drop_box['card']), drop_box
    first.dispatch_event('drop', {'dataTransfer': transfer})
    expect(first.locator('.image-list img')).to_have_count(3)
    expect(first).not_to_have_class(re.compile(r'\bdrop-active\b'))
    assert page.evaluate('window.svgExecuted === undefined')
    assert not external, 'SVG fetched an external resource.'
    page.wait_for_function("Array.from(document.querySelectorAll('.test:first-child .image-list img')).every(image => image.complete && image.naturalWidth > 0)")
    bad_svg = Path(temporary) / 'invalid.svg'
    bad_svg.write_text('<html>not an SVG</html>', encoding='utf-8')
    first.locator('.images').set_input_files(str(bad_svg))
    expect(page.locator('#action-message')).to_have_text(f'Il file {bad_svg.name} non è un SVG valido.')
    expect(first.locator('.image-list img')).to_have_count(3)
    archive = Path(temporary) / 'sources.zip'
    with zipfile.ZipFile(archive, 'w') as zipped:
        zipped.writestr('original.svg', svg_bytes)
        zipped.writestr('original.png', image.read_bytes())
    first.locator('.images').set_input_files(str(archive))
    expect(first.locator('.zip-download')).to_have_count(1)
    notes_card = page.locator('.extra')
    notes_card.locator('.images').set_input_files(str(image))
    expect(notes_card.locator('img')).to_have_count(1)
    notes_card.dispatch_event('drop', {'dataTransfer': transfer})
    expect(notes_card.locator('img')).to_have_count(2)
    # 6.29 (H14): a pasted JPEG and a pasted GIF stay as they are, each with a name of its
    # own; until 6.28 both became a PNG called clipboard.png.
    for count, kind in [(3, 'jpeg'), (4, 'gif')]:
        notes_card.locator('.rich-editor').first.evaluate('''async (box, kind) => {
            let file;
            if (kind === 'jpeg') {
                const canvas = document.createElement('canvas'); canvas.width = 4; canvas.height = 4;
                canvas.getContext('2d').fillRect(0, 0, 4, 4);
                file = new File([await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg'))], 'image.jpg', {type: 'image/jpeg'});
            } else file = new File([Uint8Array.from(atob('R0lGODlhAQABAIAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw=='), c => c.charCodeAt(0))], 'image.gif', {type: 'image/gif'});
            const data = new DataTransfer(); data.items.add(file);
            box.focus();
            box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data}));
        }''', kind)
        expect(notes_card.locator('img')).to_have_count(count)
    pasted = page.evaluate('draft.extra.images.slice(-2).map(image => [image.name, image.type])')
    assert pasted == [['appunti-1.jpg', 'image/jpeg'], ['appunti-2.gif', 'image/gif']], pasted
    # Two images pasted one right after the other are both taken, each with its number.
    notes_card.locator('.rich-editor').first.evaluate('''(box) => {
        const gif = Uint8Array.from(atob('R0lGODlhAQABAIAAAP///wAAACH5BAEAAAAALAAAAAABAAEAAAICRAEAOw=='), c => c.charCodeAt(0));
        for (let time = 0; time < 2; time++) {
            const data = new DataTransfer(); data.items.add(new File([gif], 'image.gif', {type: 'image/gif'}));
            box.focus();
            box.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: data}));
        }
    }''')
    expect(notes_card.locator('img')).to_have_count(6)
    pasted = page.evaluate('draft.extra.images.slice(-2).map(image => image.name)')
    assert pasted == ['appunti-3.gif', 'appunti-4.gif'], pasted
    # Out again, so the counts further down stay the ones they were written for.
    for count in [5, 4, 3, 2]:
        notes_card.locator('.image-list figure').last.get_by_role('button', name='Elimina', exact=True).click()
        expect(notes_card.locator('img')).to_have_count(count)
    notes_card.locator('.images').set_input_files({'name': 'notes.zip', 'mimeType': 'application/x-zip-compressed', 'buffer': archive.read_bytes()})
    expect(notes_card.locator('.zip-download')).to_have_count(1)
    zip_transfer = page.evaluate_handle('''bytes => {
        const transfer = new DataTransfer();
        transfer.items.add(new File([new Uint8Array(bytes)], 'dropped.zip', {type:''}));
        return transfer;
    }''', list(archive.read_bytes()))
    first.dispatch_event('drop', {'dataTransfer': zip_transfer})
    expect(first.locator('.zip-download')).to_have_count(2)
    notes_card.dispatch_event('drop', {'dataTransfer': zip_transfer})
    expect(notes_card.locator('.zip-download')).to_have_count(2)
    # Scaffale (2026-11-08): EPUB, CBZ, CBR, RAR and Markdown are recognised by their extension,
    # whatever type the browser gives them, and shown as a box with the extension, like a ZIP; a
    # CBR may be a RAR or a renamed ZIP, and a RAR that does not open with 'Rar!' is refused.
    rar = b'Rar!\x1a\x07\x01\x00' + bytes(32)
    shelf = [('libro.epub', 'application/octet-stream', archive.read_bytes(), 'EPUB', 'application/epub+zip'),
             ('fumetto.cbz', '', archive.read_bytes(), 'CBZ', 'application/vnd.comicbook+zip'),
             ('fumetto.cbr', 'application/x-cbr', rar, 'CBR', 'application/vnd.comicbook-rar'),
             ('zip-rinominato.cbr', '', archive.read_bytes(), 'CBR', 'application/vnd.comicbook-rar'),
             ('archivio.rar', 'application/x-rar-compressed', rar, 'RAR', 'application/vnd.rar'),
             ('appunti.md', 'text/x-markdown', '# Titolo\n'.encode(), 'MD', 'text/markdown')]
    for count, (name, mime, data, label, _) in enumerate(shelf, start=3):
        notes_card.locator('.images').set_input_files({'name': name, 'mimeType': mime, 'buffer': data})
        expect(notes_card.locator('.zip-download')).to_have_count(count)
        expect(notes_card.locator('.file-kind').last).to_have_text(label)
        expect(notes_card.locator('.zip-download').last).to_have_text('Scarica ' + label)
    recorded = page.evaluate(f'draft.extra.images.slice(-{len(shelf)}).map(image => image.type)')
    assert recorded == [entry[4] for entry in shelf], recorded
    notes_card.locator('.images').set_input_files({'name': 'finto.rar', 'mimeType': '', 'buffer': b'not a rar archive'})
    expect(page.locator('#action-message')).to_have_text('Il file finto.rar non è un RAR valido.')
    expect(notes_card.locator('.zip-download')).to_have_count(2 + len(shelf))
    # Out again, so the counts further down stay the ones they were written for.
    for count in range(1 + len(shelf), 1, -1):
        notes_card.locator('.image-list figure').last.get_by_role('button', name='Elimina', exact=True).click()
        expect(notes_card.locator('.zip-download')).to_have_count(count)
    bad_zip = Path(temporary) / 'invalid.zip'
    bad_zip.write_bytes(b'this is not a zip')
    notes_card.locator('.images').set_input_files(str(bad_zip))
    expect(page.locator('#action-message')).to_have_text(f'Il file {bad_zip.name} non è un ZIP valido.')
    expect(notes_card.locator('.zip-download')).to_have_count(2)
    # Scaffale (2026-11-08): EPUB, CBZ, CBR, RAR and Markdown are recognised by their extension,
    # whatever type the browser gives them, and shown as a box with the extension, like a ZIP; a
    # CBR may be a RAR or a renamed ZIP, and a RAR that does not open with 'Rar!' is refused.
    rar = b'Rar!\x1a\x07\x01\x00' + bytes(32)
    shelf = [('libro.epub', 'application/octet-stream', archive.read_bytes(), 'EPUB', 'application/epub+zip'),
             ('fumetto.cbz', '', archive.read_bytes(), 'CBZ', 'application/vnd.comicbook+zip'),
             ('fumetto.cbr', 'application/x-cbr', rar, 'CBR', 'application/vnd.comicbook-rar'),
             ('zip-rinominato.cbr', '', archive.read_bytes(), 'CBR', 'application/vnd.comicbook-rar'),
             ('archivio.rar', 'application/x-rar-compressed', rar, 'RAR', 'application/vnd.rar'),
             ('appunti.md', 'text/x-markdown', '# Titolo\n'.encode(), 'MD', 'text/markdown')]
    for count, (name, mime, data, label, _) in enumerate(shelf, start=3):
        notes_card.locator('.images').set_input_files({'name': name, 'mimeType': mime, 'buffer': data})
        expect(notes_card.locator('.zip-download')).to_have_count(count)
        expect(notes_card.locator('.file-kind').last).to_have_text(label)
        expect(notes_card.locator('.zip-download').last).to_have_text('Scarica ' + label)
    recorded = page.evaluate(f'draft.extra.images.slice(-{len(shelf)}).map(image => image.type)')
    assert recorded == [entry[4] for entry in shelf], recorded
    notes_card.locator('.images').set_input_files({'name': 'finto.rar', 'mimeType': '', 'buffer': b'not a rar archive'})
    expect(page.locator('#action-message')).to_have_text('Il file finto.rar non è un RAR valido.')
    expect(notes_card.locator('.zip-download')).to_have_count(2 + len(shelf))
    # Out again, so the counts further down stay the ones they were written for.
    for count in range(1 + len(shelf), 1, -1):
        notes_card.locator('.image-list figure').last.get_by_role('button', name='Elimina', exact=True).click()
        expect(notes_card.locator('.zip-download')).to_have_count(count)
    return image, svg_bytes, archive


def check_rename_and_mention(page):
    """Rename in place, with the extension kept, and a click on an attachment that writes its name
    in the field being written in."""
    from playwright.sync_api import expect
    first = page.locator('.test').first
    # Rename in place (the user's requests, 2026-10-05 and 2026-10-06): the field holds
    # the name alone, the extension stays beside it, Invio confirms and Esc cancels; a
    # name typed with the extension does not get a second one. Renamed back, so the
    # checks below keep their names.
    figura = first.locator('.image-list figure').first
    # The name is centred and shows the hand; the two buttons sit on one centred row.
    caption_style = figura.locator('figcaption').evaluate("(el)=>{const c=getComputedStyle(el);return [c.textAlign,c.cursor,c.fontSize]}")
    assert caption_style == ['center', 'pointer', '14px'], caption_style
    row = figura.locator('.attachment-actions').bounding_box()
    buttons = [figura.get_by_role('button', name=label, exact=True).bounding_box() for label in ['Rinomina', 'Elimina']]
    left_room = buttons[0]['x'] - row['x']
    right_room = row['x'] + row['width'] - (buttons[1]['x'] + buttons[1]['width'])
    assert abs(left_room - right_room) <= 1, (left_room, right_room)
    # Since the same evening: the icon before the words on a desktop, and the two buttons
    # of one size, 40px high as before (the user's request: hard to tell apart at a glance).
    assert abs(buttons[0]['width'] - buttons[1]['width']) <= 0.5 and buttons[0]['height'] == buttons[1]['height'] == 40, buttons
    for label in ['Rinomina', 'Elimina']:
        button = figura.get_by_role('button', name=label, exact=True)
        expect(button.locator('svg')).to_be_visible()
        expect(button.locator('.attachment-action-text')).to_be_visible()
        assert button.locator('svg').bounding_box()['x'] < button.locator('.attachment-action-text').bounding_box()['x'], label
    figura.get_by_role('button', name='Rinomina', exact=True).click()
    expect(figura.locator('.attachment-rename-name')).to_have_value('feedback')
    expect(figura.locator('.attachment-rename-extension')).to_have_text('.png')
    figura.locator('.attachment-rename-name').fill('schermata prova')
    figura.locator('.attachment-rename-name').press('Enter')
    expect(figura.locator('figcaption')).to_have_text('schermata prova.png')
    assert page.evaluate("draft.entries[spec.items[0].id].images[0].name") == 'schermata prova.png', 'Nome non scritto nella bozza.'
    figura.get_by_role('button', name='Rinomina', exact=True).click()
    figura.locator('.attachment-rename-name').fill('da non tenere')
    figura.locator('.attachment-rename-name').press('Escape')
    expect(figura.locator('figcaption')).to_have_text('schermata prova.png')
    figura.get_by_role('button', name='Rinomina', exact=True).click()
    figura.locator('.attachment-rename-name').fill('feedback.png')
    figura.locator('.attachment-rename-name').press('Enter')
    expect(figura.locator('figcaption')).to_have_text('feedback.png')
    # While writing in a field, a click on an attachment writes its name at the caret, as
    # inline code (since 2026-10-06; before, between quotes).
    if page.locator('.test').count() > 2:
        writing = page.locator('.test').nth(2)
        writing.locator('.rich-editor').click()
        page.keyboard.type('Vedi ')
        figura.locator('img').click()
        expect(writing.locator('.comment')).to_have_value("Vedi `feedback.png`")
        expect(writing.locator('.rich-editor code')).to_have_text('feedback.png')
        writing.locator('.rich-editor').fill('')
        expect(writing.locator('.comment')).to_have_value('')


def check_save_and_export(page, data, temporary, image, svg_bytes, archive):
    """The save survives a reload, and the export ZIP holds the original files under short names.
    Returns the export and what it holds."""
    from playwright.sync_api import expect
    first = page.locator('.test').first
    page.locator('#floating-save').click()
    expect(page.locator('#saved')).to_contain_text('Salvato in questo browser')
    page.reload()
    expect(page.locator('#save')).to_be_enabled()
    expect(first.locator('.item-state')).to_have_count(0)
    expect(first.locator('.comment')).to_have_value('Commento di verifica: <script>test</script>')
    expect(first.locator('.image-list img')).to_have_count(3)
    expect(page.locator('#notes')).to_have_value('Osservazioni libere di verifica')
    with page.expect_download() as pending:
        page.locator('#export').click()
    assert pending.value.suggested_filename == data['project'].replace(' ', '-') + '-feedback-' + data['version'] + '.zip'
    export = Path(temporary) / 'export.zip'
    pending.value.save_as(str(export))
    exported, exported_files = read_export(export)
    first_images = exported['entries'][data['items'][0]['id']]['images']
    # Short names in one folder: the test's position plus a letter, 00 for Altro.
    assert [a['file'] for a in first_images] == ['01a.png', '01b.svg', '01c.svg', '01d.zip', '01e.zip'], first_images
    assert [a['file'] for a in exported['extra']['images']] == ['00a.png', '00b.svg', '00c.zip', '00d.zip']
    assert set(exported_files) == {a['file'] for a in first_images + exported['extra']['images']}
    assert first_images[0]['name'] == 'feedback.png', 'Nome originale perso.'
    assert all('data' not in a and 'blob' not in a for a in first_images), 'Allegato come testo nel JSON.'
    assert exported_files['01a.png'] == image.read_bytes(), 'Immagine modificata.'
    for attached in first_images[1:3]:
        assert attached['type'] == 'image/svg+xml'
        assert exported_files[attached['file']] == svg_bytes, 'SVG originale modificato.'
    for attached in first_images[3:]:
        assert attached['type'] == 'application/zip'
        assert exported_files[attached['file']] == archive.read_bytes()
    for attached, original in zip(exported['extra']['images'], [image.read_bytes(), svg_bytes, archive.read_bytes(), archive.read_bytes()]):
        assert exported_files[attached['file']] == original, 'Allegato delle osservazioni modificato.'
    expect(first).to_have_class(re.compile(r'\bhas-response\b'))
    return export, exported, exported_files


def check_import(second, url, data, errors, temporary, export, exported, exported_files, archive):
    """In a new browser the export imports, ZIPs download unchanged, a wrong or incomplete export
    is refused, and an old JSON with base64 files still imports."""
    from playwright.sync_api import expect
    second.on('pageerror', lambda e: errors.append(str(e)))
    second.goto(url)
    expect(second.locator('#save')).to_be_enabled()
    with second.expect_file_chooser() as chooser:
        second.locator('#extra-section .file-button').click()
    chooser.value.set_files(str(export))
    expect(second.locator('#action-message')).to_contain_text('Risposte importate')
    expect(second.locator('.test').first.locator('.item-state')).to_have_count(0)
    expect(second.locator('.test').first.locator('.image-list img')).to_have_count(3)
    second.reload()
    expect(second.locator('#save')).to_be_enabled()
    expect(second.locator('.extra img')).to_have_count(2)
    expect(second.locator('.extra .zip-download')).to_have_count(2)
    expect(second.locator('.test').first.locator('.zip-download')).to_have_count(2)
    with second.expect_download() as pending_zip:
        second.locator('.extra .zip-download').first.click()
    zip_copy = Path(temporary) / 'downloaded.zip'
    pending_zip.value.save_as(str(zip_copy))
    assert zip_copy.read_bytes() == archive.read_bytes(), 'ZIP scaricato modificato.'
    expect(second.locator('.test').first.locator('.comment')).to_have_value('Commento di verifica: <script>test</script>')
    bad = Path(temporary) / 'invalid.zip'
    invalid = json.loads(json.dumps(exported))
    invalid['entries'][data['items'][0]['id']]['status'] = 'Esito inventato'
    write_export(bad, invalid, exported_files)
    second.locator('#import').set_input_files(str(bad))
    expect(second.locator('#action-message')).to_contain_text('Importazione non riuscita')
    missing = Path(temporary) / 'missing.zip'
    write_export(missing, exported, {k: v for k, v in exported_files.items() if k != '01a.png'})
    second.locator('#import').set_input_files(str(missing))
    expect(second.locator('#action-message')).to_contain_text('manca 01a.png')
    expect(second.locator('.test').first.locator('.item-state')).to_have_count(0)
    # A JSON exported before 2026-10-03, with the files inside as base64, still imports.
    old_json = Path(temporary) / 'old.json'
    old_draft = to_legacy(exported, exported_files)
    old_draft['entries']['3.13-01'] = {'status': 'Tutto OK', 'comment': 'Prova chiusa', 'images': []}
    old_json.write_text(json.dumps(old_draft), encoding='utf-8')
    # The page has answers: the import asks before it puts others in their place.
    second.once('dialog', lambda dialog: dialog.accept())
    second.locator('#import').set_input_files(str(old_json))
    # The import says how many answers belong to tests no longer on the page.
    expect(second.locator('#action-message')).to_contain_text('1 sono di prove chiuse')
    expect(second.locator('.test').first.locator('.image-list img')).to_have_count(3)


def check_save_and_send_notices(second):
    """Salva and Invia answer with a notice, and Invia's reminder of the tests left is on two
    centred lines."""
    from playwright.sync_api import expect
    # Salva answers with a toast as Invia does (the user's request, 2026-10-05).
    second.locator('#save').click()
    expect(second.locator('.toast.is-visible')).to_contain_text('Salvato')
    done, total = map(int, second.locator('#count-answered').inner_text().split('/'))
    second.locator('#send').click()
    # Screen readers hear the words of the notice.
    expect(second.locator('#action-message')).to_contain_text('Risposte pronte' if done == total else 'Hai dato riscontro')
    # Invia answers with a visible notice too (the user's request, 2026-10-04). With tests
    # still without an outcome the round goes anyway, and the notice reminds of them, on two
    # lines, with the counter's numbers (his request, 2026-10-11).
    # ⚠️ The check answers the first test only, so a document with one test (the 5.91) has
    # every test answered: there the notice is the plain one, and the reminder is measured
    # on documents with two tests or more.
    reminder = second.locator('.toast.is-visible')
    if done == total:
        expect(reminder).to_have_text('Risposte pronte: esportale per inviarle.')
    else:
        expected = f"Hai dato riscontro a {done} {'punto' if done == 1 else 'punti'} su {total}.\nCompleta la verifica prima di inviare."
        expect(reminder).to_have_text(expected)
        lines = reminder.evaluate("""(el) => { const s = getComputedStyle(el);
            return Math.round((el.clientHeight - parseFloat(s.paddingTop) - parseFloat(s.paddingBottom)) / parseFloat(s.lineHeight)); }""")
        assert lines == 2, ('Il promemoria di Invia non occupa due righe.', lines)
        # The two lines are centred in the notice (his request, 2026-10-12): the middle of
        # each line's text falls on the middle of the notice.
        offsets = reminder.evaluate("""(el) => {
            const box = el.getBoundingClientRect(), range = document.createRange();
            range.selectNodeContents(el);
            return [...range.getClientRects()].filter((r) => r.width > 1)
                .map((r) => r.left + r.width / 2 - (box.left + box.width / 2)); }""")
        assert len(offsets) == 2 and all(abs(o) < 1.5 for o in offsets), ('Le righe del promemoria di Invia non sono centrate.', offsets)


def check_thumbnails_and_summary(second, data):
    """Thumbnails two per row, and the summary copied with the attachments' names."""
    from playwright.sync_api import expect
    # Thumbnails two per row, on desktop and on mobile.
    thumbs = [f.bounding_box() for f in second.locator('.test').first.locator('.image-list figure').all()]
    assert abs(thumbs[0]['y'] - thumbs[1]['y']) < 1 and thumbs[2]['y'] > thumbs[0]['y'] + 1, thumbs
    assert second.evaluate('summary()').startswith('Feedback ' + data['project'] + ' ' + data['version'])
    second.locator('#copy').click()
    expect(second.locator('#action-message')).to_contain_text('Riepilogo copiato')
    clipboard = second.evaluate('navigator.clipboard.readText()')
    assert all(name in clipboard for name in ['Osservazioni libere di verifica', 'feedback.png', 'notes.zip', 'sources.zip', 'dropped.zip'])
    # The devices with the names of the header (AIV's choice Riepilogo-01 of 2026-11-13: until then
    # the summary said Telefono where the header says Smartphone), in the header's order.
    names = '|'.join(re.escape(name) for name in P['devices'])
    devices = [line.split(':')[0] for line in clipboard.splitlines() if re.match(rf'^({names}): ', line)]
    assert devices == P['devices'], devices


def panel_at(page, zoom, height):
    """Altro's panel with the visible area zoomed to a height, as an open keyboard leaves it."""
    zoom.send('Emulation.setPageScaleFactor', {'pageScaleFactor': 900 / height})
    page.wait_for_timeout(300)
    return page.evaluate("""() => {
        const view = visualViewport, panel = document.querySelector('.altro-overlay-panel');
        panel.scrollTop = 0;
        const rows = panel.querySelector('.format-actions').getBoundingClientRect();
        const field = document.querySelector('#notes-mobile-editor').getBoundingClientRect();
        const box = panel.getBoundingClientRect();
        const overlay = document.querySelector('#altro-overlay').getBoundingClientRect();
        return {view: view.height, rows: rows.bottom - view.offsetTop, field: field.height,
                gap: overlay.bottom - box.bottom};
    }""")


def check_altro_overlay_attachments(second, second_context):
    """On a phone Altro's attachments show in the panel, the last one is reachable over the
    keyboard, the panel reaches the bottom of the screen, and a tap copies the name."""
    from playwright.sync_api import expect
    # Altro's attachments show in the mobile overlay too, under the field, and there a tap
    # with no field being written in copies the quoted name (the user's request,
    # 2026-10-06). On a phone Rinomina and Elimina are icons, with the same names.
    size = second.viewport_size
    second.set_viewport_size({'width': 390, 'height': 900})
    page_figures = second.locator('.extra .image-list figure').count()
    assert page_figures > 0
    hold(second, second.locator('#floating-save'))
    overlay_figures = second.locator('#altro-overlay .image-list figure')
    expect(overlay_figures).to_have_count(page_figures)
    list_box = second.locator('#altro-overlay .image-list').bounding_box()
    rows_box = second.locator('#altro-overlay .format-actions').bounding_box()
    assert list_box['y'] >= rows_box['y'] + rows_box['height'], (list_box, rows_box)
    # With the keyboard open the visible area is shorter than the screen, and the overlay
    # follows it, so the last attachment can be scrolled into view (his note of
    # 2026-10-10: before, the panel stayed as tall as the screen and its end was under the
    # keyboard). A page zoom shrinks visualViewport the way an open keyboard does.
    zoom = second_context.new_cdp_session(second)
    zoom.send('Emulation.setPageScaleFactor', {'pageScaleFactor': 900 / 368})
    second.wait_for_timeout(300)
    # Only the panel follows the visible area: the overlay covers the whole screen, so a
    # panel a step behind the keyboard leaves ground under it and never the cards (his note
    # of 2026-10-11, with a screenshot of a strip of cards between the keys and the
    # keyboard). Below the visible area the point must still fall on the overlay.
    reach = second.evaluate("""() => {
        const view = visualViewport, panel = document.querySelector('.altro-overlay-panel');
        panel.scrollTop = panel.scrollHeight;
        const figures = document.querySelectorAll('#altro-overlay .image-list figure');
        const last = figures[figures.length - 1].getBoundingClientRect();
        const below = document.elementFromPoint(innerWidth / 2, Math.min(innerHeight - 2, view.offsetTop + view.height + 100));
        return {view: view.height, bottom: last.bottom - view.offsetTop,
                covered: Boolean(below && below.closest('#altro-overlay'))};
    }""")
    assert reach['view'] < 400, ('La pagina non si è ingrandita: la prova non misura niente.', reach)
    assert reach['bottom'] <= reach['view'] + 1, ('L\'ultimo allegato resta sotto la tastiera.', reach)
    assert reach['covered'], ('Sotto il pannello di Altro si vede la pagina.', reach)
    # The panel is not cut at the visible area: with Chrome's address bar at the bottom the
    # page is told about 341px while the screen shows 370 (his screenshot of 2026-10-11).
    # A panel cut there cut the second row of keys, and a field shrunk to make room left an
    # empty band under them (his note of 2026-10-12: before 2026-10-10 it was all right).
    # So the field keeps its 269px and the panel runs to the bottom of the screen, as tall
    # as the overlay below the visible area's top.
    roomy = panel_at(second, zoom, 368)
    assert abs(roomy['field'] - 269) < 1 and roomy['rows'] <= roomy['view'] + 1, roomy
    short = panel_at(second, zoom, 341)
    assert short['view'] < 345, ('La pagina non si è ingrandita: la prova non misura niente.', short)
    assert abs(short['field'] - 269) < 1, ('Il campo di Altro si accorcia, e sotto le file resta una fascia vuota.', short)
    assert abs(short['gap']) < 1, ('Il pannello di Altro non arriva in fondo allo schermo.', short)
    zoom.send('Emulation.setPageScaleFactor', {'pageScaleFactor': 1})
    second.wait_for_timeout(300)
    second.evaluate('document.activeElement.blur()')
    caption = overlay_figures.first.locator('figcaption')
    shown = caption.inner_text()
    caption.click()
    expect(second.locator('.toast.is-visible')).to_contain_text(shown)
    assert second.evaluate('navigator.clipboard.readText()') == '`' + shown + '`'
    remove = overlay_figures.first.get_by_role('button', name='Elimina', exact=True)
    expect(remove.locator('svg')).to_be_visible()
    expect(remove.locator('.attachment-action-text')).to_be_hidden()
    expect(overlay_figures.first.get_by_role('button', name='Rinomina', exact=True).locator('svg')).to_be_visible()
    second.locator('#altro-overlay-close').click()
    second.set_viewport_size({'width': 1280, 'height': 900})
    page_remove = second.locator('.extra .image-list figure').first.get_by_role('button', name='Elimina', exact=True)
    expect(page_remove.locator('.attachment-action-text')).to_be_visible()
    # Since the evening of 2026-10-06 the icon shows on a desktop too, before the words.
    expect(page_remove.locator('svg')).to_be_visible()
    second.set_viewport_size(size)


def check_reset_and_dark_theme(second):
    """Azzera tutto asks first, then empties; no horizontal scroll; the dark theme marks an
    answered card and keeps the fields regular."""
    from playwright.sync_api import expect
    confirmations = []
    def cancel_reset(dialog):
        confirmations.append((dialog.type, dialog.message))
        dialog.dismiss()
    second.once('dialog', cancel_reset)
    second.locator('#reset').click()
    assert confirmations and confirmations[0][0] == 'confirm'
    assert confirmations[0][1].startswith('Vuoi davvero azzerare la bozza? '), confirmations
    expect(second.locator('.test').first.locator('.item-state')).to_have_count(0)
    expect(second.locator('.test').first.locator('.image-list img')).to_have_count(3)
    second.on('dialog', lambda dialog: dialog.accept())
    second.locator('#reset').click()
    expect(second.locator('.test').first.locator('.item-state')).to_have_count(0)
    expect(second.locator('.test').first.locator('.image-list img')).to_have_count(0)
    expect(second.locator('.extra .image-list figure')).to_have_count(0)
    for width in [320, 390, 800, 1280]:
        second.set_viewport_size({'width': width, 'height': 900})
        assert second.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'Scorrimento orizzontale a {width}px.'
    second.emulate_media(color_scheme='dark')
    second.locator('.test').first.locator('.rich-editor').fill('Solo commento')
    expect(second.locator('.test').first).to_have_class(re.compile(r'\bhas-response\b'))
    for field in second.locator('.rich-editor,textarea:not([hidden]),input:not([type="file"])').all():
        assert field.evaluate('(el)=>getComputedStyle(el).fontWeight') == '400'

    second.screenshot(path='/tmp/feedback-check-dark.png', full_page=False)
    filled = second.locator('.test').first
    filled_bg = filled.evaluate('(el)=>getComputedStyle(el).backgroundColor')
    if second.locator('.test').count() > 1:
        assert filled_bg != second.locator('.test').nth(1).evaluate('(el)=>getComputedStyle(el).backgroundColor')
    else:
        filled.locator('.rich-editor').fill('')
        assert filled_bg != filled.evaluate('(el)=>getComputedStyle(el).backgroundColor')
        filled.locator('.rich-editor').fill('Solo commento')


# Puts a draft in the page's IndexedDB, where the page keeps it between visits.
PUT_DRAFT = """async draft => {
    const db = await new Promise((resolve, reject) => {
        const request = indexedDB.open(spec.project.split(' ')[0].toLowerCase() + '-feedback', 1);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    await new Promise((resolve, reject) => {
        const transaction = db.transaction('drafts', 'readwrite');
        transaction.objectStore('drafts').put(draft, 'current');
        transaction.oncomplete = resolve;
        transaction.onerror = () => reject(transaction.error);
    });
    db.close();
}"""


# Reads the page's saved draft: decisions, the answered tests, the revised labels, and the size of
# every attached file next to the size it declares.
GET_DRAFT = """async () => {
    const db = await new Promise((resolve, reject) => {
        const request = indexedDB.open(spec.project.split(' ')[0].toLowerCase() + '-feedback', 1);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    const draft = await new Promise((resolve, reject) => {
        const request = db.transaction('drafts').objectStore('drafts').get('current');
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    db.close();
    // The base64 of an old draft is stored as real files, with their bytes.
    const files = Object.values(draft.entries).flatMap((value) => value.images);
    const sizes = await Promise.all(files.map((file) =>
        file.blob instanceof Blob && !('data' in file) ? file.blob.size : -1));
    return {decisions: draft.decisions, sizes, expected: files.map((file) => file.size),
            // Saving writes an empty entry for every test: only answers count.
            entries: Object.keys(draft.entries).filter((id) => {
                const value = draft.entries[id];
                return value.status || value.comment || value.images.length;
            }),
            labels: Object.keys(draft.labels).filter((id) => draft.labels[id].revision)};
}"""


def read_draft(page):
    """The draft the page saved, as [GET_DRAFT] reads it."""
    return page.evaluate(GET_DRAFT)


def reopen_with(page, draft):
    """The page reopened over a draft saved earlier."""
    from playwright.sync_api import expect
    page.evaluate(PUT_DRAFT, draft)
    page.reload()
    expect(page.locator('#save')).to_be_enabled()


def round_key(version):
    """The order of a round, as round_key of feedback-build.py and roundOrder of the page: SlimVer
    as a decimal number, SemVer part by part, every SemVer after every SlimVer; with `semver_only`
    (Difform) a version of two numbers is SemVer with the patch left out."""
    parts = version.split('.')
    if P.get('semver_only'):
        return (1, *map(int, parts + ['0'] * (3 - len(parts))))
    return (1, *map(int, parts)) if len(parts) == 3 else (0, float(version), 0, 0)


def check_cumulative_round(migration, legacy, data):
    """A cumulative document keeps Altro of the round it continues, and of a page in the middle of
    the series, and resets only 'installed'."""
    from playwright.sync_api import expect
    # A cumulative document (the user's rule of 2026-10-12) goes on with a round he has not
    # sent yet: a draft of that round, or of any page of the series up to this one, keeps
    # Altro and the answers to tests still listed; only 'installed' resets.
    # The order of rounds across the change of scheme (AIV's `Ripartenza`): `Number('1.0.0')` is not
    # a number, and until then the page compared rounds with it. A version in neither scheme never
    # goes on with a round (Aomidori's guard).
    pairs = [('1.1', '1.2.0'), ('1.9.0', '1.10.0')] if P.get('semver_only') else \
        [('8.80', '8.81'), ('8.81', '1.0.0'), ('1.0.0', '1.0.1'), ('1.9.0', '1.10.0')]
    for first, then in pairs:
        assert migration.evaluate('([a, b]) => roundOrder(a, b)', [first, then]) < 0, first + ' prima di ' + then
    assert migration.evaluate("Number.isNaN(roundOrder('abc', '1.0.0'))"), 'Una versione non valida ha un ordine.'
    if not data.get('continues'):
        return
    reopen_with(migration, dict(legacy, version=data['continues'], installed=data['continues'],
                                notes='Altro del giro che prosegue'))
    expect(migration.locator('#notes')).to_have_value('Altro del giro che prosegue')
    expect(migration.locator('#installed-confirm')).not_to_be_checked()
    expect(migration.locator('.test').first.locator('.image-list img')).to_have_count(3)
    migration.keyboard.press('Control+s')
    expect(migration.locator('#saved')).to_contain_text('Salvato in questo browser')
    going_on = read_draft(migration)
    listed_ids = {item['id'] for item in data['items']}
    assert going_on['entries'] and set(going_on['entries']) <= listed_ids, 'Risposte del giro che prosegue: ' + str(going_on['entries'])
    assert 'e-chiusa' not in going_on['labels'], 'Etichetta di un giro chiuso rimasta.'
    # The round can go on for more releases in a row (6.20, 6.21 and 6.22, the user's
    # go-ahead of 2026-10-15): a draft saved on a page in the middle of the series is
    # the same round, and keeps Altro too. Until 6.22 the page kept it only for a
    # draft of the round named, and emptied Altro of a draft saved on the 6.21 page.
    middle = sorted({item['version'] for item in data['items']
                     if round_key(data['continues']) < round_key(item['version']) < round_key(data['version'])},
                    key=round_key)
    if middle:
        reopen_with(migration, dict(legacy, version=middle[-1], installed=middle[-1],
                                    notes='Altro salvato sulla pagina di mezzo'))
        expect(migration.locator('#notes')).to_have_value('Altro salvato sulla pagina di mezzo')
        expect(migration.locator('#installed-confirm')).not_to_be_checked()


def check_draft_migration(browser, url, data, errors, exported, exported_files):
    """A draft saved by an earlier release survives the new round: its base64 files become real
    files, its decisions stay, and the answers and labels of closed tests go."""
    from playwright.sync_api import expect
    # A previous release's saved draft must survive the cumulative document update.
    # A draft saved in the browser before 2026-10-03 holds its files as base64 text.
    legacy = to_legacy(exported, exported_files)
    legacy['version'] = legacy['installed'] = '3.14'
    legacy.pop('extra', None)
    # Earlier drafts contain images only and have no optional extra attachments.
    for value in legacy['entries'].values():
        value['images'] = [file for file in value['images'] if file['type'].startswith('image/')]

    # Keep the first current-card answer so migration still shows Accettabile + images;
    # orphaned 3.13/3.14 keys must not crash when those cards are no longer in the doc.
    first_id = data['items'][0]['id']
    kept = legacy['entries'].get(first_id)
    legacy['entries'] = {key: value for key, value in legacy['entries'].items()
                         if key.startswith(('3.13-', '3.14-'))}
    if kept is not None:
        legacy['entries'][first_id] = kept
    legacy['entries']['3.14-03'] = {'status': 'Tutto OK', 'comment': 'Riscontro precedente conservato', 'images': []}
    legacy.setdefault('labels', {})['e-chiusa'] = {'revision': 'Etichetta di un giro chiuso'}
    legacy.setdefault('decisions', {})
    legacy['decisions']['d-settings-order'] = {
        'choice': 'Applica la proposta',
        'comment': 'Decisione precedente conservata',
    }
    migration_context = browser.new_context()
    migration = migration_context.new_page()
    migration.on('pageerror', lambda e: errors.append(str(e)))
    migration.goto(url)
    expect(migration.locator('#save')).to_be_enabled()
    migration.evaluate(PUT_DRAFT, legacy)
    migration.reload()
    expect(migration.locator('#save')).to_be_enabled()
    expect(migration.locator(f'[data-id="{first_id}"] .item-state')).to_have_count(0)
    expect(migration.locator('[data-id="3.14-03"]')).to_have_count(0)
    # The page asks no decisions, but an old draft's answers survive a save through the page.
    migration.keyboard.press('Control+s')
    expect(migration.locator('#saved')).to_contain_text('Salvato in questo browser')
    kept_decisions = read_draft(migration)
    assert kept_decisions['decisions'] == legacy['decisions'], 'Decisioni della bozza precedente perse.'
    # A new round that does not go on with the previous one starts from scratch (the user's
    # choice B1 of 2026-10-16): the round he sent delivered every answer and label revision,
    # so a test proposed again after a fix starts from Non provato. Until then the answers to
    # tests still listed stayed, and Aomidori's 2.10 page showed the 2.01 verdicts again.
    assert not kept_decisions['entries'], 'Risposte di un giro inviato rimaste: ' + str(kept_decisions['entries'])
    assert not kept_decisions['labels'], 'Etichette di un giro inviato rimaste: ' + str(kept_decisions['labels'])
    expect(migration.locator('#installed-confirm')).not_to_be_checked()
    if P.get('links'):
        expect(migration.locator('.intro-install > .install-source > a').first).to_have_attribute('href', re.compile(re.escape('/v' + data['version'] + '/')))
    else:
        expect(migration.locator('.intro-install > .install-source')).to_have_text(P['install'].format(version=data['version']))
    expect(migration.locator('.test').first.locator('.image-list img')).to_have_count(0)
    for item in data['items']:
        expect(migration.locator(f'[data-id="{item["id"]}"] .item-state')).to_have_count(0)
    # A closed round's free field goes with it.
    expect(migration.locator('#notes')).to_have_value('')
    # A draft of this same round keeps its answers, and its base64 becomes real files.
    reopen_with(migration, dict(legacy, version=data['version'], installed=data['version']))
    expect(migration.locator('.test').first.locator('.image-list img')).to_have_count(3)
    migration.keyboard.press('Control+s')
    expect(migration.locator('#saved')).to_contain_text('Salvato in questo browser')
    same_round = read_draft(migration)
    assert first_id in same_round['entries'], 'Risposte del giro in corso perse: ' + str(same_round['entries'])
    assert same_round['sizes'] and same_round['sizes'] == same_round['expected'], 'Allegati salvati come testo: ' + str(same_round)
    check_cumulative_round(migration, legacy, data)
    migration_context.close()


def check(path):
    """Every check of the page, with one Playwright and one Chromium for the whole run (`_Shared`),
    stopped at the end even when a check fails."""
    outermost = _Shared.playwright is None
    try:
        _check(path)
    finally:
        if outermost:
            _stop_shared()


def _check(path):
    """Every check of the page, in order: its data, the checks that build or open a page of their
    own, then the page itself, where each check starts from the state the one before it left
    (answers, attachments, the export the import and the migration read)."""
    data = check_page_data(path)
    _settle_after_resize()
    # First, before any check that opens the page: most of them wait for a test card, and the
    # copy with the synthetic test runs them all through this same function.
    if not data['items']:
        check_without_tests(path)
        return
    check_declared_round(path)
    check_round_identifiers(path)
    check_gone_keys(path)
    check_scroll_writes(path)
    check_emoji_pieces(path)
    check_questions_and_labels(path)
    check_labels(path)
    check_keys_and_questions(path)
    check_pill_contrast(path)
    check_notices(path)
    check_state_line(path)
    check_import_asks(path)
    check_path_copy(path)
    check_attachment_buttons(path)
    check_attachment_kinds(path)
    check_id_contrast(path)
    check_selection_colors(path)
    check_keyboard_focus(path)
    check_altro_reaches_last_attachment(path)
    check_altro_strip_and_zip(path)
    check_mac_marks(path)
    check_back_button(path)
    check_line_ends(path)
    check_account_chip(path)
    check_platform_marks(path)
    check_android_mark(path)
    from playwright.sync_api import expect

    handler = functools.partial(Quiet, directory=str(Path(path).resolve().parent))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}/{Path(path).name}'
    errors = []
    try:
        with tempfile.TemporaryDirectory() as temporary, shared_playwright() as pw:
            browser = launch_chromium(pw, 'Chromium non disponibile: resa non verificata.')
            context = browser.new_context(permissions=['clipboard-read', 'clipboard-write'])
            page = context.new_page()
            check_navigation(browser, url, data, errors)
            check_formatting(browser, url, data, errors, temporary)
            page.on('pageerror', lambda e: errors.append(str(e)))
            page.goto(url)
            expect(page.locator('#save')).to_be_enabled()
            check_intro_and_notes(page)
            check_desktop_columns_and_page_keys(page)
            check_altro_commands(page, data)
            check_altro_overlay(page)
            check_theme_key_and_devices(page)
            check_desktop_intro(page, data)
            check_download_row(page, data)
            check_response_states(page)
            check_outcome_colors(page)
            check_fields_and_links(page)
            image, svg_bytes, archive = check_attachments(page, temporary)
            check_rename_and_mention(page)
            export, exported, exported_files = check_save_and_export(page, data, temporary, image, svg_bytes, archive)
            second_context = browser.new_context(permissions=['clipboard-read', 'clipboard-write'])
            second = second_context.new_page()
            check_import(second, url, data, errors, temporary, export, exported, exported_files, archive)
            check_save_and_send_notices(second)
            check_thumbnails_and_summary(second, data)
            check_altro_overlay_attachments(second, second_context)
            check_reset_and_dark_theme(second)
            page.set_viewport_size({'width': 1100, 'height': 900})
            page.screenshot(path='/tmp/feedback-check-light.png', full_page=False)
            check_draft_migration(browser, url, data, errors, exported, exported_files)
            browser.close()
        assert not errors, 'Errori nella pagina: '+str(errors)
        print(f'{len(data["items"])} prove: forma, browser, salvataggio, immagini, SVG e ZIP originali nei riquadri e nelle osservazioni, trascinamento, download, nuove schede, campi, allineamento, numerazione e navigazione mobile, formattazione e scorciatoie, conferma, colori degli esiti, evidenze, JSON, clipboard e larghezze verificati.')
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    import sys
    check(sys.argv[1])
