#!/usr/bin/env python3
"""Single source of the code the feedback documents (DF) of every product share.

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
    dfsync.py tree ROOT         the working tree at ROOT (any clone, a second one too) equals the
                                source; feedback-publish.sh runs it before publishing
    dfsync.py staged ROOT       for the pre-commit hook of a product repo: the staged copies of the
                                shared files must equal the source

The repos are found, not listed: every folder next to the hub with `cloud/feedback/
feedback-name.mjs` has a DF. Its scripts folder is the one that holds `feedback_profiles.py`
(`scripts/` when there is none yet). A second clone of the same GitHub repo (its folder is not
named like the repo, as `Difform-release`) is left to `tree` and `staged`, so `check` and `push`
see each product once.

A change to shared code is made in the source and spread with `push`, or made in one repo, taken
with `pull` and spread with `push`; then every repo commits its copies.

Author: Rocco Casadei, a.k.a. Roccobot
"""
import shutil
import subprocess
import sys
from pathlib import Path

HUB = Path(__file__).resolve().parents[2]
SOURCE = HUB / '.memo' / 'df'
MARKER = Path('cloud') / 'feedback' / 'feedback-name.mjs'
PROFILES = 'feedback_profiles.py'
COMMAND = 'python3 ../roccobot.github.io/.memo/scripts/dfsync.py'


def has_df(root):
    """ROOT is the clone of a product with a DF."""
    return (Path(root) / MARKER).is_file()


def scripts_folder(root):
    """The folder of the DF scripts in ROOT: the one with feedback_profiles.py, else `scripts`."""
    found = sorted(p.parent.name for p in Path(root).glob('*/' + PROFILES))
    return found[0] if found else 'scripts'


def origin_name(root):
    """The name of the GitHub repo ROOT is a clone of, or None without an `origin`."""
    url = subprocess.run(['git', '-C', str(root), 'remote', 'get-url', 'origin'],
                         capture_output=True, text=True).stdout.strip()
    return url.rstrip('/').rsplit('/', 1)[-1].removesuffix('.git') if url else None


def discover(hub=None):
    """The product clones next to the hub: {folder name: scripts folder}, and the second clones
    left out as {folder name: repo name}."""
    hub = hub or HUB
    repos, second = {}, {}
    for root in sorted(p for p in hub.parent.iterdir() if p.is_dir() and p != hub):
        if not has_df(root):
            continue
        name = origin_name(root)
        if name and name.lower() != root.name.lower():
            second[root.name] = name
        else:
            repos[root.name] = scripts_folder(root)
    return repos, second


def shared_files(source=None):
    """The shared paths, relative to the source and with `scripts/` as the folder of the scripts."""
    source = source or SOURCE
    return sorted(str(p.relative_to(source)) for p in source.rglob('*')
                  if p.is_file() and p.name not in ('README.md', '.DS_Store'))


def in_repo(path, folder):
    """The path of a shared file in a repo whose DF scripts live in FOLDER."""
    return folder + path[len('scripts'):] if path.startswith('scripts/') else path


def executable(path):
    """Whether the owner can run the file."""
    return bool(path.stat().st_mode & 0o100)


def drift(root, source=None):
    """The shared files whose copy in the clone at ROOT is missing or differs from the source,
    in its bytes or in being executable (a script started as `scripts/feedback-publish.sh`)."""
    source, root = source or SOURCE, Path(root)
    folder = scripts_folder(root)
    out = []
    for path in shared_files(source):
        copy = root / in_repo(path, folder)
        if (not copy.is_file() or copy.read_bytes() != (source / path).read_bytes()
                or executable(copy) != executable(source / path)):
            out.append(path)
    return out


def report_second(second):
    for folder, name in second.items():
        print(f'{folder}: secondo clone di {name}, saltato (lo controllano tree e il commit)')


def check(repos, hub=None, source=None):
    hub = hub or HUB
    return check_roots([hub.parent / repo for repo in repos], source)


def check_roots(roots, source=None):
    bad = 0
    for root in roots:
        repo = root.name
        files = drift(root, source)
        bad += len(files)
        folder = scripts_folder(root)
        print(f'{repo}: ' + ('allineato' if not files else 'diverso dalla fonte: ' + ', '.join(
            in_repo(f, folder) for f in files)))
    if bad:
        print(f'Per riallineare: {COMMAND} push (oppure pull REPO, se la modifica giusta è nel repo).')
    return 1 if bad else 0


def tree(root, source=None):
    """The working tree of the clone at ROOT equals the source."""
    root = Path(root).resolve()
    if not has_df(root):
        print(f'{root.name}: non ha un DF ({MARKER} manca)')
        return 2
    return check_roots([root], source)


def push(repos, hub=None, source=None):
    hub, source = hub or HUB, source or SOURCE
    for repo in repos:
        root = hub.parent / repo
        folder = scripts_folder(root)
        files = drift(root, source)
        for path in files:
            target = root / in_repo(path, folder)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((source / path).read_bytes())
            shutil.copymode(source / path, target)
        print(f'{repo}: ' + (f'{len(files)} file copiati: ' + ', '.join(
            in_repo(f, folder) for f in files) if files else 'già allineato'))
    return 0


def pull(repo, hub=None, source=None):
    hub, source = hub or HUB, source or SOURCE
    files = drift(hub.parent / repo, source)
    mine_folder = scripts_folder(hub.parent / repo)
    others = {r: f for r, f in discover(hub)[0].items() if r != repo}
    clash = []
    for path in files:
        mine = hub.parent / repo / in_repo(path, mine_folder)
        for other, folder in others.items():
            theirs = hub.parent / other / in_repo(path, folder)
            if theirs.is_file() and theirs.read_bytes() not in ((source / path).read_bytes(),
                                                                mine.read_bytes()):
                clash.append(f'{path} ({other})')
    if clash:
        print('Fermo: questi file sono cambiati anche in un altro repo, in un altro modo. Unisci a '
              'mano le due modifiche nella fonte: ' + ', '.join(clash))
        return 1
    for path in files:
        mine = hub.parent / repo / in_repo(path, mine_folder)
        if mine.is_file():
            (source / path).write_bytes(mine.read_bytes())
            shutil.copymode(mine, source / path)
    print(f'{repo}: ' + (f'{len(files)} file presi nella fonte: ' + ', '.join(files)
                         if files else 'niente di diverso dalla fonte'))
    if files:
        print(f'Ora: {COMMAND} push, poi un commit nell\'hub e in ogni repo.')
    return 0


def staged(root, source=None):
    """Pre-commit: the staged copies of the shared files equal the source."""
    source = source or SOURCE
    root = Path(root).resolve()
    if not has_df(root) or not source.is_dir():
        return 0
    repo, folder = root.name, scripts_folder(root)
    names = subprocess.run(['git', '-C', str(root), 'diff', '--cached', '--name-only', '-z'],
                           capture_output=True, text=True).stdout.split('\0')
    wanted = {in_repo(p, folder): p for p in shared_files(source)}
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
    if mode in ('tree', 'staged') and len(rest) == 1:
        return (tree if mode == 'tree' else staged)(rest[0])
    repos, second = discover()
    unknown = [r for r in rest if r not in repos]
    if unknown and mode in ('check', 'push', 'pull'):
        print('Nessun clone con un DF accanto all\'hub per: ' + ', '.join(unknown)
              + '. Trovati: ' + ', '.join(repos), file=sys.stderr)
        return 2
    if mode in ('check', 'push'):
        if not rest:
            report_second(second)
        return (check if mode == 'check' else push)(rest or list(repos))
    if mode == 'pull' and len(rest) == 1:
        return pull(rest[0])
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
