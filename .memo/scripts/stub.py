#!/usr/bin/env python3
"""Rewrite a project's Rules.md as a pointer to its notes in One AI Memory (OAM).

The rules of a project live in its notes of OAM (regole-di-progetto/<project>/); the Rules.md of
its repo keeps the section titles, so that the `Rules.md § '...'` references of code and documents
still find their section, and under each title says which note holds the text. Run it after the
notes change, with --from-notes, and commit the pointer in the project's repo.

Usage (from the root of the project's clone):
  stub.py RULES_MD OAM_FOLDER PROJECT_NAME [--regex REGEX] [--from-notes] [--keep FILE]

  RULES_MD      the pointer file to rewrite (Rules.md or worker/Rules.md)
  OAM_FOLDER    the notes' folder in OAM, e.g. regole-di-progetto/cleansvg
  PROJECT_NAME  the name written in the title of the pointer
  --regex       which files of the folder are notes (default: rules.md and rules-NN[x].md;
                Aomidori needs '^rules(-[a-z0-9]+)?\\.md$')
  --from-notes  take the section titles from the OAM notes, not from the current Rules.md
                (use it after a rewrite: the pointer must list the titles of the new notes)
  --keep FILE   with --from-notes, also keep the old titles listed in FILE, one per line,
                that the code still cites and that were not corrected
  --content-index  rules.md holds rules too (Aomidori: rules.md, rules-macos.md,
                rules-android.md), so its titles are listed like those of the other notes

Environment: AI_MEMORY (clone of Roccobot/ai-memory, default: next to the hub) and
OAM_REF (the ref to read, default origin/main; HEAD for unpushed local work).
Under each title the pointer says which OAM note holds the text; a title that no note
contains is listed at the end of the run.
"""
import argparse
import os
import re
import subprocess
from pathlib import Path

AI_MEMORY = os.environ.get('AI_MEMORY', str(Path(__file__).resolve().parents[3] / 'ai-memory'))
OAM_REF = os.environ.get('OAM_REF', 'origin/main')
BASE = 'https://one-ai-memory.roccobot-b90.workers.dev/memory/'

ap = argparse.ArgumentParser()
ap.add_argument('rules')
ap.add_argument('folder')
ap.add_argument('name')
ap.add_argument('--regex', default=r'^rules(-\d+[a-z]?)?\.md$')
ap.add_argument('--from-notes', action='store_true')
ap.add_argument('--keep')
ap.add_argument('--content-index', action='store_true')
a = ap.parse_args()
rules_path, folder, pattern = Path(a.rules), a.folder, re.compile(a.regex)


def git(*args):
    return subprocess.run(['git', '-C', AI_MEMORY, *args], capture_output=True, text=True,
                          check=True).stdout


def titles(lines):
    out, fence = [], False
    for line in lines:
        if line.startswith('```'):
            fence = not fence
        elif not fence and re.match(r'^#{2,4} ', line):
            out.append(line.rstrip())
    return out


files = sorted(f for f in git('ls-tree', '-r', '--name-only', OAM_REF, folder).split()
               if pattern.search(f.split('/')[-1]))
parts = {f: git('show', f'{OAM_REF}:{f}').splitlines() for f in files}
index = next((f for f in files if re.search(r'/(worker-)?rules\.md$', f) and len(files) > 1), None)
first = index or (files[0] if files else None)
if a.content_index:
    index = None

if a.from_notes:
    headings = [h for f in files if f != index for h in titles(parts[f])]
    if a.keep:
        headings += [h.rstrip() for h in Path(a.keep).read_text(encoding='utf-8').splitlines()
                     if h.strip() and h.rstrip() not in headings]
else:
    headings = titles(rules_path.read_text(encoding='utf-8').splitlines())

out = [f'# Rules.md: le regole di {a.name} vivono in One AI Memory', '',
       '> **Cos\'è questo file.** Un rimando: le regole di questo progetto vivono in One AI',
       '> Memory (OAM), e qui restano i titoli delle sezioni, perché i rimandi `Rules.md § \'...\'`',
       '> di codice e documenti trovino ancora la loro sezione. Sotto ogni titolo c\'è la nota di',
       '> OAM che ne contiene il testo, da leggere con `memory_read`. Le regole si modificano',
       '> solo in OAM.']
if first:
    out += ['>', f'> Indice in OAM: [`{first}`]({BASE}{first}).']
missing = []
for h in headings:
    where = [f for f, lines in parts.items() if h in (l.rstrip() for l in lines)]
    where = [f for f in where if f != index] or where
    out += ['', h, '']
    if where:
        out.append('In OAM: ' + ', '.join(f'[`{w}`]({BASE}{w})' for w in sorted(where)) + '.')
    else:
        missing.append(h)
        out.append(f'In OAM: in una delle note di `{folder}`.')
rules_path.write_text('\n'.join(out) + '\n', encoding='utf-8')
print(f'{rules_path}: {len(headings)} titoli, {len(missing)} senza nota trovata')
for h in missing:
    print('   ', h)
