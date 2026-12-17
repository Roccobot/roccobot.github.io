#!/usr/bin/env python3
"""Generated copies of the rules that live in One AI Memory.

The rules are written only in One AI Memory (OAM, the notes of the private repo
Roccobot/ai-memory). The tools of the hub still read a few rule files from disk: hooks.py the
step-0 command of the hub's Rules.md and the language sections of tools/rules/Roccobot.md,
refcheck.py the sections that references point to, the CLAUDE.md files with `@Rules.md`, the
rules-proxy Worker. This script rebuilds those files from their notes, so that the source is one.

    oamcopy.py            rewrite the copies from the ai-memory clone next to the hub
    oamcopy.py --check    only compare, exit 1 if a copy differs from what OAM would give
    oamcopy.py --testi    rewrite only hub/testi-avvio.json (the testi-avvio workflow of the hub)
    oamcopy.py --senza-testi    everything but hub/testi-avvio.json (the oam-copies run of tools,
                                since the testi-avvio workflow keeps that file current every hour)

Exit status 2: the ai-memory clone is missing, or the notes of a copy cannot be composed
(nothing is written in that case).

The ai-memory clone is found next to this repo (../ai-memory), or in $AI_MEMORY. Each copy has an
index note in its folder (`universali.md`, `rules.md`), and its notes are chosen this way:

1. the index note has a `## Composizione` section: the copy is the notes it lists, in that order,
   each as a link to its path (`1. [Stile](regole-condivise/universali-stile.md)`). Every note of
   the folder whose name starts with the index's name and a hyphen must be listed, and the list
   must name existing notes of the same folder, once each;
2. otherwise, the numbered parts of the folder (`rules-01.md`, `rules-01b.md`, `rules-02.md`),
   in the order of their numbers;
3. otherwise, the index note alone, when it holds the whole text.

More copies are not rule files: the texts every agent starts from, in tools/home/, each made of
the personal preferences and one start block of the platform guides (see HOME_COPIES); and the
three texts to paste that RoccoHub copies with one click, in hub/testi-avvio.json of the hub (see
PASTE_TEXTS).

Every note starts with its title and a one-line summary, which belong to OAM and are dropped,
together with an `[Indice](...)` or `Fonte:` line right after them; links between notes become
absolute links to the OAM site.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parents[2]
BASE = HUB.parent
AI_MEMORY = Path(os.environ.get('AI_MEMORY', BASE / 'ai-memory'))
SITE = 'https://one-ai-memory.roccobot-b90.workers.dev/memory/'

# (target, folder of the notes, index note, regex of the numbered parts)
COPIES = [
    (BASE / 'roccobot.github.io' / 'Rules.md', 'regole-di-progetto/roccobot.github.io', 'rules.md',
     r'^rules-\d+[a-z]?\.md$'),
    (BASE / 'tools' / 'Rules.md', 'regole-di-progetto/tools', 'rules.md', r'^rules-\d+[a-z]?\.md$'),
    (BASE / 'tools' / 'rules' / 'Roccobot.md', 'regole-condivise', 'universali.md',
     r'^universali-\d+\.md$'),
]
NOTICE = ('<!-- Copia generata da One AI Memory ({folder}) con .memo/scripts/oamcopy.py '
          'dell\'hub: non si modifica qui, le regole si cambiano in OAM. -->')
LINK = re.compile(r'\]\(((?:regole-condivise|regole-di-progetto|progetti|avvio-dei-progetti|'
                  r'riferimenti|consegne|lezioni|proposte|context)[^)\s]*)\)')
COMPOSITION = '## Composizione'
LISTED = re.compile(r'^\s*(?:\d+\.|[-*])\s.*?\]\(\s*<?([^)\s>]+\.md)>?\s*\)')


class CompositionError(Exception):
    """The notes of a copy cannot be put together: nothing is written."""


def part_key(name):
    m = re.search(r'-(\d+)([a-z]?)\.md$', name)
    return (int(m.group(1)), m.group(2)) if m else (0, '')


def body(text, name='nota'):
    """The text of one note without the lines that OAM adds in front of it."""
    lines = text.split('\n')
    i = 1                                    # the title of the note
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].startswith('#'):
        raise CompositionError(f'{name}: manca il riassunto di una riga sotto il titolo')
    i += 1                                   # the summary line
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and re.match(r'^(\[Indice\]\(|Fonte: )', lines[i]):
        i += 1
        while i < len(lines) and not lines[i].strip():
            i += 1
    return '\n'.join(lines[i:]).rstrip('\n')


def composition(index_text):
    """The paths listed in the `## Composizione` section, or None when there is none."""
    lines = index_text.split('\n')
    try:
        start = next(n for n, line in enumerate(lines) if line.strip() == COMPOSITION)
    except StopIteration:
        return None
    paths = []
    for line in lines[start + 1:]:
        if line.startswith('#'):
            break
        m = LISTED.match(line)
        if m:
            paths.append(m.group(1))
    return paths


def chosen(folder, index, pattern, names, read):
    """The names of the notes that make the copy, in order (see the module docstring)."""
    listed = composition(read(index)) if index in names else None
    if listed is not None:
        where = f'{folder}/{index} § Composizione'
        if not listed:
            raise CompositionError(f'{where}: elenco vuoto')
        out = []
        for path in listed:
            if not path.startswith(folder + '/') or '/' in path[len(folder) + 1:]:
                raise CompositionError(f'{where}: {path} non è una nota di {folder}')
            name = path[len(folder) + 1:]
            if name == index:
                raise CompositionError(f'{where}: l\'indice non può comporre sé stesso')
            if name in out:
                raise CompositionError(f'{where}: {name} elencata due volte')
            if name not in names:
                raise CompositionError(f'{where}: {name} non esiste')
            out.append(name)
        stem = index[:-len('.md')] + '-'
        missing = sorted(n for n in names if n.startswith(stem) and n not in out)
        if missing:
            raise CompositionError(f'{where}: note della cartella non elencate: {", ".join(missing)}')
        return out
    parts = sorted((n for n in names if re.search(pattern, n)), key=part_key)
    if parts:
        return parts
    if index in names:
        return [index]
    raise CompositionError(f'nessuna nota per {folder}')


def build(folder, pattern, index='rules.md'):
    def git(*args):
        return subprocess.run(['git', '-C', str(AI_MEMORY), *args], capture_output=True,
                              text=True, check=True).stdout

    def read(name):
        return git('show', f'HEAD:{folder}/{name}')

    names = git('ls-tree', '--name-only', f'HEAD:{folder}').split()
    notes = chosen(folder, index, pattern, names, read)
    parts = [body(read(n), f'{folder}/{n}') for n in notes]
    text = '\n\n'.join(parts) + '\n'
    text = LINK.sub(lambda m: f']({SITE}{m.group(1)})', text)
    return NOTICE.format(folder=folder) + '\n\n' + text


# The texts every agent starts from, one file per place, in tools/home/: the personal preferences,
# then the start block of the platform guide for that place (none for claude.ai, whose preferences
# are the whole text). Columns: file, guide note, section of the note that holds the block, first
# line of the block, written by hooks.py into a home folder on the Mac.
# - Codex-Antigravity.md and Claude.md: hooks.py writes them into ~/.codex, ~/.gemini and ~/.claude
#   at the start of every Claude Code session on the Mac, so nobody copies them by hand.
# - Claude-ai.md, ChatGPT.md and Grok-Bot.md go into settings pages that no agent can write: when
#   one changes, the oam-copies run opens or updates a card in Admin with the link to the file.
GUIDE = 'avvio-dei-progetti/piattaforme.md'
WEB_GUIDE = 'avvio-dei-progetti/piattaforme-web.md'
HOME_COPIES = [
    ('Codex-Antigravity.md', GUIDE, None, '# Avvio Roccobot (One AI Memory)', True),
    ('Claude.md', GUIDE, None, '## Regole Roccobot in One AI Memory', True),
    ('Claude-ai.md', None, None, None, False),
    ('ChatGPT.md', WEB_GUIDE, '## ChatGPT', None, False),
    ('Grok-Bot.md', WEB_GUIDE, '## Grok Bot', None, False),
]
HOME_DIR = BASE / 'tools' / 'home'
HOME_NOTICE = ('<!-- Scritto dal gancio di avvio di Claude Code sul Mac (hooks.py dell\'hub) da '
               'tools/home/{name}, generato da One AI Memory: non si modifica qui, le modifiche a '
               'mano spariscono al prossimo avvio. -->')


def fenced(text, name, first_line=None, section=None):
    """The lines of the first ```markdown block of a note: inside `section` (a heading line) when
    given, and the one that opens with first_line when given."""
    lines = text.split('\n')
    start = 0
    if section is not None:
        try:
            start = lines.index(section) + 1
        except ValueError:
            raise CompositionError(f'{name}: manca la sezione {section}') from None
    for n in range(start, len(lines)):
        line = lines[n]
        if section is not None and line.startswith('## ') and n > start:
            break
        if line.strip() == '```markdown' and (first_line is None or
                                               (n + 1 < len(lines) and lines[n + 1] == first_line)):
            end = next((m for m in range(n + 1, len(lines)) if lines[m].strip() == '```'), None)
            if end is None:
                raise CompositionError(f'{name}: blocco di codice non chiuso')
            return '\n'.join(lines[n + 1:end]).strip('\n')
    raise CompositionError(f'{name}: manca il blocco di codice da copiare')


def build_home(name, guide, section, start, notice):
    def read(path):
        return subprocess.run(['git', '-C', str(AI_MEMORY), 'show', f'HEAD:{path}'],
                              capture_output=True, text=True, check=True).stdout
    prefs = 'regole-condivise/preferenze-personali.md'
    text = fenced(read(prefs), prefs)
    if guide:
        text += '\n\n' + fenced(read(guide), guide, start, section)
    return (HOME_NOTICE.format(name=name) + '\n\n' if notice else '') + text + '\n'


# The three texts to paste that RoccoHub copies with one click: a new repo, a new session, a
# session after /clear. The hub's page cannot read OAM, which wants a sign-in, so it reads this
# copy from its own site. Columns: key, note, section that holds the block (None: the first block).
PASTE_TEXTS = [
    ('repo', 'regole-condivise/onboarding.md', None),
    ('sessione', 'avvio-dei-progetti/avvio-sessione.md', '## Il testo'),
    ('clear', 'avvio-dei-progetti/ripresa-sessione.md', '## Il testo'),
]
PASTE_COPY = BASE / 'roccobot.github.io' / 'hub' / 'testi-avvio.json'


def first_block(text, name, section=None):
    """The lines of the first fenced block of a note, of any language, after `section` if given."""
    lines = text.split('\n')
    start = 0
    if section is not None:
        try:
            start = lines.index(section) + 1
        except ValueError:
            raise CompositionError(f'{name}: manca la sezione {section}') from None
    for n in range(start, len(lines)):
        if lines[n].startswith('```'):
            end = next((m for m in range(n + 1, len(lines)) if lines[m].strip() == '```'), None)
            if end is None:
                raise CompositionError(f'{name}: blocco di codice non chiuso')
            return '\n'.join(lines[n + 1:end]).strip('\n')
    raise CompositionError(f'{name}: manca il blocco di codice da copiare')


def build_paste():
    def read(path):
        return subprocess.run(['git', '-C', str(AI_MEMORY), 'show', f'HEAD:{path}'],
                              capture_output=True, text=True, check=True).stdout
    texts = {'_fonte': 'Generato da One AI Memory con .memo/scripts/oamcopy.py: non si modifica qui.'}
    for key, note, section in PASTE_TEXTS:
        texts[key] = first_block(read(note), note, section)
    return json.dumps(texts, ensure_ascii=False, indent=1) + '\n'


def main(argv):
    check = '--check' in argv
    only_paste = '--testi' in argv
    no_paste = '--senza-testi' in argv
    if not (AI_MEMORY / '.git').exists():
        print(f'oamcopy: manca il clone di ai-memory ({AI_MEMORY})', file=sys.stderr)
        return 2
    built = []
    try:
        for target, folder, index, pattern in [] if only_paste else COPIES:
            if target.parent.exists():
                built.append((target, build(folder, pattern, index)))
        if HOME_DIR is not None and HOME_DIR.parent.exists() and not only_paste:
            for name, guide, section, start, notice in HOME_COPIES:
                built.append((HOME_DIR / name, build_home(name, guide, section, start, notice)))
        if PASTE_COPY is not None and PASTE_COPY.parent.exists() and not no_paste:
            built.append((PASTE_COPY, build_paste()))
    except CompositionError as error:
        print(f'oamcopy: {error}', file=sys.stderr)
        return 2
    differ = []
    for target, new in built:
        old = target.read_text(encoding='utf-8') if target.exists() else ''
        if new != old:
            differ.append(target)
            if not check:
                target.parent.mkdir(exist_ok=True)
                target.write_text(new, encoding='utf-8')
    verb = 'diverse da OAM' if check else 'riscritte'
    for t in differ:
        print(f'oamcopy: {verb}: {t.relative_to(BASE)}')
    return 1 if (check and differ) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
