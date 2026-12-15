#!/usr/bin/env python3
"""Single source of the code the feedback documents (DF) of Aomidori, AIV and Difform share.

The shared files live once, in `.memo/df/` of the hub, under the path they have in a product repo
(`scripts/` is `tools/` in AIV). Every file of that folder is shared: adding a file there makes it
shared, and `README.md` is the only exception. A product repo keeps its own copies, because each
one publishes its own Worker and runs its own checks; this script keeps the copies equal to the
source, in the clones next to the hub.

Usage:
    dfsync.py check [REPO...]   every copy equals the source; exit 1 with the list otherwise
    dfsync.py push [REPO...]    copy the source into the repos, only the files that differ
    dfsync.py pull REPO         take into the source the shared files REPO changed; a file that
                                another repo also changed in another way stops it
    dfsync.py staged ROOT       for the pre-commit hook of a product repo: the staged copies of the
                                shared files must equal the source

A change to shared code is made in the source and spread with `push`, or made in one repo, taken
with `pull` and spread with `push`; then every repo commits its copies.

Author: Rocco Casadei, a.k.a. Roccobot
"""
import subprocess
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parents[2]
SOURCE = HUB / '.memo' / 'df'
# Repo folder next to the hub, and the folder its DF scripts live in.
REPOS = {'Aomidori': 'scripts', 'AIV': 'tools', 'Difform': 'scripts'}
COMMAND = 'python3 ../roccobot.github.io/.memo/scripts/dfsync.py'


def shared_files(source=None):
    """The shared paths, relative to the source and with `scripts/` as the folder of the scripts."""
    source = source or SOURCE
    return sorted(str(p.relative_to(source)) for p in source.rglob('*')
                  if p.is_file() and p.name not in ('README.md', '.DS_Store'))


def in_repo(path, repo):
    """The path of a shared file inside REPO."""
    folder = REPOS[repo]
    return folder + path[len('scripts'):] if path.startswith('scripts/') else path


def drift(repo, hub=None, source=None):
    """The shared files whose copy in REPO is missing or differs from the source."""
    hub, source = hub or HUB, source or SOURCE
    root = hub.parent / repo
    out = []
    for path in shared_files(source):
        copy = root / in_repo(path, repo)
        if not copy.is_file() or copy.read_bytes() != (source / path).read_bytes():
            out.append(path)
    return out


def check(repos, hub=None, source=None):
    bad = 0
    for repo in repos:
        if not (( hub or HUB).parent / repo).is_dir():
            print(f'{repo}: il clone non è accanto all\'hub, saltato')
            continue
        files = drift(repo, hub, source)
        bad += len(files)
        print(f'{repo}: ' + ('allineato' if not files else 'diverso dalla fonte: ' + ', '.join(
            in_repo(f, repo) for f in files)))
    if bad:
        print(f'Per riallineare: {COMMAND} push (oppure pull REPO, se la modifica giusta è nel repo).')
    return 1 if bad else 0


def push(repos, hub=None, source=None):
    hub, source = hub or HUB, source or SOURCE
    for repo in repos:
        root = hub.parent / repo
        if not root.is_dir():
            print(f'{repo}: il clone non è accanto all\'hub, saltato')
            continue
        files = drift(repo, hub, source)
        for path in files:
            target = root / in_repo(path, repo)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / path).read_bytes())
        print(f'{repo}: ' + (f'{len(files)} file copiati: ' + ', '.join(
            in_repo(f, repo) for f in files) if files else 'già allineato'))
    return 0


def pull(repo, hub=None, source=None):
    hub, source = hub or HUB, source or SOURCE
    files = drift(repo, hub, source)
    others = [r for r in REPOS if r != repo and (hub.parent / r).is_dir()]
    clash = []
    for path in files:
        mine = (hub.parent / repo / in_repo(path, repo))
        for other in others:
            theirs = hub.parent / other / in_repo(path, other)
            if theirs.is_file() and theirs.read_bytes() not in ((source / path).read_bytes(),
                                                                mine.read_bytes()):
                clash.append(f'{path} ({other})')
    if clash:
        print('Fermo: questi file sono cambiati anche in un altro repo, in un altro modo. Unisci a '
              'mano le due modifiche nella fonte: ' + ', '.join(clash))
        return 1
    for path in files:
        mine = hub.parent / repo / in_repo(path, repo)
        if mine.is_file():
            (source / path).write_bytes(mine.read_bytes())
    print(f'{repo}: ' + (f'{len(files)} file presi nella fonte: ' + ', '.join(files)
                         if files else 'niente di diverso dalla fonte'))
    if files:
        print(f'Ora: {COMMAND} push, poi un commit nell\'hub e in ogni repo.')
    return 0


def staged(root, source=None):
    """Pre-commit: the staged copies of the shared files equal the source."""
    source = source or SOURCE
    root = Path(root).resolve()
    repo = next((r for r in REPOS if r.lower() == root.name.lower()), None)
    if repo is None or not source.is_dir():
        return 0
    names = subprocess.run(['git', '-C', str(root), 'diff', '--cached', '--name-only', '-z'],
                           capture_output=True, text=True).stdout.split('\0')
    wanted = {in_repo(p, repo): p for p in shared_files(source)}
    bad = []
    for name in filter(None, names):
        if name not in wanted:
            continue
        shown = subprocess.run(['git', '-C', str(root), 'show', ':' + name], capture_output=True)
        if shown.returncode or shown.stdout != (source / wanted[name]).read_bytes():
            bad.append(name)
    if bad:
        print('Codice comune dei DF modificato solo qui: ' + ', '.join(bad) + '. La fonte unica è '
              f'.memo/df/ dell\'hub (Matrice). Prendi la modifica con {COMMAND} pull {repo}, '
              f'spargila con {COMMAND} push e committa l\'hub e gli altri repo.', file=sys.stderr)
        return 1
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    mode, rest = argv[0], argv[1:]
    unknown = [r for r in rest if r not in REPOS]
    if mode in ('check', 'push') and not unknown:
        return (check if mode == 'check' else push)(rest or list(REPOS))
    if mode == 'pull' and len(rest) == 1 and not unknown:
        return pull(rest[0])
    if mode == 'staged' and len(rest) == 1:
        return staged(rest[0])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
