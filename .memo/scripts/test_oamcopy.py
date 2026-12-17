#!/usr/bin/env python3
"""Tests for oamcopy.py: the rule files rebuilt from their notes in One AI Memory."""
import json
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
        self.saved = (oamcopy.AI_MEMORY, oamcopy.BASE, oamcopy.COPIES, oamcopy.HOME_DIR,
                      oamcopy.PASTE_COPY)
        self.base = base
        oamcopy.HOME_DIR = None
        oamcopy.PASTE_COPY = None
        oamcopy.AI_MEMORY, oamcopy.BASE = base / 'ai-memory', base
        oamcopy.COPIES = [(self.target, 'regole-condivise', 'prova.md', r'^prova-\d+\.md$')]

    def tearDown(self):
        (oamcopy.AI_MEMORY, oamcopy.BASE, oamcopy.COPIES, oamcopy.HOME_DIR,
         oamcopy.PASTE_COPY) = self.saved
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

    def test_home_texts_are_the_blocks_to_paste(self):
        mem = self.base / 'ai-memory'
        (mem / 'avvio-dei-progetti').mkdir()
        (mem / 'regole-condivise' / 'preferenze-personali.md').write_text(
            '# Preferenze\n\nRiassunto.\n\n```markdown\n# Intro\n\nTesto.\n```\n', encoding='utf-8')
        (mem / 'avvio-dei-progetti' / 'piattaforme.md').write_text(
            '# Guida\n\nRiassunto.\n\n```markdown\n# Altro\n```\n\n```markdown\n'
            '# Avvio Roccobot (One AI Memory)\n\n1. Uno.\n```\n\n```markdown\n'
            '## Regole Roccobot in One AI Memory\n\nClaude.\n```\n', encoding='utf-8')
        (mem / 'avvio-dei-progetti' / 'piattaforme-web.md').write_text(
            '# Web\n\nRiassunto.\n\n## ChatGPT\n\n```markdown\n**Regole**\n- chat\n```\n\n'
            '## Grok Bot\n\n```markdown\n**Regole**\n- grok\n```\n', encoding='utf-8')
        for cmd in (['add', '.'], ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'm']):
            subprocess.run(['git', '-C', str(mem), *cmd], check=True)
        home = self.base / 'tools' / 'home'
        oamcopy.HOME_DIR = home
        self.assertEqual(oamcopy.main([]), 0)
        codex = (home / 'Codex-Antigravity.md').read_text(encoding='utf-8')
        self.assertTrue(codex.startswith('<!-- Scritto dal gancio di avvio'))
        self.assertIn('tools/home/Codex-Antigravity.md', codex.split('\n')[0])
        self.assertTrue(codex.endswith('# Intro\n\nTesto.\n\n# Avvio Roccobot (One AI Memory)\n\n1. Uno.\n'))
        self.assertNotIn('# Altro', codex)
        self.assertTrue((home / 'Claude.md').read_text(encoding='utf-8').endswith(
            '# Intro\n\nTesto.\n\n## Regole Roccobot in One AI Memory\n\nClaude.\n'))
        # The texts for the settings pages carry no notice: they are pasted as they are.
        self.assertEqual((home / 'Claude-ai.md').read_text(encoding='utf-8'), '# Intro\n\nTesto.\n')
        self.assertEqual((home / 'ChatGPT.md').read_text(encoding='utf-8'),
                         '# Intro\n\nTesto.\n\n**Regole**\n- chat\n')
        self.assertEqual((home / 'Grok-Bot.md').read_text(encoding='utf-8'),
                         '# Intro\n\nTesto.\n\n**Regole**\n- grok\n')
        self.assertEqual(oamcopy.main(['--check']), 0)

    def test_the_hub_gets_the_three_texts_to_paste(self):
        mem = self.base / 'ai-memory'
        (mem / 'avvio-dei-progetti').mkdir()
        (mem / 'regole-condivise' / 'onboarding.md').write_text(
            '# Onboarding\n\nRiassunto.\n\n```markdown\nNuovo repo: \'apici\' e righe.\n```\n', encoding='utf-8')
        for name, text in (('avvio-sessione.md', 'Avvio.'), ('ripresa-sessione.md', 'Ripresa.')):
            (mem / 'avvio-dei-progetti' / name).write_text(
                f'# T\n\nR.\n\n```\nNon questo.\n```\n\n## Il testo\n\n```\n{text}\n```\n\n## Perché\n',
                encoding='utf-8')
        for cmd in (['add', '.'], ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', 'p']):
            subprocess.run(['git', '-C', str(mem), *cmd], check=True)
        oamcopy.PASTE_COPY = self.base / 'roccobot.github.io' / 'hub' / 'testi-avvio.json'
        oamcopy.PASTE_COPY.parent.mkdir(parents=True)
        self.assertEqual(oamcopy.main([]), 0)
        texts = json.loads(oamcopy.PASTE_COPY.read_text(encoding='utf-8'))
        self.assertEqual((texts['repo'], texts['sessione'], texts['clear']),
                         ("Nuovo repo: 'apici' e righe.", 'Avvio.', 'Ripresa.'))
        self.assertEqual(oamcopy.main(['--check']), 0)
        # --testi rewrites the three texts alone, never the rule files.
        oamcopy.PASTE_COPY.unlink()
        self.target.unlink(missing_ok=True)
        self.assertEqual(oamcopy.main(['--testi']), 0)
        self.assertTrue(oamcopy.PASTE_COPY.exists())
        self.assertFalse(self.target.exists())
        # --senza-testi rewrites the rule files and leaves the three texts to the testi-avvio workflow.
        oamcopy.PASTE_COPY.unlink()
        self.assertEqual(oamcopy.main(['--senza-testi']), 0)
        self.assertTrue(self.target.exists())
        self.assertFalse(oamcopy.PASTE_COPY.exists())

    def test_check_finds_a_hand_edit_and_the_rewrite_removes_it(self):
        self.assertEqual(oamcopy.main([]), 0)
        self.assertEqual(oamcopy.main(['--check']), 0)
        self.target.write_text(self.target.read_text(encoding='utf-8') + 'a mano\n', encoding='utf-8')
        self.assertEqual(oamcopy.main(['--check']), 1)
        self.assertEqual(oamcopy.main([]), 0)
        self.assertEqual(oamcopy.main(['--check']), 0)


    def commit(self, files, remove=()):
        mem = Path(self.tmp.name) / 'ai-memory'
        for name in remove:
            (mem / 'regole-condivise' / name).unlink()
        for name, text in files.items():
            (mem / 'regole-condivise' / name).write_text(text, encoding='utf-8')
        for cmd in (['add', '-A', '.'],
                    ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty',
                     '-m', 'n']):
            subprocess.run(['git', '-C', str(mem), *cmd], check=True)

    def index(self, *items):
        rows = '\n'.join(f'{n}. [{p}](regole-condivise/{p})' for n, p in enumerate(items, 1))
        return f'# Indice\n\nLe note di prova.\n\n## Composizione\n\n{rows}\n\n## Altro\n\n- [x](regole-condivise/nota.md)\n'

    def test_composition_index_gives_the_order_and_wins_over_the_numbers(self):
        self.commit({'prova-stile.md': '# Stile\n\nRiassunto.\n\n## 💬 Stile\n\nUno.\n',
                     'prova-git.md': '# Git\n\nRiassunto.\n\n## 🌿 Git\n\nDue.\n',
                     'prova.md': self.index('prova-git.md', 'prova-stile.md')},
                    remove=('prova-01.md', 'prova-02.md'))
        text = oamcopy.build('regole-condivise', r'^prova-\d+\.md$', 'prova.md')
        self.assertLess(text.index('## 🌿 Git'), text.index('## 💬 Stile'))
        self.assertNotIn('Riassunto.', text)
        self.assertNotIn('Composizione', text)

    def test_a_note_alone_is_the_whole_copy(self):
        self.commit({'prova.md': '# Prova\n\nIl testo intero.\n\n## 🧭 Sezione\n\nTesto.\n'},
                    remove=('prova-01.md', 'prova-02.md'))
        text = oamcopy.build('regole-condivise', r'^prova-\d+\.md$', 'prova.md')
        self.assertIn('## 🧭 Sezione', text)
        self.assertNotIn('Il testo intero.', text)

    def test_a_wrong_composition_stops_with_a_clear_error_and_writes_nothing(self):
        good = '# T\n\nR.\n\n## A\n'
        cases = {
            'elenco vuoto': ({'prova.md': '# I\n\nR.\n\n## Composizione\n\nNiente.\n'}, ()),
            'non esiste': ({'prova.md': self.index('prova-manca.md')}, ('prova-01.md', 'prova-02.md')),
            'due volte': ({'prova-a.md': good, 'prova.md': self.index('prova-a.md', 'prova-a.md')},
                          ('prova-01.md', 'prova-02.md')),
            'non elencate': ({'prova-a.md': good, 'prova.md': self.index('prova-a.md')}, ()),
            'sé stesso': ({'prova.md': self.index('prova.md')}, ('prova-01.md', 'prova-02.md')),
            'non è una nota': ({'prova.md': '# I\n\nR.\n\n## Composizione\n\n1. [x](progetti/x.md)\n'},
                               ('prova-01.md', 'prova-02.md')),
            'riassunto': ({'prova-a.md': '# T\n\n## Subito un titolo\n', 'prova.md': self.index('prova-a.md')},
                          ('prova-01.md', 'prova-02.md')),
        }
        mem = Path(self.tmp.name) / 'ai-memory' / 'regole-condivise'
        for words, (files, remove) in cases.items():
            with self.subTest(words):
                for f in mem.iterdir():
                    f.unlink()
                self.commit({'prova-01.md': PART1, 'prova-02.md': PART2, 'prova.md': '# Indice\n'})
                self.commit(files, remove=remove)
                with self.assertRaisesRegex(oamcopy.CompositionError, words):
                    oamcopy.build('regole-condivise', r'^prova-\d+\.md$', 'prova.md')
                self.assertEqual(oamcopy.main([]), 2)
                self.assertFalse(self.target.exists())

    def test_the_real_copies_still_compose(self):
        """On the clone next to the hub, every copy composes (skipped without the clone)."""
        real = Path(__file__).resolve().parents[3] / 'ai-memory'
        if not (real / '.git').exists():
            self.skipTest('manca il clone di ai-memory')
        oamcopy.AI_MEMORY, oamcopy.COPIES = real, self.saved[2]
        for target, folder, index, pattern in self.saved[2]:
            with self.subTest(folder):
                self.assertTrue(oamcopy.build(folder, pattern, index).startswith('<!-- Copia'))


if __name__ == '__main__':
    unittest.main()
