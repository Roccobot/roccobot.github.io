"""Exercise the real Worker and its local Supabase/PostgreSQL service with isolated browser sessions.

Start Wrangler with the development-only secret documented in cloud/feedback/README.md.
This check is restricted to localhost and never uses a production login or storage.
"""
import base64
import hashlib
import hmac
import importlib.util
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.parse import urlparse
import zipfile
from playwright.sync_api import sync_playwright, expect

import hub

# The session cookie carries the product's name, `PRODUCT` of the repo's own feedback-name.mjs in
# lowercase, as in the Worker: the check reads it there, so the same file serves every DF.
SESSION_COOKIE = '__Host-' + re.search(r"^export const PRODUCT = '([^']+)';$", (Path(__file__).resolve().parents[1]
                                       / 'cloud/feedback/feedback-name.mjs').read_text(), re.M)[1].lower() + '-session'

# Il browser come lo cercano tutti gli strumenti (`browser.py`, dalla `6.30`, rilievo H31; nell'hub
# dalla `Attrezzi`, 2026-11-07).
_spec = importlib.util.spec_from_file_location('browser', hub.script('browser.py'))
_browser = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_browser)

origin = sys.argv[1].rstrip('/') if len(sys.argv)>1 else 'http://127.0.0.1:8787'
assert urlparse(origin).hostname in ['127.0.0.1','localhost'], 'Usare solo il Worker di sviluppo locale.'

def encoded(value):
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode()
body = encoded(json.dumps({'kind':'session','owner':'0','username':'Roccobot','exp':time.time()+3600}).encode())
session = body+'.'+encoded(hmac.new(b'development-test-secret',body.encode(),hashlib.sha256).digest())
with sync_playwright() as pw, tempfile.TemporaryDirectory() as temporary:
    browser = pw.chromium.launch(executable_path=_browser.percorso(pw),args=['--no-sandbox'])
    errors=[]
    def context(*, lose_if_match=False):
        ctx = browser.new_context(permissions=['clipboard-read','clipboard-write'])
        # Emulate the weak ETags produced by edge compression; HEAD can stay strong.
        def compressed(route):
            if lose_if_match and route.request.method == 'PUT':
                # Reproduce a save reaching the Worker with its standard header missing.
                headers = route.request.all_headers()
                del headers['if-match']
                response = route.fetch(headers=headers)
            else:
                response = route.fetch()
            headers=dict(response.headers)
            if route.request.method in ['GET','PUT'] and headers.get('etag'):
                headers['etag']='W/'+headers['etag']
            # The page can drop a request while it is being fetched here (a sync that starts
            # again, a page that moves on): then there is no request left to answer, and only
            # that case is let go. Seen on AIV's main 1ddd19d, 2026-10-18, green on the re-run.
            try:
                route.fulfill(response=response,headers=headers)
            except Exception as error:
                if 'already handled' not in str(error):
                    raise
        ctx.route('**/api/feedback',compressed)
        ctx.add_cookies([{'name':SESSION_COOKIE,'value':session,'url':'https://'+urlparse(origin).hostname+'/','secure':True,'httpOnly':True,'sameSite':'Lax'}])
        return ctx
    def page(ctx):
        result=ctx.new_page()
        result.on('pageerror',lambda error:errors.append(str(error)))
        # The Content-Security-Policy must not block anything the page uses.
        result.on('console',lambda message:errors.append(message.text) if 'Content Security Policy' in message.text else None)
        response=result.goto(origin+'/feedback')
        policy=response.headers.get('content-security-policy','')
        assert "script-src 'self'" in policy and "img-src 'self' blob:" in policy, 'Content-Security-Policy mancante: '+policy
        expect(result.locator('#save')).to_be_enabled()
        expect(result.locator('.cloud-account-logo')).to_be_visible()
        expect(result.locator('.cloud-account-user')).to_have_text('Roccobot')
        expect(result.locator('.cloud-account')).not_to_contain_text('Accedi')
        expect(result.locator('.cloud-account')).to_contain_text('Esci')
        # Desktop, connected: the mark 7px from the outline all round, Esci 6px above and below
        # and 7px on the right (at 6 it looked 1px too far right, the user's note of 2026-10-04).
        gaps=result.locator('.cloud-account').evaluate('''(chip)=>{
          const c=chip.getBoundingClientRect(),g=chip.querySelector('.cloud-account-logo').getBoundingClientRect(),
            b=chip.querySelector('button.cloud-account-action').getBoundingClientRect();
          return [g.left-c.left-1,g.top-c.top-1,c.bottom-1-g.bottom,b.top-c.top-1,c.bottom-1-b.bottom,c.right-1-b.right];}''')
        assert [round(value,2) for value in gaps]==[7,7,7,6,6,7], gaps
        # Mobile, connected: Esci 4px from the outline all round (the user's optical centring).
        size=result.viewport_size
        result.set_viewport_size({'width':390,'height':800})
        insets=result.locator('.cloud-account').evaluate('''(chip)=>{
          const c=chip.getBoundingClientRect(),b=chip.querySelector('button.cloud-account-action').getBoundingClientRect();
          return [b.top-c.top-1,c.bottom-1-b.bottom,c.right-1-b.right];}''')
        assert [round(value,2) for value in insets]==[4,4,4], insets
        result.set_viewport_size(size)
        return result

    def comment_editor(target):
        # First test-card comment (historical `.rich-editor`.first before Altro mirrors).
        # An empty proof list is valid: the same sync runs on the Altro editor.
        cards = target.locator('.test')
        if cards.count():
            return cards.first.locator('.rich-editor')
        return altro_editor(target)
    def altro_editor(target):
        # Visible Altro free-text (desktop rail, bottom card, or open mobile menu).
        return target.locator('#notes-editor, #notes-mobile-editor').locator('visible=true').first
    def save(page):
        page.locator('#floating-save').click()
        expect(page.locator('#saved')).to_contain_text('Salvato nel cloud')
    first_context=context(lose_if_match=True)
    first=page(first_context)
    # A new test run starts with the current draft, then explicitly resets its test namespace.
    first.once('dialog',lambda dialog:dialog.accept())
    first.locator('#reset').click()
    expect(first.locator('#saved')).to_contain_text('Salvato nel cloud')
    legacy=Path(temporary)/'legacy.json'
    project = first.evaluate('spec.project')
    legacy.write_text(json.dumps({'schema':1,'project':project,'version':'3.24','installed':'3.24',
                                 'device':'Mac precedente','notes':'','entries':{},'decisions':{},'extra':{'images':[]},
                                 'completed':'2026-10-01T10:00:00.000Z'}))
    with first.expect_file_chooser() as chooser:
        first.locator('#extra-section .file-button').click()
    chooser.value.set_files(str(legacy))
    expect(first.locator('#device')).to_have_value('Mac precedente')
    # A device other than the first (the Android DFs' tablet) is optional: a draft from before it has none.
    tablet = first.locator('#tablet').count() > 0
    if tablet:
        expect(first.locator('#tablet')).to_have_value('')
    expect(first.locator('#saved')).to_contain_text('Salvato nel cloud')
    # 6.29 (H17): a JSON exported after 'Invia' does not bring the send with it.
    assert first.evaluate('fetch("/api/feedback").then(response=>response.json()).then(draft=>draft.completed)') is None
    # The devices change in a modal: OK writes them.
    first.locator('#devices-edit').click()
    first.locator('#device').fill('Dispositivo di prova, versione 27')
    if tablet:
        first.locator('#tablet').fill('Tablet di prova, Android 15', timeout=2000)
    first.locator('#devices-ok').click()
    using_proof = first.locator('.test').count() > 0
    comment_editor(first).fill('Dal primo browser')
    save(first)
    assert first.evaluate('window.feedbackRemote.hasUpdates()') is False
    first.locator('#send').click()
    expect(first.locator('#action-message')).to_contain_text('Giro reso leggibile')
    sent = first.evaluate('summary()')
    # The devices with the names of the header (AIV's Riepilogo-01, 2026-11-13).
    names = [name.strip() for name in first.locator('.device-shown strong').all_text_contents()]
    assert names[0] + ': Dispositivo di prova, versione 27' in sent, sent
    if tablet:
        assert names[1] + ': Tablet di prova, Android 15' in sent, sent
    assert first.evaluate('localStorage.length')==0
    # Since 2026-10-06 (R2) the only browser store is the safety copy of the cloud draft.
    assert first.evaluate('indexedDB.databases().then(values=>values.map(value=>value.name))')==[project.split(' ')[0].lower() + '-feedback-backup']
    second_context=context()
    second=page(second_context)
    expect(second.locator('#device')).to_have_value('Dispositivo di prova, versione 27')
    if tablet:
        expect(second.locator('#tablet')).to_have_value('Tablet di prova, Android 15')
    expect(comment_editor(second)).to_have_text('Dal primo browser')
    expect(second.locator('#saved')).to_contain_text('ripristinate dal cloud')
    comment_editor(second).fill('Dal secondo browser')
    save(second)
    first.evaluate('window.dispatchEvent(new Event("focus"))')
    expect(comment_editor(first)).to_have_text('Dal secondo browser')
    # Both editors share a revision. A stale write must preserve both the newer cloud draft and local text.
    comment_editor(first).fill('Modifica contemporanea')
    first.evaluate('clearTimeout(saveTimer)')
    comment_editor(second).fill('Ultima versione del secondo browser')
    save(second)
    first.locator('#floating-save').click()
    expect(first.locator('#saved')).to_contain_text('versione salvata nel cloud è cambiata')
    expect(comment_editor(first)).to_have_text('Modifica contemporanea')
    first_context.close()
    # Files go to storage once; metadata saves do not re-upload them.
    put_files=[]
    second.on('request',lambda request:put_files.append(request.url) if request.method=='PUT' and '/api/files/' in request.url else None)
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,'w') as container:
        container.writestr('nome originale.txt','File originale')
    svg=b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="8" fill="#43B59E"/></svg>'
    attach_host = second.locator('.test').first if using_proof else second.locator('#extra-section')
    attach_host.locator('.images').set_input_files([{'name':'disegno originale.svg','mimeType':'image/svg+xml','buffer':svg},{'name':'fonti originali.zip','mimeType':'application/zip','buffer':archive.getvalue()}])
    save(second)
    assert len(put_files)==2, put_files
    altro_editor(second).fill('**Testo letterale**')
    save(second)
    assert len(put_files)==2, put_files
    wire=second.evaluate('fetch("/api/feedback").then(response=>response.json())')
    if using_proof:
        first_id=second.evaluate('() => document.querySelector(".test").dataset.id')
        stored=wire['entries'][first_id]['images']
    else:
        first_id=None
        stored=wire['extra']['images']
    assert all('data' not in file and len(file['storageKey'])==64 for file in stored)
    third_context=context()
    third=page(third_context)
    if using_proof:
        expect(comment_editor(third)).to_have_text('Ultima versione del secondo browser')
        expect(third.locator('.test').first.locator('img')).to_have_count(1)
        expect(third.locator('.test').first.locator('.zip-download')).to_have_count(1)
    else:
        expect(altro_editor(third)).to_have_text('**Testo letterale**')
        expect(third.locator('#extra-section img')).to_have_count(1)
        expect(third.locator('#extra-section .zip-download')).to_have_count(1)
    with third.expect_download() as pending:
        third.locator('#export').click()
    output=Path(temporary)/'cloud.zip'
    pending.value.save_as(str(output))
    with zipfile.ZipFile(output) as container:
        assert container.testzip() is None
        exported=json.loads(container.read('feedback.json'))
        assert exported['device']=='Dispositivo di prova, versione 27'
        if tablet:
            assert exported['tablet']=='Tablet di prova, Android 15'
        attached=exported['entries'][first_id]['images'] if using_proof else exported['extra']['images']
        assert [file['name'] for file in attached]==['disegno originale.svg','fonti originali.zip']
        assert container.read(attached[0]['file'])==svg
        assert container.read(attached[1]['file'])==archive.getvalue()
    assert third.evaluate('indexedDB.databases().then(values=>values.map(value=>value.name))')==[project.split(' ')[0].lower() + '-feedback-backup']
    # Failure remains visible; it must not pretend to be a successful cloud save.
    third.route('**/api/feedback',lambda route:route.abort() if route.request.method=='PUT' else route.continue_())
    altro_editor(third).fill('Modifica senza connessione')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Non salvato')
    expect(altro_editor(third)).to_have_text('Modifica senza connessione')
    third.locator('#send').click()
    expect(third.locator('#action-message')).to_contain_text('Invio non confermato')
    assert third.evaluate('fetch("/api/feedback").then(response=>response.json()).then(draft=>draft.completed)') is None
    # R2: a save that never arrived survives a reload, and comes back from the browser's copy.
    # Two dialogs: the browser's warning about unsaved edits at the reload, then the page's
    # offer of the copy.
    offers=[]
    def accept(dialog):
        offers.append(dialog.type)
        dialog.accept()
    third.on('dialog',accept)
    third.reload()
    expect(third.locator('#saved')).to_contain_text('Non salvato')
    expect(altro_editor(third)).to_have_text('Modifica senza connessione')
    third.unroute('**/api/feedback')
    third.evaluate('window.dispatchEvent(new Event("online"))')
    expect(third.locator('#saved')).to_contain_text('Salvato nel cloud')
    assert third.evaluate('fetch("/api/feedback").then(response=>response.json()).then(draft=>draft.notes)')=='Modifica senza connessione'
    assert 'confirm' in offers, offers
    # 6.29 (F7): a save that arrives writes the copy once, and then the small mark of its arrival.
    third.evaluate('''() => {
      window.copyWrites = [];
      const put = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function(value, key) {
        if (this.name === "copies") window.copyWrites.push([key, typeof value]);
        return put.call(this, value, key);
      };
    }''')
    altro_editor(third).fill('Modifica contata')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Salvato nel cloud')
    third.wait_for_function('window.copyWrites.length >= 2')
    assert third.evaluate('window.copyWrites')==[['cloud','object'],['arrived','string']], third.evaluate('window.copyWrites')
    # 6.29 (H20): the copy is offered by the cloud revision it starts from, not by the device's
    # clock: a copy dated well before the cloud's last save still comes back.
    third.route('**/api/feedback',lambda route:route.abort() if route.request.method=='PUT' else route.continue_())
    altro_editor(third).fill('Modifica con orologio indietro')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Non salvato')
    third.evaluate('''() => new Promise((resolve, reject) => {
      const request = indexedDB.open(BACKUP_NAME, 1);
      request.onsuccess = () => {
        const store = request.result.transaction("copies", "readwrite").objectStore("copies");
        const read = store.get("cloud");
        read.onsuccess = () => {
          store.put({ ...read.result, at: "2000-01-01T00:00:00.000Z" }, "cloud");
          store.transaction.oncomplete = () => { request.result.close(); resolve(); };
        };
      };
      request.onerror = () => reject(request.error);
    })''')
    offers.clear()
    third.reload()
    expect(altro_editor(third)).to_have_text('Modifica con orologio indietro')
    assert 'confirm' in offers, offers
    third.unroute('**/api/feedback')
    third.evaluate('window.dispatchEvent(new Event("online"))')
    expect(third.locator('#saved')).to_contain_text('Salvato nel cloud')
    third.remove_listener('dialog',accept)
    # 6.29 (H3): the other device's save reloads the draft, and the attachments it already has,
    # here the two it uploaded itself, are not downloaded again.
    downloads=[]
    second.on('request',lambda request:downloads.append(request.url) if request.method=='GET' and '/api/files/' in request.url else None)
    second.evaluate('window.dispatchEvent(new Event("focus"))')
    expect(altro_editor(second)).to_have_text('Modifica con orologio indietro')
    assert downloads==[], downloads
    def notes(target):
        return target.evaluate('fetch("/api/feedback").then(response=>response.json()).then(draft=>draft.notes)')
    # DF-07 of the Vaglio review (2026-11-13): the save reaches the cloud and its answer is lost. The page finds its
    # own save there and goes on from it; until then the next save met a 412, and a reload lost it.
    def lost_answer(route):
        if route.request.method=='PUT':
            route.fetch()
            route.abort()
        else:
            route.continue_()
    third.route('**/api/feedback',lost_answer)
    altro_editor(third).fill('Risposta persa')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Salvato nel cloud')
    third.unroute('**/api/feedback')
    altro_editor(third).fill('Dopo la risposta persa')
    save(third)
    assert notes(third)=='Dopo la risposta persa', notes(third)
    # The same, with the cloud out of reach also for the check: the save fails, and the next one,
    # back online, finds the lost save in the cloud and goes on from it.
    lost={'put':False}
    def lost_then_offline(route):
        if route.request.method=='PUT' and not lost['put']:
            lost['put']=True
            route.fetch()
            route.abort()
        elif route.request.method=='PUT' or route.request.method=='GET':
            route.abort()
        else:
            route.continue_()
    third.route('**/api/feedback',lost_then_offline)
    altro_editor(third).fill('Persa e senza rete')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Non salvato')
    third.unroute('**/api/feedback')
    altro_editor(third).fill('Tornata la rete')
    save(third)
    assert notes(third)=='Tornata la rete', notes(third)
    # DF-08: a save that never gets an answer fails after the time limit, and frees the queue.
    # A limit of 1 ms stands for a server that never answers.
    third.evaluate('window.feedbackRemote.limits.document=1')
    altro_editor(third).fill('Senza risposta')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Il cloud non risponde')
    assert third.evaluate('pendingSaves')==0
    third.evaluate('window.feedbackRemote.limits.document=30000')
    altro_editor(third).fill('Risposta di nuovo')
    save(third)
    # The time limit can run out while the body is still coming, after the headers: the first run
    # of Feedback cloud after the Vaglio fixes (43480861373) showed 'signal timed out', the
    # browser's own words, because the body was read outside request(). Here every answer of the
    # document's address comes with its headers, and its body fails as the time limit makes it
    # fail, the same error the browser gives, whatever the timing: the save says the page's
    # message, and the next one, the address back, goes on.
    third.evaluate('''() => {
      const real = window.fetch;
      window.realFetch = real;
      window.fetch = async (...args) => {
        const response = await real(...args);
        if (!String(args[0]).endsWith('/api/feedback')) return response;
        const late = () => Promise.reject(new DOMException('signal timed out', 'TimeoutError'));
        for (const read of ['arrayBuffer', 'blob', 'json', 'text']) response[read] = late;
        return response;
      };
    }''')
    altro_editor(third).fill('Corpo senza tempo')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_contain_text('Il cloud non risponde')
    assert third.evaluate('pendingSaves')==0
    third.evaluate('window.fetch = window.realFetch')
    altro_editor(third).fill('Corpo di nuovo')
    save(third)
    assert notes(third)=='Corpo di nuovo', notes(third)
    # DF-09: two taps on Invia make one send.
    puts=[]
    third.on('request',lambda request:puts.append(request.url) if request.method=='PUT' and request.url.endswith('/api/feedback') else None)
    third.locator('#send').dblclick()
    expect(third.locator('#action-message')).to_contain_text('Giro reso leggibile')
    third.wait_for_timeout(500)
    assert len(puts)==1, puts
    # DF-09, second half: a copy of another round that never reached the cloud is offered as a
    # file, and then let go; until then it was dropped without a word.
    third.evaluate('''() => new Promise((resolve, reject) => {
      const request = indexedDB.open(BACKUP_NAME, 1);
      request.onsuccess = () => {
        const store = request.result.transaction("copies", "readwrite").objectStore("copies");
        store.put({draft:{schema:1,project:spec.project,version:"0.01",installed:"",device:"",notes:"Giro vecchio",
          entries:{},decisions:{},extra:{images:[]}},at:"2026-11-01T10:00:00.000Z",from:"x"}, "cloud");
        store.delete("arrived");
        store.transaction.oncomplete = () => { request.result.close(); resolve(); };
      };
      request.onerror = () => reject(request.error);
    })''')
    asked=[]
    def export_old(dialog):
        asked.append(dialog.message)
        dialog.accept()
    third.on('dialog',export_old)
    with third.expect_download() as old_round:
        third.reload()
    expected = project.replace(' ', '-') + '-feedback-0.01.zip'
    assert old_round.value.suggested_filename==expected, old_round.value.suggested_filename
    assert any('giro 0.01' in message for message in asked), asked
    third.remove_listener('dialog',export_old)
    asked.clear()
    third.reload()
    expect(third.locator('#saved')).to_contain_text('ripristinate dal cloud')
    assert asked==[], asked
    third_context.close()
    second_context.close()
    anonymous_context=browser.new_context()
    anonymous=anonymous_context.new_page()
    anonymous.goto(origin+'/feedback')
    expect(anonymous.get_by_role('link',name='Accedi')).to_be_visible()
    expect(anonymous.locator('.cloud-account a.cloud-account-action')).to_have_text('Accedi con GitHub')
    assert anonymous.locator('.cloud-account p').count() == 0
    expect(anonymous.locator('.cloud-account-logo')).to_be_hidden()
    expect(anonymous.locator('.cloud-account-user')).to_be_hidden()
    expect(anonymous.locator('#save')).to_be_disabled()
    expect(anonymous.locator('#saved')).to_contain_text('Accedi con GitHub')
    outcomes = anonymous.locator('button[data-status]')
    if outcomes.count():
        assert outcomes.first.evaluate('element => getComputedStyle(element).cursor') == 'default'
    # The field dims only after 400 ms disabled (feedback.css): a short read of a file no longer
    # makes it flash, so the check waits for the dimming.
    expect(anonymous.locator('#extra-section .file-button')).to_have_css('opacity', '0.55')
    assert anonymous.locator('#extra-section .file-button').evaluate('element => getComputedStyle(element).cursor') == 'default'
    assert anonymous.evaluate('indexedDB.databases().then(values=>values.length)')==0
    anonymous_context.close()
    assert not errors,errors
    browser.close()
print('Cloud locale: due dispositivi isolati, sincronizzazione, Supabase locale e PostgreSQL reale, conflitto senza sovrascrittura, SVG/ZIP originali, caricamento unico, JSON, copia di sicurezza nel browser ripresa dopo un ricaricamento, risposta del salvataggio persa e ritrovata nel cloud, salvataggio senza risposta chiuso dal tempo massimo, un solo invio per due tocchi, accesso riservato ed errore di rete verificati.')
