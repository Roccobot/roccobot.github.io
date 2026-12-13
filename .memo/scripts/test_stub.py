#!/usr/bin/env python3
"""Tests for stub.py: the Rules.md pointer of a project, rebuilt from its notes in One AI Memory."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('stub.py')

INDEX = """# Prova: regole

Il riassunto.

## Composizione

1. [Parte](regole-di-progetto/prova/rules-01.md)
"""
PART = """# Prova: regole (1/1)

Il riassunto della parte.

## 🧭 Che cos'è

Testo.

```
## non è un titolo, è dentro un blocco di codice
```

### 🔢 Versione

Testo.
"""


class StubTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.mem = self.base / 'ai-memory'
        (self.mem / 'regole-di-progetto' / 'prova').mkdir(parents=True)
        self.repo = self.base / 'prova'
        self.repo.mkdir()
        (self.repo / 'Rules.md').write_text('# vecchio\n\n## Titolo vecchio\n', encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def commit(self, files):
        for name, text in files.items():
            (self.mem / 'regole-di-progetto' / 'prova' / name).write_text(text, encoding='utf-8')
        for cmd in (['init', '-q'], ['add', '-A', '.'],
                    ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'n']):
            subprocess.run(['git', '-C', str(self.mem), *cmd], check=True, capture_output=True)

    def run_stub(self, *args):
        env = dict(os.environ, AI_MEMORY=str(self.mem), OAM_REF='HEAD')
        return subprocess.run([sys.executable, str(SCRIPT), 'Rules.md', 'regole-di-progetto/prova',
                               'Prova', *args], cwd=self.repo, env=env, capture_output=True,
                              text=True)

    def test_titles_come_from_the_parts_and_point_to_their_note(self):
        self.commit({'rules.md': INDEX, 'rules-01.md': PART})
        r = self.run_stub('--from-notes')
        self.assertEqual(r.returncode, 0, r.stderr)
        text = (self.repo / 'Rules.md').read_text(encoding='utf-8')
        self.assertIn("## 🧭 Che cos'è", text)
        self.assertIn('### 🔢 Versione', text)
        self.assertNotIn('Titolo vecchio', text)
        self.assertNotIn('non è un titolo', text)
        self.assertNotIn('## Composizione', text)
        self.assertIn('In OAM: [`regole-di-progetto/prova/rules-01.md`]', text)
        self.assertIn('Indice in OAM: [`regole-di-progetto/prova/rules.md`]', text)

    def test_a_note_that_holds_rules_with_its_index_is_listed_too(self):
        self.commit({'rules.md': '# Prova: regole\n\nRiassunto.\n\n## 🧭 Comune\n\nTesto.\n',
                     'rules-macos.md': '# Prova per macOS: regole\n\nRiassunto.\n\n## 🍎 Mac\n'})
        r = self.run_stub('--from-notes', '--content-index', '--regex', r'^rules(-[a-z0-9]+)?\.md$')
        self.assertEqual(r.returncode, 0, r.stderr)
        text = (self.repo / 'Rules.md').read_text(encoding='utf-8')
        self.assertIn('## 🧭 Comune', text)
        self.assertIn('## 🍎 Mac', text)
        self.assertIn('In OAM: [`regole-di-progetto/prova/rules-macos.md`]', text)

    def test_an_old_title_kept_on_purpose_is_listed_and_reported(self):
        self.commit({'rules.md': INDEX, 'rules-01.md': PART})
        keep = self.base / 'keep.txt'
        keep.write_text('## Titolo vecchio\n', encoding='utf-8')
        r = self.run_stub('--from-notes', '--keep', str(keep))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('Titolo vecchio', r.stdout)
        self.assertIn('## Titolo vecchio', (self.repo / 'Rules.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
