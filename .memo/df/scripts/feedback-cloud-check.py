"""Exercise the real Worker and its local Supabase/PostgreSQL service with isolated browser sessions.

Start Wrangler with the development-only secret documented in cloud/feedback/Cloud-guide.md.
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
    SYNC_ERROR='Errore di sincronizzazione: salva in locale per sicurezza'
    def save(page):
        page.locator('#floating-save').click()
        expect(page.locator('#saved')).to_have_text('Salvato su cloud.')
    def holds(page,question):
        """Waits until a question the page answers with a promise is true. `wait_for_function` does
        not: it takes the promise itself for a yes, and goes on whatever the answer is."""
        end=time.monotonic()+15
        while not page.evaluate(question):
            assert time.monotonic()<end, question
            page.wait_for_timeout(50)
    # --- An old page left open, and a round left without sending it ---
    # An old page is the page of today served as the round 0.9.0; the round it reads again from its
    # own address, to know whether it is an old one, is today's. The round 0.9.0 has to be the first
    # one in the cloud, so these cases come before the others, on an empty store. The page of a round
    # taken back is served in the same way, as the round 99.0.0.
    OLD,BACK='0.9.0','99.0.0'
    DATA=re.compile(r'(<script id="feedback-data" type="application/json">\{"project": *"[^"]*", *"version": *")[^"]+')
    def as_round(ctx,version):
        def served(route):
            if route.request.resource_type != 'document':
                return route.continue_()
            response=route.fetch()
            body,count=DATA.subn(lambda found:found[1]+version,response.text())
            assert count==1, 'Versione del giro non trovata nella pagina.'
            route.fulfill(response=response,body=body)
        ctx.route(lambda url:urlparse(url).path=='/feedback',served)
    answering={}
    def cloud(target):
        return target.evaluate('fetch("/api/feedback").then(response=>response.json())')
    def dialogs(target,accept=True):
        """The words of every confirmation from now on, each answered with [accept]."""
        asked=[]
        if target in answering:
            target.remove_listener('dialog',answering[target])
        def answer(dialog):
            asked.append((dialog.type,dialog.message))
            dialog.accept() if accept else dialog.dismiss()
        answering[target]=answer
        target.on('dialog',answer)
        return asked
    def exported(download):
        target=Path(temporary)/'giro.zip'
        download.save_as(str(target))
        with zipfile.ZipFile(target) as container:
            return json.loads(container.read('feedback.json'))
    def sync(target):
        target.evaluate('window.dispatchEvent(new Event("focus"))')
    def locked(target,round_,edits=False,back=False):
        """The page says it is not in force: fields locked, Esporta and Copia usable, a way out."""
        text=('È tornato in vigore il giro ' if back else 'È uscito il giro ')+round_+': ricarica la pagina'
        expect(target.locator('#saved')).to_have_text(text)
        expect(target.locator('#saved')).to_have_class(re.compile('error'))
        expect(target.locator('#round-reload')).to_be_visible()
        if edits:
            expect(target.locator('.toast')).to_contain_text(re.compile('Le ultime modifiche non sono nel cloud|Salvataggio non riuscito'))
        for command in ['#save','#send','#reset','#floating-save','#notes']:
            expect(target.locator(command)).to_be_disabled()
        expect(altro_editor(target)).to_have_attribute('contenteditable','false')
        expect(target.locator('#export')).to_be_enabled()
        expect(target.locator('#copy')).to_be_enabled()
    old_context,unfixed_context,typing_context=context(),context(),context()
    for ctx in (old_context,unfixed_context,typing_context):
        as_round(ctx,OLD)
    old=page(old_context)
    assert old.evaluate('spec.version')==OLD
    assert cloud(old)=={'draft':None}, 'Archivio di prova non vuoto: riavvialo prima di questa prova.'
    altro_editor(old).fill('Risposte del giro vecchio')
    save(old)
    unfixed,typing=page(unfixed_context),page(typing_context)
    for target in (unfixed,typing):
        expect(altro_editor(target)).to_have_text('Risposte del giro vecchio')
        expect(target.locator('#saved')).to_have_text('Salvato su cloud.')
    # The new round finds answers never sent: it offers them as a file, once, and the cloud keeps
    # them until the first edit.
    new_context=context()
    new=new_context.new_page()
    new.on('pageerror',lambda error:errors.append(str(error)))
    asked=dialogs(new)
    with new.expect_download() as left:
        new.goto(origin+'/feedback')
    today=new.evaluate('spec.version')
    assert asked==[('confirm','Il giro 0.9.0 contiene risposte non inviate. Vuoi esportarle in un file prima di passare al giro '+today+'?')], asked
    left=exported(left.value)
    assert (left['version'],left['notes'])==(OLD,'Risposte del giro vecchio'), left
    expect(new.locator('#save')).to_be_enabled()
    expect(altro_editor(new)).to_have_text('')
    assert cloud(new)['notes']=='Risposte del giro vecchio'
    asked.clear()
    new.reload()
    expect(new.locator('#save')).to_be_enabled()
    assert asked==[], asked
    # Answers that change after the offer are offered again. The page already open does not ask while
    # the other device writes: it asks once, at the first edit.
    for words in ['Risposte del giro vecchio, continuate','Risposte del giro vecchio, finite']:
        altro_editor(old).fill(words)
        save(old)
        sync(new)
        new.wait_for_function('words=>leftRound?.notes===words',arg=words)
        expect(new.locator('#saved')).to_have_text('Salvato su cloud.')
    assert asked==[], asked
    expect(altro_editor(new)).to_have_text('')
    with new.expect_download() as left:
        altro_editor(new).fill('Risposte del giro nuovo')
    assert exported(left.value)['notes']=='Risposte del giro vecchio, finite'
    save(new)
    assert len(asked)==1 and 'Il giro 0.9.0 contiene risposte non inviate.' in asked[0][1], asked
    assert (cloud(new)['version'],cloud(new)['notes'])==(today,'Risposte del giro nuovo')
    asked.clear()
    # The old page comes back in front: it leaves the new round alone, also after a key.
    sync(old)
    locked(old,today)
    old.keyboard.press('Control+s')
    expect(old.locator('.toast.is-visible')).to_contain_text('Salvataggio non riuscito')
    old.evaluate('changed()')
    old.wait_for_timeout(600)
    assert cloud(old)['notes']=='Risposte del giro nuovo', cloud(old)
    # A page without that care, as the ones already open are: it empties the draft it loads and saves
    # over its revision. The Worker refuses, and the page keeps the edit and says it is not saved.
    unfixed.evaluate('roundInForce=async()=>"";lockForOtherRound=()=>{};')
    sync(unfixed)
    expect(altro_editor(unfixed)).to_have_text('')
    altro_editor(unfixed).fill('Tocco sulla scheda vecchia')
    unfixed.locator('#floating-save').click()
    expect(unfixed.locator('#saved')).to_have_text(SYNC_ERROR)
    expect(unfixed.locator('.toast.is-visible')).to_have_text('È uscito il giro '+today+': ricarica la pagina.')
    expect(altro_editor(unfixed)).to_have_text('Tocco sulla scheda vecchia')
    assert cloud(unfixed)['notes']=='Risposte del giro nuovo', cloud(unfixed)
    # An edit made on the old page before it knew: refused, kept in the browser, and offered as a
    # file after the reload, which the browser does not warn about.
    altro_editor(typing).fill('Scritto prima di saperlo')
    typing.locator('#floating-save').click()
    locked(typing,today,edits=True)
    asked=dialogs(typing)
    typing_context.unroute_all()
    with typing.expect_download() as left:
        typing.locator('#round-reload').click()
    assert exported(left.value)['notes']=='Scritto prima di saperlo'
    assert [kind for kind,_ in asked]==['confirm'] and 'giro 0.9.0' in asked[0][1], asked
    expect(altro_editor(typing)).to_have_text('Risposte del giro nuovo')
    expect(typing.locator('#round-reload')).to_have_count(0)
    # Opened late, the old page is locked from the start, and shows nothing of the new round.
    late=old_context.new_page()
    late.goto(origin+'/feedback')
    locked(late,today)
    expect(altro_editor(late)).to_have_text('')
    # A document published by mistake and taken back: the cloud holds a later round, but the page
    # is the one the Worker serves now. It offers the answers as a file and goes on. The Worker's half,
    # a later draft replaced by the page in force, is in worker-test.mjs: here only its answer changes.
    def later_draft(route):
        if route.request.method!='GET':
            return route.continue_()
        response=route.fetch()
        route.fulfill(response=response,json={**response.json(),'version':BACK,'installed':'','notes':'Giro pubblicato per errore'})
    new.route('**/api/feedback',later_draft)
    asked=dialogs(new,accept=False)
    new.reload()
    expect(new.locator('#save')).to_be_enabled()
    assert 'Il giro 99.0.0 contiene risposte non inviate.' in asked[0][1], asked
    new.unroute('**/api/feedback')
    altro_editor(new).fill('Dal giro tornato indietro')
    save(new)
    assert (cloud(new)['version'],cloud(new)['notes'])==(today,'Dal giro tornato indietro')
    # The page of the round taken back, still open, is locked too, and the Worker refuses its save.
    back_context=context()
    as_round(back_context,BACK)
    taken_back=back_context.new_page()
    taken_back.goto(origin+'/feedback')
    locked(taken_back,today,back=True)
    refused=taken_back.evaluate('''async version => {
      const response = await fetch("/api/feedback"), tag = response.headers.get("ETag");
      const draft = {...await response.json(), version, installed: "", notes: "Dal giro ritirato"};
      const saved = await fetch("/api/feedback", {method: "PUT", headers: {"If-Match": tag, "X-Feedback-Revision": tag}, body: JSON.stringify(draft)});
      return [saved.status, await saved.json()];
    }''',BACK)
    assert refused==[409,{'error':'È tornato in vigore il giro '+today+': ricarica la pagina.','round':today}], refused
    assert cloud(new)['notes']=='Dal giro tornato indietro'
    for ctx in (old_context,unfixed_context,typing_context,new_context,back_context):
        ctx.close()
    first_context=context(lose_if_match=True)
    first=page(first_context)
    # A new test run starts with the current draft, then explicitly resets its test namespace.
    first.once('dialog',lambda dialog:dialog.accept())
    first.locator('#reset').click()
    expect(first.locator('#saved')).to_have_text('Salvato su cloud.')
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
    expect(first.locator('#saved')).to_have_text('Salvato su cloud.')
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
    # The round sent, on its own: the document, its version and the hour.
    sent_line=re.compile(r'^DF di '+re.escape(first.title().removeprefix('DF '))+' '+re.escape(first.evaluate('spec.version'))+r' inviato alle \d\d:\d\d$')
    first.locator('#send').click()
    expect(first.locator('#action-message')).to_have_text(re.compile('Giro inviato|Hai dato riscontro'))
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
    expect(second.locator('#saved')).to_have_text(sent_line)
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
    expect(first.locator('#saved')).to_have_text(SYNC_ERROR)
    expect(first.locator('.toast.is-visible')).to_contain_text('versione salvata nel cloud è cambiata')
    expect(comment_editor(first)).to_have_text('Modifica contemporanea')
    # Closed and opened again, the page says that this browser holds answers the cloud does not have,
    # and offers them as a file; it does not put them over the other device's.
    asked=dialogs(first)
    with first.expect_download() as conflicted:
        first.reload()
    conflicted=exported(conflicted.value)
    answers=[conflicted['notes'],*(value['comment'] for value in conflicted['entries'].values())]
    assert 'Modifica contemporanea' in answers, answers
    assert [kind for kind,_ in asked]==['beforeunload','confirm'] and 'dove nel frattempo ne sono state salvate altre' in asked[1][1], asked
    expect(comment_editor(first)).to_have_text('Ultima versione del secondo browser')
    asked.clear()
    first.reload()
    expect(first.locator('#save')).to_be_enabled()
    assert asked==[], asked
    # A copy that says what the cloud says did arrive, and only its confirmation was lost.
    save(first)
    first.evaluate('''async () => {
      const copy = await readBackup();
      await writeBackup({draft: copy.draft, at: "2026-01-01T00:00:00.000Z", from: "x"});
    }''')
    first.reload()
    expect(first.locator('#save')).to_be_enabled()
    assert asked==[], asked
    assert first.evaluate('readBackup().then(copy=>copy.arrived)')
    first_context.close()
    sync(second)
    # The line says the same words before and after, so the wait is on the revision, and on the end of
    # the reload: the revision moves before the new draft takes the place of the old one.
    holds(second,'() => window.feedbackRemote.hasUpdates().then(updates => !updates && !syncing)')
    expect(second.locator('#saved')).to_have_text('Salvato su cloud.')
    # Files go to storage once; metadata saves do not re-upload them.
    put_files=[]
    second.on('request',lambda request:put_files.append(request.url) if request.method=='PUT' and '/api/files/' in request.url else None)
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,'w') as container:
        container.writestr('nome originale.txt','File originale')
    svg=b'<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20"><circle cx="10" cy="10" r="8" fill="#43B59E"/></svg>'
    attach_host = second.locator('.test').first if using_proof else second.locator('#extra-section')
    attach_host.locator('.images').set_input_files([{'name':'disegno originale.svg','mimeType':'image/svg+xml','buffer':svg},{'name':'fonti originali.zip','mimeType':'application/zip','buffer':archive.getvalue()}])
    expect(attach_host.locator('.image-list figure')).to_have_count(2)
    save(second)
    assert len(put_files)==2, put_files
    # Deleted, saved without it and then put back with Annulla: the cloud has it again, the same file
    # in the same place.
    def stored_files():
        return second.evaluate('fetch("/api/feedback").then(response=>response.json()).then(draft=>[...Object.values(draft.entries),draft.extra].flatMap(entry=>entry.images).map(file=>[file.name,file.storageKey]))')
    both=stored_files()
    attach_host.locator('.image-list figure').first.get_by_role('button',name='Elimina').click()
    second.wait_for_function('() => revision===persistedRevision')
    assert stored_files()==both[1:], stored_files()
    second.locator('.toast.is-visible').get_by_role('button',name='Annulla').click()
    second.wait_for_function('() => revision===persistedRevision')
    assert stored_files()==both, stored_files()
    put_files.clear()
    altro_editor(second).fill('**Testo letterale**')
    save(second)
    assert put_files==[], put_files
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
        whole=json.loads(container.read('feedback.json'))
        assert whole['device']=='Dispositivo di prova, versione 27'
        if tablet:
            assert whole['tablet']=='Tablet di prova, Android 15'
        attached=whole['entries'][first_id]['images'] if using_proof else whole['extra']['images']
        assert [file['name'] for file in attached]==['disegno originale.svg','fonti originali.zip']
        assert container.read(attached[0]['file'])==svg
        assert container.read(attached[1]['file'])==archive.getvalue()
    assert third.evaluate('indexedDB.databases().then(values=>values.map(value=>value.name))')==[project.split(' ')[0].lower() + '-feedback-backup']
    # Failure remains visible; it must not pretend to be a successful cloud save.
    third.route('**/api/feedback',lambda route:route.abort() if route.request.method=='PUT' else route.continue_())
    altro_editor(third).fill('Modifica senza connessione')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
    expect(altro_editor(third)).to_have_text('Modifica senza connessione')
    third.locator('#send').click()
    expect(third.locator('#action-message')).to_contain_text('Invio non riuscito')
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
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
    expect(altro_editor(third)).to_have_text('Modifica senza connessione')
    third.unroute('**/api/feedback')
    third.evaluate('window.dispatchEvent(new Event("online"))')
    # The send that had failed went with it.
    expect(third.locator('#saved')).to_have_text(sent_line)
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
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    third.wait_for_function('window.copyWrites.length >= 2')
    assert third.evaluate('window.copyWrites')==[['cloud','object'],['arrived','string']], third.evaluate('window.copyWrites')
    # 6.29 (H20): the copy is offered by the cloud revision it starts from, not by the device's
    # clock: a copy dated well before the cloud's last save still comes back.
    third.route('**/api/feedback',lambda route:route.abort() if route.request.method=='PUT' else route.continue_())
    altro_editor(third).fill('Modifica con orologio indietro')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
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
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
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
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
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
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
    third.unroute('**/api/feedback')
    altro_editor(third).fill('Tornata la rete')
    save(third)
    assert notes(third)=='Tornata la rete', notes(third)
    # Another edit saved without the network, after the one that arrived: the cloud still holds a save
    # of this page. It goes on from it, and after a reload it offers to put the last edit back.
    def lost_and_edited(first_words,then):
        lost['put']=False
        third.route('**/api/feedback',lost_then_offline)
        for words in (first_words,then):
            altro_editor(third).fill(words)
            third.locator('#floating-save').click()
            expect(third.locator('#saved')).to_have_class(re.compile('error'))
        third.unroute('**/api/feedback')
        assert notes(third)==first_words, notes(third)
    lost_and_edited('Arrivata uno','Rimasta uno')
    third.evaluate('window.dispatchEvent(new Event("online"))')
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    assert notes(third)=='Rimasta uno', notes(third)
    lost_and_edited('Arrivata due','Rimasta due')
    asked=dialogs(third)
    third.reload()
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    assert [kind for kind,_ in asked]==['beforeunload','confirm'] and asked[1][1].endswith('Vuoi ripristinarle?'), asked
    assert notes(third)=='Rimasta due', notes(third)
    # A copy of another tab that never arrived is not written over: it is set aside, and offered as a
    # file at the next opening, once.
    third.evaluate('''async () => {
      const store = await backupStore("readwrite");
      store.put({draft: {...structuredClone(draft), notes: "Scritto in un'altra scheda"}, at: "2026-01-02T00:00:00.000Z", from: "x"}, "cloud");
    }''')
    altro_editor(third).fill('Scritto in questa scheda')
    save(third)
    asked=dialogs(third)
    with third.expect_download() as pending:
        third.reload()
    assert exported(pending.value)['notes']=="Scritto in un'altra scheda"
    assert len(asked)==1 and 'ne sono state salvate altre' in asked[0][1], asked
    expect(altro_editor(third)).to_have_text('Scritto in questa scheda')
    holds(third,'() => readKept().then(copies => !copies.length)')
    asked.clear()
    third.reload()
    expect(third.locator('#save')).to_be_enabled()
    assert asked==[], asked
    third.remove_listener('dialog',answering.pop(third))
    # DF-08: a save that never gets an answer fails after the time limit, and frees the queue.
    # A limit of 1 ms stands for a server that never answers.
    third.evaluate('window.feedbackRemote.limits.document=1')
    altro_editor(third).fill('Senza risposta')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_have_text(SYNC_ERROR)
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
    expect(third.locator('#saved')).to_have_text(SYNC_ERROR)
    assert third.evaluate('pendingSaves')==0
    third.evaluate('window.fetch = window.realFetch')
    altro_editor(third).fill('Corpo di nuovo')
    save(third)
    assert notes(third)=='Corpo di nuovo', notes(third)
    # DF-09: two taps on Invia make one send.
    puts=[]
    third.on('request',lambda request:puts.append(request.url) if request.method=='PUT' and request.url.endswith('/api/feedback') else None)
    third.locator('#send').dblclick()
    expect(third.locator('#action-message')).to_have_text(re.compile('Giro inviato|Hai dato riscontro'))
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
    expect(third.locator('#saved')).to_have_text(sent_line)
    assert asked==[], asked
    # --- What the page says of saves and sends ---
    offline=lambda route:route.abort()
    def back_online(target):
        target.unroute('**/api/feedback')
        target.evaluate('window.dispatchEvent(new Event("online"))')
    # Azzera tutto and Importa are done when their save arrives: until then they are on this page
    # only, and the cloud keeps the answers of before.
    altro_editor(third).fill('Risposte da tenere')
    save(third)
    with third.expect_download() as pending:
        third.locator('#export').click()
    kept=Path(temporary)/'kept.zip'
    pending.value.save_as(str(kept))
    third.route('**/api/feedback',offline)
    third.once('dialog',lambda dialog:dialog.accept())
    third.locator('#reset').click()
    expect(third.locator('#action-message')).to_have_text('Risposte azzerate solo in questa pagina: nel cloud ci sono ancora quelle di prima.')
    third.locator('#import').set_input_files(str(kept))
    expect(third.locator('#action-message')).to_have_text('Risposte importate solo in questa pagina: non sono ancora salvate nel cloud.')
    back_online(third)
    expect(third.locator('#action-message')).to_contain_text('Risposte importate e ripristinate.')
    assert notes(third)=='Risposte da tenere', notes(third)
    # A send that fails and leaves with the network's return is told as sent, on the state line too.
    third.route('**/api/feedback',offline)
    third.locator('#send').click()
    expect(third.locator('#action-message')).to_contain_text('Invio non riuscito')
    back_online(third)
    expect(third.locator('#action-message')).to_have_text(re.compile('Giro inviato|Hai dato riscontro'))
    expect(third.locator('#saved')).to_have_text(sent_line)
    assert cloud(third)['completed']
    third.reload()
    expect(third.locator('#saved')).to_have_text(sent_line)
    # An edit after a send is not in what was sent: the line says no more that the round is sent.
    third.locator('#send').click()
    expect(third.locator('#action-message')).to_have_text(re.compile('Giro inviato|Hai dato riscontro'))
    altro_editor(third).fill('Corretto dopo l\'invio')
    expect(third.locator('#action-message')).to_have_text('')
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    assert cloud(third)['completed'] is None
    # An edit made after a send that failed takes its place: the round is not told as sent.
    third.route('**/api/feedback',offline)
    third.locator('#send').click()
    expect(third.locator('#action-message')).to_contain_text('Invio non riuscito')
    altro_editor(third).fill('Cambiato prima della rete')
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
    back_online(third)
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    expect(third.locator('#action-message')).to_have_text('')
    assert cloud(third)['completed'] is None
    # The state line after a check of the cloud that failed: the line of before comes back with the
    # network, and an expired session is told as one.
    before=third.locator('#saved').inner_text()
    third.route('**/api/feedback',offline)
    sync(third)
    expect(third.locator('#saved')).to_have_text(SYNC_ERROR)
    third.unroute('**/api/feedback')
    sync(third)
    expect(third.locator('#saved')).to_have_text(before)
    expect(third.locator('#saved')).not_to_have_class(re.compile('error'))
    cookies=third_context.cookies()
    third_context.clear_cookies()
    sync(third)
    expect(third.locator('#saved')).to_have_text('Sessione scaduta: accedi con GitHub')
    expect(third.locator('.cloud-account')).to_contain_text('Accedi')
    third_context.add_cookies(cookies)
    sync(third)
    expect(third.locator('#saved')).to_have_text(before)
    expect(third.locator('.cloud-account')).to_contain_text('Esci')
    # An edit stopped by the expired session leaves by itself once the session is back.
    third_context.clear_cookies()
    altro_editor(third).fill('Scritto a sessione scaduta')
    third.locator('#floating-save').click()
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
    expect(third.locator('.cloud-account')).to_contain_text('Accedi')
    sync(third)
    third.wait_for_timeout(300)
    expect(third.locator('#saved')).to_have_class(re.compile('error'))
    third_context.add_cookies(cookies)
    sync(third)
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    expect(third.locator('.cloud-account')).to_contain_text('Esci')
    assert notes(third)=='Scritto a sessione scaduta', notes(third)
    # A text longer than the Worker saves: the page names its field and asks the Worker nothing. The
    # file exported meanwhile, and the browser's copy, still open.
    puts.clear()
    field='il testo di Altro'
    if using_proof:
        field='il commento della prova '+first_id
        third.evaluate('id=>{entry(id).comment="a".repeat(100001);changed();hydrate();}',first_id)
    else:
        third.evaluate('draft.notes="a".repeat(100001);changed();hydrate();')
    too_short='Non salvato: un testo supera i 100.000 caratteri'
    too_long='Non salvato: '+field+' supera i 100.000 caratteri. Accorcialo e allega il testo intero come file .txt.'
    expect(third.locator('#saved')).to_have_text(too_short)
    expect(third.locator('.toast.is-visible')).to_have_text(too_long)
    assert puts==[], puts
    with third.expect_download() as pending:
        third.locator('#export').click()
    pending.value.save_as(str(kept))
    asked=dialogs(third)
    third.reload()
    expect(third.locator('#saved')).to_have_text(too_short)
    assert [kind for kind,_ in asked]==['beforeunload','confirm'], asked
    third.locator('#import').set_input_files(str(kept))
    expect(third.locator('#action-message')).to_contain_text('Risposte importate solo in questa pagina')
    if using_proof:
        third.evaluate('id=>{entry(id).comment="a".repeat(100000);changed();hydrate();}',first_id)
    else:
        third.evaluate('draft.notes="a".repeat(100000);changed();hydrate();')
    expect(third.locator('#saved')).to_have_text('Salvato su cloud.')
    # --- Files given while the page reads another device's answers ---
    # The picker of a phone closes, the page comes back to the front and looks for the other device's
    # answers, and the files arrive meanwhile: they wait, and join those answers.
    if using_proof:
        third.evaluate('id=>{entry(id).comment="Breve";changed();hydrate();}',first_id)
    else:
        third.evaluate('draft.notes="";changed();hydrate();')
    third.locator('#floating-save').click()
    third.wait_for_function('() => revision===persistedRevision')
    # Holds the answers once they have come, until `release()`.
    second.evaluate('''() => {
      const load = feedbackRemote.load;
      window.holding = false;
      feedbackRemote.load = async (...given) => {
        const answers = await load(...given);
        if (window.holding) await new Promise((done) => { window.release = () => { window.release = null; done(); }; });
        return window.asRead ? window.asRead(answers) : answers;
      };
    }''')
    def settled(target):
        holds(target,'() => window.feedbackRemote.hasUpdates().then(updates => !updates && !syncing && revision===persistedRevision)')
    def note(name):
        return {'name':name,'mimeType':'text/plain','buffer':name.encode()}
    def extra_files(target):
        return [file['name'] for file in cloud(target)['extra']['images']]
    sync(second)
    settled(second)
    present=extra_files(second)
    taking=second.locator('#extra-section')
    def other_device(text):
        """The other device writes, and this page starts to read it and stops halfway, locked."""
        altro_editor(third).fill(text)
        save(third)
        second.evaluate('window.holding=true')
        sync(second)
        second.wait_for_function('() => Boolean(window.release)')
        expect(taking.locator('.images')).to_be_disabled()
    other_device('Dal dispositivo accanto')
    taking.locator('.images').set_input_files([note('scelto.txt')])
    # A second batch, dropped before the first one is in.
    taking.dispatch_event('drop',{'dataTransfer':second.evaluate_handle('''() => {
      const data=new DataTransfer(); data.items.add(new File(["trascinato"],"trascinato.txt",{type:"text/plain"})); return data; }''')})
    second.wait_for_timeout(100)
    expect(taking.locator('.image-list figure')).to_have_count(len(present))
    second.evaluate('() => { window.holding=false; window.release(); }')
    expect(taking.locator('.image-list figure')).to_have_count(len(present)+2)
    expect(altro_editor(second)).to_have_text('Dal dispositivo accanto')
    expect(taking.locator('.images')).to_be_enabled()
    settled(second)
    assert extra_files(second)==present+['scelto.txt','trascinato.txt'], extra_files(second)
    assert notes(second)=='Dal dispositivo accanto', notes(second)
    # The other way round: the page starts reading the other device while it reads the files.
    sync(third)
    settled(third)
    altro_editor(third).fill('Scritto mentre legge i file')
    save(third)
    second.evaluate('''() => {
      const read = Blob.prototype.arrayBuffer;
      Blob.prototype.arrayBuffer = async function () {
        if (this instanceof File) await new Promise((done) => { window.readOn = done; });
        return read.call(this);
      };
      window.readAsBefore = () => { Blob.prototype.arrayBuffer = read; window.readOn(); };
    }''')
    taking.locator('.images').set_input_files([note('lento.txt')])
    second.wait_for_function('() => Boolean(window.readOn)')
    sync(second)
    expect(altro_editor(second)).to_have_text('Scritto mentre legge i file')
    second.evaluate('window.readAsBefore()')
    expect(taking.locator('.image-list figure')).to_have_count(len(present)+3)
    settled(second)
    assert extra_files(second)==present+['scelto.txt','trascinato.txt','lento.txt'], extra_files(second)
    assert notes(second)=='Scritto mentre legge i file', notes(second)
    # A file chosen with Importa waits as well, and is what stays.
    sync(third)
    settled(third)
    altro_editor(third).fill('Dal file importato')
    save(third)
    with third.expect_download() as pending:
        third.locator('#export').click()
    pending.value.save_as(str(kept))
    other_device('Scritto dopo il file')
    asked=dialogs(second)
    second.locator('#import').set_input_files(str(kept))
    second.wait_for_timeout(200)
    assert asked==[], asked
    second.evaluate('() => { window.holding=false; window.release(); }')
    expect(second.locator('#action-message')).to_contain_text('Risposte importate e ripristinate.')
    assert len(asked)==1, asked
    expect(altro_editor(second)).to_have_text('Dal file importato')
    settled(second)
    assert notes(second)=='Dal file importato', notes(second)
    # The answers turn out to be of a later round: the files have no place here, and the page says so.
    sync(third)
    settled(third)
    other_device('Prima del giro nuovo')
    taking.locator('.images').set_input_files([note('tardi.txt')])
    second.evaluate('''(round) => {
      window.asRead = (answers) => ({...answers, version: round});
      feedbackRemote.publishedRound = async () => round;
      window.holding=false; window.release();
    }''',BACK)
    expect(second.locator('.toast.is-visible')).to_have_text('File non allegati: ricarica la pagina e allegali di nuovo.')
    expect(second.locator('#saved')).to_have_text('È uscito il giro '+BACK+': ricarica la pagina')
    expect(taking.locator('.images')).to_be_disabled()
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
print('Cloud locale: due dispositivi isolati, sincronizzazione, Supabase locale e PostgreSQL reale, conflitto senza sovrascrittura, SVG/ZIP originali, caricamento unico, JSON, copia di sicurezza nel browser ripresa dopo un ricaricamento, copia rimasta nel browser dopo un conflitto offerta come file, pagina di un giro precedente fermata prima di toccare il giro nuovo, giro lasciato senza invio offerto una volta sola, giro pubblicato per errore e ritirato, riga di stato dopo invii, modifiche, errori e sessione scaduta, testo troppo lungo nominato, risposta del salvataggio persa e ritrovata nel cloud, salvataggio senza risposta chiuso dal tempo massimo, un solo invio per due tocchi, file scelti, trascinati e importati durante la lettura di un altro dispositivo, accesso riservato ed errore di rete verificati.')
