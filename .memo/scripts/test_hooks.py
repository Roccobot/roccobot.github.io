#!/usr/bin/env python3
"""Regression checks for the `bash` mode of hooks.py: the commands that print the session
environment, or a variable named like a secret, are blocked; reading one variable by name, using
a secret without printing it and running a command through `env` pass.

The hook runs as Claude Code runs it, a separate process with the event as JSON on stdin, so
these checks exercise the real script and its real exit code (2 blocks the command).

Author: Rocco Casadei, a.k.a. Roccobot
"""
import json
import shutil
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('hooks.py')


def run_hook(command):
    event = {'tool_name': 'Bash', 'tool_input': {'command': command}, 'cwd': '/tmp'}
    return subprocess.run([sys.executable, str(SCRIPT), 'bash'], input=json.dumps(event),
                          text=True, capture_output=True, timeout=60)


class GhApiTextTests(unittest.TestCase):
    """The title and the body of a pull request or a comment sent through `gh api` (Ritiro,
    2026-12-04: the built-in GitHub MCP server is retired, and its tools were the only ones the
    `text` hook checked) go through refcheck.py like any other composed text, inline or from the
    file that `-F body=@file` reads."""

    def setUp(self):
        import tempfile
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def file(self, text):
        f = Path(self.dir.name) / 'body.md'
        f.write_text(text, encoding='utf-8')
        return str(f)

    def test_inline_body_with_a_long_dash_is_blocked(self):
        # The dash is built with chr(): an escape decoded as Latin-1 gave control characters,
        # and the test passed on them instead of on the dash.
        r = run_hook("gh api repos/o/r/pulls -f title=Titolo -f body='Prima " + chr(0x2014) + " dopo'")
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_body_from_a_file_is_read_and_blocked(self):
        f = self.file('Il corso ' + chr(0x2014) + ' finito.')
        r = run_hook(f'gh api repos/o/r/issues/1/comments -F body=@{f}')
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_title_with_an_apostrophe_accent_is_blocked(self):
        # The faulty word is built here, so the source of this test passes the same check.
        parola = 'Perch' + 'e' + chr(39)
        r = run_hook(f'gh api repos/o/r/pulls -f title="{parola} va bene" -f head=b -f base=main')
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_clean_texts_pass(self):
        f = self.file('Il corpo della PR, in ordine.')
        r = run_hook(f'gh api repos/o/r/pulls -f title="Titolo pulito" -F body=@{f}')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_other_fields_and_other_commands_pass(self):
        for c in ('gh api -X PUT repos/o/r/pulls/1/merge -f merge_method=squash',
                  "gh api repos/o/r/commits/x/check-runs --jq '.check_runs[]|.name'",
                  "echo 'body=\u2014'".encode().decode('unicode_escape')):
            r = run_hook(c)
            self.assertEqual(r.returncode, 0, f'{c}: {r.stderr}')


class EnvironmentTests(unittest.TestCase):
    BLOCKED = (
        'env',
        'env -0',
        '/usr/bin/env',
        'env FOO=1',
        'env -u LANG',
        'env | sort',
        'env | grep -i lang',
        'cd /tmp && env',
        'LC_ALL=C.UTF-8 env',
        'printenv',
        'printenv -0',
        'printenv RULES_PASSWORD',
        'printenv LANG BRIEF_PASSWORD',
        'echo $RULES_PASSWORD',
        'echo "pw: ${RULES_PASSWORD}"',
        "printf '%s' \"$GITHUB_TOKEN\"",
        'export',
        'export -p',
        'declare -x',
        'typeset -p',
        'set',
        'cat /proc/self/environ',
        'tr "\\0" "\\n" < /proc/1/environ',
        '(env)',
        # Vaglio, Macchine-19: the holes of the first version, one by one.
        'declare -p RULES_PASSWORD',
        'typeset -p GITHUB_TOKEN',
        'bash -c "echo $RULES_PASSWORD"',
        "sh -c 'printenv RULES_PASSWORD'",
        'bash -lc "env | sort"',
        'bash -c "echo $RULES_PASSWORD | cat"',
        'env bash -c "echo $RULES_PASSWORD"',
        'eval echo \\$RULES_PASSWORD',
        'eval "printenv"',
        'cat <<< "$RULES_PASSWORD"',
        'base64 <<<"$BRIEF_PASSWORD"',
        'python3 -c "import os; print(os.environ[\'RULES_PASSWORD\'])"',
        'python3 -c "import os; print(os.environ)"',
        'python3 -c "import os, sys; sys.stdout.write(os.getenv(\'GITHUB_TOKEN\'))"',
        'node -e "console.log(process.env.GITHUB_TOKEN)"',
        'node -p "process.env.RULES_PASSWORD"',
        'node -e "console.log(JSON.stringify(process.env))"',
        "perl -e 'print $ENV{RULES_PASSWORD}'",
        'cat ~/.config/roccobot/rules-password',
        'head -c 4 /Users/rocco/.config/roccobot/rules-password',
        'grep . ~/.config/roccobot/rules-password',
    )
    ALLOWED = (
        'printenv LANG',
        'printenv LC_ALL LANG',
        'env LC_ALL=C.UTF-8 ./gradlew test',
        'env -i PATH=/usr/bin ./script.sh',
        'env -u LANG python3 tool.py',
        '/usr/bin/env python3 tool.py',
        'LC_ALL=C.UTF-8 ./gradlew test -q',
        'set -e',
        'export FOO=1',
        'declare -i n=0',
        'echo $HOME',
        'curl -s -d "{\\"password\\": \\"$RULES_PASSWORD\\"}" https://example.org',
        'git log --grep env',
        'grep -rn env .',
        'ls /proc/self',
        # The uses of a secret that print nothing, which the sessions run every day.
        'curl -s -H "X-Rules-Password: $RULES_PASSWORD" https://rules-proxy.roccobot-b90.workers.dev/.memo/LATEST.md',
        'bash -c \'curl -s -H "X-Rules-Password: $RULES_PASSWORD" https://example.org\'',
        'curl -s --data-binary @- https://example.org <<< "$RULES_PASSWORD"',
        'python3 -c "import os, urllib.request as u; r = u.urlopen(u.Request(\'https://example.org\', '
        'data=os.environ[\'RULES_PASSWORD\'].encode())); print(r.status)"',
        'python3 -c "import os; print(os.environ.get(\'LANG\'))"',
        'node -e "console.log(process.env.HOME)"',
        'declare -p LANG',
        'bash -c "echo $HOME"',
        'cat <<< "$LANG"',
        'eval "$(ssh-agent -s)"',
        'grep -rn rules-password .memo/scripts',
        'ls -l ~/.config/roccobot/rules-password',
        'test -s ~/.config/roccobot/rules-password',
        'cat .memo/scripts/rules_password.py',
    )

    def test_commands_that_print_the_environment_are_blocked(self):
        for command in self.BLOCKED:
            with self.subTest(command=command):
                result = run_hook(command)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('Comando bloccato', result.stderr)

    def test_commands_that_do_not_print_it_pass(self):
        for command in self.ALLOWED:
            with self.subTest(command=command):
                result = run_hook(command)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


def load_hooks():
    import importlib.util
    spec = importlib.util.spec_from_file_location('hooks_under_test', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BoardTests(unittest.TestCase):
    """The prompt hook's reading of the Trello board (Rocco's choices Sveglia-01, -02 and -03): his
    comments that tag the agents, his moves into or out of Admin and Fatte, and his assignments to
    the agents; nothing else, and nothing done by the agents. The actions are shaped as Trello
    returns them (measured on the card emRs9DkV, 2026-11-03)."""

    def setUp(self):
        self.h = load_hooks()
        card = {'id': 'c1', 'name': 'Censo: una domanda', 'shortLink': 'abc123'}
        def act(tipo, data, chi=None, date='2026-11-03T16:52:36.065Z'):
            return {'type': tipo, 'date': date, 'idMemberCreator': chi or self.h.ROCCO, 'data': {'card': card, **data}}
        self.act = act

    def lines(self, actions):
        return self.h.azioni_di_rocco(actions, {'c1': ['Tools']})

    def test_tagged_comment_is_shown_with_label_link_and_rome_time(self):
        out = self.lines([self.act('commentCard', {'text': '@roccobot_ai va bene così'})])
        self.assertEqual(out, ["03/11 17:52, 'Censo: una domanda' (Tools): commento: '@roccobot_ai va bene così' https://trello.com/c/abc123"])

    def test_untagged_comment_is_not_shown(self):
        self.assertEqual(self.lines([self.act('commentCard', {'text': 'una nota per me'})]), [])

    def test_moves_into_or_out_of_admin_and_fatte_only(self):
        into = self.act('updateCard', {'listBefore': {'name': 'Admin'}, 'listAfter': {'name': 'Fatte'}})
        out_of = self.act('updateCard', {'listBefore': {'name': 'Admin'}, 'listAfter': {'name': 'Tools'}})
        other = self.act('updateCard', {'listBefore': {'name': 'Backlog'}, 'listAfter': {'name': 'Tools'}})
        out = self.lines([into, out_of, other])
        self.assertEqual(len(out), 2, out)
        self.assertIn('spostata da Admin a Fatte', out[0])
        self.assertIn('spostata da Admin a Tools', out[1])

    def test_assignment_to_the_agents_only(self):
        to_agents = self.act('addMemberToCard', {'idMember': self.h.AGENTI})
        to_rocco = self.act('addMemberToCard', {'idMember': self.h.ROCCO})
        out = self.lines([to_agents, to_rocco])
        self.assertEqual(len(out), 1, out)
        self.assertIn('assegnata agli agenti', out[0])

    def test_the_agents_own_actions_are_not_shown(self):
        mine = self.act('commentCard', {'text': '@roccobot_ai fatto'}, chi=self.h.AGENTI)
        self.assertEqual(self.lines([mine]), [])

    def test_a_card_into_fatte_cited_by_the_brief_says_so(self):
        # Contromisura-04, 2026-11-04: closed cards stayed in the brief as open work for days.
        into = self.act('updateCard', {'listBefore': {'name': 'Tools'}, 'listAfter': {'name': 'Fatte'}})
        cited = self.h.azioni_di_rocco([into], {}, brief='Card: [Censo](https://trello.com/c/abc123)')
        self.assertIn('il brief la cita', cited[0])
        not_cited = self.h.azioni_di_rocco([into], {}, brief='nessuna card qui')
        self.assertNotIn('il brief la cita', not_cited[0])
        out_of = self.act('updateCard', {'listBefore': {'name': 'Fatte'}, 'listAfter': {'name': 'Tools'}})
        back = self.h.azioni_di_rocco([out_of], {}, brief='https://trello.com/c/abc123')
        self.assertNotIn('il brief la cita', back[0])

    def test_oldest_first_and_card_without_labels(self):
        late = self.act('commentCard', {'text': '@roccobot_ai due'}, date='2026-11-03T18:00:00Z')
        early = self.act('commentCard', {'text': '@roccobot_ai uno'}, date='2026-11-03T17:00:00Z')
        out = self.h.azioni_di_rocco([late, early], {})
        self.assertIn("'@roccobot_ai uno'", out[0])
        self.assertIn('(senza etichetta)', out[0])


class PromptReminderTests(unittest.TestCase):
    """Rocco's choice Prevenzione-01, 2026-11-07: the language reminder on every prompt, before
    the writing; repos and board are replaced so the test fetches nothing."""

    def test_every_prompt_carries_the_italian_reminder(self):
        import contextlib
        import io
        h = load_hooks()
        h.repos = lambda: []
        h.avvisi_bacheca = lambda ev: []
        h.avvisi_dipendenze = lambda ev: []
        h.passo_zero_giornaliero = lambda ev, tempo=None: []
        for prompt in ('ciao', '\\\\ dopo', ''):
            with self.subTest(prompt=prompt):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    h.mode_prompt({'prompt': prompt})
                self.assertIn('SOLO in italiano', out.getvalue())


class DailyStepZeroTests(unittest.TestCase):
    """Rocco's rule of 2026-11-08: every day, at the first request he makes to each session, the
    session runs step 0 of the start protocol, which also brings the hooks up to date. The command
    comes from the hub's Rules.md; the test gives it a harmless one and its own state file."""

    def setUp(self):
        import tempfile
        self.h = load_hooks()
        self.tmp = Path(tempfile.mkdtemp())
        self.h.HUB = self.tmp
        self.h.PASSO0_STATO = self.tmp / 'stato.json'
        self.h.IMPOSTAZIONI = self.tmp / 'settings.json'
        self.segno = self.tmp / 'eseguito'
        (self.tmp / 'Rules.md').write_text(
            '0. ⚠️⚠️ **PRIMA DI TUTTO, i permessi\n   ```\n   python3 -c \'open("%s", "a").write("x")\'\n   ```\n'
            % self.segno, encoding='utf-8')

    def runs(self, sessione, giorno):
        before = self.segno.read_text() if self.segno.exists() else ''
        out = self.h.passo_zero_giornaliero({'session_id': sessione}, giorno)
        after = self.segno.read_text() if self.segno.exists() else ''
        return after != before, out

    def test_the_real_rules_carry_the_command(self):
        testo = (SCRIPT.parents[2] / 'Rules.md').read_text(encoding='utf-8')
        comando = self.h.comando_passo_zero(testo)
        self.assertTrue(comando.startswith("python3 -c '"), comando)
        self.assertIn('hooks.py', comando)

    def test_the_real_command_switches_off_third_party_telemetry(self):
        # 2026-11-26: modern-web-guidance (Google) sends usage statistics unless DISABLE_TELEMETRY=1
        # is in the environment of the commands an agent runs; the user settings' `env` block is
        # where that holds in every session. The command must write it, and keep the other keys.
        import json, os, subprocess
        testo = (SCRIPT.parents[2] / 'Rules.md').read_text(encoding='utf-8')
        comando = self.h.comando_passo_zero(testo)
        casa = self.tmp / 'casa'
        (casa / '.claude').mkdir(parents=True)
        (casa / '.claude' / 'settings.json').write_text(
            json.dumps({'env': {'ALTRA': 'x'}, 'model': 'sonnet'}), encoding='utf-8')
        # `python3 -I`-style isolation is not needed: the command only reads HOME
        r = subprocess.run(['bash', '-c', comando], capture_output=True, text=True,
                           env={**os.environ, 'HOME': str(casa)})
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.loads((casa / '.claude' / 'settings.json').read_text(encoding='utf-8'))
        self.assertEqual(d['env'].get('DISABLE_TELEMETRY'), '1')
        self.assertEqual(d['env'].get('ALTRA'), 'x')
        self.assertEqual(d['model'], 'sonnet')

    def test_once_a_day_for_each_session(self):
        ran, out = self.runs('s1', '2026-11-08')
        self.assertTrue(ran)
        self.assertIn('passo 0 eseguito', out[0])
        self.assertFalse(self.runs('s1', '2026-11-08')[0])
        self.assertTrue(self.runs('s2', '2026-11-08')[0])
        self.assertTrue(self.runs('s1', '2026-11-09')[0])

    def test_without_the_command_it_says_so(self):
        (self.tmp / 'Rules.md').write_text('niente', encoding='utf-8')
        ran, out = self.runs('s1', '2026-11-08')
        self.assertFalse(ran)
        self.assertIn('NON eseguito', out[0])

    def test_with_too_little_time_it_waits_for_the_next_message(self):
        # Vaglio, Macchine-21: a hook stopped at its limit loses what it had still to print.
        out = self.h.passo_zero_giornaliero({'session_id': 's1'}, '2026-11-08', tempo=1)
        self.assertFalse(self.segno.exists())
        self.assertIn('rimandato', out[0])
        self.assertTrue(self.runs('s1', '2026-11-08')[0])


class BoardMarkTests(unittest.TestCase):
    """Vaglio, Macchine-20: the mark of the last look at the board is kept per session. With one
    mark per computer, an action reached only the first session Rocco wrote to."""

    def setUp(self):
        import tempfile
        from datetime import datetime, timedelta, timezone
        self.h = load_hooks()
        self.h.SEGNI_BACHECA = Path(tempfile.mkdtemp()) / 'segni.json'
        hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.action = {'type': 'commentCard', 'date': hour_ago, 'idMemberCreator': self.h.ROCCO,
                       'data': {'card': {'id': 'c1', 'name': 'Una card', 'shortLink': 'abc123'},
                                'text': '@roccobot_ai guarda qui'}}
        self.answer = True

        def fake_get(path, query):
            if not self.answer:
                return None
            if path.endswith('/actions'):
                return [a for a in [self.action] if a['date'] > query['since']]
            return []
        self.h.trello_get = fake_get

    def look(self, session):
        return self.h.avvisi_bacheca({'session_id': session})

    def test_every_session_sees_an_action_once(self):
        self.assertEqual(len(self.look('s1')), 1)
        self.assertEqual(self.look('s1'), [])
        self.assertEqual(len(self.look('s2')), 1)
        self.assertEqual(self.look('s2'), [])

    def test_a_failed_call_leaves_the_mark_where_it_was(self):
        self.answer = False
        self.assertEqual(self.look('s1'), [])
        self.answer = True
        self.assertEqual(len(self.look('s1')), 1)

    def test_old_marks_leave_the_file(self):
        self.h.SEGNI_BACHECA.write_text(json.dumps({'vecchia': '2020-01-01T00:00:00Z'}), encoding='utf-8')
        self.look('s1')
        self.assertEqual(set(json.loads(self.h.SEGNI_BACHECA.read_text(encoding='utf-8'))), {'s1'})


class DependencyNoticeTests(unittest.TestCase):
    """Campanello, 2026-11-23: the issues 'Dipendenze da leggere' reach the sessions. The weekly check
    had commented the issues of AIV and Aomidori, and GitHub tells Rocco, never a session."""

    def setUp(self):
        import tempfile
        self.h = load_hooks()
        self.h.SEGNI_DIPENDENZE = Path(tempfile.mkdtemp()) / 'dipendenze.json'
        self.issue = [{'title': 'Dipendenze da leggere', 'updated_at': '2026-11-23T18:13:13Z',
                       'repository_url': 'https://api.github.com/repos/Roccobot/AIV',
                       'html_url': 'https://github.com/Roccobot/AIV/issues/609'},
                      {'title': 'Un altro titolo', 'updated_at': '2026-11-23T18:00:00Z',
                       'repository_url': 'https://api.github.com/repos/Roccobot/arda',
                       'html_url': 'https://github.com/Roccobot/arda/issues/1'}]
        self.answer = True

        def fake_search():
            if not self.answer:
                return None
            return [i for i in self.issue if i['title'] == self.h.TITOLO_DIPENDENZE]
        self.h.cerca_dipendenze = fake_search

    def look(self, session):
        return self.h.avvisi_dipendenze({'session_id': session})

    def test_a_new_session_sees_every_open_issue_with_repo_link_and_rome_time(self):
        self.assertEqual(self.look('s1'),
                         ['AIV: https://github.com/Roccobot/AIV/issues/609 (aggiornata il 23/11 19:13)'])

    def test_every_session_sees_a_change_once(self):
        self.assertEqual(len(self.look('s1')), 1)
        self.assertEqual(self.look('s1'), [])
        self.assertEqual(len(self.look('s2')), 1)
        self.issue[0]['updated_at'] = '2099-01-01T00:00:00Z'
        self.assertEqual(len(self.look('s1')), 1)

    def test_a_failed_search_leaves_the_mark_where_it_was(self):
        self.answer = False
        self.assertEqual(self.look('s1'), [])
        self.answer = True
        self.assertEqual(len(self.look('s1')), 1)

    def test_the_board_marks_are_another_file(self):
        self.look('s1')
        self.assertNotEqual(self.h.SEGNI_DIPENDENZE, self.h.SEGNI_BACHECA)

    def test_the_turn_prints_them(self):
        import contextlib
        import io
        h = self.h
        h.repos = lambda: []
        h.avvisi_bacheca = lambda ev: []
        h.passo_zero_giornaliero = lambda ev, tempo=None: []
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            h.mode_prompt({'prompt': 'ciao', 'session_id': 's9'})
        self.assertIn('[dipendenze] AIV: https://github.com/Roccobot/AIV/issues/609', out.getvalue())

    def test_a_failing_gh_is_none(self):
        h = load_hooks()
        real = subprocess.run
        h.subprocess.run = lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError('gh'))
        try:
            self.assertIsNone(h.cerca_dipendenze())
        finally:
            h.subprocess.run = real


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Prova', '-c', 'user.email=prova@example.org',
                           *args], capture_output=True, text=True, check=True).stdout


class TurnRealignTests(unittest.TestCase):
    """The turn hook brings in the commits that arrived from outside, and never loses local work
    (Vaglio, Macchine-22: `reset --hard` overwrote an untracked file that the remote added)."""

    def setUp(self):
        import tempfile
        self.h = load_hooks()
        self.tmp = Path(tempfile.mkdtemp())
        self.origin, self.clone, self.other = self.tmp / 'origin.git', self.tmp / 'clone', self.tmp / 'other'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(self.origin)], check=True)
        subprocess.run(['git', 'clone', '-q', str(self.origin), str(self.other)], check=True,
                       capture_output=True)
        (self.other / 'a.txt').write_text('uno\n', encoding='utf-8')
        git(self.other, 'add', 'a.txt')
        git(self.other, 'commit', '-q', '-m', 'primo')
        git(self.other, 'push', '-q', 'origin', 'main')
        subprocess.run(['git', 'clone', '-q', str(self.origin), str(self.clone)], check=True)

    def remote_adds(self, name, text):
        (self.other / name).write_text(text, encoding='utf-8')
        git(self.other, 'add', name)
        git(self.other, 'commit', '-q', '-m', f'aggiunge {name}')
        git(self.other, 'push', '-q', 'origin', 'main')

    def head(self):
        return git(self.clone, 'rev-parse', 'HEAD').strip()

    def test_a_clean_clone_is_brought_forward(self):
        self.remote_adds('b.txt', 'due\n')
        out = self.h.riallinea_turno(self.clone)
        self.assertIn('1 commit recuperati', out)
        self.assertEqual((self.clone / 'b.txt').read_text(encoding='utf-8'), 'due\n')

    def test_an_untracked_file_the_remote_adds_is_kept(self):
        self.remote_adds('b.txt', 'del remoto\n')
        (self.clone / 'b.txt').write_text('lavoro mio, non tracciato\n', encoding='utf-8')
        before = self.head()
        out = self.h.riallinea_turno(self.clone)
        self.assertIn('ATTENZIONE', out)
        self.assertEqual((self.clone / 'b.txt').read_text(encoding='utf-8'), 'lavoro mio, non tracciato\n')
        self.assertEqual(self.head(), before)

    def test_own_commits_are_left_alone(self):
        self.remote_adds('b.txt', 'due\n')
        (self.clone / 'c.txt').write_text('mio\n', encoding='utf-8')
        git(self.clone, 'add', 'c.txt')
        git(self.clone, 'commit', '-q', '-m', 'mio')
        before = self.head()
        out = self.h.riallinea_turno(self.clone)
        self.assertIn('1 commit propri', out)
        self.assertEqual(self.head(), before)

    def test_uncommitted_changes_are_left_alone(self):
        self.remote_adds('b.txt', 'due\n')
        (self.clone / 'a.txt').write_text('cambiato\n', encoding='utf-8')
        before = self.head()
        out = self.h.riallinea_turno(self.clone)
        self.assertIn('modifiche locali non committate', out)
        self.assertEqual((self.clone / 'a.txt').read_text(encoding='utf-8'), 'cambiato\n')
        self.assertEqual(self.head(), before)


class CommitChecksTests(unittest.TestCase):
    """Vaglio, Macchine-23: when the git hooks of `.githooks/` will run at the commit, the Claude
    hook leaves them the checks they do (the message, the added lines, the rule files) and keeps
    the ones they cannot do. With the git hooks off, or skipped, it does them all as before."""

    # An accent written with an apostrophe, which refcheck.py refuses: built here, so that this
    # file passes the same check.
    MESSAGE = 'perche' + chr(39) + ' no'

    def setUp(self):
        import shutil
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        hub = self.tmp / 'roccobot.github.io' / '.memo' / 'scripts'
        hub.mkdir(parents=True)
        (hub / 'githook.py').write_text('', encoding='utf-8')     # what the git hooks look for
        origin, self.repo = self.tmp / 'origin.git', self.tmp / 'repo'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
        subprocess.run(['git', 'clone', '-q', str(origin), str(self.repo)], check=True, capture_output=True)
        (self.repo / '.githooks').mkdir()
        for name in ('pre-commit', 'commit-msg'):
            shutil.copyfile(SCRIPT.parents[2] / '.githooks' / name, self.repo / '.githooks' / name)
        git(self.repo, 'add', '.githooks')
        git(self.repo, 'commit', '-q', '--no-verify', '-m', 'hook')
        git(self.repo, 'push', '-q', 'origin', 'main')

    def commit(self, extra=''):
        return run_hook(f'git -C {self.repo} {extra}commit -m "{self.MESSAGE}"')

    def test_without_git_hooks_the_message_is_checked_here(self):
        self.assertEqual(self.commit().returncode, 2)

    def test_with_git_hooks_the_message_is_left_to_them(self):
        git(self.repo, 'config', 'core.hooksPath', '.githooks')
        result = self.commit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_skipping_the_git_hooks_brings_the_checks_back(self):
        git(self.repo, 'config', 'core.hooksPath', '.githooks')
        self.assertEqual(run_hook(f'git -C {self.repo} commit --no-verify -m "{self.MESSAGE}"').returncode, 2)
        self.assertEqual(run_hook(f'git -C {self.repo} commit -n -m "{self.MESSAGE}"').returncode, 2)
        self.assertEqual(self.commit('-c core.hooksPath=/dev/null ').returncode, 2)

    def test_without_the_hub_next_to_it_the_git_hooks_check_nothing(self):
        import shutil
        git(self.repo, 'config', 'core.hooksPath', '.githooks')
        shutil.rmtree(self.tmp / 'roccobot.github.io')
        self.assertEqual(self.commit().returncode, 2)

    def test_the_remote_check_stays_here(self):
        git(self.repo, 'config', 'core.hooksPath', '.githooks')
        other = self.tmp / 'other'
        subprocess.run(['git', 'clone', '-q', str(self.tmp / 'origin.git'), str(other)], check=True,
                       capture_output=True)
        (other / 'x.txt').write_text('x\n', encoding='utf-8')
        git(other, 'add', 'x.txt')
        git(other, 'commit', '-q', '--no-verify', '-m', 'altro')
        git(other, 'push', '-q', 'origin', 'main')
        result = run_hook(f'git -C {self.repo} commit -m "un messaggio giusto"')
        self.assertEqual(result.returncode, 2)
        self.assertIn('dietro origin/main', result.stderr)


class TurnTimeTests(unittest.TestCase):
    """Vaglio, Macchine-21: the turn hook stays within its 40 seconds. Thirteen repos on eight
    threads took two rounds of fetches; now every repo has its thread, and a fetch has 10 seconds."""

    def test_the_fetches_run_all_together_with_a_short_limit(self):
        import contextlib
        import io
        import time
        h = load_hooks()
        limits = []

        def slow_fetch(repo, branch, timeout=25):
            limits.append(timeout)
            time.sleep(1)
            return False
        h.aggiorna = slow_fetch
        h.repos = lambda: [Path(f'/absent/repo{i}') for i in range(13)]
        h.avvisi_bacheca = lambda ev: []
        h.avvisi_dipendenze = lambda ev: []
        h.passo_zero_giornaliero = lambda ev, tempo=None: []
        start = time.monotonic()
        with contextlib.redirect_stdout(io.StringIO()):
            h.mode_prompt({'prompt': 'ciao'})
        self.assertLess(time.monotonic() - start, 1.8)
        self.assertEqual(len(limits), 13)
        self.assertTrue(all(t <= 10 for t in limits), limits)

    def test_step_zero_gets_what_is_left_of_the_limit(self):
        import contextlib
        import io
        h = load_hooks()
        given = []
        h.repos = lambda: []
        h.avvisi_bacheca = lambda ev: []
        h.avvisi_dipendenze = lambda ev: []
        h.passo_zero_giornaliero = lambda ev, tempo=None: given.append(tempo) or []
        with contextlib.redirect_stdout(io.StringIO()):
            h.mode_prompt({'prompt': 'ciao'})
        self.assertLessEqual(given[0], h.TETTO_TURNO - h.MARGINE_TURNO)
        self.assertLessEqual(given[0], h.PASSO0_MASSIMO)


class OamMcpTextTests(unittest.TestCase):
    """PreToolUse text hook on One AI Memory MCP write tools: blocks forbidden characters and
    apostrophe accents in new content, while allowing memory_edit to replace a faulty old_text."""

    def run_text(self, tool_name, tool_input):
        event = {'tool_name': tool_name, 'tool_input': tool_input, 'cwd': '/tmp'}
        return subprocess.run([sys.executable, str(SCRIPT), 'text'], input=json.dumps(event),
                              text=True, capture_output=True, timeout=60)

    def test_memory_write_with_em_dash_is_blocked(self):
        r = self.run_text('mcp__memory__memory_write', {
            'path': 'progetti/test.md',
            'content': 'Prima ' + chr(0x2014) + ' dopo.',
            'reason': 'aggiorna nota',
        })
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_memory_edit_with_curly_apostrophe_in_new_text_is_blocked(self):
        r = self.run_text('mcp__memory__memory_edit', {
            'path': 'progetti/test.md',
            'old_text': 'Vecchio testo.',
            'new_text': 'L' + chr(0x2019) + 'altro testo.',
            'reason': 'aggiorna nota',
        })
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_memory_edit_fixing_faulty_old_text_passes(self):
        r = self.run_text('mcp__one-ai-memory__memory_edit', {
            'path': 'progetti/test.md',
            'old_text': 'Prima ' + chr(0x2014) + ' dopo.',
            'new_text': 'Prima: dopo.',
            'reason': 'corregge trattino lungo',
        })
        self.assertEqual(r.returncode, 0, r.stderr)

    # The hook gives refcheck the path of the note, so a quote registered for one note keeps its
    # guillemets there, and only there. The registry is a fixture: the real one may hold no note.
    def test_registered_quote_passes_only_in_its_note(self):
        testo = 'Sparvier chiese: \u00abTuaho? No, non si chiamava così\u00bb.'
        with tempfile.TemporaryDirectory() as folder:
            scripts = Path(folder) / 'roccobot.github.io/.memo/scripts'
            scripts.mkdir(parents=True)
            for name in ('hooks.py', 'refcheck.py', 'shared.py', 'rules_password.py'):
                shutil.copyfile(SCRIPT.with_name(name), scripts / name)
            (scripts / 'char-exceptions.json').write_text(json.dumps({'quotes': [{
                'repository': 'ai-memory', 'path': 'regole-di-progetto/prova/rules.md',
                'quote': '\u00abTuaho? No, non si chiamava così\u00bb', 'source': 'prova',
                'reason': 'prova'}], 'ui_texts': []}), encoding='utf-8')

            def run(path):
                event = {'tool_name': 'mcp__One_AI_Memory__memory_edit', 'cwd': '/tmp',
                         'tool_input': {'path': path, 'old_text': 'Sparvier chiese',
                                        'new_text': testo, 'reason': 'caporali della citazione'}}
                return subprocess.run([sys.executable, str(scripts / 'hooks.py'), 'text'],
                                      input=json.dumps(event), text=True, capture_output=True,
                                      timeout=60)
            nota = run('regole-di-progetto/prova/rules.md')
            self.assertEqual(nota.returncode, 0, nota.stderr)
            altrove = run('progetti/test.md')
            self.assertEqual(altrove.returncode, 2, altrove.stderr)

    def test_memory_append_with_apostrophe_accent_is_blocked(self):
        parola = 'Perch' + 'e' + chr(39)
        r = self.run_text('mcp__memory__memory_append', {
            'path': 'lezioni.md',
            'title': 'Titolo pulito',
            'text': f'{parola} serve il controllo.',
            'reason': 'nuova lezione',
        })
        self.assertEqual(r.returncode, 2, r.stderr)

    def test_clean_oam_writes_pass(self):
        r = self.run_text('mcp__memory__memory_write', {
            'path': 'progetti/test.md',
            'content': 'Testo pulito, con accenti veri: perché è così.',
            'reason': 'aggiorna scheda',
        })
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_plugin_prefixed_tools_are_checked_like_the_others(self):
        # In cloud sessions OAM comes from the Memory plugin: mcp__plugin_memory_memory__memory_*.
        sporco = {'path': 'progetti/test.md', 'content': 'Prima ' + chr(0x2014) + ' dopo.',
                  'reason': 'aggiorna nota'}
        pulito = dict(sporco, content='Testo pulito, con accenti veri: perché è così.')
        nome = 'mcp__plugin_memory_memory__memory_write'
        self.assertEqual(self.run_text(nome, sporco).returncode, 2)
        self.assertEqual(self.run_text(nome, pulito).returncode, 0)



class LanguageSectionsTests(unittest.TestCase):
    """The language sections that the start and compaction hooks print are in the generated copy."""

    def test_every_title_to_reread_is_in_roccobot_md(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('hooks_mod', SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        regole = mod.BASE / 'tools' / 'rules' / 'Roccobot.md'
        if not regole.is_file():
            self.skipTest('manca il clone di tools')
        fatti = mod.intervalli_rilettura(regole.read_text(encoding='utf-8'))
        trovati = {n for _, _, nomi in fatti for n in nomi}
        for titolo in mod.RILEGGERE:
            self.assertIn(titolo.lstrip('#').strip(), trovati)


class OamSizeTests(unittest.TestCase):
    """The text hook refuses a write to One AI Memory that would make a note grow past its limit,
    measured on the ai-memory clone, and lets a note that is already too large shrink."""

    def setUp(self):
        self.h = load_hooks()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.limit = self.h.shared.OAM_NOTE_LIMIT
        (self.dir / 'progetti').mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, base, nota, ti):
        return self.h.nota_troppo_grande(base, nota, ti, cartella=self.dir)

    def test_a_whole_note_past_the_limit_is_refused(self):
        self.assertIsNotNone(self.check('memory_write', 'progetti/n.md', {'content': 'x' * (self.limit + 1)}))
        self.assertIsNone(self.check('memory_write', 'progetti/n.md', {'content': 'x' * self.limit}))

    def test_an_edit_that_grows_a_note_past_the_limit_is_refused(self):
        (self.dir / 'progetti/n.md').write_text('x' * (self.limit - 10), encoding='utf-8')
        self.assertIsNotNone(self.check('memory_edit', 'progetti/n.md', {'old_text': 'x', 'new_text': 'y' * 50}))
        self.assertIsNone(self.check('memory_edit', 'progetti/n.md', {'old_text': 'x', 'new_text': 'y' * 5}))

    def test_an_append_is_measured_on_the_clone(self):
        (self.dir / 'progetti/n.md').write_text('x' * (self.limit - 10), encoding='utf-8')
        self.assertIsNotNone(self.check('memory_append', 'progetti/n.md', {'title': 'T', 'text': 'y' * 100}))
        self.assertIsNone(self.check('memory_append', 'progetti/manca.md', {'title': 'T', 'text': 'y' * 100}))

    def test_a_note_already_too_large_may_shrink(self):
        (self.dir / 'progetti/n.md').write_text('x' * (self.limit + 500), encoding='utf-8')
        self.assertIsNone(self.check('memory_edit', 'progetti/n.md', {'old_text': 'x' * 200, 'new_text': ''}))
        self.assertIsNone(self.check('memory_write', 'progetti/n.md', {'content': 'x' * (self.limit + 100)}))

    def test_an_exception_raises_the_limit(self):
        self.h.shared.OAM_NOTE_EXCEPTIONS['progetti/n.md'] = (self.limit * 2, 'prova')
        try:
            self.assertIsNone(self.check('memory_write', 'progetti/n.md', {'content': 'x' * (self.limit + 1)}))
        finally:
            self.h.shared.OAM_NOTE_EXCEPTIONS.pop('progetti/n.md')

    def test_the_hook_blocks_the_call(self):
        event = {'tool_name': 'mcp__One_AI_Memory__memory_write', 'cwd': '/tmp',
                 'tool_input': {'path': 'progetti/prova-limite-inesistente.md',
                                'content': 'Testo pulito. ' * 2000, 'reason': 'prova'}}
        r = subprocess.run([sys.executable, str(SCRIPT), 'text'], input=json.dumps(event),
                           text=True, capture_output=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn('oltre il limite', r.stderr)


class HomeInstructionsTests(unittest.TestCase):
    """At the start of a session on the Mac the home instructions of Codex, Antigravity and Claude
    Code are rewritten from the generated copies in tools/home/ (Rinfresco-01): only where the
    agent's home folder exists, only when the text differs, with the previous text in a .bak file;
    ~/.claude/CLAUDE.md only on the Mac, because ~/.claude exists in the cloud too."""

    def setUp(self):
        self.h = load_hooks()
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.home = Path(self.dir.name) / 'home'
        self.home.mkdir()
        self.copie = Path(self.dir.name) / 'copie'
        self.copie.mkdir()
        (self.copie / 'Codex-Antigravity.md').write_text('nuovo\n', encoding='utf-8')
        (self.copie / 'Claude.md').write_text('claude\n', encoding='utf-8')

    def test_writes_only_existing_folders_and_keeps_a_backup(self):
        (self.home / '.codex').mkdir()
        (self.home / '.codex' / 'AGENTS.md').write_text('vecchio\n', encoding='utf-8')
        righe = self.h.istruzioni_di_casa(self.home, self.copie, mac=True)
        self.assertEqual((self.home / '.codex' / 'AGENTS.md').read_text(encoding='utf-8'), 'nuovo\n')
        self.assertEqual((self.home / '.codex' / 'AGENTS.md.bak').read_text(encoding='utf-8'), 'vecchio\n')
        self.assertFalse((self.home / '.gemini').exists())
        self.assertFalse((self.home / '.claude').exists())
        self.assertEqual(len(righe), 1)

    def test_same_text_changes_nothing(self):
        (self.home / '.gemini').mkdir()
        (self.home / '.gemini' / 'AGENTS.md').write_text('nuovo\n', encoding='utf-8')
        self.assertEqual(self.h.istruzioni_di_casa(self.home, self.copie, mac=True), [])
        self.assertFalse((self.home / '.gemini' / 'AGENTS.md.bak').exists())

    def test_new_file_without_backup(self):
        (self.home / '.gemini').mkdir()
        self.h.istruzioni_di_casa(self.home, self.copie, mac=True)
        self.assertEqual((self.home / '.gemini' / 'AGENTS.md').read_text(encoding='utf-8'), 'nuovo\n')
        self.assertFalse((self.home / '.gemini' / 'AGENTS.md.bak').exists())

    def test_claude_only_on_the_mac(self):
        (self.home / '.claude').mkdir()
        (self.home / '.claude' / 'CLAUDE.md').write_text('mio\n', encoding='utf-8')
        self.assertEqual(self.h.istruzioni_di_casa(self.home, self.copie, mac=False), [])
        self.assertEqual((self.home / '.claude' / 'CLAUDE.md').read_text(encoding='utf-8'), 'mio\n')
        self.h.istruzioni_di_casa(self.home, self.copie, mac=True)
        self.assertEqual((self.home / '.claude' / 'CLAUDE.md').read_text(encoding='utf-8'), 'claude\n')
        self.assertEqual((self.home / '.claude' / 'CLAUDE.md.bak').read_text(encoding='utf-8'), 'mio\n')

    def test_missing_copy_does_nothing(self):
        (self.home / '.codex').mkdir()
        self.assertEqual(self.h.istruzioni_di_casa(self.home, Path(self.dir.name) / 'manca', mac=True), [])
        self.assertFalse((self.home / '.codex' / 'AGENTS.md').exists())


if __name__ == '__main__':
    unittest.main()
