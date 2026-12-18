#!/usr/bin/env python3
"""Regression checks for punctuation, the narrowly approved source quotations, and the input
of the --text and --diff modes.

Author: Rocco Casadei, a.k.a. Roccobot
"""
import importlib.util
import json
import os
import pty
import re
import subprocess
import sys
import shutil
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name('refcheck.py')
spec = importlib.util.spec_from_file_location('refcheck', SCRIPT)
refcheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refcheck)


class CaporaliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use isolated neighbouring repositories so these checks also run in CI where
        # the private tools repository cannot be cloned.
        cls.fixture = tempfile.TemporaryDirectory()
        base = Path(cls.fixture.name)
        scripts = base / 'hub/.memo/scripts'
        scripts.mkdir(parents=True)
        cls.command_script = scripts / 'refcheck.py'
        shutil.copyfile(SCRIPT, cls.command_script)
        shutil.copyfile(SCRIPT.with_name('shared.py'), scripts / 'shared.py')
        # The tests use their own registry of exceptions, so that they do not depend on which
        # quotes the real one holds at the moment (the two canons left One AI Memory on 2026-12-12
        # and their quotes left the real registry with them).
        quotes = [{'repository': 'tools', 'path': 'rules/Earthsea.md', 'source': 'prova', 'reason': 'prova',
                   'quote': q} for q in ('\u00abTutte le cose hanno un nome\u00bb',
                                         '\u00abUn Signore dei Draghi è uno con cui i draghi parlano\u00bb')]
        quotes.append({'repository': 'ai-memory', 'path': 'regole-condivise/nota-di-prova.md',
                       'source': 'prova', 'reason': 'prova',
                       'quote': '\u00abTutte le cose hanno un nome\u00bb'})
        (scripts / 'char-exceptions.json').write_text(
            json.dumps({'quotes': quotes, 'ui_texts': []}), encoding='utf-8')
        cls.original_exceptions = refcheck.EXCEPTIONS
        refcheck.EXCEPTIONS = scripts / 'char-exceptions.json'
        cls.original_site, cls.original_tools = refcheck.SITO, refcheck.TOOLS
        refcheck.SITO, refcheck.TOOLS = base / 'hub', base / 'tools'
        refcheck.TOOLS.mkdir()

    @classmethod
    def tearDownClass(cls):
        refcheck.SITO, refcheck.TOOLS = cls.original_site, cls.original_tools
        refcheck.EXCEPTIONS = cls.original_exceptions
        cls.fixture.cleanup()

    def test_prose_is_rejected(self):
        for text in ('Testo \u00abnon ammesso\u00bb.', '\u00abApertura', 'Chiusura\u00bb'):
            with self.subTest(text=text):
                self.assertTrue(refcheck.char_defects(text))

    def test_text_command_rejects_prose(self):
        result = subprocess.run([sys.executable, str(self.command_script), '--text'],
                                input='Testo \u00abnon ammesso\u00bb.', text=True,
                                capture_output=True)
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_literal_character_names_remain_valid(self):
        self.assertEqual(refcheck.char_defects('Caratteri vietati: `\u00ab` e `\u00bb`.'), [])

    def test_authorized_source_quote_is_narrow(self):
        quote = '\u00abTutte le cose hanno un nome\u00bb'
        path = refcheck.TOOLS / 'rules/Earthsea.md'
        self.assertEqual(refcheck.char_defects(quote, path), [])
        self.assertTrue(refcheck.char_defects(quote))
        self.assertTrue(refcheck.char_defects(quote, refcheck.TOOLS / 'Rules.md'))
        self.assertTrue(refcheck.char_defects('\u00abUna frase nuova\u00bb', path))

    # 2026-12-11: a note of One AI Memory gets its text through the hook, not from a file, so
    # `--text` takes the note's path with `--as=` and applies the exceptions of that note.
    def test_text_command_applies_the_exceptions_of_the_note_given_with_as(self):
        quote = 'Risposta: \u00abTutte le cose hanno un nome\u00bb disse Ogion.'
        note = Path(self.fixture.name) / 'ai-memory/regole-condivise/nota-di-prova.md'
        def run(*args):
            return subprocess.run([sys.executable, str(self.command_script), '--text', *args],
                                  input=quote, text=True, capture_output=True).returncode
        self.assertEqual(run(f'--as={note}'), 0)
        self.assertEqual(run(), 1)
        self.assertEqual(run(f'--as={note.with_name("altra-nota.md")}'), 1)

    def test_multiline_source_quote_survives_reflow(self):
        quote = '\u00abUn Signore dei Draghi è uno\n  con cui i draghi parlano\u00bb'
        self.assertEqual(refcheck.char_defects(quote, refcheck.TOOLS / 'rules/Earthsea.md'), [])

    def test_source_exception_does_not_hide_other_defects(self):
        quote = '\u00abTutte le cose hanno un nome\u00bb'
        defects = refcheck.char_defects(quote + ' Testo\u2014sbagliato.',
                                        refcheck.TOOLS / 'rules/Earthsea.md')
        self.assertEqual([d[2] for d in defects], ['\u2014'])

    def test_diff_rejects_new_prose(self):
        diff = 'diff --git a/Rules.md b/Rules.md\n--- a/Rules.md\n+++ b/Rules.md\n@@ -1 +1 @@\n-Testo\n+Testo \u00abnon ammesso\u00bb.\n'
        result = subprocess.run([sys.executable, str(self.command_script), '--diff'],
                                input=diff, text=True, capture_output=True,
                                cwd=refcheck.TOOLS)
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_diff_reads_a_latin1_file_on_disk(self):
        # A third-party source in Latin-1 (cmscgats.c of Little CMS in AIV, 2026-11-18): reading
        # it from disk stopped the --diff mode, and with it every commit of that repo.
        work = refcheck.TOOLS / 'latin1'
        work.mkdir(exist_ok=True)
        (work / 'cmscgats.c').write_bytes('/* Copyright Martí Maria */\n'.encode('latin-1'))
        diff = ('diff --git a/cmscgats.c b/cmscgats.c\nnew file mode 100644\n--- /dev/null\n'
                '+++ b/cmscgats.c\n@@ -0,0 +1 @@\n+/* Copyright Mart� Maria */\n')
        result = subprocess.run([sys.executable, str(self.command_script), '--diff'],
                                input=diff, text=True, capture_output=True, cwd=work)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_diff_allows_only_registered_quote(self):
        for quote, expected in (('\u00abTutte le cose hanno un nome\u00bb', 0),
                                ('\u00abUna frase nuova\u00bb', 1)):
            diff = 'diff --git a/rules/Earthsea.md b/rules/Earthsea.md\n--- a/rules/Earthsea.md\n+++ b/rules/Earthsea.md\n@@ -1 +1 @@\n-Testo\n+' + quote + '\n'
            result = subprocess.run([sys.executable, str(self.command_script), '--diff'],
                                    input=diff, text=True, capture_output=True,
                                    cwd=refcheck.TOOLS)
            self.assertEqual(result.returncode, expected, result.stdout)


    def test_diff_checks_unchanged_delimiters_when_quote_body_changes(self):
        approved = '\u00abUn Signore dei Draghi è uno\ncon cui i draghi parlano\u00bb'
        path = refcheck.TOOLS / 'rules/Earthsea.md'
        self.assertEqual(refcheck.diff_quote_defects(approved, path, {2}), [])
        changed = approved.replace('i draghi', 'i maghi')
        self.assertEqual(len(refcheck.diff_quote_defects(changed, path, {2})), 2)

    def test_diff_preserves_context_for_multiline_quotes(self):
        for body, expected in (('con cui i draghi parlano', 0),
                               ('con cui i maghi parlano', 1)):
            diff = ('diff --git a/rules/Earthsea.md b/rules/Earthsea.md\n'
                    '--- a/rules/Earthsea.md\n+++ b/rules/Earthsea.md\n'
                    '@@ -1,2 +1,2 @@\n \u00abUn Signore dei Draghi è uno\n'
                    '-vecchio testo\u00bb\n+' + body + '\u00bb\n')
            result = subprocess.run([sys.executable, str(self.command_script), '--diff'],
                                    input=diff, text=True, capture_output=True,
                                    cwd=refcheck.TOOLS)
            self.assertEqual(result.returncode, expected, result.stdout)

    def test_exception_does_not_cover_prose_after_the_quote(self):
        text = '\u00abTutte le cose hanno un nome\u00bb e \u00abun commento\u00bb'
        defects = refcheck.char_defects(text, refcheck.TOOLS / 'rules/Earthsea.md')
        self.assertEqual([d[2] for d in defects], ['\u00ab', '\u00bb'])


class ThirdPartySkillTests(unittest.TestCase):
    """The files of third-party skills are the authors' own: the monthly routine replaces them
    whole, so the diff checks leave them alone. The house skills stay checked, and they are the
    folders of `tools/.agents/skills/`, read when the check runs (the hub keeps only third-party
    skills since 2026-11-25). The tests build a workspace with that folder, as the tests of the
    quotation marks do, so they also run in CI, where `tools` is private and cannot be cloned."""

    HOUSE = ('audit', 'blend', 'epub', 'handoff')

    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory()
        base = Path(cls.fixture.name)
        scripts = base / 'roccobot.github.io/.memo/scripts'
        scripts.mkdir(parents=True)
        for name in ('refcheck.py', 'githook.py', 'shared.py', 'char-exceptions.json'):
            shutil.copyfile(SCRIPT.with_name(name), scripts / name)
        for skill in cls.HOUSE:
            (base / 'tools/.agents/skills' / skill).mkdir(parents=True)
        cls.script = scripts / 'refcheck.py'
        cls.refcheck = cls.load('refcheck', cls.script)
        cls.githook = cls.load('githook', scripts / 'githook.py')

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    @staticmethod
    def load(name, path):
        sys.path.insert(0, str(path.parent))
        try:
            module_spec = importlib.util.spec_from_file_location(name + '_fixture', path)
            module = importlib.util.module_from_spec(module_spec)
            module_spec.loader.exec_module(module)
        finally:
            sys.path.remove(str(path.parent))
        return module

    @staticmethod
    def block(path, line):
        return ('diff --git a/%s b/%s\n--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n-old\n+%s\n'
                % (path, path, path, path, line))

    def run_diff(self, diff):
        return subprocess.run([sys.executable, str(self.script), '--diff'], input=diff, text=True,
                              capture_output=True, cwd=tempfile.gettempdir())

    def test_the_house_skills_are_the_folders_of_tools(self):
        self.assertEqual(self.refcheck.skill_di_casa(), self.HOUSE)

    def test_which_paths_count_as_third_party(self):
        cases = {'.agents/skills/hallmark/SKILL.md': True,
                 '.agents/skills/hallmark/scripts/install-hook.mjs': True,
                 '.agents/skills/handoff/SKILL.md': False,
                 '.agents/skills/epub/SKILL.md': False,
                 '.agents/skills/blend/blend_css.py': False,
                 '.agents/skills/audit/SKILL.md': False,
                 '.agents/skills-extra/x/SKILL.md': False,
                 'docs/.agents/skills/x/SKILL.md': False,
                 'Rules.md': False}
        for path, expected in cases.items():
            with self.subTest(path=path):
                self.assertEqual(self.refcheck.skill_di_terzi(path), expected)

    def test_a_new_house_skill_is_checked_with_no_name_to_add(self):
        path = '.agents/skills/nuova/SKILL.md'
        self.assertTrue(self.refcheck.skill_di_terzi(path))
        folder = self.refcheck.TOOLS / '.agents/skills/nuova'
        folder.mkdir()
        try:
            self.assertFalse(self.refcheck.skill_di_terzi(path))
        finally:
            folder.rmdir()

    def test_without_tools_every_skill_counts_as_third_party(self):
        original = self.refcheck.TOOLS
        self.refcheck.TOOLS = original.with_name('assente')
        try:
            self.assertEqual(self.refcheck.skill_di_casa(), ())
            self.assertTrue(self.refcheck.skill_di_terzi('.agents/skills/handoff/SKILL.md'))
        finally:
            self.refcheck.TOOLS = original

    def test_the_filter_drops_only_third_party_blocks(self):
        mixed = (self.block('.agents/skills/hallmark/SKILL.md', 'a \u2014 b')
                 + self.block('.agents/skills/handoff/SKILL.md', 'c')
                 + self.block('Rules.md', 'd'))
        kept = self.refcheck.senza_terzi(mixed)
        self.assertNotIn('hallmark', kept)
        self.assertIn('handoff', kept)
        self.assertIn('Rules.md', kept)

    def test_diff_ignores_a_third_party_skill_and_checks_a_house_skill(self):
        line = 'Testo \u00abnon ammesso\u00bb.'
        third = self.run_diff(self.block('.agents/skills/hallmark/SKILL.md', line))
        house = self.run_diff(self.block('.agents/skills/handoff/SKILL.md', line))
        self.assertEqual(third.returncode, 0, third.stdout)
        self.assertEqual(house.returncode, 1, house.stdout)

    def test_git_hook_ignores_long_dashes_in_a_third_party_skill_only(self):
        line = 'a \u2014 b'
        third = self.githook.check_diff(self.block('.agents/skills/hallmark/scripts/x.mjs', line))
        house = self.githook.check_diff(self.block('.agents/skills/handoff/scripts/x.py', line))
        self.assertFalse([p for p in third if 'trattino lungo' in p], third)
        self.assertTrue([p for p in house if 'trattino lungo' in p], house)


class InputTests(unittest.TestCase):
    """A mode that reads text must say so when it read nothing.

    On 2026-10-08 a session ran `refcheck.py --text FILE`: the path was ignored, the empty stdin
    of the shell was checked instead, and the text was declared clean with exit 0. With a stdin
    that never closes the same command waited until it was killed.
    """

    def run_script(self, *args, stdin=subprocess.DEVNULL, input=None):
        kwargs = {'input': input} if input is not None else {'stdin': stdin}
        return subprocess.run([sys.executable, str(SCRIPT), *args], text=True,
                              capture_output=True, timeout=refcheck.ATTESA_INGRESSO + 30,
                              **kwargs)

    def write(self, text):
        handle = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8')
        with handle:
            handle.write(text)
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_empty_input_is_an_error(self):
        for mode in ('--text', '--diff'):
            for text in ('', '\n\n'):
                with self.subTest(mode=mode, text=text):
                    result = self.run_script(mode, input=text)
                    self.assertEqual(result.returncode, 2, result.stdout)
                    self.assertIn('nessun testo in ingresso', result.stdout)

    def test_text_reads_the_named_file(self):
        result = self.run_script('--text', self.write('Un apice curvo: l\u2019errore.\n'))
        self.assertEqual(result.returncode, 1, result.stdout)
        result = self.run_script('--text', self.write('Un testo in regola.\n'))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_diff_reads_the_named_file(self):
        diff = ('diff --git a/Rules.md b/Rules.md\n--- a/Rules.md\n+++ b/Rules.md\n'
                '@@ -1 +1 @@\n-Testo\n+Testo \u00abnon ammesso\u00bb.\n')
        with tempfile.TemporaryDirectory() as empty:
            result = subprocess.run([sys.executable, str(SCRIPT), '--diff', self.write(diff)],
                                    text=True, capture_output=True, cwd=empty,
                                    stdin=subprocess.DEVNULL, timeout=30)
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_missing_or_empty_file_is_an_error(self):
        cases = [(mode, path) for mode in ('--text', '--diff')
                 for path in ('/nessun/file/qui.txt', self.write(''))]
        # --html and --fix already refused a run without a file; a missing one answered 1 and 0.
        cases += [(mode, '/nessun/file/qui.html') for mode in ('--html', '--fix')]
        for mode, path in cases:
            with self.subTest(mode=mode, path=path):
                result = self.run_script(mode, path)
                self.assertEqual(result.returncode, 2, result.stdout)

    def test_silent_stdin_does_not_hang(self):
        # A pipe whose writer stays open and silent, as in the remote Bash tool of that session.
        process = subprocess.Popen([sys.executable, str(SCRIPT), '--text'], text=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            code = process.wait(timeout=refcheck.ATTESA_INGRESSO + 30)
        finally:
            process.kill()
            process.stdin.close()
            out = process.stdout.read()
            process.stdout.close()
        self.assertEqual(code, 2, out)
        self.assertIn('nessun testo in ingresso', out)

    def test_terminal_stdin_is_an_error(self):
        master, slave = pty.openpty()
        try:
            result = self.run_script('--text', stdin=slave)
        finally:
            os.close(slave)
            os.close(master)
        self.assertEqual(result.returncode, 2, result.stdout)



class RepoPathTests(unittest.TestCase):
    """A path written with the repository in front, `Roccobot/tools/.memo/LATEST.md`, lives in
    that repository's clone.

    On 2026-10-08, with every project repository mounted, three correct paths in the rules of
    AIV were reported as missing and blocked every commit on a rule file: the check looked for
    a `Roccobot/` folder inside the hub, and the paths had passed only as unverifiable while
    some project was not cloned.
    """

    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        tools = Path(fixture.name) / 'tools'
        (tools / '.memo').mkdir(parents=True)
        (tools / '.memo/LATEST.md').write_text('brief', encoding='utf-8')
        original = refcheck.TOOLS
        refcheck.TOOLS = tools
        self.addCleanup(setattr, refcheck, 'TOOLS', original)

    def test_existing_file_in_the_named_repo_is_found(self):
        self.assertEqual(refcheck.stato_in_repo('Roccobot/tools/.memo/LATEST.md'), 'ok')

    def test_missing_file_in_the_named_repo_is_broken(self):
        self.assertEqual(refcheck.stato_in_repo('Roccobot/tools/.memo/OLD.md'), 'rotto')

    def test_repo_without_a_clone_is_unverifiable(self):
        refcheck.TOOLS = refcheck.TOOLS.parent / 'absent'
        self.assertEqual(refcheck.stato_in_repo('Roccobot/tools/.memo/LATEST.md'), 'assente')

    def test_other_paths_are_left_to_the_usual_check(self):
        for path in ('rules/Roccobot.md', 'Roccobot/tools', 'Roccobot/nobody/file.md'):
            with self.subTest(path=path):
                self.assertIsNone(refcheck.stato_in_repo(path))

class SpaceSymbolTests(unittest.TestCase):
    """The space bar's symbol, U+2423, is a Mac key like ⏎ and is allowed in prose (the feedback
    documents write it with ⌘⇧ and the space bar, 2026-10-16); its neighbours stay out."""

    def check(self, text):
        with tempfile.NamedTemporaryFile('w', suffix='.md', encoding='utf-8', delete=False) as handle:
            handle.write(text)
        self.addCleanup(os.unlink, handle.name)
        return subprocess.run([sys.executable, str(SCRIPT), '--text', handle.name],
                              capture_output=True, text=True)

    def test_the_space_symbol_passes(self):
        result = self.check('Il tasto ⌘⇧␣ scrive ␣ nel campo.\n')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_its_neighbour_is_reported_without_blocking(self):
        # An undeclared character is a preference since rules 7.70: reported, never blocking.
        result = self.check('Un simbolo vicino: ␤.\n')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('carattere non previsto', result.stdout)


class AbsentProjectTests(unittest.TestCase):
    """A line that names a project whose repository is not cloned, by the name the texts use
    ('Aomidori', 'Terramare'), makes its paths unverifiable, not missing.

    On 2026-10-16 rules-check of tools, where only the hub and tools are cloned, reported eleven
    correct paths of AIV and Aomidori as missing (`docs/AppStore.md` next to 'Aomidori'), and
    was red on every commit: only `Roccobot/Aomidori` was recognised.
    """

    def setUp(self):
        original = refcheck.PROGETTI
        refcheck.PROGETTI = {**original, 'Aomidori': Path('/absent/Aomidori'), 'earthsea': Path('/absent/earthsea')}
        self.addCleanup(setattr, refcheck, 'PROGETTI', original)

    def test_the_plain_name_of_an_absent_project_counts(self):
        for line in ('i passi di TestFlight (`docs/AppStore.md`) di Aomidori',
                     'nel registro di Terramare: `docs/Dependencies.json`'):
            with self.subTest(line=line):
                self.assertTrue(refcheck.cita_progetto_assente([line], 0))

    def test_the_repository_name_still_counts(self):
        self.assertTrue(refcheck.cita_progetto_assente(['vedi `Roccobot/earthsea`'], 0))

    def test_other_words_do_not_count(self):
        for line in ('le regole di `docs/Workflow.md`', 'un aomidori scritto in minuscolo',
                     'la parola Terramareggiata'):
            with self.subTest(line=line):
                self.assertFalse(refcheck.cita_progetto_assente([line], 0))

    def test_a_cloned_project_does_not_count(self):
        refcheck.PROGETTI = {**refcheck.PROGETTI, 'Aomidori': Path(__file__).resolve().parent}
        self.assertFalse(refcheck.cita_progetto_assente(['`docs/AppStore.md` di Aomidori'], 0))

    def test_every_project_has_its_names(self):
        # Vaglio, Macchine-13: Aomidroid, userscripts, cheparolae and rocco.bot had no plain name.
        self.assertEqual(set(refcheck.NOMI_PROGETTI), set(refcheck.PROGETTI))
        absent = {name: Path('/absent') / name for name in refcheck.PROGETTI}
        refcheck.PROGETTI = absent
        for line in ('`android/build.gradle.kts` di Aomidroid', 'lo userscript `DIVRoccobot.user.js`',
                     "la pagina 'Ma che parola è' (`manifest.json`)", 'il sito di Roccobot.me, `docs/`'):
            with self.subTest(line=line):
                self.assertTrue(refcheck.cita_progetto_assente([line], 0))


class ScriptsReadmeTests(unittest.TestCase):
    """The README.md of this folder is the one list of its scripts (the hub's AGENTS.md says so),
    and on 2026-11-13 three files that the rules-check Action runs were missing from it (Vaglio,
    Macchine-24)."""

    def test_every_file_of_the_folder_has_its_row(self):
        folder = SCRIPT.parent
        readme = (folder / 'README.md').read_text(encoding='utf-8')
        listed = set(re.findall(r'^\| `([^`]+)` \|', readme, re.M))
        files = {f.name for f in folder.iterdir() if f.is_file() and f.name != 'README.md'}
        self.assertEqual(sorted(files - listed), [])
        self.assertEqual(sorted(listed - files), [])


class HeadingAboveTests(unittest.TestCase):
    """A brief entry names its project in the heading and cites the project's files many lines
    below (Vaglio, Macchine-13: `docs/Editor.md` under `### AIV: la 8.61`, twenty-seven lines
    apart, was reported as missing because the hub has a `docs/` folder too)."""

    ENTRY = ['### AIV: la 8.61 e la filigrana', '', '- uno', '- due', '- tre', '- quattro',
             '- la specifica in `docs/Editor.md` (filigrana)']

    def setUp(self):
        original = refcheck.PROGETTI
        refcheck.PROGETTI = {**original, 'Aomidori': Path('/absent/Aomidori')}
        self.addCleanup(setattr, refcheck, 'PROGETTI', original)

    def test_the_nearest_heading_names_aiv(self):
        self.assertTrue(refcheck.cita_aiv(self.ENTRY, len(self.ENTRY) - 1))

    def test_the_nearest_heading_names_an_absent_project(self):
        entry = ['### Aomidroid: il lettore', ''] + self.ENTRY[2:]
        self.assertTrue(refcheck.cita_progetto_assente(entry, len(entry) - 1))

    def test_a_later_heading_closes_the_entry(self):
        entry = self.ENTRY[:4] + ['### Hub: il verificatore'] + self.ENTRY[4:]
        self.assertFalse(refcheck.cita_aiv(entry, len(entry) - 1))

    def test_a_comment_inside_a_code_block_is_not_a_heading(self):
        entry = ['### Hub: i comandi', '```', '# AIV: un commento', '```', '', '', '- `docs/Editor.md`']
        self.assertEqual(refcheck.titolo_sopra(entry, len(entry) - 1), '### Hub: i comandi')
        self.assertFalse(refcheck.cita_aiv(entry, len(entry) - 1))

    def test_the_brief_case_end_to_end(self):
        # The real script on a hub and a tools without the AIV clone: the path is unverifiable.
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            scripts = base / 'roccobot.github.io/.memo/scripts'
            scripts.mkdir(parents=True)
            for name in ('refcheck.py', 'shared.py', 'char-exceptions.json'):
                shutil.copyfile(SCRIPT.with_name(name), scripts / name)
            (base / 'roccobot.github.io/docs').mkdir()
            (base / 'tools/.memo').mkdir(parents=True)
            (base / 'tools/.memo/LATEST.md').write_text('# Handoff\n\n' + '\n'.join(self.ENTRY) + '\n',
                                                        encoding='utf-8')
            for name in refcheck.PROGETTI:
                (base / name).mkdir()
            result = subprocess.run([sys.executable, str(scripts / 'refcheck.py')],
                                    capture_output=True, text=True)
        self.assertNotIn('percorsi citati inesistenti', result.stdout)
        self.assertIn('non verificabili', result.stdout)


class RemovedFileTests(unittest.TestCase):
    """Every repository's `docs/Removed.md` is a rule file, so its titles can be cited.

    On 2026-10-25 (`Dieta`) the rule files of CleanSVG and cheparolae began to point to a
    section of their `docs/Removed.md`, and the correct references were reported as missing
    sections, which blocked every commit: those files were outside the index.
    """

    def test_removed_files_are_indexed(self):
        # Only the files that exist: a repository that is not cloned (AIV and Aomidori are private,
        # so the rules-check workflow cannot clone them) has nothing to index.
        indicizzati = set(refcheck.RULEFILES)
        for repo in (refcheck.SITO, refcheck.TOOLS, refcheck.AIV, *refcheck.PROGETTI.values()):
            path = repo / 'docs/Removed.md'
            if not path.exists():
                continue
            with self.subTest(repo=repo.name):
                self.assertTrue(path in indicizzati, f'{path} is not indexed')


class BriefDoneTests(unittest.TestCase):
    """A brief entry marked as done is an error: it has to be deleted, not annotated.

    On 2026-10-10 the brief had grown to 2,479 lines of release history, with 126 check
    marks the day before, because sessions logged 'fatta e pubblicata' at each release.
    """

    def check(self, testo):
        with tempfile.TemporaryDirectory() as cartella:
            path = Path(cartella) / 'LATEST.md'
            path.write_text(testo, encoding='utf-8')
            return refcheck.check_brief_evase(path)

    def test_check_mark_is_rejected(self):
        difetti, _ = self.check('# Handoff\n- ✅ **4.97 fatta**: release v4.97\n')
        self.assertEqual([n for _, n, _ in difetti], [2])

    def test_written_formula_is_rejected(self):
        difetti, _ = self.check('- **La 4.96 è Fatta e pubblicata** il 2026-10-09\n')
        self.assertEqual(len(difetti), 1)

    # 2026-12-11: six entries of the OAM migration carried their state in lowercase brackets.
    def test_state_in_brackets_is_rejected(self):
        difetti, _ = self.check('- **B, la guida (completata)**: creata\n'
                                '- **A, verifiche (fatta)**:\n'
                                '- **Divisione delle note (Completata, `326199b`)**: spezzate\n')
        self.assertEqual([n for _, n, _ in difetti], [1, 2, 3])

    def test_words_outside_brackets_pass(self):
        difetti, _ = self.check('- la verifica è fatta a metà, la guida completata resta da rileggere\n')
        self.assertEqual(difetti, [])

    def test_open_entries_pass(self):
        difetti, nota = self.check('- **Da fare**: la stringa della filigrana\n'
                                   '- la 0.52 è pubblicata, la 0.60 è in uscita\n')
        self.assertEqual((difetti, nota), ([], None))

    def test_long_brief_is_only_a_warning(self):
        difetti, nota = self.check('- voce aperta\n' * (refcheck.BRIEF_RIGHE_AVVISO + 1))
        self.assertEqual(difetti, [])
        self.assertIn('brief lungo', nota)

    # Contromisura-01, 2026-11-04: titles that declare the entry closed were left for days.
    def test_closed_title_is_rejected(self):
        testo = ('## In sospeso\n'
                 '### Tutti i repo: `Dieta`, le note: FATTA su dodici repo\n'
                 '### `Tools`: `Glossa`, proposta RITIRATA\n'
                 '### Tutti i repo: `Bacheca`: ADOTTATO Trello\n')
        difetti, _ = self.check(testo)
        self.assertEqual([n for _, n, _ in difetti], [2, 3, 4])

    def test_lowercase_words_and_open_titles_pass(self):
        testo = ('### `Argine`, la voce chiusa si toglie, IN CORSO\n'
                 '- la card è chiusa e fatta\n')
        difetti, _ = self.check(testo)
        self.assertEqual(difetti, [])

    def test_old_decisions_are_only_a_warning(self):
        testo = ("## Decisioni dell'utente\n"
                 '- **2026-11-03** (Tools): recente\n'
                 '- **2026-10-20** (Tools): vecchia\n'
                 '## Allegati\n'
                 '- **2026-01-01** fuori dalla sezione\n')
        with tempfile.TemporaryDirectory() as cartella:
            path = Path(cartella) / 'LATEST.md'
            path.write_text(testo, encoding='utf-8')
            difetti, nota = refcheck.check_brief_evase(path, oggi=refcheck.datetime.date(2026, 11, 4))
        self.assertEqual(difetti, [])
        self.assertIn('più vecchie di 7 giorni: 1', nota)
        self.assertIn('2026-10-20', nota)


class SymbolTests(unittest.TestCase):
    """Arrows are symbols the rules use, whatever block they are in.

    On 2026-10-16 the circular arrows of Aomidori's rotate items (U+27F2, U+27F3) were refused in
    the brief: Supplemental Arrows-A was missing from the declared ranges, and no rule forbids it.
    """

    def test_circular_arrows_pass(self):
        self.assertEqual(refcheck.char_defects('Ruota immagine a sinistra ⟲, a destra ⟳.'), [])


class SoftCharacterTests(unittest.TestCase):
    """The single ellipsis character is a preference of the owner, not a hard rule: it is
    reported and never blocks anything.

    The One AI Memory server cuts the reason of a write to 100 characters and closes it with the
    ellipsis character; that commit title, written by no agent, stopped the first scheduled
    rules-check of ai-memory. A label of a feedback document, written as the app shows it,
    is not even reported.
    """

    DF = ('# DF\n\nUna prova con \u2026 nel testo.\n\n## Etichette testuali\n\n'
          '### e-clip_export_gif \u00b7 Il tasto \u2026 della GIF\nEsporta GIF\u2026\n\n'
          '## Aggiornamenti recenti\n\nRiga \u2026 dopo le etichette.\n')

    def ellipses(self, path):
        return [n for n, _, ch, _ in refcheck.char_warnings(self.DF, path) if ch == '\u2026']

    def test_never_a_defect(self):
        self.assertEqual(refcheck.char_defects(self.DF, Path('docs/Editor.md')), [])
        self.assertEqual(refcheck.char_defects(self.DF), [])

    def test_label_text_is_not_reported_and_prose_is(self):
        self.assertEqual(self.ellipses(Path('docs/Feedback.md')), [3, 7, 12])

    def test_other_files_report_every_line(self):
        self.assertEqual(self.ellipses(Path('docs/Editor.md')), [3, 7, 8, 12])
        self.assertEqual(self.ellipses(None), [3, 7, 8, 12])

    def test_plus_between_letters_is_a_warning(self):
        text = "Il valore dell+Aria."
        self.assertEqual(refcheck.char_defects(text), [])
        self.assertTrue(refcheck.char_warnings(text))

    def test_code_is_not_reported(self):
        self.assertEqual(refcheck.char_warnings('Il carattere `\u2026` si nomina fra backtick.'), [])

    def test_text_command_passes_a_truncated_oam_commit(self):
        message = ('Blocco di avvio di Codex e Antigravity: copie generate, stile delle regole, '
                   'email e firma dei commi\u2026\n\nvia: Claude Code (Roccobot Cloud) \u00b7 Claude\n')
        result = subprocess.run([sys.executable, str(Path(refcheck.__file__)), '--text'],
                                input=message, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('NON blocca', result.stdout)


class LexiconTests(unittest.TestCase):
    """The user's lexical corrections are reported, and a word named in code still passes.

    Since rules 7.70 a formula is a preference of the owner and warns without blocking; the
    contraction 'sta/'sto is the one formula he keeps rigid.

    On 2026-10-15 the user corrected two words in chat, centratura and orientamento: the first
    had been a preference in `Roccobot.md` for months, and nothing checked it.
    """

    def test_corrected_words_are_reported(self):
        for text in ('La prova del centraggio.', 'I centraggi delle pagine.',
                     "Un'orientazione EXIF nuova."):
            with self.subTest(text=text):
                blocks, warnings = refcheck.formula_defects(text)
                self.assertEqual(blocks, [])
                self.assertTrue(warnings)

    def test_the_contraction_still_blocks(self):
        self.assertTrue(refcheck.formula_defects("Con 'sto file non si lavora.")[0])

    def test_preferences_never_block(self):
        for text in ('Va in errore e solleva un\'eccezione.', 'Tutta la roba del giro.',
                     'Niente da fare per oggi.', 'Il testo esce tagliato.'):
            with self.subTest(text=text):
                blocks, warnings = refcheck.formula_defects(text)
                self.assertEqual(blocks, [])
                self.assertTrue(warnings)

    def test_named_words_pass(self):
        self.assertEqual(refcheck.formula_defects('Si dice centratura, mai `centraggio`.')[0], [])

    def test_feedback_document_in_linea_is_reported(self):
        # The same day: a published page is online; in Italian 'in linea' is someone reachable
        # on a chat or a call.
        for text in ('Il DF 2.00 è in linea.', '**DF 6.21 in linea** (AIV#615).',
                     'Il documento di feedback del giro 1.73 è in linea.'):
            with self.subTest(text=text):
                self.assertTrue(refcheck.formula_defects(text)[1])

    def test_published_in_linea_is_a_warning(self):
        blocks, warnings = refcheck.formula_defects('La pagina nuova è in linea da stamattina.')
        self.assertEqual((len(blocks), len(warnings)), (0, 1))

    def test_other_senses_of_in_linea_pass(self):
        for text in ('Lo copia come codice in linea.', 'Niente stili in linea nel capitolo.',
                     'La resa è in linea con le preferenze.', 'Il DF è in linea di principio.',
                     'Sotto, in linea e allineati a destra, i chip.',
                     'Blocca accanto al documento di feedback e avvisa su `è in linea`.'):
            with self.subTest(text=text):
                self.assertEqual(refcheck.formula_defects(text), ([], []))

    def test_missing_accent_is_a_warning(self):
        # Vaglio, Regole-32: the accent left out altogether, which the closed list of the
        # apostrophe forms does not see ('DPR molto piu alto', 'hanno densita ben maggiore').
        for text in ('Screenshot da smartphone: DPR molto piu alto.',
                     'Gli schermi hanno densita ben maggiore.', 'Non si puo fare.',
                     'Lo ha gia detto.'):
            with self.subTest(text=text):
                blocks, warnings = refcheck.formula_defects(text)
                self.assertEqual((len(blocks), len(warnings)), (0, 1))

    def test_words_that_exist_without_accent_pass(self):
        for text in ('La meta non è ancora chiara.', 'La squadra è unita.',
                     'Il testo meta resta fuori.', 'Il progetto necessita di una prova.',
                     'Si scrive `piu` solo per nominarlo.', 'Più, perché, già e così.'):
            with self.subTest(text=text):
                self.assertEqual(refcheck.formula_defects(text), ([], []))

    def test_ui_text_chosen_by_the_owner_passes_only_where_registered(self):
        # Parola (2026-10-19): a text the owner chose word for word passes in the file it is
        # registered for, and only as written. A registry of the test's own: the real one changes
        # with the sites (on 2026-10-27 the phrase with 'roba' left Aomidori's site, and with it
        # the registry entry this test used to read).
        page = refcheck.SITO / 'Aomidori/index.html'
        chosen = "niente roba AI a pagamento"
        line = "claim: 'Niente fuffa, niente lettura audio, niente roba AI a pagamento.',"
        with tempfile.TemporaryDirectory() as folder:
            registry = Path(folder) / 'char-exceptions.json'
            registry.write_text('{"quotes": [], "ui_texts": [{"repository": "roccobot.github.io", '
                                '"path": "Aomidori/index.html", "text": "' + chosen + '"}]}', encoding='utf-8')
            saved, refcheck.EXCEPTIONS = refcheck.EXCEPTIONS, registry
            try:
                self.assertEqual(refcheck.formula_defects(line, page), ([], []))
                for text, path in ((line, refcheck.SITO / 'Rules.md'),
                                   ("claim: 'Niente roba inutile.',", page),
                                   ("claim: 'Niente roba IA a pagamento.',", page)):
                    with self.subTest(text=text, path=path):
                        self.assertTrue(refcheck.formula_defects(text, path)[1])
            finally:
                refcheck.EXCEPTIONS = saved


class UniversalRulePathTests(unittest.TestCase):
    """A universal rule names files that live in every project repo, like `docs/Stores.md`."""

    def run_on(self, with_clones):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            scripts = base / 'roccobot.github.io/.memo/scripts'
            scripts.mkdir(parents=True)
            for name in ('refcheck.py', 'shared.py', 'char-exceptions.json'):
                shutil.copyfile(SCRIPT.with_name(name), scripts / name)
            (base / 'roccobot.github.io/docs').mkdir()
            (base / 'tools/rules').mkdir(parents=True)
            (base / 'tools/rules/Roccobot.md').write_text(
                '# Regole\n\n> **Versione**: 1.00\n\nI testi in `docs/Stores.md`.\n', encoding='utf-8')
            if with_clones:
                for name in (*refcheck.PROGETTI, 'AIV'):
                    (base / name).mkdir()
            return subprocess.run([sys.executable, str(scripts / 'refcheck.py')],
                                  capture_output=True, text=True)

    def test_without_the_project_clones_it_is_unverifiable(self):
        result = self.run_on(with_clones=False)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('non verificabili', result.stdout)

    def test_with_every_clone_a_missing_file_is_broken(self):
        result = self.run_on(with_clones=True)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn('docs/Stores.md', result.stdout)


class BriefCardTests(unittest.TestCase):
    """Every pending job with a code name has a link to its card on the Trello board."""

    BRIEF = """# Handoff

## In sospeso

### Aomidori: `Travaso`, convertire EPUB e Markdown (richiesta del 2026-10-27)

Card: [Travaso](https://trello.com/c/ftlz3OVq) (`Da fare Aomidori`).

### `Tools`: `Glossa`, proposta ritirata (sessione `Aomidori`, 2026-10-31)

Testo della voce, senza card.

### AIV: stato e coda dei lavori (Claude Code, `AIV`, 2026-10-27)

Nessun nome in codice nel titolo.

### `Universale-01`: due regole da rileggere

Card: [Universale-01](https://trello.com/c/CHHT0MAm).

### `Obolo-01`: l'acquisto una tantum

Testo che cita [Travaso](https://trello.com/c/ftlz3OVq) e non la sua card.

## Decisioni dell'utente

### `Fuori`: una voce fuori da In sospeso non conta
"""

    def check(self, text):
        with tempfile.TemporaryDirectory() as folder:
            brief = Path(folder) / 'LATEST.md'
            brief.write_text(text, encoding='utf-8')
            return [m for _, _, m in refcheck.check_brief_card(brief)]

    def test_only_the_jobs_without_their_card_are_reported(self):
        found = self.check(self.BRIEF)
        self.assertEqual(len(found), 2, found)
        self.assertIn('`Glossa`', found[0])
        self.assertIn('`Obolo-01`', found[1])

    def test_repo_and_session_names_are_not_code_names(self):
        self.assertFalse(any('`Tools`' in m or '`AIV`' in m or '`Aomidori`' in m
                             for m in self.check(self.BRIEF)))

    def test_a_brief_with_every_card_passes(self):
        text = (self.BRIEF.replace('Testo della voce, senza card.',
                                   'Card: [Glossa](https://trello.com/c/vTIvS0J9).')
                .replace('e non la sua card.', 'e la sua [Obolo](https://trello.com/c/3JhuoJ8v).'))
        self.assertEqual(self.check(text.replace('`Obolo-01`', '`Obolo`')), [])

    def test_any_number_makes_a_code_name(self):
        for code in ('Nota-7', 'Nota-123', 'Icona-06a'):
            with self.subTest(code=code):
                text = f"## In sospeso\n\n### `{code}`: una voce\n\nSenza card.\n"
                self.assertEqual(len(self.check(text)), 1)
                linked = text.replace('Senza card.', f'[{code}](https://trello.com/c/abc123)')
                self.assertEqual(self.check(linked), [])

    def test_a_promise_inside_another_voice_needs_its_card(self):
        # The real case of 2026-11-01: a commitment written as a reply in another session's
        # voice, with no title of its own, so no code name for the check above to see.
        text = ("## Sessioni aperte\n\n- **Risposta di `Tools`**: d'accordo, lo spostamento lo fa "
                "`Tools`, quando `Aomidroid` lo chiede.\n")
        self.assertEqual(len(self.check(text)), 1)
        linked = text.replace("`Tools`, quando", "`Tools` ([Attrezzi](https://trello.com/c/v6MFWzra)), quando")
        self.assertEqual(self.check(linked), [])
        for fine in ("una richiesta nella propria area la fa chi la riceve",
                     "`SharpCopy` la fa entrare in 150 ms",
                     "il lavoro lo fa la sessione `Aomidori` ([Catalogo](https://trello.com/c/ahws65oO))"):
            with self.subTest(fine=fine):
                self.assertEqual(self.check(f"## Stato\n\n- {fine}.\n"), [])



class OamPathTests(unittest.TestCase):
    """A path of an OAM note is looked up in the ai-memory clone, and without it is unverifiable."""

    def test_note_paths_are_checked_in_the_clone(self):
        import tempfile
        saved = refcheck.OAM
        with tempfile.TemporaryDirectory() as tmp:
            refcheck.OAM = Path(tmp)
            try:
                self.assertEqual(refcheck.stato_in_oam('regole-condivise/nucleo.md'), 'assente')
                (Path(tmp) / 'context.md').write_text('# c\n', encoding='utf-8')
                (Path(tmp) / 'progetti').mkdir()
                (Path(tmp) / 'progetti' / 'aiv.md').write_text('# a\n', encoding='utf-8')
                self.assertEqual(refcheck.stato_in_oam('progetti/aiv.md'), 'ok')
                self.assertEqual(refcheck.stato_in_oam('progetti/manca.md'), 'rotto')
                self.assertIsNone(refcheck.stato_in_oam('docs/Workflow.md'))
                self.assertEqual(refcheck.stato_in_repo('Roccobot/ai-memory/progetti/aiv.md'), 'ok')
            finally:
                refcheck.OAM = saved


class OamGrowthTests(unittest.TestCase):
    """refcheck --oam refuses a note past its limit, warns about dates and versions in the rules,
    and writes the size of the memory and of each folder."""

    def run_oam(self, notes):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in {'context.md': '# Contesto\n', **notes}.items():
                file = Path(tmp) / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding='utf-8')
            out, err = io.StringIO(), io.StringIO()
            saved = os.environ.pop('GITHUB_STEP_SUMMARY', None)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = refcheck.main_oam([tmp])
            finally:
                if saved is not None:
                    os.environ['GITHUB_STEP_SUMMARY'] = saved
            return code, out.getvalue(), err.getvalue()

    def test_note_past_the_limit_is_a_defect(self):
        code, _, err = self.run_oam({'progetti/grande.md': 'x' * (refcheck.shared.OAM_NOTE_LIMIT + 1)})
        self.assertEqual(code, 1)
        self.assertIn('progetti/grande.md', err)

    def test_note_at_the_limit_passes(self):
        code, _, err = self.run_oam({'progetti/giusta.md': 'x' * refcheck.shared.OAM_NOTE_LIMIT})
        self.assertEqual(code, 0, err)

    def test_an_exception_raises_the_limit_of_its_note_only(self):
        saved = dict(refcheck.shared.OAM_NOTE_EXCEPTIONS)
        refcheck.shared.OAM_NOTE_EXCEPTIONS['progetti/grande.md'] = (40_000, 'prova')
        try:
            big = 'x' * 20_000
            code, _, err = self.run_oam({'progetti/grande.md': big, 'progetti/altra.md': big})
        finally:
            refcheck.shared.OAM_NOTE_EXCEPTIONS.clear()
            refcheck.shared.OAM_NOTE_EXCEPTIONS.update(saved)
        self.assertEqual(code, 1)
        self.assertIn('progetti/altra.md', err)
        self.assertNotIn('progetti/grande.md', err)

    def test_dates_and_versions_in_rules_are_warnings(self):
        code, out, _ = self.run_oam({
            'regole-di-progetto/prova/rules.md': '- Deciso il 2026-11-23, versione 1.2.3.\n'
                                                 '- Il tag `v1.1.0` resta, citato come codice.\n'
                                                 '```\nversione 4.5.6 in un blocco\n```\n'
                                                 '- La versione si scrive 3.44.\n',
            'consegne/prova.md': '- Fatto il 2026-11-23 con la 1.2.3.\n'})
        self.assertEqual(code, 0)
        avvisi = [r for r in out.splitlines() if 'data o versione' in r]
        self.assertEqual(len(avvisi), 1, out)
        self.assertIn('rules.md:1', avvisi[0])
        self.assertIn('2026-11-23', avvisi[0])
        self.assertIn('1.2.3', avvisi[0])

    def test_a_line_the_owner_keeps_is_not_reported(self):
        nota, testo = next(iter(refcheck.OAM_CHRONICLE_OK))
        code, out, _ = self.run_oam({nota: f'- {testo} qui.\n'})
        self.assertNotIn('data o versione', out)

    def test_the_balance_lists_the_folders_and_warns_past_the_total(self):
        saved = refcheck.shared.OAM_TOTAL_WARN
        refcheck.shared.OAM_TOTAL_WARN = 100
        try:
            code, out, _ = self.run_oam({'progetti/a.md': 'x' * 80, 'consegne/b.md': 'y' * 40})
        finally:
            refcheck.shared.OAM_TOTAL_WARN = saved
        self.assertEqual(code, 0)
        self.assertIn('bilancio:', out)
        self.assertIn('progetti 80', out)
        self.assertIn('oltre la soglia di 100', out)


class CurlyQuoteDiffTests(unittest.TestCase):
    """--diff blocks a curly apostrophe or quote in the added lines of a file people read
    (Revisione-08), and lets through the uses that name the character instead of writing with it."""

    @staticmethod
    def diff(path, line):
        return ('diff --git a/%s b/%s\n--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n-old\n+%s\n'
                % (path, path, path, path, line))

    def run_diff(self, path, line):
        with tempfile.TemporaryDirectory() as empty:
            return subprocess.run([sys.executable, str(SCRIPT), '--diff'],
                                  input=self.diff(path, line), text=True, capture_output=True,
                                  cwd=empty, timeout=30)

    def test_curly_quotes_in_prose_block(self):
        cases = [('Difform/privacy.html', '<p>L\u2019app non raccoglie dati.</p>'),
                 ('docs/Guida.md', 'Il file si chiama \u201cprova\u201d.'),
                 ('app.js', "el.textContent = 'L\u2019elenco \u00e8 vuoto';"),
                 ('note.txt', 'Un\u2018altra riga.')]
        for path, line in cases:
            with self.subTest(path=path):
                result = self.run_diff(path, line)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn('apici curvi', result.stdout)

    def test_uses_that_name_the_character_pass(self):
        cases = [('RoccobotOS/Characters.html', '<td class="c">\u2018</td>'),
                 ('ENFRoccobot.user.js', "const q = s.replace(/[\u2018\u2019]/g, \"'\");"),
                 ('docs/Guida.md', 'Si scrive `l\u2019app` solo per nominare il carattere.'),
                 ('scripts/js-tests/fixtures/marks.html', '<p>L\u2019app.</p>'),
                 ('build.py', "CURLY = '\u2019'")]
        for path, line in cases:
            with self.subTest(path=path):
                result = self.run_diff(path, line)
                self.assertEqual(result.returncode, 0, result.stdout)


class OamLinkTests(unittest.TestCase):
    """refcheck --oam (Revisione-23): a missing context.md, a link to a note that is not there or
    that the server refuses for its size, and the staged notes in place of the working tree."""

    def run_oam(self, notes, context=True, staged=False, unstaged=None):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {'context.md': '# Contesto\n', **notes} if context else dict(notes)
            for name, text in files.items():
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding='utf-8')
            args = [tmp]
            if staged:
                subprocess.run(['git', 'init', '-q', tmp], check=True)
                subprocess.run(['git', '-C', tmp, 'add', '-A'], check=True)
                args.append('--staged')
            for name, text in (unstaged or {}).items():
                (root / name).write_text(text, encoding='utf-8')
            out, err = io.StringIO(), io.StringIO()
            saved = os.environ.pop('GITHUB_STEP_SUMMARY', None)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = refcheck.main_oam(args)
            finally:
                if saved is not None:
                    os.environ['GITHUB_STEP_SUMMARY'] = saved
            return code, out.getvalue(), err.getvalue()

    def test_a_memory_without_context_is_a_defect(self):
        code, _, err = self.run_oam({'progetti/aiv.md': '# AIV\n'}, context=False)
        self.assertEqual(code, 1)
        self.assertIn('context.md mancante', err)

    def test_links_to_present_notes_pass(self):
        host = 'https://' + refcheck.OAM_HOST + '/memory/'
        code, out, err = self.run_oam({
            'progetti/aiv.md': '# AIV\n',
            'regole-di-progetto/aiv/rules.md': '- La scheda: [AIV](./progetti/aiv.md).\n'
                                               '- Da fuori: [AIV](' + host + 'progetti/aiv.md).\n'
                                               '- Un altro sito: [x](https://example.com/a.md).\n'
                                               '- Dalla radice: [AIV](progetti/aiv.md).\n'})
        self.assertEqual(code, 0, err)
        self.assertIn('rimandi interni', out)

    def test_a_link_to_a_missing_note_is_a_defect(self):
        host = 'https://' + refcheck.OAM_HOST + '/memory/'
        for link in ('progetti/manca.md', host + 'progetti/manca.md'):
            with self.subTest(link=link):
                code, _, err = self.run_oam({'progetti/aiv.md': f'- Vedi [manca]({link}).\n'})
                self.assertEqual(code, 1)
                self.assertIn('progetti/aiv.md:1: rimando OAM non raggiungibile', err)

    def test_a_link_to_a_note_the_server_refuses_is_a_defect(self):
        saved = dict(refcheck.shared.OAM_NOTE_EXCEPTIONS)
        # The limit of the note is raised above what the server serves, so the only defect left
        # is the link: a note past OAM_MAX_BYTES cannot be read.
        refcheck.shared.OAM_NOTE_EXCEPTIONS['progetti/grande.md'] = (refcheck.OAM_MAX_BYTES * 2, 'prova')
        try:
            code, _, err = self.run_oam({
                'progetti/grande.md': 'x' * (refcheck.OAM_MAX_BYTES + 1),
                'progetti/aiv.md': '- Vedi [grande](progetti/grande.md).\n'})
            code_ok, _, err_ok = self.run_oam({
                'progetti/grande.md': 'x' * refcheck.OAM_MAX_BYTES,
                'progetti/aiv.md': '- Vedi [grande](progetti/grande.md).\n'})
        finally:
            refcheck.shared.OAM_NOTE_EXCEPTIONS.clear()
            refcheck.shared.OAM_NOTE_EXCEPTIONS.update(saved)
        self.assertEqual(code, 1)
        self.assertIn('rimando OAM non raggiungibile: progetti/grande.md', err)
        self.assertEqual(code_ok, 0, err_ok)

    def test_staged_reads_the_index_not_the_working_tree(self):
        broken = '- Vedi [manca](progetti/manca.md).\n'
        code, _, err = self.run_oam({'progetti/aiv.md': '# AIV\n'}, staged=True,
                                    unstaged={'progetti/aiv.md': broken})
        self.assertEqual(code, 0, err)
        code, _, err = self.run_oam({'progetti/aiv.md': broken}, staged=True,
                                    unstaged={'progetti/aiv.md': '# AIV\n'})
        self.assertEqual(code, 1)
        self.assertIn('rimando OAM non raggiungibile', err)


if __name__ == '__main__':
    unittest.main()
