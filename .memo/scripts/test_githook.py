#!/usr/bin/env python3
"""Regression checks for the Freno warning of githook.py: a commit that touches only text names
the workflows it would start, and a workflow whose filter lists the code folders stays quiet.

The cases are the real ones of 2026-11-01: Aomidori's tests filtered by `paths-ignore` ran on
every pull request of `.scratch/` alone, and the same filter written by inclusion does not.

Author: Rocco Casadei, a.k.a. Roccobot
"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('githook', Path(__file__).with_name('githook.py'))
githook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(githook)

IGNORE = """name: tests
on:
  push:
    branches: [main]
    paths-ignore:
      - 'Rules.md'
      - 'docs/**'
  pull_request:
    paths-ignore:
      - 'Rules.md'
      - 'docs/**'
jobs: {}
"""

INCLUDE = """name: tests
on:
  push:
    branches: [main]
    # only the code the tests read
    paths:
      - 'Sources/**'
      - 'Package.swift'
  pull_request:
    paths: ['Sources/**', 'Package.swift']
jobs: {}
"""

RULES = """name: rules-check
on:
  push:
    branches: [main]
  pull_request:
jobs: {}
"""


def repo_with(**workflows):
    root = Path(tempfile.mkdtemp())
    wf = root / '.github' / 'workflows'
    wf.mkdir(parents=True)
    for name, text in workflows.items():
        (wf / (name.replace('_', '-') + '.yml')).write_text(text, encoding='utf-8')
    return root


class FrenoTests(unittest.TestCase):
    def test_scratch_wakes_the_ignore_filter(self):
        root = repo_with(tests=IGNORE, rules_check=RULES)
        self.assertEqual(githook.actions_warning(['.scratch/aomidroid/map.md'], root), ['tests.yml'])

    def test_inclusion_filter_stays_quiet(self):
        root = repo_with(tests=INCLUDE, rules_check=RULES)
        self.assertEqual(githook.actions_warning(['.scratch/aomidroid/map.md', 'README.md'], root), [])

    def test_ignored_docs_stay_quiet(self):
        root = repo_with(tests=IGNORE)
        self.assertEqual(githook.actions_warning(['docs/adr/0001.md', 'Rules.md'], root), [])

    def test_code_is_not_text_only(self):
        root = repo_with(tests=IGNORE)
        self.assertEqual(githook.actions_warning(['Sources/A.swift', 'notes.md'], root), [])

    def test_inline_list_is_read(self):
        filters = githook.workflow_filters(INCLUDE)
        self.assertEqual(filters['pull_request'], ('paths', ['Sources/**', 'Package.swift']))
        self.assertEqual(filters['push'], ('paths', ['Sources/**', 'Package.swift']))

    def test_tag_push_is_not_a_commit(self):
        release = "name: release\non:\n  push:\n    tags:\n      - 'v*'\n  workflow_dispatch:\njobs: {}\n"
        root = repo_with(release=release)
        self.assertEqual(githook.actions_warning(['README.md'], root), [])

    def test_glob(self):
        self.assertTrue(githook._glob('docs/**').match('docs/adr/x.md'))
        self.assertTrue(githook._glob('docs/**/*.md').match('docs/x.md'))
        self.assertFalse(githook._glob('*.md').match('docs/x.md'))


class ScheduledRunTests(unittest.TestCase):
    """Vaglio, Macchine-14: a scheduled run has no `before`, and must check the commits since
    the run before, the ones the push filter let through without a run (the brief of `tools`).
    The scheduled callers run once a week, so the window is a week plus one day."""

    def commit(self, root, name, hours_ago):
        import os
        import subprocess
        import time
        stamp = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime(time.time() - hours_ago * 3600))
        env = dict(os.environ, GIT_AUTHOR_DATE=stamp + 'Z', GIT_COMMITTER_DATE=stamp + 'Z')
        (root / name).write_text(name + '\n', encoding='utf-8')
        for args in (['add', name], ['commit', '-q', '-m', f'{name}\n\nAgent: Claude Code']):
            subprocess.run(['git', '-C', str(root), *args], check=True, env=env,
                           capture_output=True)

    def test_scheduled_run_checks_the_last_week(self):
        import contextlib
        import io
        import os
        import subprocess
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        for args in (['config', 'user.email', 'a@b.c'], ['config', 'user.name', 'prova']):
            subprocess.run(['git', '-C', str(root), *args], check=True)
        # Ten days ago: before the run of the week before. Five days ago: after it, and missed
        # by a window of one day.
        self.commit(root, 'old.txt', 240)
        self.commit(root, 'one.txt', 120)
        self.commit(root, 'two.txt', 2)
        here = os.getcwd()
        out = io.StringIO()
        try:
            os.chdir(root)
            os.environ['GITHUB_EVENT_NAME'] = 'schedule'
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                githook.main(['ci', '', 'HEAD'])
        finally:
            os.environ.pop('GITHUB_EVENT_NAME', None)
            os.chdir(here)
        self.assertIn(': 2 commit,', out.getvalue())

    def test_pull_request_diff_starts_at_the_merge_base(self):
        """Vaglio, Macchine-16: a line main removed after the branch was cut is not an addition
        of the branch, so a defect already fixed on main cannot turn the pull request red."""
        import contextlib
        import io
        import os
        import subprocess
        root = Path(tempfile.mkdtemp())
        run = lambda *a: subprocess.run(['git', '-C', str(root), *a], check=True,
                                        capture_output=True, text=True).stdout.strip()
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(root)], check=True)
        run('config', 'user.email', 'a@b.c')
        run('config', 'user.name', 'prova')
        (root / 'a.md').write_text('riga ' + chr(0x2014) + ' vecchia\n', encoding='utf-8')
        run('add', 'a.md')
        run('commit', '-q', '-m', 'base\n\nAgent: Claude Code')
        run('checkout', '-q', '-b', 'ramo')
        (root / 'b.md').write_text('pulito\n', encoding='utf-8')
        run('add', 'b.md')
        run('commit', '-q', '-m', 'ramo\n\nAgent: Claude Code')
        run('checkout', '-q', 'main')
        (root / 'a.md').write_text('riga: corretta\n', encoding='utf-8')
        run('commit', '-q', '-am', 'corretto su main\n\nAgent: Claude Code')
        base, head = run('rev-parse', 'main'), run('rev-parse', 'ramo')
        here = os.getcwd()
        try:
            os.chdir(root)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = githook.main(['ci', base, head])
        finally:
            os.chdir(here)
        self.assertEqual(code, 0)


BRIEF_DIFF = """diff --git a/.memo/LATEST.md b/.memo/LATEST.md
--- a/.memo/LATEST.md
+++ b/.memo/LATEST.md
@@ -1,4 +1,4 @@
 # Handoff - 2026-11-13
{stamp}
 ## In sospeso
-- voce vecchia
+- voce nuova
"""
OLD_STAMP = ' > **Last turn**: 2026-11-08T12:35Z, Claude Code; tools 1111111'
NEW_STAMP = ('-> **Last turn**: 2026-11-08T12:35Z, Claude Code; tools 1111111\n'
             '+> **Last turn**: 2026-11-13T13:00Z, Claude Code; tools 2222222')
OTHER_DIFF = """diff --git a/Rules.md b/Rules.md
--- a/Rules.md
+++ b/Rules.md
@@ -1 +1 @@
-vecchia
+nuova
"""


class StampTests(unittest.TestCase):
    """Vaglio, Regole-34: the brief changed in more than ten commits with its Last turn stamp
    still at 2026-11-08, and nothing said so."""

    def test_brief_without_new_stamp_warns(self):
        self.assertTrue(githook.stale_stamp(BRIEF_DIFF.format(stamp=OLD_STAMP)))

    def test_brief_with_new_stamp_is_quiet(self):
        self.assertFalse(githook.stale_stamp(BRIEF_DIFF.format(stamp=NEW_STAMP)))

    def test_other_files_are_quiet(self):
        self.assertFalse(githook.stale_stamp(OTHER_DIFF))

    def test_brief_after_another_file(self):
        diff = OTHER_DIFF + BRIEF_DIFF.format(stamp=OLD_STAMP)
        self.assertTrue(githook.stale_stamp(diff))


class NonUtf8Diff(unittest.TestCase):
    """A staged file in Latin-1 (the case of Little CMS in AIV, 2026-11-18): reading the diff
    stopped the hook with a UnicodeDecodeError, and with it every commit of that repo."""

    def test_latin1_file_is_read(self):
        import subprocess
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        (root / 'cmscgats.c').write_bytes('/* Copyright Martí Maria */\n'.encode('latin-1'))
        subprocess.run(['git', '-C', str(root), 'add', 'cmscgats.c'], check=True)
        diff = githook.git('-C', str(root), 'diff', '--cached', '-M')
        self.assertIn('Copyright Mart', diff)


FEEDBACK = """name: Feedback cloud
on:
  workflow_dispatch:
  push:
    branches: [main]
    paths: ['cloud/feedback/**', 'publish/**']
jobs:
  check:
    runs-on: ubuntu-latest
"""

LISTED = """name: tests
on:
  push:
    branches:
      - main
      - 'release/*'
jobs:
  build:
    runs-on: macos-latest
"""

LOCAL = """name: build
on:
  push:
jobs:
  build:
    runs-on: [self-hosted, macOS]
"""

MANUAL = """name: Feedback cloud
on:
  workflow_dispatch:
jobs:
  check:
    runs-on: ubuntu-latest
"""


class ArgineTests(unittest.TestCase):
    """The pre-push check (Argine-01): the paid workflows a push starts, with their filters."""

    def test_code_push_wakes_the_filtered_workflow(self):
        root = repo_with(feedback_cloud=FEEDBACK, rules_check=RULES)
        self.assertEqual(githook.push_woken({'publish/feedback-ui.js'}, 'main', root), ['feedback-cloud.yml'])

    def test_other_paths_and_branches_stay_quiet(self):
        root = repo_with(feedback_cloud=FEEDBACK)
        self.assertEqual(githook.push_woken({'Sources/A.swift'}, 'main', root), [])
        self.assertEqual(githook.push_woken({'publish/feedback-ui.js'}, 'claude/x', root), [])

    def test_branch_list_and_glob(self):
        self.assertEqual(githook.push_branches(LISTED), ['main', 'release/*'])
        root = repo_with(tests=LISTED)
        self.assertEqual(githook.push_woken({'a.swift'}, 'release/3.3', root), ['tests.yml'])
        self.assertEqual(githook.push_woken({'a.swift'}, 'feature/x', root), [])

    def test_no_branch_filter_runs_everywhere(self):
        self.assertIsNone(githook.push_branches(INCLUDE.replace('    branches: [main]\n', '')))

    def test_self_hosted_and_manual_cost_nothing(self):
        root = repo_with(build=LOCAL, feedback_cloud=MANUAL)
        self.assertEqual(githook.push_woken({'publish/feedback.html', 'x.swift'}, 'main', root), [])

    def test_private_push_stops_without_the_estimate(self):
        code, message = githook.argine_verdict({'tests.yml': 'main'}, True, False, {'tests.yml': 6.5})
        self.assertEqual(code, 1)
        self.assertIn('circa 6,5 minuti', message)
        self.assertIn('ACTIONS_OK=1', message)

    def test_declared_estimate_and_public_repo_pass(self):
        self.assertEqual(githook.argine_verdict({'tests.yml': 'main'}, True, True, {})[0], 0)
        self.assertEqual(githook.argine_verdict({'tests.yml': 'main'}, False, False, {})[0], 0)
        self.assertEqual(githook.argine_verdict({}, True, False, {}), (0, ''))

    def test_unknown_privacy_stops(self):
        self.assertEqual(githook.argine_verdict({'tests.yml': 'main'}, None, False, {})[0], 1)

    def test_job_minutes_round_each_job_up(self):
        jobs = [{'startedAt': '2026-12-15T10:00:00Z', 'completedAt': '2026-12-15T10:04:10Z'},
                {'startedAt': '2026-12-15T10:05:00Z', 'completedAt': '2026-12-15T10:05:20Z'},
                {'startedAt': '0001-01-01T00:00:00Z', 'completedAt': '0001-01-01T00:00:00Z'}]
        self.assertEqual(githook.job_minutes(jobs), 6)

    def test_repo_slug(self):
        self.assertEqual(githook.repo_slug('https://github.com/Roccobot/Aomidori.git'), 'Roccobot/Aomidori')
        self.assertEqual(githook.repo_slug('git@github.com:Roccobot/roccobot.github.io.git'), 'Roccobot/roccobot.github.io')
        self.assertIsNone(githook.repo_slug('/tmp/elsewhere'))


class OamCommitTests(unittest.TestCase):
    """The pre-commit of a clone of ai-memory runs refcheck --oam on the staged notes
    (Revisione-23): a broken link blocks there, and the same note passes in any other repo."""

    def run_hook(self, origin, note):
        import subprocess
        import sys
        root = Path(tempfile.mkdtemp())
        subprocess.run(['git', 'init', '-q', str(root)], check=True)
        subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin', origin], check=True)
        (root / 'context.md').write_text('# Contesto\n', encoding='utf-8')
        (root / 'progetti').mkdir()
        (root / 'progetti' / 'aiv.md').write_text(note, encoding='utf-8')
        subprocess.run(['git', '-C', str(root), 'add', '-A'], check=True)
        return subprocess.run([sys.executable, str(Path(__file__).with_name('githook.py')),
                               'pre-commit'], cwd=root, text=True, capture_output=True, timeout=60)

    def test_a_broken_link_blocks_the_commit_in_ai_memory(self):
        for origin in ('https://github.com/Roccobot/ai-memory.git', 'git@github.com:Roccobot/ai-memory'):
            with self.subTest(origin=origin):
                result = self.run_hook(origin, '- Vedi [manca](progetti/manca.md).\n')
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn('rimando OAM non raggiungibile', result.stderr)

    def test_a_sound_note_passes_in_ai_memory(self):
        result = self.run_hook('https://github.com/Roccobot/ai-memory',
                               '- Vedi [contesto](context.md).\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('refcheck OAM:', result.stdout)

    def test_other_repos_skip_the_memory_check(self):
        result = self.run_hook('https://github.com/Roccobot/tools',
                               '- Vedi [manca](progetti/manca.md).\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('refcheck OAM', result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main()
