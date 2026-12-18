#!/usr/bin/env python3
"""hooks.py - gli hook di Claude per tutti i repo di Roccobot, da un posto solo.

PERCHÉ ESISTE. Fino al 2026-09-27 ogni repo aveva i suoi hook scritti in linea nel proprio
`.claude/settings.json`, e quelli dell'hub guardavano cartelle (`arda/top/`) che dal
2026-09-26 vivono in repo propri. Ma il difetto grosso era un altro, ed è misurato dal
2026-07-30: quando la sessione monta più repo affiancati, la radice di progetto è la cartella
che li CONTIENE, dove non c'è nessun `.claude/`, quindi nessun hook di progetto gira. Con un
repo per progetto quella è diventata la norma. Gli hook che girano comunque sono quelli delle
impostazioni UTENTE (`~/.claude/settings.json`), che non sanno in che repo si lavora: per
questo la logica vive qui, e capisce il repo dal comando o dal file che la chiamata tocca.

DOVE SI INSTALLA. Lo stesso comando, identico carattere per carattere, sta in tre posti: le
impostazioni utente (le scrive la riga del passo 0 del protocollo di avvio, in `Rules.md`, che è anche la
riga dello script di setup dell'ambiente), il `.claude/settings.json` dell'hub e quelli dei
repo dei siti. Claude Code toglie i doppioni fra comandi identici, quindi ogni controllo gira
una volta sola; e il comando cerca questo file in più percorsi, così vale da qualunque radice.

MODI (primo argomento; l'evento arriva in JSON su stdin):
  start     SessionStart: riallinea i repo puliti, confronta badge e datiVersion dei siti;
            dopo una compattazione indica invece le sezioni sul linguaggio da rileggere
  prompt    UserPromptSubmit: il promemoria sulla lingua (dal 2026-11-07, sua scelta
            Prevenzione-01), recupera i commit arrivati da fuori (salvataggi admin, bot), al
            primo messaggio del giorno di ogni sessione esegue il passo 0 del protocollo di
            avvio (dal 2026-11-08), e mostra le azioni di Rocco sulla bacheca Trello dopo il
            controllo precedente e le issue 'Dipendenze da leggere' cambiate da allora (dal
            2026-11-23, Campanello); sul Mac, le cose installate dalle sessioni da almeno due
            giorni e non ancora confermate (dal 2026-11-27, Scorta)
  edit      PreToolUse Edit|Write: riallinea il repo del file prima di toccarlo
  bash      PreToolUse Bash: blocca i comandi che stampano l'ambiente o un segreto, e fa i
            controlli prima di un `git commit`, che possono bloccarlo
  text      PreToolUse su PR, commenti, domande e artefatti: i caratteri del testo composto
  compact   PreCompact: il promemoria del brief
  (Fino al 2026-09-27 si chiamavano avvio, turno, modifica, testo e compatta; dal 2026-09-28
  quei nomi non sono più accettati, perché nessuna installazione li usa.)

⚠️ Un hook che blocca esce con 2 e scrive il perché su stderr: è quello che Claude legge.
⚠️ Nessun controllo deve rompere il lavoro per un suo guasto: un errore imprevisto qui dentro
esce 0 e lo dichiara, perché un hook che fallisce a vuoto bloccherebbe ogni comando.
"""
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rules_password  # noqa: E402
import shared  # noqa: E402

HUB = Path(__file__).resolve().parents[2]
BASE = HUB.parent                      # la cartella che contiene i repo
REFCHECK = HUB / '.memo' / 'scripts' / 'refcheck.py'
TRATTINI = (chr(0x2014), chr(0x2013))

# The time limits of the hooks, from the step-0 command in the hub's Rules.md: 60 seconds for
# `start`, 40 for `prompt`, 30 for `edit`. A hook past its limit is stopped by Claude Code with
# whatever it had still to print. Until 2026-11-13 (Vaglio, Macchine-21) the turn hook could need
# 50 seconds of fetches (13 repos on 8 threads, 25 seconds each) and then 30 of step 0. Now every
# repo has its own thread, so the fetches take as long as the slowest one.
TETTO_TURNO = 40
MARGINE_TURNO = 5           # printing and exit
FETCH_TURNO = 10            # at each message of Rocco's
FETCH_AVVIO = 20            # at the start, followed by catchup.py (20)
FETCH_MODIFICA = 15         # before an edit, followed by a merge


def git(repo, *args, timeout=20):
    try:
        r = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, r.stdout.strip()
    except (subprocess.TimeoutExpired, OSError):
        return 1, ''


def repos():
    """I repo clonati accanto all'hub, hub compreso."""
    return sorted(p for p in BASE.iterdir() if (p / '.git').exists()) if BASE.is_dir() else []


def radice(percorso):
    """Il repo che contiene un percorso, o None."""
    p = Path(percorso)
    d = p if p.is_dir() else p.parent
    while not d.exists() and d != d.parent:
        d = d.parent
    rc, out = git(d, 'rev-parse', '--show-toplevel', timeout=5)
    return Path(out) if rc == 0 and out else None


# Il ramo principale di un clone e il fetch di quel ramo vivono in shared.py, che li dà anche a
# catchup.py (Vaglio, Macchine-17).
ramo_principale = shared.main_branch
aggiorna = shared.fetch_main


def pulito(repo):
    return git(repo, 'status', '--porcelain', '--untracked-files=no', timeout=10)[1] == ''


def conta(repo, intervallo):
    rc, out = git(repo, 'rev-list', '--count', intervallo, timeout=10)
    return int(out) if rc == 0 and out.isdigit() else 0


def versioni(repo):
    """(badge, datiVersion) di un sito col badge di ripiego, altrimenti None."""
    src, dati = repo / 'index.src.html', repo / 'dati.js'
    if not (src.is_file() and dati.is_file()):
        return None
    b = re.search(r'vb-v">v</span>([0-9.]+)', src.read_text(encoding='utf-8', errors='replace'))
    d = re.search(r'datiVersion = "([0-9.]+)', dati.read_text(encoding='utf-8', errors='replace'))
    return (b.group(1), d.group(1)) if b and d else None


def leggi_evento():
    try:
        return json.load(sys.stdin)
    except (ValueError, OSError):
        return {}


# ── avvio ─────────────────────────────────────────────────────────────────────

# The sections of the universal rules about language, which fail in chat. They are the whole
# startup read of rules/Roccobot.md (the rest is read when the work needs it), and after a
# compaction they are read again: that text enters as the result of a read and the summary
# shortens it, while the CLAUDE.md files and what they import are reloaded by the system.
RILEGGERE = ('## 💬 Stile di comunicazione', '### Grammatica', '### 🙂 Formule da non usare',
             '### Caratteri', "## ⌨️ Comandi da terminale (richieste all'utente)")


def intervalli_rilettura(testo):
    # Each section runs to the next heading of level 3 or higher, so the `##` one keeps only its
    # introduction and a `###` one keeps its `####` subsections. Contiguous ranges are merged.
    righe = testo.splitlines()
    titoli = [(i, l) for i, l in enumerate(righe, 1) if re.match(r'#{2,3} ', l)]
    fatti = []
    for n, (i, l) in enumerate(titoli):
        if l.strip() in RILEGGERE:
            fine = titoli[n + 1][0] - 1 if n + 1 < len(titoli) else len(righe)
            nome = l.lstrip('#').strip()
            if fatti and fatti[-1][1] == i - 1:
                fatti[-1] = (fatti[-1][0], fine, fatti[-1][2] + [nome])
            else:
                fatti.append((i, fine, [nome]))
    return fatti


def rilettura(avvio=False):
    regole = BASE / 'tools' / 'rules' / 'Roccobot.md'
    if avvio:
        motivo = ("All'avvio delle regole universali si leggono solo le sezioni sul linguaggio, e il "
                  'resto quando il lavoro lo tocca')
    else:
        motivo = 'Dopo la compattazione il testo delle regole universali non è più in scena'
    if not regole.is_file():
        print(f'[start] {motivo}, e Roccobot/tools '
              'non è clonato: leggi ORA da One AI Memory (indice regole-condivise/universali.md) '
              'le sezioni ' +
              ', '.join(f"'{t.lstrip('#').strip()}'" for t in RILEGGERE) + '.')
        return
    fatti = intervalli_rilettura(regole.read_text(encoding='utf-8'))
    trovati = {n for _, _, nomi in fatti for n in nomi}
    mancanti = [t.lstrip('#').strip() for t in RILEGGERE if t.lstrip('#').strip() not in trovati]
    # One read returns at most about 25.000 tokens, and 547-1355 alone went over it on
    # 2026-09-28: pieces of 400 lines each fit in one read.
    parti = [f"righe {a}-{b} ({', '.join(repr(n) for n in nomi)})" for a, b, nomi in fatti]
    pezzi = [f'{i}-{min(i + 399, b)}' for a, b, _ in fatti for i in range(a, b + 1, 400)]
    print(f'[start] {motivo}: leggi ORA, per '
          f"intero e prima di rispondere, {regole}: {'; '.join(parti)}. Una lettura per pezzo: "
          f"{', '.join(pezzi)}.")
    if mancanti:
        print(f"[start] ATTENZIONE: titoli non trovati in Roccobot.md ({', '.join(mancanti)}): aggiorna "
              'RILEGGERE in hooks.py, e intanto rileggi quelle sezioni cercandole a mano.')


# (folder in the home, file, generated copy in tools/home/, Mac only)
HOME_FILES = (
    ('.codex', 'AGENTS.md', 'Codex-Antigravity.md', False),
    ('.gemini', 'AGENTS.md', 'Codex-Antigravity.md', False),
    ('.claude', 'CLAUDE.md', 'Claude.md', True),
)


def istruzioni_di_casa(home, copie, mac=None):
    """Rewrite the home instructions of Codex, Antigravity and Claude Code from tools/home/.

    The files of `copie` are generated copies (oamcopy.py: personal preferences plus a start block
    of the platform guide in One AI Memory), and ~/.codex/AGENTS.md, ~/.gemini/AGENTS.md and
    ~/.claude/CLAUDE.md are what the three agents load at the start of every session on Rocco's
    Mac. Only a session on the Mac reaches them, so the start of a Claude Code session there keeps
    them current (his choice Rinfresco-01). A home folder that does not exist is left alone (the
    agent is not installed); ~/.claude exists in the cloud too, so its file is written on the Mac
    only. The previous text goes to a .bak file next to it before it is replaced. Claude Code has
    already read its own file when this runs: the new one counts from the next session.
    """
    if mac is None:
        mac = sys.platform == 'darwin'
    righe = []
    for nome, file, copia, solo_mac in HOME_FILES:
        fonte = copie / copia
        cartella = home / nome
        if (solo_mac and not mac) or not fonte.is_file() or not cartella.is_dir():
            continue
        testo = fonte.read_text(encoding='utf-8')
        dest = cartella / file
        try:
            vecchio = dest.read_text(encoding='utf-8') if dest.exists() else None
            if vecchio == testo:
                continue
            if vecchio is not None:
                (cartella / (file + '.bak')).write_text(vecchio, encoding='utf-8')
            dest.write_text(testo, encoding='utf-8')
        except OSError as errore:
            righe.append(f'~/{nome}/{file} non aggiornato: {errore.strerror}')
            continue
        righe.append(f'~/{nome}/{file} aggiornato dalle istruzioni di One AI Memory'
                     + (f' (la versione di prima è in {file}.bak)' if vecchio is not None else ''))
    return righe


def repository_in_home(home):
    """A git repository in the home folder makes every file of the user a change of that repo
    (found on 2026-10-10 on Rocco's Mac: `~/.git`, deleted with his choice H1). His answer C1 of
    2026-10-11 asks for the rule and for this check at the start of every session."""
    if (home / '.git').exists():
        return (f'ATTENZIONE: c\'è un repository git nella cartella Inizio ({home / ".git"}): ogni file '
                'dell\'utente risulta una sua modifica. Non si crea mai; se c\'è, si chiede all\'utente '
                'se cancellarlo (Roccobot.md § \'🌿 Workflow git e versioni\').')
    return None


def mode_start(ev):
    if ev.get('source') == 'compact':
        rilettura()
        return
    def uno(repo):
        ramo = ramo_principale(repo)
        if not aggiorna(repo, ramo, FETCH_AVVIO):
            return f'{repo.name}: fetch non riuscito, nessun allineamento'
        corrente = git(repo, 'symbolic-ref', '--short', '-q', 'HEAD', timeout=5)[1]
        dietro = conta(repo, f'HEAD..origin/{ramo}')
        if not dietro:
            return None
        if corrente == ramo and pulito(repo):
            ok = git(repo, 'merge', '--ff-only', '--quiet', f'origin/{ramo}')[0] == 0
            return (f'{repo.name}: {dietro} commit recuperati da origin/{ramo}' if ok else
                    f'{repo.name}: {ramo} diverge da origin/{ramo}, nessun allineamento')
        perche = f"ramo '{corrente}'" if corrente != ramo else 'modifiche locali non committate'
        return f'{repo.name}: {dietro} commit dietro origin/{ramo} ({perche}): riallinea a mano'

    elenco = repos()
    with ThreadPoolExecutor(max(len(elenco), 1)) as ex:
        righe = [r for r in ex.map(uno, elenco) if r]
    # The git hooks of `.githooks/` (githook.py) work only once a clone points git at them, and
    # a fresh container clones everything anew: done here, it never depends on remembering it.
    for repo in repos():
        if (repo / '.githooks' / 'pre-commit').is_file() and \
                git(repo, 'config', '--get', 'core.hooksPath', timeout=5)[1] != '.githooks':
            git(repo, 'config', 'core.hooksPath', '.githooks', timeout=5)
            righe.append(f'{repo.name}: hook di git attivati (.githooks)')
    for repo in repos():
        v = versioni(repo)
        if v and v[0] != v[1]:
            righe.append(f'{repo.name}: versione disallineata, badge v{v[0]} contro datiVersion {v[1]} '
                         '(fonte unica: dati.js). Allinea il badge di index.src.html prima di committare.')
    utente = Path.home() / '.claude' / 'settings.json'
    try:
        d = json.loads(utente.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        d = {}
    installati = 'hooks.py' in json.dumps(d.get('hooks', {}))
    # Il permesso `Artifact` nelle impostazioni utente, come faceva l'hook dell'hub: vale dalla
    # sessione successiva, e copre chi non ha ancora la riga nello script di setup.
    al = d.setdefault('permissions', {}).setdefault('allow', [])
    if 'Artifact' not in al:
        al.append('Artifact')
        try:
            utente.parent.mkdir(parents=True, exist_ok=True)
            utente.write_text(json.dumps(d, indent=1), encoding='utf-8')
            righe.append('permesso Artifact scritto nelle impostazioni utente')
        except OSError:
            pass
    if not installati:
        righe.append('gli hook NON sono nelle impostazioni utente: nelle sessioni coi repo affiancati '
                     'non girano. La riga del passo 0 del protocollo di avvio (Rules.md dell\'hub) li installa, e '
                     'messa nello script di setup dell\'ambiente vale dalla sessione successiva.')
    # After the alignment above, so the copy in the tools clone is the latest one.
    righe += istruzioni_di_casa(Path.home(), BASE / 'tools' / 'home')
    avviso_inizio = repository_in_home(Path.home())
    if avviso_inizio:
        righe.insert(0, avviso_inizio)
    for r in righe:
        print(f'[start] {r}')
    rilettura(avvio=True)
    # What the other agents did since the last turn: catchup.py reads the stamp of the brief.
    # The remote branches were just fetched above, hence --no-fetch.
    catchup = HUB / '.memo' / 'scripts' / 'catchup.py'
    if catchup.is_file():
        try:
            r = subprocess.run([sys.executable, str(catchup), '--no-fetch'], capture_output=True,
                               text=True, timeout=20)
            out = r.stdout.strip().splitlines()
        except (subprocess.TimeoutExpired, OSError):
            out = []
        for riga in out[:40]:
            print(f'[catchup] {riga}')
        if len(out) > 40:
            print(f'[catchup] ... altre {len(out) - 40} righe: lancia catchup.py per il resto')


# ── la bacheca ────────────────────────────────────────────────────────────────
# Rocco's actions on the Trello board, shown at the start of the turn (his choices Sveglia-01, -02
# and -03 of 2026-11-03): no session hears from Trello by itself, so his tags, moves and
# assignments went unseen until he wrote about them. One call per message of his, through the
# rules-proxy Worker (route since its rev 10); every session sees everything, with the card's
# labels, and acts only on its own area (choice Area-01).
# ⚠️ Since 2026-11-13 (Vaglio, Macchine-20) the mark of the last check is kept per session, in a
# JSON file like the step-0 state: until then it was one file per computer (`trello-since`), so on
# Rocco's Mac, with several sessions in the same home folder, an action reached only the first
# session he wrote to, which could belong to another area. A session without a mark starts one
# day back, as a new container always did.

BACHECA, ROCCO, WORKER = shared.BOARD, shared.ROCCO, shared.WORKER
AGENTI = '6ae3acdf8660d605eb672abe'          # the agents' account, roccobot_ai
TAG_AGENTI = '@roccobot_ai'
LISTE_DI_RITORNO = {'Admin', 'Fatte'}       # his decisions: a card into or out of these lists
FILTRO_AZIONI = 'commentCard,updateCard:idList,addMemberToCard'
SEGNI_BACHECA = Path.home() / '.claude' / 'roccobot-bacheca.json'
GIORNI_SEGNO = 7                            # a session silent for longer leaves the file


def azioni_di_rocco(azioni, etichette, brief=''):
    """The lines to show for Trello's actions: Rocco's comments that tag the agents, his moves of a
    card into or out of Admin and Fatte, and the cards he assigns to the agents; oldest first, the
    time in Rome's zone. `etichette` maps a card's id to the names of its labels; `brief` is the
    text of the brief, and a card he moves into Fatte that the brief cites says so (Contromisura-04,
    2026-11-04: closed cards stayed in the brief as open work for days)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    righe = []
    for a in sorted(azioni or [], key=lambda a: a.get('date', '')):
        if a.get('idMemberCreator') != ROCCO:
            continue
        d, tipo = a.get('data') or {}, a.get('type')
        card = d.get('card') or {}
        if tipo == 'commentCard' and TAG_AGENTI in (d.get('text') or ''):
            testo = ' '.join((d.get('text') or '').split())
            cosa = f"commento: '{testo[:300]}{'...' if len(testo) > 300 else ''}'"
        elif tipo == 'updateCard' and 'listAfter' in d:
            prima, dopo = (d.get('listBefore') or {}).get('name'), (d.get('listAfter') or {}).get('name')
            if not {prima, dopo} & LISTE_DI_RITORNO:
                continue
            cosa = f'spostata da {prima} a {dopo}'
            if dopo == 'Fatte' and card.get('shortLink') and f"trello.com/c/{card['shortLink']}" in brief:
                cosa += '; il brief la cita: togli o riscrivi la sua voce in questo turno'
        elif tipo == 'addMemberToCard' and AGENTI in (d.get('idMember'), (d.get('member') or {}).get('id')):
            cosa = 'assegnata agli agenti'
        else:
            continue
        try:
            ora = datetime.fromisoformat(a['date'].replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Rome'))
            quando = ora.strftime('%d/%m %H:%M')
        except (KeyError, ValueError):
            quando = '?'
        nomi = ', '.join(etichette.get(card.get('id'), [])) or 'senza etichetta'
        righe.append(f"{quando}, '{card.get('name', '?')}' ({nomi}): {cosa} "
                     f"https://trello.com/c/{card.get('shortLink', '')}")
    return righe


def trello_get(path, query):
    """One GET to Trello through the Worker; None on any failure, so a slow Trello never blocks."""
    import urllib.request
    parola = rules_password.read()
    if not parola:
        return None
    corpo = json.dumps({'action': 'trello', 'password': parola, 'method': 'GET',
                        'path': path, 'query': query}).encode()
    req = urllib.request.Request(WORKER, data=corpo, method='POST', headers={
        'Content-Type': 'application/json', 'User-Agent': shared.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=6) as r:
            risposta = json.load(r)
    except Exception:
        return None
    return risposta.get('data') if isinstance(risposta, dict) and 'data' in risposta else None


def leggi_segni(percorso=None):
    percorso = percorso or SEGNI_BACHECA
    try:
        segni = json.loads(percorso.read_text(encoding='utf-8'))
        return segni if isinstance(segni, dict) else {}
    except (OSError, ValueError):
        return {}


def scrivi_segno(sessione, quando, adesso, percorso=None):
    """Write this session's mark. The file is read again just before writing and replaced in one
    step, so a session writing at the same moment loses at most its own mark, and then sees the
    same actions twice: never none."""
    from datetime import timedelta
    percorso = percorso or SEGNI_BACHECA
    vecchio = (adesso - timedelta(days=GIORNI_SEGNO)).strftime('%Y-%m-%dT%H:%M:%SZ')
    segni = {k: v for k, v in leggi_segni(percorso).items() if isinstance(v, str) and v >= vecchio}
    segni[sessione] = quando
    try:
        percorso.parent.mkdir(parents=True, exist_ok=True)
        provvisorio = percorso.with_name(f'{percorso.name}.{os.getpid()}')
        provvisorio.write_text(json.dumps(segni), encoding='utf-8')
        os.replace(provvisorio, percorso)
    except OSError:
        pass


def avvisi_bacheca(ev):
    from datetime import datetime, timedelta, timezone
    adesso = datetime.now(timezone.utc)
    sessione = ev.get('session_id') or 'senza-id'
    dal = leggi_segni().get(sessione) or (adesso - timedelta(days=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
    azioni = trello_get(f'/boards/{BACHECA}/actions', {'filter': FILTRO_AZIONI, 'since': dal, 'limit': '100'})
    if azioni is None:
        return []                   # the mark stays where it was: the next message asks again
    scrivi_segno(sessione, adesso.strftime('%Y-%m-%dT%H:%M:%SZ'), adesso)
    if not azioni_di_rocco(azioni, {}):
        return []                   # the labels cost two more calls: only when there is news
    carte = trello_get(f'/boards/{BACHECA}/cards', {'fields': 'idLabels'}) or []
    nomi = {e.get('id'): e.get('name') for e in (trello_get(f'/boards/{BACHECA}/labels', {'fields': 'name'}) or [])}
    etichette = {c.get('id'): [nomi[i] for i in c.get('idLabels', []) if nomi.get(i)] for c in carte}
    try:
        brief = (BASE / 'tools' / '.memo' / 'LATEST.md').read_text(encoding='utf-8')
    except OSError:
        brief = ''                  # tools not cloned: the move is shown without the reminder
    return azioni_di_rocco(azioni, etichette, brief)


# ── le dipendenze ─────────────────────────────────────────────────────────────
# The issues 'Dipendenze da leggere' that the weekly dependency check opens or comments (Campanello,
# Rocco's choices Avviso-03 and Aggiorno-01 of 2026-11-23): GitHub notifies him and no session, so
# on 2026-11-23 the versions found in AIV and Aomidori reached nobody. Every session sees the open
# ones that changed since its last look, with their repo, and the session that holds the repo's
# area reads and brings them in during that turn. One search per message of his, through `gh`; a
# failure shows nothing and leaves the mark where it was. A session without a mark sees them all.

TITOLO_DIPENDENZE = 'Dipendenze da leggere'
SEGNI_DIPENDENZE = Path.home() / '.claude' / 'roccobot-dipendenze.json'


def cerca_dipendenze():
    """The open issues titled TITOLO_DIPENDENZE in Rocco's repos, from GitHub's search, or None."""
    domanda = f'user:Roccobot "{TITOLO_DIPENDENZE}" in:title is:issue is:open'
    try:
        r = subprocess.run(['gh', 'api', '-X', 'GET', 'search/issues', '-f', f'q={domanda}',
                            '-f', 'per_page=50'], capture_output=True, text=True, timeout=8)
        if r.returncode != 0:
            return None
        trovate = json.loads(r.stdout).get('items')
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None
    if not isinstance(trovate, list):
        return None
    return [i for i in trovate if isinstance(i, dict) and i.get('title') == TITOLO_DIPENDENZE]


def righe_dipendenze(issue, dal):
    """One line per issue changed after `dal` (every one when `dal` is None), by repo, with the
    time of the change in Rome's zone."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    righe = []
    for i in sorted(issue, key=lambda i: i.get('repository_url', '')):
        cambiata = i.get('updated_at') or ''
        if dal and cambiata <= dal:
            continue
        repo = (i.get('repository_url') or '').rsplit('/', 1)[-1] or '?'
        try:
            ora = datetime.fromisoformat(cambiata.replace('Z', '+00:00')).astimezone(ZoneInfo('Europe/Rome'))
            quando = ora.strftime('%d/%m %H:%M')
        except ValueError:
            quando = '?'
        righe.append(f"{repo}: {i.get('html_url', '')} (aggiornata il {quando})")
    return righe


def avvisi_dipendenze(ev):
    from datetime import datetime, timezone
    adesso = datetime.now(timezone.utc)
    sessione = ev.get('session_id') or 'senza-id'
    dal = leggi_segni(SEGNI_DIPENDENZE).get(sessione)
    issue = cerca_dipendenze()
    if issue is None:
        return []                   # the mark stays where it was: the next message asks again
    scrivi_segno(sessione, adesso.strftime('%Y-%m-%dT%H:%M:%SZ'), adesso, SEGNI_DIPENDENZE)
    return righe_dipendenze(issue, dal)


# Scorta, Rocco's choices of 2026-11-27 (Pulizia-01-A, Attesa-01-A): a local session records in an
# inventory on the Mac what it installs outside a repo, and two days later asks him whether to keep
# it. The session cannot remember across days, so the turn hook reminds it. The logic is the house
# skill's script (`mac-cleanup` in tools), run here; without the inventory (cloud sessions, a Mac
# where nothing was recorded) nothing runs.
SCORTA_INVENTARIO = Path(os.environ.get('ROCCOBOT_INVENTORY')
                         or Path.home() / '.roccobot' / 'inventory.json')
SCORTA_SCRIPT = BASE / 'tools' / '.agents' / 'skills' / 'mac-cleanup' / 'inventory.py'
SCORTA_TEMPO = 10


def avvisi_scorta(script=None):
    script = script or SCORTA_SCRIPT
    if not SCORTA_INVENTARIO.exists() or not script.exists():
        return []
    try:
        r = subprocess.run([sys.executable, str(script), 'due'], capture_output=True, text=True,
                           timeout=SCORTA_TEMPO)
        voci = json.loads(r.stdout) if r.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        voci = None
    if voci is None:
        return ["inventario del Mac non letto: lancia a mano `inventory.py due` della skill mac-cleanup"]
    return [f"{v['path']} ({v['purpose']}, {v.get('mb', '?')} MB, installato dalla sessione "
            f"{v['session']} il {v['installed']})" for v in voci]


# ── turno ─────────────────────────────────────────────────────────────────────

# Rocco's rule of 2026-11-08: every day, at the first request he makes to each session, the session
# runs step 0 of the start protocol, which writes the permissions and brings the hook entries of the
# user settings up to date. The command has one source, the hub's Rules.md (§ '🚀 Protocollo di
# avvio'), read after the repos are realigned; the state file keeps the day each session ran it.
# Settings written inside a session count from the next one (measured on 2026-09-25).
PASSO0_STATO = Path.home() / '.claude' / 'roccobot-passo0.json'
PASSO0_TITOLO = '0. ⚠️⚠️ **PRIMA DI TUTTO'
IMPOSTAZIONI = Path.home() / '.claude' / 'settings.json'
PASSO0_MASSIMO = 15         # step 0 writes a JSON file: it takes well under a second
PASSO0_MINIMO = 3


def comando_passo_zero(testo):
    """The step-0 command: the first code block after the title of step 0 in the hub's Rules.md."""
    i = testo.find(PASSO0_TITOLO)
    if i < 0:
        return None
    m = re.search(r'```\n\s*(python3 -c .+?)\n\s*```', testo[i:], re.S)
    return m.group(1).strip() if m else None


def passo_zero_giornaliero(ev, oggi=None, tempo=PASSO0_MASSIMO):
    """Run step 0 if this session has not run it today; return the lines to show. `tempo` is
    what is left of the turn hook's time: with too little the step waits for the next message,
    since a hook stopped halfway would lose the language reminder too (Vaglio, Macchine-21)."""
    sessione = ev.get('session_id') or 'senza-id'
    oggi = oggi or date.today().isoformat()
    try:
        stato = json.loads(PASSO0_STATO.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        stato = {}
    if stato.get(sessione) == oggi:
        return []
    if tempo < PASSO0_MINIMO:
        return ['passo 0 rimandato al prossimo messaggio: il gancio del turno è vicino al suo tempo massimo']
    try:
        comando = comando_passo_zero((HUB / 'Rules.md').read_text(encoding='utf-8'))
    except OSError:
        comando = None
    if not comando:
        return ["passo 0 NON eseguito: il comando non si trova in Rules.md dell'hub, § '🚀 Protocollo di avvio'"]
    prima = IMPOSTAZIONI.read_bytes() if IMPOSTAZIONI.exists() else b''
    try:
        r = subprocess.run(['bash', '-c', comando], capture_output=True, text=True, timeout=tempo)
    except (subprocess.TimeoutExpired, OSError) as e:
        return [f'passo 0 NON riuscito: {e}']
    if r.returncode:
        return [f'passo 0 NON riuscito: {(r.stderr or r.stdout).strip()[:200]}']
    dopo = IMPOSTAZIONI.read_bytes() if IMPOSTAZIONI.exists() else b''
    stato = {k: v for k, v in stato.items() if v == oggi}
    stato[sessione] = oggi
    try:
        PASSO0_STATO.parent.mkdir(parents=True, exist_ok=True)
        PASSO0_STATO.write_text(json.dumps(stato), encoding='utf-8')
    except OSError:
        pass
    if dopo != prima:
        return ['passo 0 eseguito (primo messaggio di oggi): permessi e hook aggiornati nelle '
                'impostazioni utente, validi dalla sessione dopo; il codice degli hook è quello appena riallineato']
    return ['passo 0 eseguito (primo messaggio di oggi): permessi e hook già aggiornati']


def riallinea_turno(repo, tempo=FETCH_TURNO):
    """Bring in the commits that arrived from outside (admin saves, bots, other sessions), or say
    why not; None when the repo is current or the remote did not answer.
    ⚠️ Only a fast-forward, which cannot lose anything: no own commits (they would wait unpushed),
    a clean tree, and `merge --ff-only`, which stops on an untracked file that the remote adds
    with the same name. Until 2026-11-13 it was `reset --hard`, which overwrote that file without
    a word (Vaglio, Macchine-22); the start hook already used `--ff-only`."""
    ramo = ramo_principale(repo)
    if not aggiorna(repo, ramo, tempo):
        return None
    dietro = conta(repo, f'HEAD..origin/{ramo}')
    if not dietro:
        return None
    avanti = conta(repo, f'origin/{ramo}..HEAD')
    corrente = git(repo, 'symbolic-ref', '--short', '-q', 'HEAD', timeout=5)[1]
    if avanti:
        perche = f'{avanti} commit propri'
    elif not pulito(repo):
        perche = 'modifiche locali non committate'
    elif git(repo, 'merge', '--ff-only', '--quiet', f'origin/{ramo}')[0] == 0:
        return (f"{repo.name}: ramo '{corrente}' riallineato a origin/{ramo}, {dietro} commit recuperati "
                '(salvataggio admin, bot o altra sessione)')
    else:
        perche = 'un avanti veloce non riuscito (un file non tracciato che il remoto aggiunge?)'
    return (f'{repo.name}: ATTENZIONE, {dietro} commit dietro origin/{ramo} e {perche}: riallinea a mano '
            'prima di toccare quei file')


PROMEMORIA_LINGUA = ("[prompt] Scrivi a Rocco SOLO in italiano: ogni frase, anche quelle brevi fra "
                     "un comando e l'altro e il resoconto finale. Commit, commenti al codice e note "
                     "di rilascio seguono le regole del repo.")


def mode_prompt(ev):
    # Rocco's choice Prevenzione-01, 2026-11-07, after four relapses into English sentences in chat:
    # prevention only, since a check at the end of the turn would block after he has read the
    # message and cost a rewrite (it lived in this file for an hour, and he had it removed). The
    # reminder acts before the writing, when the rule read at start-up is far back in the context.
    print(PROMEMORIA_LINGUA)
    # ⚠️ A message that opens with ‼ (U+203C, with or without U+FE0E) or with two backslashes
    # is QUEUED, not urgent: rule in rules/Roccobot.md § "L'operatore ‼︎", which holds with
    # the /desc skill active too. The reminder is printed because the rule alone fell on
    # 2026-10-03, on a message that arrived while a turn was running.
    testa = (ev.get('prompt') or '').lstrip()
    if testa.startswith(('‼', '\\\\')):
        print(f"[prompt] {testa[:1] if testa.startswith('‼') else testa[:2]} = IN CODA: finisci "
              "il lavoro in corso (merge e verifiche compresi), di' in una riga che la voce è "
              "accodata, e solo dopo eseguila.")

    inizio = time.monotonic()
    elenco = repos()
    # One thread per repo, plus the board and the dependencies: the fetches take as long as the
    # slowest one.
    with ThreadPoolExecutor(len(elenco) + 3) as ex:
        bacheca = ex.submit(avvisi_bacheca, ev)
        dipendenze = ex.submit(avvisi_dipendenze, ev)
        scorta = ex.submit(avvisi_scorta)
        for r in ex.map(riallinea_turno, elenco):
            if r:
                print(f'[prompt] {r}')
        righe = bacheca.result()
        nuove = dipendenze.result()
        scadute = scorta.result()
    resta = TETTO_TURNO - MARGINE_TURNO - (time.monotonic() - inizio)
    for r in passo_zero_giornaliero(ev, tempo=min(PASSO0_MASSIMO, resta)):
        print(f'[prompt] {r}')
    if righe:
        print('[bacheca] Azioni di Rocco sulla bacheca dopo il controllo precedente. Una card della '
              'tua area la lavori tu; quelle di un\'altra area le lasci alla sua titolare.')
        for riga in righe:
            print(f'[bacheca] {riga}')
    if nuove:
        print("[dipendenze] Il controllo del lunedì ha versioni nuove da leggere. La sessione titolare "
              "dell'area del repo le legge e le porta dentro in questo turno, con le prove del "
              "progetto (Aggiorno-01); le altre sessioni le lasciano.")
        for riga in nuove:
            print(f'[dipendenze] {riga}')
    if scadute:
        print("[scorta] Installate sul Mac da almeno due giorni e non ancora confermate: dopo il lavoro "
              "chiesto, chiedi a Rocco se tenerle o cancellarle (skill mac-cleanup, punto 2).")
        for riga in scadute:
            print(f'[scorta] {riga}')


# ── modifica ──────────────────────────────────────────────────────────────────

def mode_edit(ev):
    f = (ev.get('tool_input') or {}).get('file_path') or ''
    repo = radice(f) if f else None
    if not repo:
        return
    ramo = ramo_principale(repo)
    corrente = git(repo, 'symbolic-ref', '--short', '-q', 'HEAD', timeout=5)[1]
    if corrente != ramo:
        print(f"[PreEdit] {repo.name}: ramo '{corrente}', nessun allineamento automatico a {ramo}")
        return
    if not pulito(repo):
        print(f'[PreEdit] {repo.name}: modifiche locali non committate, allineamento saltato')
        return
    aggiorna(repo, ramo, FETCH_MODIFICA)
    if git(repo, 'merge', '--ff-only', '--quiet', f'origin/{ramo}')[0] == 0:
        print(f"[PreEdit] {repo.name}: allineato a origin/{ramo} ({git(repo, 'rev-parse', '--short', 'HEAD')[1]})")
    else:
        print(f'[PreEdit] {repo.name}: {ramo} diverge da origin/{ramo}, risolvi a mano')


# ── bash: i controlli prima di un commit ─────────────────────────────────────

def segmenti(comando):
    """Il comando spezzato in comandi semplici, coi token già separati."""
    out = []
    for pezzo in re.split(r'&&|\|\||;|\n', comando):
        try:
            t = shlex.split(pezzo)
        except ValueError:
            t = pezzo.split()
        if t:
            out.append(t)
    return out


def commit_nel_comando(comando, cwd):
    """[(repo, messaggio o None, aggiunge, salta_hook)] per ogni `git commit` del comando;
    `salta_hook` è vero quando il comando non lascia girare gli hook di git (`--no-verify`, `-n`,
    o un `core.hooksPath` diverso passato con `-c`)."""
    trovati, qui, aggiunge = [], Path(cwd or os.getcwd()), False
    for t in segmenti(comando):
        if t[0] == 'cd' and len(t) > 1:
            qui = (qui / os.path.expanduser(t[1])).resolve()
            continue
        if t[0] != 'git':
            continue
        dove, i, salta_hook = qui, 1, False
        while i < len(t) and t[i].startswith('-'):
            if t[i] == '-C' and i + 1 < len(t):
                dove = (qui / os.path.expanduser(t[i + 1])).resolve()
                i += 2
                continue
            if t[i] == '-c' and i + 1 < len(t) and t[i + 1].lower().startswith('core.hookspath'):
                salta_hook = True
            i += 2 if t[i] == '-c' else 1
        sotto = t[i] if i < len(t) else ''
        resto = t[i + 1:]
        if sotto == 'add':
            aggiunge = True
        if sotto != 'commit':
            continue
        messaggio, j = [], 0
        while j < len(resto):
            a = resto[j]
            if a in ('-m', '--message') and j + 1 < len(resto):
                messaggio.append(resto[j + 1]); j += 2; continue
            if a.startswith('-m') and len(a) > 2 and not a.startswith('--'):
                messaggio.append(a[2:]); j += 1; continue
            if a in ('-F', '--file') and j + 1 < len(resto):
                try:
                    messaggio.append((dove / resto[j + 1]).read_text(encoding='utf-8'))
                except OSError:
                    pass
                j += 2; continue
            if re.fullmatch(r'-[a-zA-Z]*a[a-zA-Z]*', a) or a == '--all':
                aggiunge = True
            if re.fullmatch(r'-[a-zA-Z]*n[a-zA-Z]*', a) or a == '--no-verify':
                salta_hook = True
            j += 1
        repo = radice(dove)
        if repo:
            trovati.append((repo, '\n\n'.join(messaggio) if messaggio else None, aggiunge, salta_hook))
    return trovati


def hook_di_git_attivi(repo):
    """True when `git commit` in this repo runs githook.py through `.githooks/`: the setting is on,
    the two files are there, and they find the hub the way they look for it (this repo, or a clone
    named roccobot.github.io next to it). Without the hub they let the commit pass unchecked."""
    if git(repo, 'config', '--get', 'core.hooksPath', timeout=5)[1] != '.githooks':
        return False
    if not all((repo / '.githooks' / f).is_file() for f in ('pre-commit', 'commit-msg')):
        return False
    vicini = [repo] + [d for d in repo.parent.iterdir() if d.name.lower() == 'roccobot.github.io']
    return any((d / '.memo' / 'scripts' / 'githook.py').is_file() for d in vicini)


def diff_da_controllare(repo, aggiunge):
    """Le righe che entreranno nel commit. Con un `git add` nello stesso comando, a questo
    punto non sono ancora in stage: allora si guarda il lavoro contro HEAD, file nuovi compresi."""
    if not aggiunge:
        return git(repo, 'diff', '--cached', timeout=20)[1]
    parti = [git(repo, 'diff', 'HEAD', timeout=20)[1]]
    nuovi = git(repo, 'ls-files', '--others', '--exclude-standard', timeout=10)[1]
    for f in [x for x in nuovi.splitlines() if x][:200]:
        r = subprocess.run(['git', '-C', str(repo), 'diff', '--no-index', '/dev/null', f],
                           capture_output=True, text=True)
        parti.append(r.stdout)
    return '\n'.join(parti)


def refcheck(*args, stdin=None, cwd=None):
    if not REFCHECK.is_file():
        return 0, ''
    r = subprocess.run([sys.executable, str(REFCHECK), *args], input=stdin, capture_output=True,
                       text=True, timeout=60, cwd=cwd)
    return r.returncode, (r.stdout + r.stderr).strip()


def senza_terzi(diff):
    """Il diff senza i file delle skill di terzi: l'elenco di quali sono nostre vive in
    `refcheck.py`, e qui lo si legge da lì invece di ricopiarlo."""
    if not REFCHECK.is_file():
        return diff
    spec = importlib.util.spec_from_file_location('refcheck', REFCHECK)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.senza_terzi(diff)


def blocca(msg):
    print(msg, file=sys.stderr)
    sys.exit(2)


# The session environment holds real secrets (`RULES_PASSWORD`), and a command that prints it
# whole writes them into the transcript: it happened on 2026-10-15, with an `env` run to read the
# locale of the container. So a command that prints the whole environment, or a variable named
# like a secret, is blocked; any other variable is read by name (`printenv LANG`), and a secret
# is used without printing it (`curl -d "$RULES_PASSWORD"` passes).
# ⚠️ It is a brake against accidents, not a lock: a secret copied into another variable, a script
# file that prints it, or a command substitution (`echo "$(printenv X)"`) still pass. Since
# 2026-11-13 (Vaglio, Macchine-19) it also looks inside `bash -c`, `sh -c` and `eval`, at
# `declare -p`, at here-strings (`<<<`) fed to a command that prints its input, at the code of
# `python -c`, `node -e`, `perl -e` and `ruby -e`, and at the file of the rules password.
SEGRETO = re.compile(r'(PASSWORD|PASSWD|SECRET|TOKEN|_KEY|_PAT)$', re.I)
ASSEGNAZIONE = re.compile(r'[A-Za-z_][A-Za-z0-9_]*=.*', re.S)
VARIABILE = re.compile(r'\$\{?([A-Za-z_][A-Za-z0-9_]*)')
# The commands that print what they read, from a file or from their input.
STAMPANO = {'cat', 'tac', 'nl', 'head', 'tail', 'less', 'more', 'bat', 'od', 'xxd', 'hexdump',
            'strings', 'base64', 'rev', 'fold', 'tee', 'cut', 'sort', 'uniq', 'paste', 'column',
            'tr', 'grep', 'egrep', 'fgrep', 'rg', 'sed', 'awk'}
# Their first argument is a pattern, not a file: `grep -rn rules-password .` looks for the name.
CON_MODELLO = {'grep', 'egrep', 'fgrep', 'rg', 'sed', 'awk'}
SHELL = {'sh', 'bash', 'zsh', 'dash', 'ksh'}
FILE_PAROLA = rules_password.FILE.name  # read first on Rocco's Mac
# The flags that give an interpreter its code on the command line; `node -p` prints the result.
CODICE = {'python': ('-c',), 'python3': ('-c',), 'node': ('-e', '--eval', '-p', '--print', '-pe'),
          'perl': ('-e', '-E'), 'ruby': ('-e',)}
STAMPA_CODICE = re.compile(r'\b(print|pprint|console\.(log|error|info|warn|dir)|'
                           r'(process|sys)\.std(out|err)\.write)\s*\(')
AMBIENTE_INTERO = re.compile(r'os\.environ(?!\s*\[|\.get\b)|process\.env(?!\s*\[|\.\w)')


def comandi_semplici(comando):
    """The command split into simple commands, on `;`, `&&`, `||`, pipes, `&` and new lines, with
    quotes respected: `bash -c "echo $X | cat"` keeps its string whole. Leading assignments
    (`LC_ALL=C.UTF-8 ./gradlew`) are dropped, so the command comes first, and so are the brackets
    of a subshell. A command shlex cannot read (an open quote) falls back to splitting on spaces."""
    try:
        lx = shlex.shlex(comando, posix=True, punctuation_chars=';&|<>()\n')
        lx.whitespace, lx.whitespace_split, lx.commenters = ' \t\r', True, ''
        token = list(lx)
    except ValueError:
        token = comando.replace('\n', ' ; ').split()
    out, t = [], []
    for x in token + [';']:
        if x and set(x) <= set(';&|\n'):
            while t and ASSEGNAZIONE.fullmatch(t[0]):
                t = t[1:]
            if t:
                out.append(t)
            t = []
        elif x not in ('(', ')'):
            t.append(x)
    return out


def _stampa_nel_codice(codice):
    """Why a line of Python or JavaScript prints a secret or the whole environment, or None: the
    arguments of every print call are read, so a secret sent somewhere else does not count."""
    for m in STAMPA_CODICE.finditer(codice):
        livello, i = 1, m.end()
        while i < len(codice) and livello:
            livello += {'(': 1, ')': -1}.get(codice[i], 0)
            i += 1
        argomento = codice[m.end():i]
        segreti = [n for n in re.findall(r'[A-Z_][A-Z0-9_]*', argomento) if SEGRETO.search(n)]
        if segreti:
            return f"il codice stampa un segreto ({', '.join(segreti)})"
        if AMBIENTE_INTERO.search(argomento):
            return "il codice stampa l'ambiente intero"
    return None


def stampa_ambiente(t, profondita=0):
    """Why the simple command `t` prints the whole environment or a secret, or None."""
    nome, arg = os.path.basename(t[0]), t[1:]
    if any(re.search(r'/proc/[^/\s]+/environ', a) for a in t):
        return "legge l'ambiente di un processo da /proc"

    def dentro(testo):
        # A command written as a string runs like one typed: the same checks, one level down.
        if profondita >= 3:
            return None
        for interno in comandi_semplici(testo):
            motivo = stampa_ambiente(interno, profondita + 1)
            if motivo:
                return motivo
        return None

    if nome == 'env':
        # `env` prints the environment unless it runs a command; `-i` empties it first, and
        # `-S` is a command written as a string.
        i = 0
        while i < len(arg):
            a = arg[i]
            if a in ('-i', '--ignore-environment', '-S', '--split-string') or a.startswith('--split-string='):
                return None
            if a in ('-u', '--unset', '-C', '--chdir'):
                i += 2
                continue
            if a.startswith('-') or ASSEGNAZIONE.fullmatch(a):
                i += 1
                continue
            return stampa_ambiente(arg[i:], profondita + 1) if profondita < 3 else None
        return "`env` senza un comando da lanciare stampa l'ambiente intero"
    if nome in SHELL:
        # `bash -c 'script'`, `bash -lc 'script'`: the script is the first argument after the flag.
        for i, a in enumerate(arg):
            if a.startswith('-') and not a.startswith('--') and 'c' in a[1:]:
                script = next((s for s in arg[i + 1:] if not s.startswith('-')), '')
                return dentro(script)
        return None
    if nome == 'eval':
        return dentro(' '.join(arg))
    if nome in CODICE:
        for i, a in enumerate(arg[:-1]):
            if a in CODICE[nome] or (nome.startswith('python') and re.fullmatch(r'-[A-Za-z]*c', a)):
                codice = arg[i + 1]
                if a in ('-p', '--print', '-pe'):
                    codice = f'print({codice})'
                if nome in ('perl', 'ruby'):
                    # Without brackets (`print $ENV{X}`, `puts ENV['X']`): a print and a secret.
                    segreti = [n for n in re.findall(r'[A-Z_][A-Z0-9_]*', codice) if SEGRETO.search(n)]
                    if segreti and re.search(r'\b(print|say|puts|p|printf)\b', codice):
                        return f"il codice stampa un segreto ({', '.join(segreti)})"
                    return None
                return _stampa_nel_codice(codice)
        return None
    if nome in STAMPANO:
        # The rules password file (rules_password.FILE): a path to it, or its name alone where it
        # cannot be a pattern.
        file_ = [a for a in arg if a.endswith('/' + FILE_PAROLA)
                 or (a == FILE_PAROLA and nome not in CON_MODELLO)]
        if file_:
            return f'`{nome}` stampa il file della parola delle regole ({file_[0]})'
        # A here-string goes to the command's input, and these print it.
        for i, a in enumerate(arg[:-1]):
            if a == '<<<':
                segreti = [m for m in VARIABILE.findall(arg[i + 1]) if SEGRETO.search(m)]
                if segreti:
                    return f"`{nome}` stampa un segreto passato con `<<<` ({', '.join(segreti)})"
        return None
    if nome in ('declare', 'typeset', 'export', 'readonly'):
        opzioni = [a for a in arg if a.startswith('-')]
        segreti = [a for a in arg if not a.startswith('-') and SEGRETO.search(a.split('=')[0])
                   and '=' not in a]
        if segreti and any('p' in o for o in opzioni):
            return f"`{nome} -p` stampa un segreto ({', '.join(segreti)})"
    if nome == 'printenv':
        nomi = [a for a in arg if not a.startswith('-')]
        if not nomi:
            return "`printenv` senza un nome stampa l'ambiente intero"
        segreti = [n for n in nomi if SEGRETO.search(n)]
        if segreti:
            return f"`printenv` stampa un segreto ({', '.join(segreti)})"
        return None
    if nome in ('export', 'declare', 'typeset') and all(a.startswith('-') for a in arg):
        return f'`{nome}` senza un nome stampa le variabili esportate'
    if nome == 'set' and not arg:
        return '`set` senza argomenti stampa tutte le variabili'
    if nome in ('echo', 'printf'):
        segreti = [m for a in arg for m in re.findall(r'\$\{?([A-Za-z_][A-Za-z0-9_]*)', a) if SEGRETO.search(m)]
        if segreti:
            return f"`{nome}` stampa un segreto ({', '.join(segreti)})"
    return None


def testi_gh_api(t, cwd):
    """The `title` and `body` fields of a `gh api` command, inline (`-f body=...`) or read from
    the file of `-F body=@file`. Since the built-in GitHub MCP server was retired (Ritiro,
    2026-12-04) pull requests and comments are written this way, and the `text` hook, which read
    the fields of those MCP tools, no longer sees them."""
    if len(t) < 2 or Path(t[0]).name != 'gh' or t[1] != 'api':
        return []
    testi, i = [], 2
    while i < len(t):
        a, valore, file_ok = t[i], None, False
        for flag, legge in (('-f', False), ('--raw-field', False), ('-F', True), ('--field', True)):
            if a == flag and i + 1 < len(t):
                valore, file_ok = t[i + 1], legge
                i += 1
            elif a.startswith(flag + '=') and flag.startswith('--'):
                valore, file_ok = a[len(flag) + 1:], legge
            elif a.startswith(flag) and len(flag) == 2 and len(a) > 2:
                valore, file_ok = a[2:], legge
            if valore is not None:
                break
        i += 1
        if valore is None or '=' not in valore:
            continue
        chiave, testo = valore.split('=', 1)
        if chiave not in ('title', 'body'):
            continue
        if file_ok and testo.startswith('@') and testo != '@-':
            f = Path(testo[1:])
            f = f if f.is_absolute() else Path(cwd or '.') / f
            try:
                testo = f.read_text(encoding='utf-8')
            except OSError:
                continue
        testi.append(testo)
    return testi


def mode_bash(ev):
    comando = (ev.get('tool_input') or {}).get('command') or ''
    for t in comandi_semplici(comando):
        motivo = stampa_ambiente(t)
        if motivo:
            blocca(f'Comando bloccato: {motivo}. Le variabili d\'ambiente della sessione contengono '
                   'segreti (RULES_PASSWORD), che non si stampano mai: una variabile si legge per nome '
                   '(`printenv LANG`), e un segreto si usa senza stamparlo.')
        testi = [x for x in testi_gh_api(t, ev.get('cwd')) if x.strip()]
        if testi:
            rc, out = refcheck('--text', stdin='\n\n'.join(testi))
            if rc:
                blocca('Comando bloccato: caratteri o formule fuori regola nel titolo o nel corpo '
                       f'mandato con `gh api` (PR, issue o commento).\n{out}')
    if 'git' not in comando or 'commit' not in comando:
        return
    commit = commit_nel_comando(comando, ev.get('cwd'))
    if not commit:
        return
    regole_viste = False
    for repo, messaggio, aggiunge, salta_hook in commit:
        ramo = ramo_principale(repo)
        aggiorna(repo, ramo)
        dietro = conta(repo, f'HEAD..origin/{ramo}')
        if dietro:
            blocca(f'Commit bloccato in {repo.name}: {dietro} commit dietro origin/{ramo} (salvataggio '
                   'admin, bot o altra sessione). Riallinea a origin/' + ramo + ' e riapplica sopra: '
                   'se il file è dati.js, per nome e mai per indice (Rules.md di roccobot.github.io, § Branch, '
                   'allineamento e push).')
        v = versioni(repo)
        if v and v[0] != v[1]:
            blocca(f'Commit bloccato in {repo.name}: badge v{v[0]} contro datiVersion {v[1]} (fonte '
                   'unica: dati.js). Allinea il badge di ripiego in index.src.html prima di committare.')
        # The rest (dashes, refcheck.py on the added lines, on the message and on the rule files)
        # is what githook.py does through `.githooks/` at the same commit: when those hooks will
        # run, they do it once, at the moment git records the commit (Vaglio, Macchine-23: every
        # commit of Claude ran the same three checks twice, and the full one costs seconds). The
        # two checks above need the network or the sites, and githook.py does not do them.
        if not salta_hook and hook_di_git_attivi(repo):
            continue
        diff = senza_terzi(diff_da_controllare(repo, aggiunge))
        aggiunte =[l for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++')]
        if any(c in l for l in aggiunte for c in TRATTINI):
            blocca(f'Commit bloccato in {repo.name}: trattino lungo (em-dash o en-dash) nelle righe '
                   'aggiunte. Tolleranza zero per entrambi: trattino breve negli intervalli (1954-55), '
                   'altrimenti virgola, due punti o parentesi.')
        # Il controllo completo dei file di regole gira solo se il commit ne tocca uno: su un
        # commit che non li cambia non ha niente da dire, e bloccarlo per un difetto di un altro
        # repo fermerebbe il lavoro (è successo il 2026-09-27 a una sessione su AIV).
        toccati = re.findall(r'^\+\+\+ b/(.+)$', diff, flags=re.M)
        if shared.touches_rules(toccati) and not regole_viste:
            regole_viste = True
            rc, out = refcheck()
            if rc:
                blocca('Commit bloccato: riferimenti incrociati rotti nei file di regole, o caratteri '
                       f'fuori regola in quei file.\n{out}')
        # Un messaggio vuoto non si passa: `--text` senza testo esce 2, e il blocco direbbe
        # 'caratteri fuori regola' dove non c'è niente (un messaggio vuoto lo rifiuta git).
        if messaggio is not None and messaggio.strip():
            rc, out = refcheck('--text', stdin=messaggio)
            if rc:
                blocca(f'Commit bloccato in {repo.name}: caratteri o formule fuori regola nel MESSAGGIO '
                       f'di commit.\n{out}')
        if diff.strip():
            rc, out = refcheck('--diff', stdin=diff, cwd=repo)
            if rc:
                blocca(f'Commit bloccato in {repo.name}: accento reso con apostrofo, caporale vietato, apice curvo o formula fuori '
                       f'regola, nelle righe aggiunte (vale in ogni file, commenti compresi).\n{out}')
            if out:
                print(out)


# ── testo: quello che si compone dentro una chiamata a uno strumento ─────────

CAMPI_TESTO = ('title', 'body', 'question', 'header', 'label', 'description')
# One AI Memory MCP write tools: old_text is intentionally excluded from memory_edit so an agent
# can fix an existing forbidden character without the hook rejecting the search passage itself.
CAMPI_OAM = {
    'memory_write': ('content', 'reason'),
    'memory_edit': ('new_text', 'reason'),
    'memory_append': ('text', 'title', 'reason'),
}


def oam_tool_base(nome):
    """Returns the OAM write tool name (memory_write/edit/append) regardless of MCP server prefix."""
    for base in CAMPI_OAM:
        if nome == base or nome.endswith('__' + base):
            return base
    return None


def raccogli(x, fuori):
    if isinstance(x, dict):
        for k, v in x.items():
            if k in CAMPI_TESTO and isinstance(v, str):
                fuori.append(v)
            else:
                raccogli(v, fuori)
    elif isinstance(x, list):
        for v in x:
            raccogli(v, fuori)


def nota_troppo_grande(base, nota, ti, cartella=None):
    """The refusal for a write that would make a note of One AI Memory grow past its limit.

    The note's current text comes from the ai-memory clone next to the hub, which the turn hook
    keeps aligned; without it only memory_write, which sends the whole note, can be measured. A
    write that leaves a note smaller than it was passes even past the limit, so a note that is
    already too large can still be split.
    """
    cartella = Path(cartella) if cartella else BASE / 'ai-memory'
    file = cartella / nota
    try:
        attuale = len(file.read_bytes()) if file.is_file() else None
    except OSError:
        attuale = None
    misura = lambda campo: len((ti.get(campo) or '').encode('utf-8'))
    if base == 'memory_write':
        dopo = misura('content')
    elif attuale is None:
        return None
    elif base == 'memory_append':
        dopo = attuale + misura('title') + misura('text') + 4
    else:
        dopo = attuale - misura('old_text') + misura('new_text')
    limite = shared.oam_note_limit(nota)
    if dopo <= limite or (attuale is not None and dopo <= attuale):
        return None
    return (f'Scrittura bloccata: {nota} arriverebbe a circa {dopo} byte, oltre il limite di {limite} '
            f'per una nota di One AI Memory. Dividi la nota in note più piccole per argomento (con un '
            f'indice se serve) o togli la storia e i doppioni; il limite di una nota si alza solo per '
            f'scelta del titolare, in OAM_NOTE_EXCEPTIONS di shared.py dell\'hub.')


def mode_text(ev):
    nome = ev.get('tool_name') or ''
    ti = ev.get('tool_input') or {}
    if nome == 'Artifact':
        f = ti.get('file_path') or ''
        if (ti.get('action') or 'publish') != 'publish' or ti.get('asset') or not f.endswith('.html'):
            return
        rc, out = refcheck('--html', f)
        if rc:
            blocca(f'Pubblicazione bloccata: caratteri o formule fuori regola nel testo visibile di {f}.\n{out}')
        return
    testi = []
    base_oam = oam_tool_base(nome)
    if base_oam:
        for campo in CAMPI_OAM[base_oam]:
            val = ti.get(campo)
            if isinstance(val, str):
                testi.append(val)
    else:
        raccogli(ti, testi)
    # Campi tutti vuoti: niente da controllare, e `--text` senza testo esce 2.
    if not any(t.strip() for t in testi):
        return
    # A note of OAM is a file of the ai-memory clone next to the hub: its path lets refcheck apply
    # the exceptions registered for that note (the Terramare quotes between guillemets).
    destino = []
    if base_oam and isinstance(ti.get('path'), str) and ti['path'].strip():
        nota = ti['path'].strip().lstrip('/')
        nota = nota if nota.endswith('.md') else nota + '.md'
        destino = [f'--as={BASE / "ai-memory" / nota}']
        troppo = nota_troppo_grande(base_oam, nota, ti)
        if troppo:
            blocca(troppo)
    rc, out = refcheck('--text', *destino, stdin='\n\n'.join(testi))
    if rc:
        blocca(f'Chiamata bloccata ({nome}): caratteri o formule fuori regola nel testo. Il messaggio '
               f'di commit passa da un file e si controlla da sé; questo testo no, per questo c\'è il gancio.\n{out}')


# ── compatta ──────────────────────────────────────────────────────────────────

def mode_compact(_ev):
    print("[PreCompact] Il riassunto può accorciare, NON può perdere voci aperte: riporta per intero "
          "le cose ancora da fare, le domande senza risposta e le richieste dell'utente non ancora evase.")
    print('[PreCompact] Dopo la compattazione il TESTO di Roccobot.md non è più in scena: gli hook e '
          'refcheck.py controllano file, commit e chiamate, ma non la chat. Per questo, a compattazione '
          'finita, il gancio di avvio dice quali sezioni sul linguaggio rileggere.')
    brief = BASE / 'tools' / '.memo' / 'LATEST.md'
    if not brief.is_file():
        print('[PreCompact] ATTENZIONE: brief non trovato. Se Roccobot/tools non è agganciato, '
              'scrivilo via Worker rules-proxy prima di compattare.')
        return
    testa = brief.read_text(encoding='utf-8').splitlines()[:1]
    if testa and date.today().isoformat() in testa[0]:
        print(f'[PreCompact] brief di consegna aggiornato a oggi: {brief}')
    else:
        print(f"[PreCompact] ATTENZIONE: il brief è vecchio ({(testa[0] if testa else '').strip('# ')}). "
              'Esegui la skill handoff in modo scrittura PRIMA di compattare.')


MODI = {'start': mode_start, 'prompt': mode_prompt, 'edit': mode_edit,
        'bash': mode_bash, 'text': mode_text, 'compact': mode_compact}

if __name__ == '__main__':
    modo = sys.argv[1] if len(sys.argv) > 1 else ''
    if modo not in MODI:
        print(f'uso: hooks.py {{{"|".join(MODI)}}} < evento.json', file=sys.stderr)
        sys.exit(0)
    evento = leggi_evento()
    try:
        MODI[modo](evento)
    except SystemExit:
        raise
    except Exception as e:                      # un guasto del gancio non blocca il lavoro
        print(f'[hook] {modo}: errore interno, controllo saltato ({type(e).__name__}: {e})')
        sys.exit(0)
