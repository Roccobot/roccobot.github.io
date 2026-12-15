#!/usr/bin/env python3
"""Tests of dfsync.py, on a fake hub and three fake product clones in a temporary folder.

Run: python3 .memo/scripts/test_dfsync.py
"""
import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path

import dfsync


class DfsyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.hub = base / 'roccobot.github.io'
        self.source = self.hub / '.memo' / 'df'
        (self.source / 'scripts').mkdir(parents=True)
        (self.source / 'publish').mkdir()
        (self.source / 'scripts' / 'feedback-build.py').write_text('build 1\n')
        (self.source / 'publish' / 'feedback.css').write_text('css 1\n')
        (self.source / 'README.md').write_text('not shared\n')
        for repo, folder in dfsync.REPOS.items():
            (base / repo / folder).mkdir(parents=True)
            (base / repo / 'publish').mkdir()
            (base / repo / folder / 'feedback-build.py').write_text('build 1\n')
            (base / repo / 'publish' / 'feedback.css').write_text('css 1\n')
        self.base = base

    def tearDown(self):
        self.tmp.cleanup()

    def quiet(self, fn, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fn(*args, hub=self.hub, source=self.source) if fn is not dfsync.staged \
                else fn(*args, source=self.source)

    def test_readme_is_not_shared(self):
        self.assertEqual(dfsync.shared_files(self.source),
                         ['publish/feedback.css', 'scripts/feedback-build.py'])

    def test_scripts_folder_of_aiv(self):
        self.assertEqual(dfsync.in_repo('scripts/feedback-build.py', 'AIV'), 'tools/feedback-build.py')
        self.assertEqual(dfsync.in_repo('publish/feedback.css', 'AIV'), 'publish/feedback.css')

    def test_aligned_copies_pass(self):
        self.assertEqual(self.quiet(dfsync.check, list(dfsync.REPOS)), 0)

    def test_changed_copy_is_found_and_push_restores_it(self):
        (self.base / 'AIV' / 'tools' / 'feedback-build.py').write_text('build 2\n')
        self.assertEqual(dfsync.drift('AIV', self.hub, self.source), ['scripts/feedback-build.py'])
        self.assertEqual(self.quiet(dfsync.check, list(dfsync.REPOS)), 1)
        self.quiet(dfsync.push, list(dfsync.REPOS))
        self.assertEqual((self.base / 'AIV' / 'tools' / 'feedback-build.py').read_text(), 'build 1\n')

    def test_pull_takes_a_change_made_in_one_repo(self):
        (self.base / 'Difform' / 'publish' / 'feedback.css').write_text('css 2\n')
        self.assertEqual(self.quiet(dfsync.pull, 'Difform'), 0)
        self.assertEqual((self.source / 'publish' / 'feedback.css').read_text(), 'css 2\n')
        self.quiet(dfsync.push, list(dfsync.REPOS))
        self.assertEqual((self.base / 'Aomidori' / 'publish' / 'feedback.css').read_text(), 'css 2\n')

    def test_pull_stops_on_two_different_changes(self):
        (self.base / 'Difform' / 'publish' / 'feedback.css').write_text('css 2\n')
        (self.base / 'AIV' / 'publish' / 'feedback.css').write_text('css 3\n')
        self.assertEqual(self.quiet(dfsync.pull, 'Difform'), 1)
        self.assertEqual((self.source / 'publish' / 'feedback.css').read_text(), 'css 1\n')

    def test_staged_copy_must_equal_the_source(self):
        root = self.base / 'Aomidori'
        run = lambda *a: subprocess.run(['git', '-C', str(root), *a], capture_output=True, check=True)
        run('init', '-q')
        run('add', '.')
        self.assertEqual(self.quiet(dfsync.staged, root), 0)
        (root / 'publish' / 'feedback.css').write_text('css 2\n')
        run('add', 'publish/feedback.css')
        self.assertEqual(self.quiet(dfsync.staged, root), 1)

    def test_other_repos_are_not_checked_at_commit(self):
        other = self.base / 'Haul'
        other.mkdir()
        self.assertEqual(self.quiet(dfsync.staged, other), 0)


if __name__ == '__main__':
    unittest.main()
