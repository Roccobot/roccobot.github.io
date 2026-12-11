#!/usr/bin/env python3
"""Generated copies of the rules that live in One AI Memory (Sgombero, choice Strumenti-01).

Since 2026-12-11 the rules are written only in One AI Memory (OAM, the notes of the private repo
Roccobot/ai-memory). The tools of the hub still read a few rule files from disk: hooks.py the
step-0 command of the hub's Rules.md and the language sections of tools/rules/Roccobot.md,
refcheck.py the sections that references point to, the CLAUDE.md files with `@Rules.md`, the
rules-proxy Worker. This script rebuilds those files from their notes, so that the source is one.

    oamcopy.py            rewrite the copies from the ai-memory clone next to the hub
    oamcopy.py --check    only compare, exit 1 if a copy differs from what OAM would give

The ai-memory clone is found next to this repo (../ai-memory), or in $AI_MEMORY. A note is made of
parts: the first lines of each part (its title, its summary, the index and source line) belong to
OAM and are dropped; links between notes become absolute links to the OAM site.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parents[2]
BASE = HUB.parent
AI_MEMORY = Path(os.environ.get('AI_MEMORY', BASE / 'ai-memory'))
SITE = 'https://one-ai-memory.roccobot-b90.workers.dev/memory/'

# (target, folder of the notes, regex of the parts, in order)
COPIES = [
    (BASE / 'roccobot.github.io' / 'Rules.md', 'regole-di-progetto/roccobot.github.io', r'^rules-\d+[a-z]?\.md$'),
    (BASE / 'tools' / 'Rules.md', 'regole-di-progetto/tools', r'^rules-\d+[a-z]?\.md$'),
    (BASE / 'tools' / 'rules' / 'Roccobot.md', 'regole-condivise', r'^universali-\d+\.md$'),
    (BASE / 'tools' / 'rules' / 'JRRT.md', 'regole-condivise', r'^canone-tolkien\.md$'),
    (BASE / 'tools' / 'rules' / 'Earthsea.md', 'regole-condivise', r'^canone-terramare-\d+[a-z]?\.md$'),
]
NOTICE = ('<!-- Copia generata da One AI Memory ({folder}) con .memo/scripts/oamcopy.py '
          'dell\'hub: non si modifica qui, le regole si cambiano in OAM. -->')
LINK = re.compile(r'\]\(((?:regole-condivise|regole-di-progetto|progetti|avvio-dei-progetti|'
                  r'riferimenti|consegne|lezioni|proposte|context)[^)\s]*)\)')


def part_key(name):
    m = re.search(r'-(\d+)([a-z]?)\.md$', name)
    return (int(m.group(1)), m.group(2)) if m else (0, '')


def body(text):
    """The text of one part without the lines that OAM adds in front of it."""
    lines = text.split('\n')
    i = 1                                    # the title of the part
    while i < len(lines) and not lines[i].strip():
        i += 1
    i += 1                                   # the summary line
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and re.match(r'^(\[Indice\]\(|Fonte: )', lines[i]):
        i += 1
        while i < len(lines) and not lines[i].strip():
            i += 1
    return '\n'.join(lines[i:]).rstrip('\n')


def build(folder, pattern):
    def git(*args):
        return subprocess.run(['git', '-C', str(AI_MEMORY), *args], capture_output=True,
                              text=True, check=True).stdout
    names = [n for n in git('ls-tree', '--name-only', f'HEAD:{folder}').split()
             if re.search(pattern, n)]
    if not names:
        raise SystemExit(f'oamcopy: nessuna nota per {folder} {pattern}')
    parts = [body(git('show', f'HEAD:{folder}/{n}')) for n in sorted(names, key=part_key)]
    text = '\n\n'.join(parts) + '\n'
    text = LINK.sub(lambda m: f']({SITE}{m.group(1)})', text)
    return NOTICE.format(folder=folder) + '\n\n' + text


def main(argv):
    check = '--check' in argv
    if not (AI_MEMORY / '.git').exists():
        print(f'oamcopy: manca il clone di ai-memory ({AI_MEMORY})', file=sys.stderr)
        return 2
    differ = []
    for target, folder, pattern in COPIES:
        if not target.parent.exists():
            continue
        new = build(folder, pattern)
        old = target.read_text(encoding='utf-8') if target.exists() else ''
        if new != old:
            differ.append(target)
            if not check:
                target.write_text(new, encoding='utf-8')
    verb = 'diverse da OAM' if check else 'riscritte'
    for t in differ:
        print(f'oamcopy: {verb}: {t.relative_to(BASE)}')
    return 1 if (check and differ) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
