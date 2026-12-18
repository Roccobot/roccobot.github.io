#!/usr/bin/env python3
"""Rules checks that do not depend on the agent: git hooks and the rules-check Action.

Usage:
    githook.py pre-commit          staged changes of the repo in the current directory
    githook.py commit-msg FILE     the message git is about to record
    githook.py ci BASE HEAD        every commit in BASE..HEAD (the rules-check Action)
    githook.py pre-push REMOTE URL the workflows a push would start (refs on stdin, as git gives them)

The Claude hooks (hooks.py) run only on Claude Code, and not even there when the session
mounts several repos side by side without the user-level settings. These checks run for
whoever commits from a terminal (Codex, a person) through the files in
`.githooks/` of each repo, and for everyone else on GitHub through the Action: a commit made
from a web page or by an agent that skips hooks shows up there as a red check.

The checks are those of hooks.py minus the ones that need the network or the admin sites
(alignment with the remote, badge against datiVersion): no em-dash or en-dash in the added
lines, refcheck.py on the added lines and on the message, and the full refcheck.py when the
change touches a rule file.

Exit status: 0 when everything is in order, 1 when something must be fixed.

Author: Rocco Casadei, a.k.a. Roccobot
"""
import os
import re
import importlib.util
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared  # noqa: E402

REFCHECK = Path(__file__).resolve().parent / 'refcheck.py'
DASHES = (chr(0x2014), chr(0x2013))


# Days a scheduled run looks back: a week, plus one day of overlap with the run before.
SCHEDULED_DAYS = 8


def git(*args):
    # A diff can hold bytes that are not UTF-8 (third-party sources in Latin-1, like Little CMS in
    # AIV): they are replaced, so the hook checks the rest instead of stopping on a decode error.
    r = subprocess.run(['git', *args], capture_output=True, text=True, errors='replace')
    return r.stdout


def refcheck(*args, stdin=None):
    r = subprocess.run([sys.executable, str(REFCHECK), *args], input=stdin,
                       capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def without_third_party(diff):
    """The diff without the files of third-party skills; which skills are ours is decided
    in refcheck.py, and read from there instead of copied."""
    spec = importlib.util.spec_from_file_location('refcheck', REFCHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.senza_terzi(diff)


def check_diff(diff):
    """Problems in the added lines of a diff, as a list of messages."""
    problems = []
    diff = without_third_party(diff)
    added = [l for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++')]
    dashed = [l[1:].strip()[:100] for l in added if any(c in l for c in DASHES)]
    if dashed:
        problems.append('trattino lungo (em-dash o en-dash) nelle righe aggiunte, a tolleranza '
                        'zero: trattino breve negli intervalli (1954-55), altrimenti virgola, due '
                        'punti o parentesi.\n   ' + '\n   '.join(dashed[:10]))
    if diff.strip():
        rc, out = refcheck('--diff', stdin=diff)
        if rc:
            problems.append('accento reso con apostrofo, caporale vietato, apice curvo o formula fuori regola, nelle righe '
                            f'aggiunte (vale in ogni file, commenti compresi).\n{out}')
    touched = re.findall(r'^\+\+\+ b/(.+)$', diff, flags=re.M)
    # A new version of a file of rules/ goes with a line in rules/Changelog.md, the short log
    # that catchup.py shows and that the Worker serves to agents without a clone.
    bumped = [f for f, body in re.findall(r'^\+\+\+ b/(rules/[^\n]+\.md)\n(.*?)(?=^diff --git|\Z)',
                                          diff, flags=re.M | re.S)
              if f != 'rules/Changelog.md' and re.search(r'^\+> \*\*Versione\*\*:', body, re.M)]
    if bumped and 'rules/Changelog.md' not in touched:
        problems.append('versione nuova di ' + ', '.join(bumped) + ' senza la sua riga in '
                        'rules/Changelog.md (data, file e versione, agente, una riga su che cosa '
                        'cambia).')
    if shared.touches_rules(touched):
        rc, out = refcheck()
        if rc:
            problems.append('riferimenti incrociati rotti, o caratteri fuori regola, nei file di '
                            f'regole.\n{out}')
    return problems


# ── Freno (2026-11-01): which workflows a commit wakes up ──
# Twenty-five pull requests of sole documentation in Aomidori ran its tests every time: a folder
# the agents had just created (`.scratch/`) was missing from the list of paths the tests skip.
# In a private repo each run is paid out of the monthly minutes, so before a commit lands the hook
# says which workflows it will start when it touches only text. A warning, not a block: the fix is
# in the workflow's filter, and the commit itself is fine.
TEXT_ONLY = re.compile(r'(\.md$|^\.scratch/|^docs/)')
# The workflows that exist for text, and so are meant to run on it: the rules check, and the
# copy of the nucleus (rules/Core.md) into every AGENTS.md.
FOR_TEXT = ('rules-check', 'core-sync')


def _glob(pattern):
    """A GitHub Actions path filter as a regular expression: `**` crosses folders, `*` does not."""
    out = ''
    i = 0
    while i < len(pattern):
        if pattern.startswith('**', i):
            out += '.*'
            i += 2
            if pattern.startswith('/', i):
                out += '/?'
                i += 1
        elif pattern[i] == '*':
            out += '[^/]*'
            i += 1
        else:
            out += re.escape(pattern[i])
            i += 1
    return re.compile(out + '$')


def workflow_filters(text):
    """{event: (kind, [patterns])} for the push and pull_request triggers of a workflow, where
    kind is 'paths', 'paths-ignore' or None (no filter). A small reader of the `on:` block, so
    the hook needs no YAML library on a Mac's system Python."""
    events = {}
    lines = text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if re.match(r"^['\"]?on['\"]?:", l))
    except StopIteration:
        return events
    head = lines[start].split(':', 1)[1].strip()
    if head:  # on: [push, pull_request] or on: push
        for ev in re.findall(r'\b(push|pull_request)\b', head):
            events[ev] = (None, [])
        return events
    current, kind = None, None
    for l in lines[start + 1:]:
        if l and not l[0].isspace() and not l.startswith('#'):
            break
        m = re.match(r'^  (\w[\w-]*):\s*(.*)$', l)
        if m:
            current = m.group(1) if m.group(1) in ('push', 'pull_request') else None
            kind = None
            if current:
                events[current] = (None, [])
            continue
        if not current:
            continue
        # A push filtered by tags alone starts on a tag, never on a commit to a branch.
        if re.match(r'^\s+tags:', l) and current == 'push':
            events.setdefault('_tags_only', True)
        if re.match(r'^\s+branches:', l) and current == 'push':
            events['_tags_only'] = False
        m = re.match(r'^\s+(paths|paths-ignore):\s*(.*)$', l)
        if m:
            kind = m.group(1)
            inline = re.findall(r"['\"]([^'\"]+)['\"]", m.group(2))
            events[current] = (kind, inline)
            continue
        m = re.match(r"^\s+-\s*['\"]?([^'\"#]+?)['\"]?\s*(#.*)?$", l)
        if m and kind:
            events[current][1].append(m.group(1))
        elif re.match(r'^\s+\w', l):
            kind = None
    if events.pop('_tags_only', False):
        events.pop('push', None)
    return events


def would_run(filt, files):
    kind, patterns = filt
    if not kind:
        return True
    regs = [_glob(p) for p in patterns]
    hit = [f for f in files if any(r.match(f) for r in regs)]
    return bool(hit) if kind == 'paths' else len(hit) < len(files)


def actions_warning(files, root=Path('.')):
    """The workflows a text-only commit would start on push or on a pull request, by name."""
    if not files or not all(TEXT_ONLY.search(f) for f in files):
        return []
    woken = []
    for wf in sorted((root / '.github' / 'workflows').glob('*.y*ml')):
        if wf.stem in FOR_TEXT:
            continue
        filters = workflow_filters(wf.read_text(encoding='utf-8'))
        if any(would_run(f, files) for f in filters.values()):
            woken.append(wf.name)
    return woken


# ── Argine: a push that starts paid workflows (Argine-01, the owner's choice of 2026-12-15) ──
# The rule (Roccobot.md, GitHub Actions): no workflow starts without a warning and an estimate.
# Freno speaks at commit time and only for text; a push of code started a paid run with no word,
# twice in a row from Codex. Here the hook reads the workflows the push will start on GitHub, with
# their path and branch filters, and their cost from the last runs. In a private repository the
# push stops until the estimate has been told: ACTIONS_OK=1 git push lets it through. A public
# repository's minutes are free, so there it only says what starts. Workflows on a self-hosted
# runner cost nothing, and those of FOR_TEXT are the routine ones every push is meant to start.
ARGINE_RUNS = 3


def push_branches(text):
    """The branch patterns of a workflow's push trigger, or None when it has no branch filter."""
    lines = text.splitlines()
    try:
        start = next(i for i, l in enumerate(lines) if re.match(r"^['\"]?on['\"]?:", l))
    except StopIteration:
        return None
    inside, listing, found = False, False, None
    for l in lines[start + 1:]:
        if l and not l[0].isspace() and not l.startswith('#'):
            break
        m = re.match(r'^  (\w[\w-]*):', l)
        if m:
            inside, listing = m.group(1) == 'push', False
            continue
        if not inside:
            continue
        m = re.match(r'^\s+branches:\s*(.*)$', l)
        if m:
            found = re.findall(r"[\w./*-]+", m.group(1).split('#')[0])
            listing = not found
            continue
        m = re.match(r"^\s+-\s*['\"]?([^'\"#\s]+)", l)
        if m and listing:
            found.append(m.group(1))
        elif re.match(r'^\s+\w', l):
            listing = False
    return found


def self_hosted(text):
    """True when every job of the workflow runs on a self-hosted runner."""
    runners = re.findall(r'^\s+runs-on:\s*(.+)$', text, re.M)
    return bool(runners) and all('self-hosted' in r for r in runners)


def push_woken(files, branch, root=Path('.')):
    """The workflows a push of these files to this branch starts on GitHub, and costs minutes."""
    woken = []
    for wf in sorted((root / '.github' / 'workflows').glob('*.y*ml')):
        if wf.stem in FOR_TEXT:
            continue
        text = wf.read_text(encoding='utf-8')
        push = workflow_filters(text).get('push')
        if not push or self_hosted(text):
            continue
        branches = push_branches(text)
        if branches is not None and not any(_glob(b).match(branch) for b in branches):
            continue
        if would_run(push, files):
            woken.append(wf.name)
    return woken


def gh(*args):
    """The output of a gh command, or None when gh is missing, fails or takes too long."""
    try:
        done = subprocess.run(('gh',) + args, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def repo_slug(url):
    m = re.search(r'github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?/?$', url or '')
    return m.group(1) if m else None


def repo_private(slug):
    """True, False, or None when GitHub cannot say (no gh, no network)."""
    out = gh('api', f'repos/{slug}', '--jq', '.private')
    return {'true': True, 'false': False}.get(out)


def job_minutes(jobs):
    """Billable minutes of a run's jobs: each job from start to end, rounded up to the minute as
    GitHub bills it (the timing endpoint answers 0 for every job)."""
    from datetime import datetime
    total = 0
    for job in jobs:
        start, end = job.get('startedAt'), job.get('completedAt')
        if not start or not end or start.startswith('0001'):
            continue
        seconds = (datetime.fromisoformat(end.replace('Z', '+00:00')) -
                   datetime.fromisoformat(start.replace('Z', '+00:00'))).total_seconds()
        if seconds > 0:
            total += -(-int(seconds) // 60)
    return total


def estimate(slug, workflow):
    """Billable minutes of the workflow's last completed runs, on average, or None."""
    out = gh('run', 'list', '-R', slug, '-w', workflow, '-s', 'completed', '-L', str(ARGINE_RUNS),
             '--json', 'databaseId', '--jq', '.[].databaseId')
    if not out:
        return None
    minutes = []
    for run in out.split():
        jobs = gh('run', 'view', run, '-R', slug, '--json', 'jobs')
        if jobs:
            import json
            minutes.append(job_minutes(json.loads(jobs).get('jobs', [])))
    return round(sum(minutes) / len(minutes), 1) if minutes else None


def pushed_files(local, remote_sha, remote):
    """The files a push changes: against the remote tip when it is known here, otherwise the
    commits no remote branch has yet."""
    known = lambda *args: subprocess.run(['git', *args], capture_output=True).returncode == 0
    if remote_sha.strip('0') and known('cat-file', '-e', remote_sha + '^{commit}') and \
            known('merge-base', '--is-ancestor', remote_sha, local):
        return set(git('diff', '--name-only', '-M', remote_sha, local).split())
    files = set()
    for sha in git('rev-list', local, '--not', f'--remotes={remote}').split():
        files.update(git('diff-tree', '--no-commit-id', '--name-only', '-r', '-M', sha).split())
    return files


def argine_verdict(woken, private, allowed, costs):
    """(exit status, message) for the workflows a push starts. woken: {workflow: branch}."""
    if not woken:
        return 0, ''
    parts = []
    for name in sorted(woken):
        cost = costs.get(name)
        parts.append(f'{name} su {woken[name]} ({"circa " + str(cost).replace(".", ",") + " minuti a corsa" if cost is not None else "stima non disponibile"})')
    listed = '; '.join(parts)
    if private is False:
        return 0, f'githook (Argine): il push fa partire {listed}. Repo pubblico: minuti gratuiti.'
    if allowed:
        return 0, f'githook (Argine): il push fa partire {listed}, con la stima dichiarata (ACTIONS_OK=1).'
    where = 'Repo privato' if private else 'GitHub non dice se il repo è privato'
    return 1, (f'githook (Argine): push fermato. Fa partire {listed}. {where}: ogni corsa costa minuti. '
               'Di\' prima all\'utente quali flussi partono e la stima, poi ripeti con ACTIONS_OK=1 git push '
               '(Roccobot.md, la voce su GitHub Actions).')


def pre_push(remote, url, lines):
    woken = {}
    for line in lines:
        parts = line.split()
        if len(parts) != 4 or not parts[1].strip('0'):
            continue  # a deletion starts nothing
        local, remote_ref, remote_sha = parts[1], parts[2], parts[3]
        if not remote_ref.startswith('refs/heads/'):
            continue
        branch = remote_ref[len('refs/heads/'):]
        for name in push_woken(pushed_files(local, remote_sha, remote), branch,
                               Path(git('rev-parse', '--show-toplevel').strip())):
            woken.setdefault(name, branch)
    if not woken:
        return 0
    slug = repo_slug(url)
    private = repo_private(slug) if slug else None
    allowed = os.environ.get('ACTIONS_OK') == '1'
    costs = {name: estimate(slug, name) for name in woken} if slug and private is not False else {}
    code, message = argine_verdict(woken, private, allowed, costs)
    print(message, file=sys.stderr)
    return code


# ── The stamp of the brief (Vaglio, Regole-34, 2026-11-13) ──
# The second line of the brief, `> **Last turn**: ...`, is what catchup.py reads to show a new
# session what arrived after the last turn; the rules want it redone at every writing of the
# brief, and for five days it stayed still across more than ten commits. A warning and not a
# block: a commit that only fixes a typo in the brief is a good commit, and the stamp comes from
# `catchup.py --stamp`, which the hook cannot run for the agent.
BRIEF = '.memo/LATEST.md'
STAMP = re.compile(r'^\+> \*\*Last turn\*\*:', re.M)


def stale_stamp(diff):
    """True when the diff changes the brief and leaves its Last turn stamp as it was."""
    for name, body in re.findall(r'^\+\+\+ b/([^\n]+)\n(.*?)(?=^diff --git|\Z)', diff,
                                 flags=re.M | re.S):
        if name == BRIEF:
            return not STAMP.search(body)
    return False


STAMP_WARNING = ('githook (avviso): il brief cambia e il timbro "Last turn" della seconda riga '
                 'no. Rifallo con `catchup.py --stamp "<agente>"` dell\'hub (Roccobot.md, la voce '
                 'su che cosa è cambiato dall\'ultimo turno).')


def clean_message(text):
    """The message as git records it: no comment lines, nothing below the scissors line."""
    lines = []
    for line in text.splitlines():
        if line.startswith('# ------------------------ >8 ------------------------'):
            break
        if not line.startswith('#'):
            lines.append(line)
    return '\n'.join(lines).strip()


def has_agent(text):
    return bool(re.search(r'^Agent: *\S', text, re.M))


def check_message(text):
    message = clean_message(text)
    if not message:
        return []
    rc, out = refcheck('--text', stdin=message)
    return [f'caratteri o formule fuori regola nel messaggio di commit.\n{out}'] if rc else []


def report(problems, where):
    for p in problems:
        print(f'!! {where}: {p}\n', file=sys.stderr)
    return 1 if problems else 0


def main(argv):
    mode = argv[0] if argv else ''
    if mode == 'pre-commit':
        # -M: a moved file is a rename, not a deletion plus a file full of added lines. Without
        # it, the legitimate dashes of a moved rule file (the rule that names them) would block.
        woken = actions_warning(git('diff', '--cached', '--name-only', '-M').split())
        if woken:
            print('githook (avviso, Freno): il commit tocca solo testo ma, una volta pubblicato, fa '
                  'partire ' + ', '.join(woken) + '. In un repo privato sono minuti a pagamento: '
                  'il filtro dei percorsi di quel flusso deve elencare le cartelle del codice '
                  '(Roccobot.md, la voce sui flussi che partono da soli).', file=sys.stderr)
        staged = git('diff', '--cached', '-M')
        if stale_stamp(staged):
            print(STAMP_WARNING, file=sys.stderr)
        problems = check_diff(staged)
        # Matrice: a copy of the shared DF code changed without its single source in the hub.
        import dfsync
        if dfsync.staged(git('rev-parse', '--show-toplevel').strip()):
            problems.append('codice comune dei DF diverso dalla fonte unica (dfsync.py)')
        origin = git('config', '--get', 'remote.origin.url').strip().lower().rstrip('/').removesuffix('.git')
        oam = origin.endswith(('github.com/roccobot/ai-memory', 'github.com:roccobot/ai-memory'))
        if oam and any(path.lower().endswith('.md') for path in git(
                'diff', '--cached', '--name-only', '--no-renames', '-z').split('\0')):
            root = git('rev-parse', '--show-toplevel').strip()
            rc, out = refcheck('--oam', root, '--staged')
            if rc:
                problems.append(out)
            else:
                print(out)
        return report(problems, 'commit bloccato')
    if mode == 'commit-msg' and len(argv) == 2:
        text = Path(argv[1]).read_text(encoding='utf-8')
        if not has_agent(clean_message(text)):
            # A warning, not a block: the line says who made the commit (catchup.py shows it),
            # and a commit without it is still a good commit.
            print('githook: manca la riga "Agent: <piattaforma>" in coda al messaggio '
                  '(Claude Code, Codex, Grok Bot).', file=sys.stderr)
        return report(check_message(text), 'commit bloccato')
    if mode == 'pre-push' and len(argv) == 3:
        return pre_push(argv[1], argv[2], sys.stdin.read().splitlines())
    if mode == 'ci' and len(argv) == 3:
        base, head = argv[1], argv[2]
        # A scheduled run has no BASE: it checks the commits of the last 8 days, the ones a
        # push filter let through without a run (in tools, the brief: Vaglio, Macchine-14). The
        # scheduled callers run once a week, on Monday (core-sync of tools, the dependencies
        # check, ai-memory); the extra day overlaps the run of the week before, so a late run
        # leaves no gap.
        if not base.strip('0') and os.environ.get('GITHUB_EVENT_NAME') == 'schedule':
            recent = git('rev-list', f'--since={SCHEDULED_DAYS} days ago', head).split()
            if not recent:
                print(f'controllo delle regole: nessun commit negli ultimi {SCHEDULED_DAYS} giorni')
                return 0
            base = f'{recent[-1]}~1'
        # A new branch has no BASE (all zeros): then only HEAD itself is checked.
        if not base.strip('0') or not git('rev-parse', '--verify', '-q', f'{base}^{{commit}}'):
            base = f'{head}~1' if git('rev-parse', '--verify', '-q', f'{head}~1') else ''
        span = f'{base}..{head}' if base else head
        # Three dots: the diff starts at the merge base. On a pull request whose base moved on,
        # two dots would show main's later removals as additions of the branch (Vaglio,
        # Macchine-16); on a push the merge base is BASE itself, so nothing changes there.
        diff = git('diff', '-M', f'{base}...{head}') if base else git('show', '-M', '--format=', head)
        problems = check_diff(diff)
        commits = git('rev-list', '--no-merges', span).split()
        anonymous = []
        unstamped = []
        for sha in commits:
            body = git('log', '-1', '--format=%B', sha)
            for p in check_message(body):
                problems.append(f'commit {sha[:7]}: {p}')
            if not has_agent(body):
                anonymous.append(sha[:7])
            # Only the run on GitHub sees the brief written through the Worker, so the stamp is
            # checked here commit by commit, not on the whole range.
            if stale_stamp(git('show', '-M', '--format=', sha)):
                unstamped.append(sha[:7])
        if anonymous:
            print(f'(avviso) senza riga Agent: {" ".join(anonymous)}')
        if unstamped:
            print(f'(avviso) brief cambiato senza il timbro Last turn rifatto: {" ".join(unstamped)}')
        # A green run says what it looked at: an empty range would pass too, and only this
        # line tells the two apart in the log.
        added = sum(1 for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++'))
        print(f'controllo delle regole su {span}: {len(commits)} commit, {added} righe aggiunte, '
              f'{len(problems)} problemi')
        return report(problems, 'controllo delle regole')
    print(__doc__.split('\n\n')[1], file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
