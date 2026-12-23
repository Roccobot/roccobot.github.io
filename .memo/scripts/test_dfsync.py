#!/usr/bin/env python3
"""Tests of dfsync.py, on a fake hub and fake product clones in a temporary folder.

Run: python3 .memo/scripts/test_dfsync.py
"""
import contextlib
import io
import shutil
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
        self.base = base
        for repo, folder in self.REPOS.items():
            self.make_repo(repo, folder)

    REPOS = {'Aomidori': 'scripts', 'AIV': 'tools', 'Difform': 'scripts'}

    def make_repo(self, repo, folder, profiles=True):
        root = self.base / repo
        (root / folder).mkdir(parents=True)
        (root / 'publish').mkdir()
        (root / 'cloud' / 'feedback').mkdir(parents=True)
        (root / 'cloud' / 'feedback' / 'feedback-name.mjs').write_text("export const PRODUCT = 'X';\n")
        if profiles:
            (root / folder / 'feedback_profiles.py').write_text('PROFILES = {}\n')
        (root / folder / 'feedback-build.py').write_text('build 1\n')
        (root / 'publish' / 'feedback.css').write_text('css 1\n')
        return root

    def tearDown(self):
        self.tmp.cleanup()

    def quiet(self, fn, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fn(*args, source=self.source) if fn in (dfsync.staged, dfsync.tree) \
                else fn(*args, hub=self.hub, source=self.source)

    def test_readme_is_not_shared(self):
        self.assertEqual(dfsync.shared_files(self.source),
                         ['publish/feedback.css', 'scripts/feedback-build.py'])

    def test_workflows_are_shared_and_keep_their_path(self):
        workflows = self.source / '.github' / 'workflows'
        workflows.mkdir(parents=True)
        (workflows / 'feedback-cloud.yml').write_text('name: Feedback cloud\n')
        self.assertIn('.github/workflows/feedback-cloud.yml', dfsync.shared_files(self.source))
        self.assertEqual(self.quiet(dfsync.check, ['AIV']), 1)
        self.quiet(dfsync.push, ['AIV'])
        self.assertEqual((self.base / 'AIV' / '.github' / 'workflows' / 'feedback-cloud.yml').read_text(),
                         'name: Feedback cloud\n')
        self.assertEqual(self.quiet(dfsync.check, ['AIV']), 0)

    def test_git_hooks_are_shared_executable_and_checked_at_commit(self):
        hook = self.source / '.githooks' / 'pre-commit'
        hook.parent.mkdir()
        hook.write_text('#!/bin/sh\n')
        hook.chmod(0o755)
        root = self.base / 'AIV'
        self.assertEqual(self.quiet(dfsync.check, ['AIV']), 1)
        self.quiet(dfsync.push, ['AIV'])
        copy = root / '.githooks' / 'pre-commit'
        self.assertTrue(dfsync.executable(copy))
        self.assertEqual(self.quiet(dfsync.check, ['AIV']), 0)
        run = lambda *a: subprocess.run(['git', '-C', str(root), *a], capture_output=True, check=True)
        run('init', '-q')
        run('add', '.')
        self.assertEqual(self.quiet(dfsync.staged, root), 0)
        copy.write_text('#!/bin/sh\nexit 0\n')
        run('add', '.githooks/pre-commit')
        self.assertEqual(self.quiet(dfsync.staged, root), 1)

    def test_real_hooks_tell_the_truth_without_the_hub(self):
        root = self.base / 'Solo'
        root.mkdir()
        subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
        for name in ('pre-commit', 'commit-msg'):
            hook = Path(__file__).resolve().parents[1] / 'df' / '.githooks' / name
            self.assertTrue(dfsync.executable(hook))
            alone = Path(shutil.copy(hook, self.base / name))
            done = subprocess.run([str(alone)], cwd=root, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0)
            self.assertIn('in quelli privati sulle pull request, a mano e ogni lunedì', done.stderr)

    def test_scripts_folder_of_aiv(self):
        self.assertEqual(dfsync.scripts_folder(self.base / 'AIV'), 'tools')
        self.assertEqual(dfsync.in_repo('scripts/feedback-build.py', 'tools'), 'tools/feedback-build.py')
        self.assertEqual(dfsync.in_repo('publish/feedback.css', 'tools'), 'publish/feedback.css')

    def test_repos_are_found_not_listed(self):
        (self.base / 'Haul').mkdir()
        self.make_repo('Nuovo', 'tools')
        self.assertEqual(dfsync.discover(self.hub)[0],
                         {'AIV': 'tools', 'Aomidori': 'scripts', 'Difform': 'scripts', 'Nuovo': 'tools'})

    def test_new_repo_without_profiles_gets_scripts_and_the_copies(self):
        root = self.make_repo('Nuovo', 'scripts', profiles=False)
        (root / 'scripts' / 'feedback-build.py').unlink()
        self.assertEqual(self.quiet(dfsync.check, ['Nuovo']), 1)
        self.quiet(dfsync.push, ['Nuovo'])
        self.assertEqual((root / 'scripts' / 'feedback-build.py').read_text(), 'build 1\n')

    def test_second_clone_is_left_to_tree(self):
        for folder in ('Difform', 'Difform-release'):
            root = self.base / folder if folder == 'Difform' else self.make_repo(folder, 'scripts')
            subprocess.run(['git', '-C', str(root), 'init', '-q'], check=True)
            subprocess.run(['git', '-C', str(root), 'remote', 'add', 'origin',
                            'https://github.com/Roccobot/Difform.git'], check=True)
        repos, second = dfsync.discover(self.hub)
        self.assertIn('Difform', repos)
        self.assertEqual(second, {'Difform-release': 'Difform'})
        (self.base / 'Difform-release' / 'publish' / 'feedback.css').write_text('css 2\n')
        self.assertEqual(self.quiet(dfsync.tree, self.base / 'Difform-release'), 1)
        self.assertEqual(self.quiet(dfsync.tree, self.base / 'Difform'), 0)

    def test_aligned_copies_pass(self):
        self.assertEqual(self.quiet(dfsync.check, list(self.REPOS)), 0)

    def test_changed_copy_is_found_and_push_restores_it(self):
        (self.base / 'AIV' / 'tools' / 'feedback-build.py').write_text('build 2\n')
        self.assertEqual(dfsync.drift(self.base / 'AIV', self.source), ['scripts/feedback-build.py'])
        self.assertEqual(self.quiet(dfsync.check, list(self.REPOS)), 1)
        self.quiet(dfsync.push, list(self.REPOS))
        self.assertEqual((self.base / 'AIV' / 'tools' / 'feedback-build.py').read_text(), 'build 1\n')

    def test_executable_bit_is_compared_and_copied(self):
        script = self.source / 'scripts' / 'feedback-publish.sh'
        script.write_text('#!/bin/bash\n')
        script.chmod(0o755)
        self.quiet(dfsync.push, list(self.REPOS))
        copy = self.base / 'Difform' / 'scripts' / 'feedback-publish.sh'
        self.assertTrue(dfsync.executable(copy))
        copy.chmod(0o644)
        self.assertEqual(dfsync.drift(self.base / 'Difform', self.source), ['scripts/feedback-publish.sh'])
        self.quiet(dfsync.push, ['Difform'])
        self.assertTrue(dfsync.executable(copy))

    def test_pull_takes_a_change_made_in_one_repo(self):
        (self.base / 'Difform' / 'publish' / 'feedback.css').write_text('css 2\n')
        self.assertEqual(self.quiet(dfsync.pull, 'Difform'), 0)
        self.assertEqual((self.source / 'publish' / 'feedback.css').read_text(), 'css 2\n')
        self.quiet(dfsync.push, list(self.REPOS))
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
