#!/usr/bin/env python3
"""Build the static feedback document from the canonical Markdown and app version.

One generator for every DF (AIV, Aomidori's Mac and Android, Difform), the same file in each
repository: what belongs to a product (its source, page, version, interface texts and header)
lives in the profiles of feedback_profiles.py, next to this file. `--profile NAME` picks one;
without it, the first of the table."""
from pathlib import Path
import hashlib
import html
import json
import plistlib
import re
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve().relative_to(ROOT).as_posix()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from feedback_profiles import PROFILES  # noqa: E402

# A round is `x.yy` (SlimVer) or `x.y.z` (SemVer); a test is its round and a number. Historical
# SlimVer rounds keep their identifiers after a product moves to SemVer.
VERSION_PATTERN = r'\d+\.\d+(?:\.\d+)?'
IDENTIFIER_PATTERN = VERSION_PATTERN + r'-\d+'
# The three outcomes are written here only: the page reads them from the embedded data, and the
# CSS colours an outcome through its kind, never through its label.
OUTCOMES = [('Tutto OK', 'ok'), ('Accettabile', 'warn'), ('Non approvato', 'bad')]


def plist_version(path):
    """A Mac app's version, CFBundleShortVersionString in its Info.plist, its only source."""
    return plistlib.loads((ROOT / path).read_bytes())['CFBundleShortVersionString']


def gradle_version(path):
    """An Android app's version, versionName in its build.gradle.kts, its only source."""
    found = re.search(r'^\s*versionName\s*=\s*"(' + VERSION_PATTERN + r')"', (ROOT / path).read_text(encoding='utf-8'), re.M)
    if not found:
        raise SystemExit(f'versionName non trovato in {path}')
    return found[1]


def strings_localizable(path):
    """The Mac's Italian interface texts, `"key" = "text";` per line, with \\" and \\n unescaped."""
    texts = {}
    entry = re.compile(r'^"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)";\s*$')
    for line in (ROOT / path).read_text(encoding='utf-8').splitlines():
        match = entry.match(line)
        if match:
            texts[match[1]] = re.sub(r'\\(.)', lambda m: '\n' if m[1] == 'n' else m[1], match[2])
    return texts


def android_text(element):
    """A text of an Android resource as the app shows it: `\\'`, `\\"`, `\\n`, `\\t` and `\\uXXXX`
    unescaped, as the resource compiler does (until 2026-12-11 AIV's DF showed `\\'`)."""
    text = ''.join(element.itertext())
    return re.sub(r'\\(u[0-9a-fA-F]{4}|.)',
                  lambda m: chr(int(m[1][1:], 16)) if len(m[1]) == 5 else {'n': '\n', 't': '\t'}.get(m[1], m[1]),
                  text)


def strings_android(folder):
    """Android's Italian interface texts: every XML of the folder, as Android merges them (since
    AIV's 6.30, F50 of the 6.25 review: the six strings of `healing.xml` were never seen as new
    or changed). A plural is its quantities, an array its items; the untranslatable texts are
    left out (they are names, not texts to approve). No folder yet, no texts yet."""
    texts = {}
    for file in sorted((ROOT / folder).glob('*.xml')):
        for element in ET.parse(file).getroot():
            name = element.get('name')
            if element.get('translatable') == 'false':
                continue
            if element.tag == 'string':
                texts[name] = android_text(element)
            elif element.tag == 'plurals':
                texts[name] = ' | '.join(f"{item.get('quantity')}: {android_text(item)}" for item in element)
            elif element.tag == 'string-array':
                texts[name] = ' | '.join(android_text(item) for item in element)
    return texts


def pbxproj_version(path):
    """A Mac app's version written only in its Xcode project, MARKETING_VERSION in project.pbxproj
    (Nami: its Info.plist says $(MARKETING_VERSION)). Every configuration must agree."""
    found = set(re.findall(r'^\s*MARKETING_VERSION\s*=\s*"?(' + VERSION_PATTERN + r')"?;', (ROOT / path).read_text(encoding='utf-8'), re.M))
    if len(found) != 1:
        raise SystemExit(f'MARKETING_VERSION in {path}: ' + (', '.join(sorted(found)) or 'non trovato'))
    return found.pop()


def strings_xcstrings(folder):
    """A Mac app's Italian interface texts from its string catalogs, every .xcstrings under the
    folder (Nami). The key is the catalog's key, prefixed by the table and a slash for every table
    but Localizable (a storyboard's `Main/nLO-cW-deo.title`); a plural is its quantities, as on
    Android. A text with no Italian translation is left out."""
    texts = {}
    for file in sorted((ROOT / folder).rglob('*.xcstrings')):
        table = file.stem
        for key, entry in json.loads(file.read_text(encoding='utf-8'))['strings'].items():
            it = entry.get('localizations', {}).get('it')
            if not it:
                continue
            name = key if table == 'Localizable' else f'{table}/{key}'
            if 'stringUnit' in it:
                texts[name] = it['stringUnit']['value']
            elif 'variations' in it:
                texts[name] = ' | '.join(f'{quantity}: {form["stringUnit"]["value"]}'
                                         for kind in it['variations'].values()
                                         for quantity, form in kind.items() if 'stringUnit' in form)
    return texts


READERS = {'plist': plist_version, 'gradle': gradle_version, 'pbxproj': pbxproj_version,
           'localizable': strings_localizable, 'android': strings_android, 'xcstrings': strings_xcstrings}
PROFILE_NAME = sys.argv[sys.argv.index('--profile') + 1] if '--profile' in sys.argv else next(iter(PROFILES))
if PROFILE_NAME not in PROFILES:
    raise SystemExit(f'Profilo sconosciuto: {PROFILE_NAME} ({", ".join(PROFILES)})')
PROFILE = PROFILES[PROFILE_NAME]
PROJECT = PROFILE['project']
BUILD_COMMAND = SELF + ('' if PROFILE_NAME == next(iter(PROFILES)) else ' --profile ' + PROFILE_NAME)


def read(spec):
    """A profile's `version` or `strings`: the reader's name and its path."""
    kind, path = spec
    return READERS[kind](path)


def option(name, default):
    """`--source FILE` and `--output FILE` let `feedback-interactive-check.py` build a
    throwaway page from a synthetic source with the real generator and template, so a
    document with no open tests can still be exercised without a second copy of the markup."""
    if name in sys.argv:
        return Path(sys.argv[sys.argv.index(name) + 1])
    return default


md = option('--source', ROOT / PROFILE['source']).read_text(encoding='utf-8')
# The round of the page is the one the source declares on its first line, `Versione **x.yy**` or
# `Versione **x.y.z**`, since AIV's 6.29 (H34 of the 6.25 review); the app's version only bounds it.
# Until then the round came from the app's version, so between the version bump and its release
# the page could not be rebuilt (a touch to its CSS or JS changes the `?v=`) without moving it to a
# round whose build did not exist yet.
app_version = read(PROFILE['version'])
declared = re.search(r'^Versione \*\*(' + VERSION_PATTERN + r')\*\*', md, re.M)
if not declared:
    raise SystemExit(f'{PROFILE["source"]} deve dire il suo giro nella prima riga: Versione **x.yy** o **x.y.z**')
version = declared[1]


def round_key(text):
    """The order of a round or version, as roundOrder in feedback-data.js. SlimVer compares as a
    decimal number, SemVer part by part, and every SemVer comes after every SlimVer (AIV's
    `Ripartenza`; DF-14 of the Vaglio review, 2026-11-13, for the order of Aggiornamenti recenti).
    A profile with `semver_only` never used SlimVer: there a version of two numbers is SemVer with
    the patch left out (Difform's 1.0 and 1.1 come before 1.2.0), and read as SlimVer it put
    999.00 before 1.3.0."""
    parts = text.split('.')
    if PROFILE.get('semver_only'):
        return (1, *map(int, parts + ['0'] * (3 - len(parts))))
    return (1, *map(int, parts)) if len(parts) == 3 else (0, float(text), 0, 0)


if round_key(version) > round_key(app_version):
    raise SystemExit(f'Il giro {version} di {PROFILE["source"]} supera la versione dell\'app {app_version}.')
identifiers = re.findall(r'^\| (' + IDENTIFIER_PATTERN + r') \|', md, re.M)
items = []
# The words that may not end a line (Legatura, the user's note on the 2.01 round: a word of one or
# two letters left alone at the end of a line, `a`, `di`, `il`, or a number apart from its unit):
# the space after them becomes a non-breaking one. Only plain text is bound, never code or a link.
# Up to the end of the run too: `il` before a `code` span is bound to it.
SHORT_WORD = re.compile(r"(?<![\w'’])(\w{1,2}) (?=\S|\Z)")
UNIT = re.compile(r'(\d) (?=(?:pt|px|ms|s|min|h|%|KB|MB|GB|mm|cm|m|km|kg|g)\b)')
# A path on the user's computer in code (`~/Developer/...`) gets a Copy button after it: a link to a
# local file does not open from a web page, so the path goes to the clipboard and Finder takes it
# with ⌘⇧G (his request of 2026-10-27; `feedback-ui.js` handles the click).
LOCAL_PATH = re.compile(r'^(?:~|/(?:Users|Volumes|Applications|Library))/')


# A consequential sign never opens or closes a line (Roccobot.md § 'Caratteri', the user's rule of
# 2026-11-01): it is tied to the word before and to the word after. Since DF-12 of the Vaglio
# review (2026-11-13) also inside code, where `Impostazioni › Avanzate` left the sign at the end
# of a line at 320, 360, 390 and 412 px in AIV's DF.
SIGN = re.compile(r' ([→›>]) ')
# The last word of a title, under ten characters, is tied to the one before (DF-13 of the same
# review): a title does not end with a short word alone on its line.
LAST_WORD = re.compile(r' (\S{1,9})$')


def bind(text):
    """The plain text with its short words, its numbers and its signs tied to what follows."""
    text = SIGN.sub('\u00a0\\1\u00a0', text)
    text = UNIT.sub('\\1\u00a0', text)
    # Twice, for a run of short words (`e a`): a match takes the space a following one starts at.
    for _ in range(2):
        text = SHORT_WORD.sub('\\1\u00a0', text)
    return text


def bind_title(text):
    """A title bound as text, with its last word tied to the one before."""
    return LAST_WORD.sub('\u00a0\\1', bind(text))


LAST_SHORT_WORD = re.compile(r"(?<![\w'’])\w{1,2}$")


def tie_after(body, text, i, out):
    """After a bold, an italic or a link whose last word is short (`note A e **B** (`), the space
    that follows belongs to the next run, where bind() cannot see the word: it is tied here."""
    if LAST_SHORT_WORD.search(body) and text.startswith(" ", i):
        out.append("\u00a0")
        return i + 1
    return i


def inline_md(text):
    """Render code, links, bold, italic used in Feedback.md paragraphs."""
    out = []
    plain = []

    def flush():
        if plain:
            out.append(html.escape(bind(''.join(plain))))
            plain.clear()

    i = 0
    n = len(text)
    while i < n:
        if text[i] not in "`[*_\\":
            plain.append(text[i])
            i += 1
            continue
        flush()
        if text[i] == "`":
            j = text.find("`", i + 1)
            if j != -1:
                # A sentence of the interface in code is bound like the text; a key of one or two
                # characters (`L`) is tied to the word after it.
                code = text[i + 1:j]
                if LOCAL_PATH.match(code):
                    # A path has no spaces: a break opportunity after each slash lets a long one
                    # wrap on a 320px phone instead of widening the page (Difform's 1.3.0 round,
                    # 2026-11-30: a 347px path made its page 408px wide, and the floating keys
                    # could not be tapped). Copia still copies it whole, from data-path.
                    out.append("<code>" + "/<wbr>".join(html.escape(part) for part in code.split("/")) + "</code>")
                else:
                    out.append("<code>" + html.escape(bind(code)) + "</code>")
                if LOCAL_PATH.match(code):
                    out.append('<button type="button" class="path-copy" data-path="' + html.escape(code, quote=True) + '">Copia</button>')
                i = j + 1
                if len(code) <= 2 and text.startswith(" ", i):
                    out.append("\u00a0")
                    i += 1
                continue
        m = re.match(r"\[((?:\\.|[^\]\\])+)\]\((https?://[^\s)]+)\)", text[i:])
        if m:
            label = re.sub(r"\\([\\*`\[\]_])", r"\1", m.group(1))
            href = html.escape(m.group(2), quote=True)
            out.append(f'<a target="_blank" rel="noopener noreferrer" href="{href}">' + inline_md(label) + "</a>")
            i += m.end()
            i = tie_after(label, text, i, out)
            continue
        matched = False
        for marker, open_t, close_t in (
            ("***", "<strong><em>", "</em></strong>"),
            ("**", "<strong>", "</strong>"),
            ("*", "<em>", "</em>"),
            ("_", "<em>", "</em>"),
        ):
            if not text.startswith(marker, i):
                continue
            end = i + len(marker)
            while end < n:
                if text[end] == "\\":
                    end += 2
                    continue
                if text.startswith(marker, end):
                    break
                end += 1
            if end >= n or end <= i + len(marker):
                continue
            body = text[i + len(marker):end]
            out.append(open_t + inline_md(body) + close_t)
            i = tie_after(body, text, end + len(marker), out)
            matched = True
            break
        if matched:
            continue
        if text[i] == "\\" and i + 1 < n and text[i + 1] in "\\*`[]_":
            plain.append(text[i + 1])
            i += 2
        else:
            plain.append(text[i])
            i += 1
    flush()
    return "".join(out)


# In a title the only quote is the straight apostrophe: never a backtick, an acute accent, a double
# quote, curly quotes or guillemets (the owner's note of 2026-10-31 on Aomidori 2.94-03, where a
# label in backticks showed them as quotes; the universal rule on characters says the same).
TITLE_QUOTES = '`\u00b4"\u2018\u2019\u201c\u201d\u00ab\u00bb'

# A title has no emoji (the owner's rule of 2026-12-05, from Difform 1.7.0-02, where the Return key
# written as U+21A9 was drawn as a coloured emoji instead of the text sign U+23CE). The characters
# are those Unicode marks Emoji=Yes outside ASCII, plus U+FE0F, which asks any symbol for its
# coloured form. The keys of macOS are text signs: the command, shift, option, control, return,
# delete, escape and tab signs.
TITLE_EMOJI = re.compile(
    '[\u203c\u2049\u2139\u2194-\u2199\u21a9\u21aa\u231a\u231b\u2328\u23cf\u23e9-\u23f3'
    '\u23f8-\u23fa\u24c2\u25aa\u25ab\u25b6\u25c0\u25fb-\u25fe\u2600-\u27bf\u2934\u2935'
    '\u2b05-\u2b07\u2b1b\u2b1c\u2b50\u2b55\u3030\u303d\u3297\u3299\U0001f000-\U0001faff\ufe0f]')


def check_title(kind, ident, title, code=False):
    """Stops the build on a quote other than the apostrophe, or on an emoji, in a title. A
    question's title is rendered as markdown, so there a backtick marks a label or a command in
    code, as in the paragraphs (the owner's choice of 2026-10-31); the other titles are plain
    text."""
    quotes = TITLE_QUOTES.replace('`', '') if code else TITLE_QUOTES
    found = sorted({c for c in title if c in quotes})
    if found:
        raise SystemExit(f"{kind} {ident}: nei titoli solo l'apice ', non {' '.join(found)}")
    emoji = sorted({c for c in title if TITLE_EMOJI.match(c)})
    if emoji:
        marks = ' '.join(f'U+{ord(c):04X}' for c in emoji)
        raise SystemExit(f"{kind} {ident}: nei titoli niente emoji ({marks}); un tasto si scrive "
                         "col suo segno testuale, Invio con U+23CE")


def test_title(item):
    """A test's title in its card, as plain text."""
    check_title('Prova', item['id'], item['title'])
    return esc(bind_title(item['title']))

# Contrassegno (2026-11-14, from AIV's 1.1.0 round): the card of a numbered block takes its
# identifier from the table by position, so the table has one row per block, and the text of a
# block names no identifier of the round but its own. There a block held two (06 and 07), the table
# had one row more than the blocks, and from the seventh card on the identifiers written in the
# text were one ahead of the cards. Identifiers of earlier rounds stay allowed: a test may point to
# the one it follows ('come nella prova 2.94-01').
blocks = re.findall(r'^## (\d+)\. ', md, re.M)
if len(blocks) != len(identifiers):
    raise SystemExit(f'Contrassegno: la tabella ha {len(identifiers)} voci e i blocchi numerati sono '
                     f'{len(blocks)}; ogni blocco è una scheda, con una voce sola.')
for match in re.finditer(r'^## (\d+)\. ([^\n]+)\n(.*?)(?=^## |\Z)', md, re.M | re.S):
    number = int(match[1])
    identifier = identifiers[number - 1]
    others = sorted(set(re.findall(r'(?<![\d.])(' + IDENTIFIER_PATTERN + r')\b', match[3])) & set(identifiers) - {identifier})
    if others:
        raise SystemExit(f'Contrassegno: il blocco {number} è la scheda {identifier}, ma nel testo nomina '
                         f'{", ".join(others)}; una scheda ha una sigla sola, la sua.')
    paragraphs = []
    for p in match[3].strip().split('\n\n'):
        flat = re.sub(r'\s*\n\s*', ' ', p).strip()
        if flat:
            paragraphs.append(flat)
    items.append(dict(id=identifier, version=identifier.rsplit('-', 1)[0], title=match[2],
                      paragraphs=paragraphs))
# Optional "Etichette testuali" section: each `### id[ · title]` heading plus its body is the
# proposed Italian text. The string keys a label covers are the ones named in a `<!-- chiavi: a b c
# -->` comment, so one card can hold a family of short strings, or else its id without `e-`.
labels = []
label_keys = set()
labels_match = re.search(r'^## Etichette testuali\n(.*?)(?=^## |\Z)', md, re.M | re.S)
if labels_match:
    for lm in re.finditer(r'^### ([^\n]+)\n(.*?)(?=^### |\Z)', labels_match[1], re.M | re.S):
        head = lm[1].strip()
        if ' · ' in head:
            lid, ltitle = head.split(' · ', 1)
        else:
            lid, ltitle = head, head
        check_title('Etichetta', lid.strip(), ltitle)
        raw = lm[2]
        notes = ' '.join(re.findall(r'<!--(.*?)-->', raw, re.S))
        a11y = bool(re.search(r'contentdescription|talkback|screen reader|non visibile|solo lettore|\baria\b', notes + ' ' + head, re.I))
        proposal = re.sub(r'<!--.*?-->', '', raw, flags=re.S).strip()
        if not proposal:
            raise SystemExit(f'Etichetta {lid}: manca il testo ITA proposto')
        # The title bound as the tests' (the page writes it from the data); the proposal is the
        # interface's own text, left as it is.
        entry = dict(id=lid.strip(), title=bind_title(ltitle.strip()), proposal=proposal)
        if a11y:
            entry['a11y'] = True
        labels.append(entry)
        # The card's id is its key only when it names no keys of its own (AIV's 8.61: `e-fabulous`
        # lists its five keys, and `fabulous`, the product name, is not translated, so
        # --approve-labels stopped on it). Keys with spaces (Difform's are English sentences) are
        # written one per line after `chiavi:`; on the same line they are split at spaces.
        named_keys = []
        for comment in re.findall(r'<!--(.*?)-->', raw, re.S):
            named = re.match(r'\s*chiavi:(.*)', comment, re.S)
            if named:
                lines = [line.strip() for line in named[1].split('\n')[1:] if line.strip()]
                named_keys.extend(lines or named[1].replace(',', ' ').split())
        if named_keys:
            label_keys.update(named_keys)
        else:
            label_keys.add(entry['id'][2:] if entry['id'].startswith('e-') else entry['id'])


# Optional "Domande" section, after the tests and before the labels (the user's rule of
# 2026-10-08: numbered blocks are tests of one feature each, and the questions taken from the
# brief live in a block of their own). Each `### d-key · title` holds the question; a paragraph
# that opens with `**C1**:` is an option, the one that opens with `Parere:` names the advised
# option in bold. The answer is saved under the draft's `decisions`, which schema 1 kept.
def parse_questions(text):
    found = []
    section = re.search(r'^## Domande\n(.*?)(?=^## |\Z)', text, re.M | re.S)
    if not section:
        return found
    for qm in re.finditer(r'^### ([^\n]+)\n(.*?)(?=^### |\Z)', section[1], re.M | re.S):
        head = qm[1].strip()
        if ' · ' not in head:
            raise SystemExit(f'Domanda {head}: il titolo vuole la forma `### d-chiave · titolo`')
        qid, qtitle = (part.strip() for part in head.split(' · ', 1))
        check_title('Domanda', qid, qtitle, code=True)
        if not re.fullmatch(r'd-[a-z0-9-]+', qid):
            raise SystemExit(f'Domanda {qid}: la chiave deve essere `d-` seguito da minuscole, cifre e trattini')
        paragraphs, options, advice, advice_text = [], [], None, ''
        for p in qm[2].strip().split('\n\n'):
            flat = re.sub(r'\s*\n\s*', ' ', p).strip()
            if not flat:
                continue
            option_match = re.match(r'\*\*([A-Z][A-Za-z0-9]{0,5})\*\*:\s*(.+)', flat)
            if option_match:
                options.append(dict(key=option_match[1], text=option_match[2]))
            elif flat.startswith('Parere:'):
                advised = re.search(r'\*\*([A-Z][A-Za-z0-9]{0,5})\*\*', flat)
                advice, advice_text = (advised[1] if advised else None), flat
            else:
                paragraphs.append(flat)
        keys = [option['key'] for option in options]
        if len(set(keys)) != len(keys):
            raise SystemExit(f'Domanda {qid}: due opzioni con la stessa lettera')
        if options and advice not in keys:
            raise SystemExit(f'Domanda {qid}: il paragrafo `Parere:` deve nominare in grassetto una delle opzioni')
        if not paragraphs:
            raise SystemExit(f'Domanda {qid}: manca il testo della domanda')
        found.append(dict(id=qid, title=qtitle, paragraphs=paragraphs, options=options,
                          advice=advice, adviceText=advice_text))
    return found


questions = parse_questions(md)
if len({question['id'] for question in questions}) != len(questions):
    raise SystemExit('Due domande con la stessa chiave')


# Every Italian interface text that is new or changed since the user last approved it is listed
# under "Etichette testuali", the ones he picked himself included (his rule, restated on
# 2026-10-08 after the DFs from 4.02 to 4.64 showed none while 64 texts came in). The approved
# texts live in docs/Labels-approved.json; `--approve-labels` records the current text of every
# key the labels cover, once his answers to them are applied. A throwaway build (`--source`)
# skips the check: it exercises the page, it is not a document. `--approved FILE` points the
# build to another registry, so `feedback-interactive-check.py` can exercise the cleanup below.
APPROVED = option('--approved', ROOT / PROFILE['approved'])


def italian_strings():
    return read(PROFILE['strings'])


def save_approved(approved):
    APPROVED.write_text(json.dumps(dict(sorted(approved.items())), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def drop_gone(approved, current):
    """A key the app no longer has leaves the registry (Rocco's request of 2026-11-14, after AIV's
    1.2.0 round found 30 of them, kept since the strings were removed: until then nothing took
    a key out). Every build that writes the page cleans the registry, and `--check` stops on a
    registry that still has one, so a commit of the DF never carries them."""
    gone = sorted(key for key in approved if key not in current)
    if gone and '--check' in sys.argv:
        raise SystemExit('Il registro ' + APPROVED.name + ' ha ' + str(len(gone)) + ' chiavi che l\'app non ha più: ' +
                         ', '.join(gone) + '. Esegui ' + BUILD_COMMAND + ', che le toglie.')
    for key in gone:
        del approved[key]
        print(f'tolta dal registro {key}: non è più in {PROFILE["strings_name"]}')
    return bool(gone)


if '--approve-labels' in sys.argv:
    current, approved = italian_strings(), json.loads(APPROVED.read_text(encoding='utf-8'))
    drop_gone(approved, current)
    for key in sorted(label_keys):
        if key not in current:
            raise SystemExit(f'Etichetta {key}: la chiave non esiste in {PROFILE["strings_name"]}')
        approved[key] = current[key]
        print(f'approvata {key}: {current[key]}')
    save_approved(approved)
    sys.exit(0)
if '--source' not in sys.argv or '--approved' in sys.argv:
    current, approved = italian_strings(), json.loads(APPROVED.read_text(encoding='utf-8'))
    if drop_gone(approved, current):
        save_approved(approved)
if '--source' not in sys.argv:
    # A label whose key is not a text of the app could not be approved after the round (Aomidori's
    # 0.96 card `e-comic_fit`, whose texts are `comic_fit_width` and `comic_fit_height`): stop here.
    unknown = sorted(label_keys - current.keys())
    if unknown:
        raise SystemExit('Etichette con chiavi che non esistono in ' + PROFILE['strings_name'] + ': ' + ', '.join(unknown) +
                         '. La chiave della card è un testo dell\'app, oppure le chiavi vanno nel commento "chiavi:".')
    unsubmitted = [key for key, text in current.items()
                   if approved.get(key) != text and key not in label_keys]
    if unsubmitted:
        raise SystemExit('Testi italiani nuovi o cambiati senza etichetta nel DF (' + str(len(unsubmitted)) +
                         '): ' + ', '.join(sorted(unsubmitted)) +
                         '. Mettili in "Etichette testuali" (manuale-df-interfaccia.md di One AI Memory).')
# The steps of a test live in its card and not in the embedded data, since AIV's 6.29 (H10 of the
# 6.25 review): no script of the page reads them, and they were a fifth of the page.
data = dict(project=PROJECT, version=version,
            items=[{key: item[key] for key in ('id', 'version', 'title')} for item in items],
            questions=questions, labels=labels,
            outcomes=[dict(label=label, kind=kind) for label, kind in OUTCOMES])
if PROFILE.get('semver_only'):
    data['semverOnly'] = True
# A cumulative document (the rule of 2026-10-12: with the exception the new version is released and
# the document goes on at once) names the round it continues on a line of its own,
# `Prosegue il giro **2.00**.`; the page keeps a draft's Altro for that round and for the cumulative
# pages that came after it, up to this one (the user's choice A1 of 2026-10-15, ported from AIV).
# It must be an older round with tests still on the page, or the line would keep the notes of nothing.
continued = re.search(r'^Prosegue il giro \*\*(' + VERSION_PATTERN + r')\*\*', md, re.M)
if continued:
    if round_key(continued[1]) >= round_key(version) or not any(item['version'] == continued[1] for item in items):
        raise SystemExit(f'Prosegue il giro {continued[1]}: deve essere un giro precedente con prove ancora in pagina')
    data['continues'] = continued[1]
next_match = re.search(r'^## Prossimi passi\n(.*?)(?=^## |\Z)', md, re.M | re.S)
if not next_match:
    raise SystemExit(f'{PROFILE["source"]} deve contenere la sezione Prossimi passi')
next_steps = []
for line in next_match[1].splitlines():
    if line.startswith('- '):
        next_steps.append(line[2:].strip())
if not next_steps:
    raise SystemExit('la sezione Prossimi passi deve contenere almeno una voce')
next_steps_html = '<section class=\"card next-steps\"><h2>Prossimi passi</h2><ul>'
next_steps_html += ''.join('<li>' + inline_md(step) + '</li>' for step in next_steps)
next_steps_html += '</ul></section>'
# The "Aggiornamenti recenti" card is built from the table in the source, so the closed
# results live in one place. One paragraph per round, newest first, and each row in three labelled
# parts since AIV's 6.29 (H28 of the 6.25 review, the owner's choice K1): 'Richiesta' from `Stato`,
# 'Riscontro' from the owner's column, 'Esito' from `Azione successiva`. Until 6.28 the sentence
# glued feature, identifier and `Stato` with spaces, as in "velo del Feed 6.20-01 Giro della 6.10",
# and the outcome stayed out. An empty table leaves the card out.
# The paragraphs are grouped by the round of the identifier, so a row without one has no place on
# the page: the build stops and names it. An empty cell, or one with a lone `-`, is a part left out.
concluded, unplaced = [], []
concluded_match = re.search(r'^## Aggiornamenti recenti\n(.*?)(?=^## |\Z)', md, re.M | re.S)
if concluded_match:
    table = [line.strip() for line in concluded_match[1].splitlines() if line.strip().startswith('|')]
    # The first two lines are the header and its rule.
    for line in table[2:]:
        cells = ['' if c.strip() == '-' else c.strip() for c in line.removeprefix('|').removesuffix('|').split('|')]
        if len(cells) < 5 or not re.fullmatch(IDENTIFIER_PATTERN, cells[1]):
            unplaced.append(cells[0] or line)
            continue
        concluded.append(cells[:5])
if unplaced:
    raise SystemExit('Righe di "Aggiornamenti recenti" senza la sigla di una prova, per esempio 1.2.3-01, o con meno di '
                     'cinque celle (' + str(len(unplaced)) + '): ' + '; '.join(unplaced) +
                     '. Scrivi la sigla della prova da cui nasce la riga, anche di un giro precedente.')
def part(label, text):
    """One labelled part; a cell that begins with the label's own word reads on from it,
    'Richiesta del 2026-10-15' and not 'Richiesta: richiesta del 2026-10-15'."""
    text = text.rstrip('.')
    if not text:
        return ''
    if text.lower().startswith(label.lower() + ' '):
        return f'{label}{text[len(label):]}.'
    return f'{label}: {text[:1].lower() + text[1:] if text[:1].isupper() and not text[1:2].isupper() else text}.'
rounds = {}
for feature, identifier, request, feedback, outcome in concluded:
    parts = [f'**{feature.rstrip(".")}** (`{identifier}`).', part('Richiesta', request),
             part('Riscontro', feedback), part('Esito', outcome)]
    rounds.setdefault(identifier.rsplit('-', 1)[0], []).append(' '.join(p for p in parts if p))
concluded_html = ''
if rounds:
    ordered = sorted(rounds, key=round_key, reverse=True)
    concluded_html = ('<section class="card archive"><h2>Aggiornamenti recenti</h2>'
                      + ''.join('<p>' + inline_md('Giro ' + v + ': ' + ' '.join(rounds[v])) + '</p>' for v in ordered)
                      + '</section>')
esc = html.escape
# What every attachment field offers, the tests' and Altro's: one list for all of them (DF-15 of
# the Vaglio review, 2026-11-13). Until then a test's field still offered only images and ZIP, and
# on a phone the files of Scaffale (EPUB, CBZ, CBR, RAR, Markdown) could be attached only in Altro.
# The page checks the type again (fileKinds in feedback-data.js), and so does the Worker. Since
# Bobina (2026-11-13) JSON, MP4 and plain text too.
ACCEPT = ('image/png,image/jpeg,image/webp,image/gif,image/svg+xml,.svg,application/zip,'
          'application/pdf,.pdf,application/x-zip-compressed,.zip,.epub,.cbz,.cbr,.rar,.md,'
          'application/json,.json,video/mp4,.mp4,text/plain,.txt')
cards = []
for index, item in enumerate(items, 1):
    cards.append(f'<article class="card test" id="{item["id"]}" data-id="{item["id"]}"><p class="check-position">Verifica <strong>{index}</strong>/{len(items)}</p><p class="eyebrow">{item["id"]} · {PROJECT} {item["version"]}</p><h3>{test_title(item)}</h3>')
    cards.extend('<p>' + inline_md(p) + '</p>' for p in item['paragraphs'])
    cards.append('<fieldset><legend>Esito della prova</legend>')
    for status, kind in OUTCOMES:
        cards.append(f'<button type="button" class="outcome" data-status="{status}" data-kind="{kind}" aria-pressed="false">{status}</button>')
    cards.append('</fieldset><label>Commento<textarea class="comment" rows="3"></textarea></label><label class="attachment" aria-label="Allega file o trascinali qui"><span class="attachment-plus" aria-hidden="true">+</span><input class="images" aria-label="Allega file o trascinali qui" type="file" accept="' + ACCEPT + '" multiple></label><div class="image-list"></div></article>')
# The questions: no number and no outcome. An option is a toggle (a second tap clears it), and
# `Rimando` keeps the question in the brief for ten more rounds.
questions_html = ''
if questions:
    parts = ['<section id="questions"><h2>Domande</h2><p>' + inline_md(
        'Domande del brief, da decidere. Tocca un\'opzione, o **Rimando** per lasciarla nel brief '
        'altri dieci giri; un secondo tocco la toglie. Non sono prove di collaudo.') + '</p>']
    for question in questions:
        qid = esc(question['id'])
        parts.append(f'<article class="card question" id="{qid}" data-id="{qid}"><p class="question-id">{qid}</p><h3>{inline_md(LAST_WORD.sub(chr(0xa0) + chr(92) + "1", question["title"]))}</h3>')
        parts.extend('<p>' + inline_md(p) + '</p>' for p in question['paragraphs'])
        parts.append('<fieldset class="choices"><legend>Risposta</legend>')
        for choice in question['options']:
            tag = '<span class="advised">parere</span>' if choice['key'] == question['advice'] else ''
            parts.append(f'<button type="button" class="choice" data-choice="{esc(choice["key"])}" aria-pressed="false"><strong>{esc(choice["key"])}</strong> {inline_md(choice["text"])}{tag}</button>')
        parts.append('<button type="button" class="choice postpone" data-choice="rimando" aria-pressed="false">Rimando</button></fieldset>')
        if question['adviceText']:
            parts.append('<p class="advice">' + inline_md(question['adviceText']) + '</p>')
        parts.append('<label>Commento<textarea class="question-comment" rows="3"></textarea></label></article>')
    parts.append('</section>')
    questions_html = ''.join(parts)

# Where the tester gets the round's build (AIV's Sportello, 2026-10-19) is the product's own
# channel, the one the gate of the DF manual in One AI Memory (manuale-df-pubblicare.md) checks before a round goes out: one link
# (`href`), several after a label (`verb` and `links`, AIV's row since 2026-11-10, where the label
# goes when the row does not fit: fitInstallRow), or, without an address, a line that says where.
install = PROFILE['install']
if install.get('links'):
    install_html = ('<span class="install-source"><span class="install-verb">' + html.escape(install['verb']) + '</span>'
                    + ''.join('<a target="_blank" rel="noopener noreferrer" href="' + html.escape(href.format(version=version))
                              + '">' + html.escape(text) + '</a>' for text, href in install['links'])
                    + '</span>')
elif install.get('href'):
    install_html = ('<a class="install-source" target="_blank" rel="noopener noreferrer" href="'
                    + html.escape(install['href'].format(version=version)) + '">'
                    + html.escape(install['text'].format(version=version)) + '</a>')
else:
    install_html = '<span class="install-source">' + html.escape(install['text'].format(version=version)) + '</span>'
# The other platform's DF of the same product (Aomidori's Mac and Android), when there is one.
other = PROFILE.get('other')
other_html = ('<span class="df-platform-switch"><span aria-hidden="true">→</span> '
              + '<a class="df-other-platform" target="_blank" rel="noopener noreferrer" href="'
              + html.escape(other['href']) + '">' + html.escape(other['title']) + '</a></span>') if other else ''
# The title: the app's name, the short one when the profile has it (shown by fitTitleRow when the
# name does not fit), and the platform's marks, named for a screen reader.
title_html = (f'<span class="df-title">{html.escape(PROFILE["title"])}</span>'
              + (f'<span class="df-title-short" hidden>{html.escape(PROFILE["title_short"])}</span>'
                 if PROFILE.get('title_short') else '')
              + f'<span class="df-platform" role="img" aria-label="{html.escape(PROFILE["platform"])}">'
              + ''.join(f'<span class="df-mark df-mark-{m}"></span>' for m in PROFILE['marks'])
              + '</span>')
devices = PROFILE['devices']
assert devices[0]['key'] == 'device', 'The first device is the draft key schema 1 has always had.'
device_rows = ''.join(
    f'<span class="device-row"><span class="device-shown"><strong>{html.escape(d["label"])}</strong>: '
    f'<span id="{d["key"]}-shown"></span></span><button type="button" class="device-edit {d["edit"]}" '
    f'data-field="{d["key"]}" aria-label="{html.escape(d["aria"])}"></button></span>' for d in devices)
device_fields = ''.join(
    f'<label>{html.escape(d["field"])}<input id="{d["key"]}" placeholder="{html.escape(d["example"])}"></label>'
    for d in devices)
tpl = (Path(__file__).resolve().parent / 'feedback-page.html.in').read_text(encoding='utf-8')
page = (tpl
    .replace('__PAGE_TITLE__', html.escape(PROFILE.get('page_title', 'DF ' + PROJECT)))
    .replace('__TITLE__', title_html)
    .replace('__ICON_CLASS__', ' ' + PROFILE['icon_class'] if PROFILE.get('icon_class') else '')
    .replace('__ICON_LIGHT__', PROFILE['icons'][0])
    .replace('__ICON_DARK__', PROFILE['icons'][1])
    .replace('__DEVICE_ROWS__', device_rows)
    .replace('__DEVICE_TITLE__', html.escape(PROFILE['devices_title']))
    .replace('__DEVICE_FIELDS__', device_fields)
    .replace('__ACCEPT__', ACCEPT)
    .replace('__INSTALL__', install_html)
    .replace('__OTHER_PLATFORM__', other_html)
    .replace('__TOTAL__', str(len(items)))
    # The eyebrow names the product: '<project> · giro della <version>'.
    .replace('__PROJECT__', html.escape(PROJECT))
    .replace('__VERSION__', version)
    .replace('__CARDS__', '\n'.join(cards))
    .replace('__QUESTIONS__', questions_html)
    .replace('__NEXT_STEPS__', next_steps_html)
    .replace('__CONCLUDED__', concluded_html)
    .replace('__DATA__', json.dumps(data, ensure_ascii=False).replace('<', '\\u003c')))
# Each local file the page loads carries `?v=` plus the start of its own SHA-256, so a
# browser fetches it again exactly when it changes; nobody bumps a number by hand.
def versioned(match):
    path = ROOT / 'publish' / match[1]
    if not path.is_file():
        raise SystemExit(f'Il modello carica {match[1]}, che non esiste in publish/.')
    return match[1] + '?v=' + hashlib.sha256(path.read_bytes()).hexdigest()[:10]


page = re.sub(r'([\w./-]+)\?v=__HASH__', versioned, page)
if '__HASH__' in page:
    raise SystemExit('Un segnaposto __HASH__ del modello non è stato sostituito.')
output = option('--output', ROOT / PROFILE['output'])
if '--check' in sys.argv:
    if not output.exists() or output.read_text(encoding='utf-8') != page:
        sys.exit(f'Il documento HTML non corrisponde a {PROFILE["source"]}: esegui {BUILD_COMMAND}.')
    print(f'Documento HTML allineato alle {len(items)} prove, {len(questions)} domande, {len(labels)} etichette e alla versione {version}')
else:
    output.write_text(page, encoding='utf-8')
    print('Creato ' + str(output))
