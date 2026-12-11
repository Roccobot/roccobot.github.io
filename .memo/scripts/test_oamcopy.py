#!/usr/bin/env python3
"""Tests for oamcopy.py: the rule files rebuilt from their notes in One AI Memory."""
import subprocess
import tempfile
import unittest
from pathlib import Path

import oamcopy

PART1 = """# Regole di prova (1/2)

🧭 Prima sezione

[Indice](regole-condivise/prova.md) · Fonte: [`Roccobot/tools/rules/Prova.md`](https://github.com/x).

# Prova.md: regole di prova

> **Versione**: 1.00

## 🧭 Prima sezione

Vedi [la seconda](regole-condivise/prova-02.md) e [GitHub](https://github.com/Roccobot/tools).
"""
PART2 = """# Regole di prova (2/2)

Continuazione del documento originale.

[Indice](regole-condivise/prova.md) · Fonte: [`Roccobot/tools/rules/Prova.md`](https://github.com/x).


## 🌿 Seconda sezione

Testo.
"""


class OamCopyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        mem = base / 'ai-memory' / 'regole-condivise'
        mem.mkdir(parents=True)
        (mem / 'prova-01.md').write_text(PART1, encoding='utf-8')
        (mem / 'prova-02.md').write_text(PART2, encoding='utf-8')
        (mem / 'prova.md').write_text('# Indice\n', encoding='utf-8')
        for cmd in (['init', '-q'], ['add', '.'],
                    ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'n']):
            subprocess.run(['git', '-C', str(base / 'ai-memory'), *cmd], check=True)
        (base / 'tools' / 'rules').mkdir(parents=True)
        self.target = base / 'tools' / 'rules' / 'Prova.md'
        self.saved = (oamcopy.AI_MEMORY, oamcopy.BASE, oamcopy.COPIES)
        oamcopy.AI_MEMORY, oamcopy.BASE = base / 'ai-memory', base
        oamcopy.COPIES = [(self.target, 'regole-condivise', r'^prova-\d+\.md$')]

    def tearDown(self):
        oamcopy.AI_MEMORY, oamcopy.BASE, oamcopy.COPIES = self.saved
        self.tmp.cleanup()

    def test_parts_lose_their_oam_lines_and_join_in_order(self):
        text = oamcopy.build('regole-condivise', r'^prova-\d+\.md$')
        self.assertNotIn('Regole di prova (1/2)', text)
        self.assertNotIn('Continuazione del documento originale', text)
        self.assertNotIn('Fonte:', text)
        self.assertLess(text.index('# Prova.md'), text.index('## 🌿 Seconda sezione'))
        self.assertTrue(text.startswith('<!-- Copia generata da One AI Memory'))

    def test_links_between_notes_become_absolute(self):
        text = oamcopy.build('regole-condivise', r'^prova-\d+\.md$')
        self.assertIn(f'](https://one-ai-memory.roccobot-b90.workers.dev/memory/regole-condivise/prova-02.md)', text)
        self.assertIn('](https://github.com/Roccobot/tools)', text)

    def test_check_finds_a_hand_edit_and_the_rewrite_removes_it(self):
        self.assertEqual(oamcopy.main([]), 0)
        self.assertEqual(oamcopy.main(['--check']), 0)
        self.target.write_text(self.target.read_text(encoding='utf-8') + 'a mano\n', encoding='utf-8')
        self.assertEqual(oamcopy.main(['--check']), 1)
        self.assertEqual(oamcopy.main([]), 0)
        self.assertEqual(oamcopy.main(['--check']), 0)


if __name__ == '__main__':
    unittest.main()
