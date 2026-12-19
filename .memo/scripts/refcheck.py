#!/usr/bin/env python3
"""Verifica i riferimenti incrociati fra i file di regole dei due repo.

Perché esiste: i rimandi fra file di regole si rompono in silenzio. Chi li segue
non trova nulla, o trova la cosa sbagliata, e nessuno se ne accorge finché non
rilegge tutto da capo. Un elenco scritto a mano sarebbe una seconda fonte di
verità che invecchia: qui i rimandi si CALCOLANO.

Uso: python3 .memo/scripts/refcheck.py [-v]
     python3 .memo/scripts/refcheck.py --text FILE   (solo i caratteri; senza FILE, da stdin)
     python3 .memo/scripts/refcheck.py --html PAGINA.html   (i caratteri del testo visibile)
     python3 .memo/scripts/refcheck.py --fix FILE   (corregge gli accenti a lista chiusa)
     python3 .memo/scripts/refcheck.py --oam DIRECTORY   (note e link di One AI Memory)
     python3 .memo/scripts/refcheck.py --oam DIRECTORY --staged   (snapshot del prossimo commit)
     git diff --cached | python3 .memo/scripts/refcheck.py --diff   (accenti, righe aggiunte;
                                                    anche --diff FILE)
Esce 1 se trova difetti, 0 se è tutto in ordine, 2 se non ha niente da controllare (nessun
file, file assente o vuoto, stdin vuoto, terminale o muto): un controllo senza ingresso non è
un verde. Gli hook PreToolUse sui commit lo lanciano da sé: vedi .claude/settings.json nei
due repo.

Otto controlli:
  1. link markdown relativi       -> il file bersaglio esiste?
  2. percorsi citati fra backtick -> il file esiste?
  3. rimandi a sezione per titolo -> quel titolo esiste in un file di regole?
  4. titoli VOLATILI              -> nessun titolo contiene date o versioni
  5. CARATTERI                    -> niente omografi, niente caratteri vietati fuori dal codice
  6. riquadro del brief           -> la copia in LATEST.md combacia con la sorgente nella skill
  7. voci evase nel brief         -> niente segno di spunta, 'fatta e pubblicata', '(fatta)' o
                                     '(completata)', né titoli FATTA,
                                     ADOTTATA, RITIRATA o CHIUSA; avviso sulle decisioni
                                     più vecchie di sette giorni
  8. card della bacheca           -> ogni lavoro in sospeso col nome in codice ha la sua card

Il controllo 3 è permissivo per scelta: verifica che il titolo esista da
qualche parte, non che il file citato sia quello giusto. Becca il caso peggiore,
il rimando che non porta da nessuna parte, senza pretendere di risolvere la
prosa. Il controllo 4 è la prevenzione: un titolo con una data dentro cambia, e
ogni rimando che lo cita resta indietro (caso reale: il protocollo di avvio ha
cambiato titolo due volte in un giorno). I controlli 5 e 6 sono del 2026-07-30 e
hanno la loro spiegazione accanto al codice, che è dove serve leggerla.
"""
import datetime
import html as htmllib
import os
import json
import re
import select
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared  # noqa: E402

VERBOSE = "-v" in sys.argv

# Root dei repo, ricavate dalla posizione di questo file: mai percorsi
# assoluti scritti a mano, e nessuna dipendenza dalla cwd, che negli ambienti
# Claude Code può essere la cartella che contiene i repo.
SITO = Path(__file__).resolve().parents[2]
TOOLS = SITO.parent / "tools"
# ⚠️ `AIV` è entrato il 2026-09-02, ed è un file di REGOLE come gli altri: `AIV/CLAUDE.md` è nato il 2026-09-01 e
# dal giorno dopo il brief ne citava una sezione, che il verificatore segnalava come
# inesistente proprio perché il file era fuori copertura. È il sintomo rovesciato già visto
# con `Earthsea.md`, e la lezione è la stessa: un file di regole nuovo deve entrare da sé.
# Il clone si trova con `_clone`, qui sotto: fino al 2026-09-27 era cercato col nome esatto,
# e in queste sessioni la cartella è `aiv`, quindi `AIV/CLAUDE.md` non era mai controllato.
# ⚠️ Dal 2026-09-26 i progetti vivono ciascuno nel SUO repo, clonato accanto a questo, e i loro
# `CLAUDE.md` sono file di regole come quello di AIV: fuori dall'indice, un rimando corretto a
# una loro sezione risultava 'inesistente', che è il sintomo rovesciato già visto due volte.
# Qui l'elenco è il NOME del repo come compare nel testo (`Roccobot/earthsea`), ed è l'unico
# elenco a mano del file: un repo nuovo si aggiunge qui il giorno in cui nasce.
# La cartella si cerca SENZA badare alle maiuscole: il clone prende il nome che gli dà chi lo
# fa, e in queste sessioni `Roccobot/ABP` finisce in `abp`. Col nome esatto il repo risultava
# assente pur essendo lì, e i suoi rimandi passavano per non verificabili.
# ⚠️ Dal 2026-10-09 vince il nome esatto, poi un clone git: sul box di Grok Bot accanto ad `AIV`
# (il clone) vive anche `aiv`, una cartella di lavoro senza le regole, e l'ordine della cartella
# faceva prendere quella. Quattro rimandi giusti del brief alle sezioni di `AIV/Rules.md`
# risultavano così 'inesistenti'.
def _clone(nome):
    simili = sorted(d for d in (SITO.parent.iterdir() if SITO.parent.is_dir() else ())
                    if d.is_dir() and d.name.lower() == nome.lower())
    for d in simili:
        if d.name == nome:
            return d
    for d in simili:
        if (d / ".git").exists():
            return d
    return simili[0] if simili else SITO.parent / nome


AIV = _clone("AIV")
# One AI Memory: le regole vivono nelle note del clone di `Roccobot/ai-memory`, e i file dei repo
# le citano col percorso della nota (`regole-condivise/universali.md`). Un percorso che comincia
# con una cartella di OAM si cerca lì; senza il clone è non verificabile, non rotto.
OAM = _clone("ai-memory")
OAM_DIRS = ("regole-condivise", "regole-di-progetto", "avvio-dei-progetti", "progetti",
            "consegne", "riferimenti")


def stato_in_oam(p):
    """'ok', 'rotto' o 'assente' per un percorso di nota di OAM, `None` per gli altri percorsi."""
    if p.partition("/")[0] not in OAM_DIRS:
        return None
    if not (OAM / "context.md").exists():
        return "assente"
    return "ok" if (OAM / p).exists() else "rotto"


PROGETTI = {nome: _clone(nome) for nome in (
    "earthsea", "arda", "ratiolab", "CleanSVG", "ABP", "userscripts", "RoccobotOS",
    "cheparolae", "Aomidori", "rocco.bot", "Haul", "CraftLook", "Roccobot", "monochromenewtab", "Difform",
    "Nami")}

RULEFILES = [
    SITO / "CLAUDE.md",
    TOOLS / ".memo/LATEST.md",
    TOOLS / "CLAUDE.md",
    TOOLS / "Platforms.md",
# Le skill di `tools` a glob dal 2026-10-16: fino ad allora c'era la sola `desc`, e `council` e
# la nuova `audit` restavano fuori controllo. Dal 2026-11-25 ci sono anche `handoff`, `epub` e
# `blend`, spostate dall'hub: l'hub tiene le sole skill di terzi.
] + sorted(TOOLS.glob(".agents/skills/*/SKILL.md")) + [
# ⚠️ I `CLAUDE.md` di progetto e i file di `rules/` si prendono a GLOB e non a elenco, dal
# 2026-08-21, per la stessa ragione degli snippet qui sotto: erano un elenco scritto a mano, e
# due file di regole nati lo stesso giorno (`earthsea/top/CLAUDE.md` e `rules/Earthsea.md`)
# sono rimasti FUORI copertura senza che nessuno lo notasse. Il sintomo era rovesciato e per
# questo ingannevole: un rimando corretto a una sezione di `Earthsea.md` veniva segnalato come
# 'sezione inesistente', perché quel file non era indicizzato. Un elenco a mano di file che
# nascono è una manutenzione che prima o poi si dimentica; un glob no.
# ⚠️ I `docs/` di AIV (dal 2026-09-28) sono le specifiche delle funzioni, spostate fuori da
# `Rules.md` col punto 12: le regole li citano per sezione, quindi si indicizzano come loro. Lo
# stesso vale dal 2026-10-10 per i `docs/` dell'hub (scelta C2: `docs/Workflow.md`).
# ⚠️ E dal 2026-10-25 (`Dieta`) per il `docs/Removed.md` di ogni repo, dove le regole spostano le
# note sulle cose tolte e lasciano il rimando alla sezione: fuori dall'indice, quei rimandi giusti
# risultavano 'sezioni inesistenti' e bloccavano il commit. Un file assente si scarta più sotto.
] + sorted(SITO.glob("*/CLAUDE.md")) + sorted(SITO.glob("*/*/CLAUDE.md")) \
  + sorted(AIV.glob("CLAUDE.md")) + sorted(AIV.glob("*/CLAUDE.md")) \
  + sorted(AIV.glob("docs/*.md")) + sorted(SITO.glob("docs/*.md")) \
  + [f for r in PROGETTI.values() for f in sorted(r.glob("CLAUDE.md")) + sorted(r.glob("*/CLAUDE.md"))] \
  + sorted(TOOLS.glob("rules/*.md")) \
  + [r / nome for r in (SITO, TOOLS, AIV, *PROGETTI.values()) for nome in ("AGENTS.md", "Rules.md")] \
  + [r / "docs/Removed.md" for r in (TOOLS, *PROGETTI.values())] \
  + [f for r in (AIV, *PROGETTI.values()) for nome in ("AGENTS.md", "Rules.md") for f in sorted(r.glob(f"*/{nome}"))] + [
# ⚠️ Dal 2026-09-27 le regole di un repo stanno in tre file: `AGENTS.md` (il nucleo, letto da
# tutti gli agenti), `Rules.md` (il testo completo) e un `CLAUDE.md` corto che li importa. I due
# nuovi entrano qui per ogni repo, anche dove non esistono ancora: un file assente si scarta più
# sotto, e così il repo che li riceve entra nel controllo da sé. Come i `CLAUDE.md`, si prendono
# anche un livello più in basso: `arda` ed `earthsea` hanno le regole del Worker in `worker/`.
# Gli snippet di `tools/snippets/` sono regole anche loro: testi che qualcuno incollerà
# in una sessione nuova come istruzioni di partenza. Sono entrati qui il 2026-07-30 dopo
# averne trovati DUE stantii nello stesso momento, entrambi con rimandi a file di regole
# cancellati il giorno prima: fuori copertura, un rimando morto là non lo segnalava
# nessuno. Glob e non elenco: uno snippet nuovo entra nel controllo da sé, che è l'unico
# modo perché non si ripeta.
] + sorted(TOOLS.glob("snippets/*.md"))
# ⚠️ Dal 2026-08-19 al 2026-11-13 c'era anche un insieme di documenti di un repo terzo,
# `mihon-aniyomi-ext`, di cui si controllavano solo caratteri e link: quel repo è archiviato e
# fuori da `Repos.md` di `tools`, e il controllo è stato tolto con lui (`Vaglio`, Macchine-18).
# I documenti dei nostri repo sono in `RULEFILES`, e le righe aggiunte di ogni file le guarda il
# modo `--diff`.

# Eccezioni DICHIARATE, non pigrizia: senza di esse il controllo darebbe 17
# falsi positivi su zero difetti veri, e un controllo rumoroso viene ignorato.
SKIP_PATHS = {
    # file cancellati che una nota cita per dire che non esistono più: è una categoria,
    # non un elenco di casi. Un file che non c'è PIÙ si nomina, perché senza il suo nome
    # la nota che spiega la sua assenza non si può nemmeno scrivere. (2026-08-01: usciti
    # dall'elenco i due file di regole cancellati il 2026-07-29, perché l'utente ha voluto
    # via anche le note che li citavano.)
    "RoccobotOS/Da fare.txt",     # 2026-07-30, residuo vecchio: non si ricrea
    # Percorsi DENTRO il pacchetto EPUB che la skill `epub` costruisce, non file di un repo: la
    # skill li nomina per dire dove finisce il foglio di stile. Dal 2026-11-25 la skill è in
    # `tools` e il suo testo entra fra i file controllati (prima nessuno lo guardava).
    "Styles/style.css",
    "Styles/cover.css",
}
SKIP_PREFIXES = (
    "scratchpad/",  # strumenti effimeri: lo scratchpad non sopravvive alla sessione
    # La cartella condivisa del box di Grok Bot, fuori da ogni repo: la skill `crafthub` dice dove
    # il manuale e l'helper si trovano anche là (2026-11-25).
    "/workspace/",
)
SKIP_LINKS = {"URL"}  # l'esempio letterale [titolo](URL) nella regola sui link
# Gli esempi letterali dentro le regole che DEFINISCONO la sintassi dei rimandi:
# per dire come si scrive un rimando bisogna scriverne uno finto, esattamente
# come la regola sull'em-dash deve nominare l'em-dash.
SKIP_SECTS = {"Titolo", "Titolo esatto"}
# Il brief di consegna è datato per definizione (il modello della skill handoff
# prescrive '# Handoff - AAAA-MM-GG') e non ha sezioni che qualcuno citi come
# ancora: il controllo sui titoli volatili non lo riguarda. I suoi RIMANDI si
# controllano come tutti gli altri.
VOLATILE_SKIP = {"LATEST.md"}

# ── Caratteri: che cosa è ammesso, e perché così ──
# La lista dei caratteri VIETATI sarebbe infinita (gli omografi Unicode sono migliaia e
# crescono a ogni versione), quindi si dichiara l'insieme AMMESSO, che nei nostri file è già
# piccolo per regola. Il criterio in tre righe:
#   1. una LETTERA deve essere latina: qualunque lettera di un altro alfabeto è un omografo
#      o un errore di copia-incolla, e si vieta sempre, anche dentro il codice, dove un
#      carattere sbagliato rompe il comando (caso reale: U+0435, la 'è cirillica, finita in
#      un messaggio di commit il 2026-07-29 e invisibile a occhio).
#   2. i caratteri tipograficamente vietati dalle nostre regole si vietano FUORI dal codice:
#      dentro backtick o in un blocco di codice restano ammessi, perché una regola che vieta
#      l'em-dash deve poterlo mostrare.
#   3. i simboli (emoji, frecce, box drawing) passano per intervallo, non a uno a uno.
# ⚠️ Corollario per chi scrive le regole: un omografo NON si incolla per nominarlo, si scrive
# per codepoint (`U+0435`). Nel TESTO l'em-dash invece si incolla, perché lo si riconosce a
# vista; nel CODICE no, per la ragione scritta sotto.
# ⚠️ Le chiavi si scrivono per CODEPOINT, non incollando il carattere, e per due ragioni che
# valgono entrambe: un file che vieta l'em-dash non deve contenerne uno (l'hook pre-commit sul
# diff lo bloccherebbe, e ha ragione), e per gli invisibili il codepoint è l'unica forma
# leggibile. È la regola che questo elenco impone ai file di testo, applicata al codice.
# Parole italiane che si scrivono con l'ACCENTO e che finiscono spesso scritte con
# l'apostrofo (`perché` invece di `perché`), per contagio dai commenti del codice, che in
# questi repo sono in ASCII. La lista è CHIUSA di proposito: una regex generica su
# 'vocale + apostrofo' colpirebbe gli apici di chiusura delle citazioni, trasformando
# 'comando' in 'comandò. Meglio pochi casi certi che una regola che rompe il testo.
ACCENTATE = {
    "e": "è", "gia": "già", "piu": "più", "cosi": "così", "puo": "può", "pero": "però",
    "perche": "perché", "poiche": "poiché", "finche": "finché", "benche": "benché",
    "cioe": "cioè", "meta": "metà", "citta": "città", "cio": "ciò", "sara": "sarà",
    "fara": "farà", "dara": "darà", "andra": "andrà", "avra": "avrà", "potra": "potrà",
    "dovra": "dovrà", "liberta": "libertà", "verita": "verità", "identita": "identità",
    "qualita": "qualità", "novita": "novità", "possibilita": "possibilità",
    "attivita": "attività", "utilita": "utilità", "priorita": "priorità",
    "modalita": "modalità", "specificita": "specificità", "luminosita": "luminosità",
    "opacita": "opacità", "tonalita": "tonalità", "profondita": "profondità",
    "pieta": "pietà",
    # Aggiunte il 2026-08-02, dopo un `a sé` finito nel corpo di una PR: erano proprio le
    # parole che l'errore preferisce, e non c'erano. Le quattro corte (se, ne, si, la) hanno un
    # rischio di falso positivo che le altre non hanno, perché possono chiudere una citazione
    # ('rispondi sì): se un giorno il verificatore inciampa lì, si riscrive la frase, non si
    # toglie la parola dall'elenco.
    "se": "sé", "ne": "né", "si": "sì", "la": "là", "li": "lì",
    # Aggiunte il 2026-08-17: `percio` era la parola PIÙ frequente del censimento (12
    # occorrenze) e non c'era, il che spiega da solo perché una lista chiusa va allargata
    # quando salta fuori un caso, invece di correggere il solo file che l'ha mostrato.
    "percio": "perciò", "affinche": "affinché", "nonche": "nonché", "anziche": "anziché",
    "purche": "purché", "sicche": "sicché", "cosicche": "cosicché", "giu": "giù",
    # ⚠️ Qui NON si aggiungono futuri (`tornera`, `restera`) né nomi in -tà: sarebbe tornare
    # all'elenco aneddotico, un caso alla volta. Quelli li copre la corsia che avvisa.
    "velocita": "velocità", "capacita": "capacità", "necessita": "necessità",
    "unita": "unità", "eta": "età", "complessita": "complessità",
    "densita": "densità", "intensita": "intensità", "visibilita": "visibilità",
    "affidabilita": "affidabilità", "compatibilita": "compatibilità",
    "stabilita": "stabilità", "accessibilita": "accessibilità",
}
# ⚠️ Il seguito si esprime per NEGAZIONE (non una lettera, non una cifra) e non con un elenco
# chiuso di punteggiatura, com'era fino al 2026-08-17: quell'elenco non conteneva l'asterisco,
# quindi `**Accessibilità**:` passava indisturbato dentro il file più presidiato del sistema.
# Un elenco di caratteri ammessi dopo l'apostrofo è una seconda lista chiusa, con lo stesso
# difetto della prima.
RE_ACCENTATE = re.compile(r"\b(" + "|".join(ACCENTATE) + r")'(?![A-Za-zÀ-ÿ0-9])", re.I)

# ── Le altre due corsie (2026-08-17) ────────────────────────────────────────────────────
# La lista chiusa qui sopra BLOCCA, e resta chiusa: là dentro stanno solo parole la cui
# forma con l'apostrofo non esiste in italiano, quindi un rilievo è certo. Ma da sola la
# lista non copre la lingua, e il censimento del 2026-08-17 l'ha misurato: 76 occorrenze nei
# due repo, con TRE buchi sistematici (`percio` mancante, i futuri in -rà tutti, e mezza
# famiglia dei -tà). Da qui le due corsie che seguono.
#
# ⚠️⚠️ PERCHÉ NON SI ALLARGA LA LISTA CHE BLOCCA, che è la domanda naturale: perché le due
# famiglie morfologiche sono INDISTINGUIBILI dai nomi femminili che finiscono uguale, e un
# nome può chiudere una citazione. `lettera'` ha la stessa forma di `restera'`, `tastiera'`
# di `continuera'`, `vita'` di `qualità`. Un controllo che le bloccasse fermerebbe un
# commit su `'principessa pastora'` o `'Abbreviazioni da tastiera'`, che sono testo corretto:
# e un presidio che blocca il giusto viene disattivato, non corretto. Perciò le famiglie
# AVVISANO e non bloccano, e il giudizio resta a chi legge la riga.
APOCOPI_OK = {"po", "be", "mo", "to", "ca", "ni"}
# ⚠️ Apocopi con l'apostrofo LEGITTIMO: `un po'`, `be'`, `mo'`. Non si segnalano MAI. Il loro
# errore è l'opposto (`pò`), che sta in ACCENTO_SBAGLIATO qui sotto.

AMBIGUE = {"da": "dà", "fa": "fa senza segno", "va": "va senza segno",
           "sta": "sta senza segno", "di": "dì"}
# ⚠️⚠️ Le cinque in cui apostrofo E accento sono entrambi corretti, e distinguono
# l'IMPERATIVO dall'indicativo (osservazione dell'utente, 2026-08-17): `da' retta` è
# imperativo e si scrive così, `dà 7,44:1` è indicativo e vuole l'accento. Nessun controllo
# statico può deciderlo senza capire la frase, quindi qui si avvisa e si stampa la riga.
# Nota di merito: solo `da` e `di` hanno una forma accentata (`dà`, `dì`); per `fa`, `va` e
# `sta` l'indicativo è senza segno, e `fà`/`và`/`stà` sono sempre errori.

FAM_TA = re.compile(r"(?<![\w'])([a-zà-ÿ]{3,}(?:it|et|lt|st|t)a)'(?![A-Za-zÀ-ÿ0-9])", re.I)
FAM_RA = re.compile(r"(?<![\w'])([a-zà-ÿ]{3,}(?:[aei]r|dr|tr|vr|rr)a)'(?![A-Za-zÀ-ÿ0-9])", re.I)
# I nomi astratti in -tà/-ità e i futuri in -rà: due famiglie REGOLARI, quindi enumerabili
# con un pattern invece che a mano. È ciò che rende la copertura completa dove la lista era
# aneddotica.

# ⚠️⚠️ Le chiavi si scrivono per CODEPOINT e non incollando il carattere, per la ragione già
# scritta in testa a questo blocco: un file che vieta una forma non deve contenerla, o il
# presidio blocca sé stesso. Accertato subito, e non in teoria: la prima stesura le aveva
# incollate, e il controllo sul diff ha fermato il commit che lo introduceva. Vale come prova
# che funziona, e come promemoria per chi ne aggiungerà una quinta.
ACCENTO_SBAGLIATO = {
    "p\u00f2": "si scrive `po'` con l'apostrofo: è il troncamento di 'poco', "
               "non una parola accentata",
    "f\u00e0": "si scrive `fa` senza segno (l'imperativo vuole l'apostrofo)",
    "v\u00e0": "si scrive `va` senza segno (l'imperativo vuole l'apostrofo)",
    "st\u00e0": "si scrive `sta` senza segno (l'imperativo vuole l'apostrofo)",
}
RE_ACCENTO_SBAGLIATO = re.compile(r"(?<![\w'])(" + "|".join(ACCENTO_SBAGLIATO) + r")(?![\w'])")
# ⚠️ Queste BLOCCANO, e non sono simmetriche alle altre: sono l'errore che nasce quando
# qualcuno 'corregge' un'apocope legittima, cioè il danno tipico di una sostituzione
# automatica fatta male. Censite il 2026-08-17: zero nei due repo, quindi questo è un
# presidio che nasce pulito e serve a restare tale.

# ⚠️⚠️ Il repertorio accentato dell'italiano è CHIUSO e minuscolo: le cinque vocali col grave
# e le cinque con l'acuto, e nient'altro. Serve perché le regole sugli accenti qui sopra
# sono regole ITALIANE, e il modo `--diff` gira su qualunque file: su una riga in un'altra
# lingua segnalano testo corretto. Misurato il 2026-08-31 sulle traduzioni di AIV: il
# vietnamita `và`, la congiunzione `e`, è identico alla forma che in italiano è sempre un
# errore, e da solo
# bloccava 8 righe giuste. Un presidio che blocca il giusto viene disattivato, non corretto,
# ed è la ragione per cui questa uscita esiste.
# ⚠️ Le chiavi per CODEPOINT, come tutto il resto di questo blocco: un file che vieta una
# forma non deve contenerla.
ITALIANE = {chr(c) for c in list(range(0x41, 0x5B)) + list(range(0x61, 0x7B)) + [
    0x00E0, 0x00E8, 0x00E9, 0x00EC, 0x00ED, 0x00EE, 0x00F2, 0x00F3, 0x00F9, 0x00FA,
    0x00C0, 0x00C8, 0x00C9, 0x00CC, 0x00CD, 0x00CE, 0x00D2, 0x00D3, 0x00D9, 0x00DA,
]}


def altra_lingua(riga):
    """Vero se la riga contiene una lettera che l'italiano non usa.

    ⚠️ Il criterio è il REPERTORIO, non un elenco di lingue né una libreria di
    riconoscimento: una `ơ` vietnamita, una `ń` polacca o una lettera bengalese dicono da sé
    che la riga non è italiano, e costano un confronto per carattere.
    ⚠️ Il falso negativo che si accetta, e va detto invece di scoprirlo dopo: una riga
    MISTA (un `verità` italiano accanto a una `ü` tedesca) non viene più guardata. Il
    rovescio, cioè bloccare ogni riga di ogni traduzione, costa di più: là il difetto è
    certo e frequente, qui è un caso di confine. E l'italiano puro resta coperto, che è
    dove l'errore nasce: nelle 11 traduzioni nuove il presidio ha comunque trovato il
    `verità` del commento di intestazione, che è italiano.
    """
    return any(unicodedata.category(ch).startswith("L") and ch not in ITALIANE for ch in riga)


def dentro_identificatore(riga, col):
    """Vero se il token accentato è incollato a un identificatore da `-` o `_`.

    ⚠️ Il caso vero, misurato il 2026-09-02 sulla pagina di download di AIV:
    `el('note-metà)` finisce per `meta` più l'apostrofo, cioè esattamente la forma che la
    lista chiusa blocca, ma là quell'apostrofo **chiude una stringa** e non è punteggiatura
    italiana. Bloccava un commit corretto, e un presidio che blocca il giusto viene
    disattivato invece che corretto.
    ⚠️ Il criterio è il segno PRIMA del token e non un elenco di caratteri ammessi dopo
    l'apostrofo, che sarebbe la seconda lista chiusa contro cui avverte la nota di
    `RE_ACCENTATE`: in italiano una parola accentata non segue mai un trattino o un
    trattino basso senza spazio, mentre in un identificatore è la norma.
    ⚠️ Quello che NON copre, e va detto invece di scoprirlo dopo: un identificatore la cui
    parola accentata sta in TESTA (`meta_note`) o dopo un punto (`dati.metà`). Il primo
    non ha l'apostrofo attaccato e quindi non arriva qui; il secondo resta scoperto, e si
    guarda a mano.
    """
    prima = riga[col - 2] if col >= 2 else ""
    return prima in ("-", "_")


def dentro_stringa(riga, col):
    """Vero se l'apostrofo del token CHIUDE una stringa di codice invece di essere un accento.

    \u26a0\ufe0f Il criterio \u00e8 la PARIT\u00c0 degli apici che precedono il token, e non il segno prima come
    in `dentro_identificatore`: un numero dispari vuol dire che una stringa \u00e8 aperta, quindi
    l'apice del token la chiude. Il caso vero, misurato il 2026-09-25 sulle trentacinque skill
    di terzi entrate in `.agents/skills/`: `['cat-file', '-e', 'x']` porta il token `e'` col
    carattere `l` davanti, cio\u00e8 in mezzo alla parola `file`, e il segno prima non dice niente.
    \u26a0\ufe0f Con lui cade la prima stesura, che guardava quel segno: copriva `{ to: 'e' }` e non
    `'cat-file'`, cio\u00e8 met\u00e0 dei casi dello stesso file.
    \u26a0\ufe0f Vale nei SOLI file che non sono prosa, e la restrizione non \u00e8 prudenza generica: in un
    testo italiano un apice apre una citazione (`si scrive 'perch\u00e9'`), e l\u00e0 la parit\u00e0 direbbe
    esattamente il contrario del vero. I file di regole sono coperti dal modo a file intero,
    dove questa esenzione non esiste.
    """
    return riga[:col - 1].count("'") % 2 == 1


VIETATI = {
    "\u00ab": "caporali vietati: usa l'apice dritto, salvo citazioni autorizzate",
    "\u00bb": "caporali vietati: usa l'apice dritto, salvo citazioni autorizzate",
    "\u2014": "em-dash: usa due punti, virgole o parentesi",
    "\u2013": "en-dash: usa il trattino breve, anche negli intervalli numerici (dal 2026-08-01)",
    "\u2018": "apice curvo di apertura: usa l'apice dritto",
    "\u2019": "apice curvo di chiusura: usa l'apice dritto",
    "\u201c": "doppio apice curvo di apertura: usa l'apice dritto",
    "\u201d": "doppio apice curvo di chiusura: usa l'apice dritto",
    "\u00a0": "spazio insecabile: usa lo spazio normale",
    "\u200b": "spazio a larghezza zero: togli",
    "\ufeff": "BOM: togli",
    "\u00b4": "accento acuto isolato: usa l'apice dritto",
}
# Caratteri che sono una PREFERENZA del titolare sui testi, non una regola rigida: si segnalano
# e non fermano mai niente (né un commit, né una scrittura in One AI Memory, né una corsa di
# rules-check). Il caso che li ha separati da `VIETATI`: il server di One AI Memory tronca il
# motivo di una scrittura a 100 caratteri chiudendolo con l'ellissi unicode, e quel titolo di
# commit, che nessun agente ha scritto, fermava `rules-check` di `ai-memory`.
CARATTERI_AVVISA = {
    "\u2026": "ellissi unicode: preferenza del titolare, meglio tre punti",
}
# Intervalli di SIMBOLI ammessi, ricavati da quelli davvero in uso nei file di regole più il
# blocco intero da cui vengono: punteggiatura generale, frecce, operatori matematici, tecnici,
# box drawing, forme, simboli e dingbat, frecce supplementari, simboli misti, emoji, selettori
# di variante, ZWJ. Un carattere fuori da questi non è un errore per forza: è un carattere
# NUOVO, e va dichiarato qui invece di entrare di straforo.
# ⚠️ Il blocco Letterlike Symbols (2100-214F) NON si ammette in blocco: contiene omografi
# veri, che Unicode classifica come lettere maiuscole e che a schermo sono indistinguibili
# dalle latine (U+212A KELVIN SIGN è una 'K', U+212B ANGSTROM SIGN una 'A' con l'anello,
# U+2126 OHM SIGN una omega). Si ammette il solo simbolo in uso, U+2139.
# ⚠️ U+FF0B FULLWIDTH PLUS SIGN si ammette da solo, e non è un vezzo: è il glifo VERO del
# tasto che aggiunge un allegato nei documenti di collaudo (a quel corpo il `+` normale sta
# alto e stretto), quindi la prosa che nomina quel tasto deve poterlo scrivere. Ammesso il
# solo codepoint, non il blocco Halfwidth and Fullwidth Forms, che contiene le latine a
# larghezza intera, cioè omografi perfetti.
# U+2423 OPEN BOX, il simbolo della barra spaziatrice, si ammette da solo dal 2026-10-16: i
# documenti di collaudo lo scrivono con `⌘⇧␣`, e la prosa che nomina quel tasto deve poterlo
# scrivere, come gli altri tasti del Mac del blocco 2300-23FF.
# Il blocco 27F0-27FF, Supplemental Arrows-A, è ammesso dal 2026-10-16: le frecce circolari delle
# voci di rotazione di Aomidori (U+27F2, U+27F3) sono frecce come le altre, e nessuna regola le
# vieta; mancava solo l'intervallo, e il brief le aveva respinte.
# U+20AC EURO SIGN si ammette da solo dal 2026-11-08: la tessera di RoccoHub scrive `Extra: <x> €`
# per sua richiesta, e la prosa che la descrive deve poterlo scrivere. Non il blocco Currency
# Symbols intero, che a questo repo non serve.
SIMBOLI_OK = [
    (0x00A1, 0x00BF), (0x00D7, 0x00D7), (0x00F7, 0x00F7), (0xFF0B, 0xFF0B), (0x2423, 0x2423),
    (0x20AC, 0x20AC),
    (0x2000, 0x206F), (0x2139, 0x2139), (0x2150, 0x218F), (0x2190, 0x21FF),
    (0x2200, 0x22FF), (0x2300, 0x23FF), (0x2460, 0x24FF), (0x2500, 0x257F),
    (0x25A0, 0x25FF), (0x2600, 0x27BF), (0x27F0, 0x27FF), (0x2900, 0x297F), (0x2B00, 0x2BFF),
    (0xFE00, 0xFE0F), (0x1F000, 0x1FAFF), (0x200D, 0x200D),
]

# ── Il riquadro fisso del brief: una sorgente, una copia ──
# Il brief di consegna apre con un riquadro di istruzioni che la skill `handoff` prescrive di
# conservare verbatim. Fino al 2026-07-30 quella prescrizione era una raccomandazione a chi
# scriveva, e nessuno poteva accorgersi se la skill cambiava e il riquadro restava indietro:
# nella skill non c'era il testo, c'era un segnaposto, quindi non esistevano due stringhe da
# confrontare. Ora il testo vive UNA volta sola nella skill, fra i marcatori qui sotto, e il
# brief ne porta la copia fra gli stessi marcatori: il confronto è una macchina, non un
# ricordo. ⚠️ Chi modifica il riquadro tocca la SORGENTE e ricopia; l'ordine inverso funziona
# ma perde la ragione per cui la sorgente è una.
MARCATORI = ("<!-- brief-intro:inizio -->", "<!-- brief-intro:fine -->")
INTRO_SORGENTE = TOOLS / ".agents/skills/handoff/SKILL.md"
INTRO_COPIA = TOOLS / ".memo/LATEST.md"

# ── Il lessico: le formule bandite e il registro ──
# ⚠️⚠️ NASCE PERCHÉ LA PROSA NON È BASTATA, e la misura è di una giornata sola: il 2026-09-03
# alle 03:27 sono state bandite in `Roccobot.md` due formule ('sollevare' per un errore, e la
# coda che dichiara quello che NON si è fatto); alle 11 le ho riscritte tutte e due, in file
# che erano stati appena bonificati. Nel frattempo la conversazione era stata compattata, cioè
# il testo delle regole non era più in scena: una regola che vive solo come prosa dipende dal
# fatto che quella prosa sia sotto gli occhi nel momento in cui si scrive, e la compattazione
# toglie esattamente quello.
# ⚠️ I divieti che NON sono più tornati sono quelli con una macchina dietro: i trattini lunghi
# e gli omografi non ricompaiono da quando questo script li blocca. Non è una questione di
# quante regole ci sono, ma di quali hanno un controllo. Quindi il rimedio per questa famiglia
# è qui e non in un'altra riga di prosa.
# ⚠️ DUE CANALI E NON UNO, e la ragione è il rumore: una formula che ha anche un uso legittimo
# (`a occhio` nel senso di 'allineamento ottico', `esce` nel senso di 'uscire da un luogo')
# non può bloccare un commit, o il presidio viene disattivato in due giorni. Quelle bloccano
# solo dove la forma è inequivocabile, e per il resto avvisano.
# ⚠️⚠️ REGOLE RIGIDE E PREFERENZE (regole universali 7.70): una formula è una preferenza di
# registro del titolare, e una preferenza si segnala e non ferma mai niente. Per sua scelta resta
# rigida la sola contrazione 'sta/'sto (`FORMULE_BLOCCA`); le formule di `FORMULE_PREFERENZE`,
# scritte qui sotto coi loro casi misurati, entrano tutte nel canale che avvisa. I commenti che
# dicono 'blocca' raccontano dove la forma è inequivocabile, non che oggi fermi un commit.
MOTIVO_RESA = ("'niente da fare' in italiano vuol dire 'non c'è rimedio': apre un resoconto "
               "di routine con una nota di resa. Non si scrive nessuna formula al suo posto, "
               "si dice il fatto")
FORMULE_PREFERENZE = [
    # ⚠️⚠️ IL SENSO FISICO DI `sollevare` È LEGITTIMO e non si tocca: 'sollevare una colonna
    # a piena altezza', 'la firma restava sollevata'. Il divieto riguarda l'errore, quindi la
    # forma si riconosce dalla parola che le sta accanto. Senza questo vincolo il controllo
    # segnalerebbe due note di grafica corrette, e un presidio che sbaglia in quel verso viene
    # disattivato.
    (re.compile(r"\bsollev\w*\b[^.;]{0,30}?\b(error\w*|eccezion\w*|exception)\b", re.I),
     "'sollevare' per un errore: va in errore, dà errore, fallisce, lo rifiuta"),
    # La correzione dell'utente del 2026-10-15 su una nota di Aomidori (l'orientamento EXIF di
    # una foto): la parola non ha un uso legittimo nel nostro italiano, quindi blocca ovunque.
    (re.compile(r"\borientazion[ei]\b", re.I),
     "'orientazione' non si usa: si dice orientamento"),
    # Una preferenza scritta in `Roccobot.md` da mesi e senza un controllo: il 2026-10-15 la
    # parola è tornata in chat, e l'utente l'ha corretta. La regola dice mai, quindi blocca ovunque.
    (re.compile(r"\bcentragg(?:io|i)\b", re.I),
     "'centraggio' non si usa: si dice centratura"),
    # Lo stesso giorno, la correzione su un documento di feedback pubblicato: nel web si dice
    # online, e in italiano `in linea` è chi si può raggiungere in chat o in chiamata. Blocca
    # solo accanto al documento di feedback, dove nel corpus c'era cinque volte su cinque; gli
    # altri sensi della locuzione (in linea con, codice in linea, sulla stessa riga) sono di
    # casa, e per il resto c'è l'avviso fra le forme ambigue.
    # Il punto di una versione (`2.00`) non chiude la frase, e il tratto lo deve attraversare;
    # un backtick invece lo chiude, perché da lì la forma è citata.
    (re.compile(r"\b(?:DF|document[oi] di feedback)\b(?:[^.;\n`]|(?<=\d)\.(?=\d)){0,40}?"
                r"\bin linea\b(?!\s+(?:con|di)\b)", re.I),
     "un documento pubblicato è online: in italiano 'in linea' è chi si raggiunge in chat "
     "o in chiamata"),
    # ⚠️⚠️ IL CONNETTIVO NON DECIDE NIENTE, E QUESTA RIGA LO HA IMPARATO A PROPRIE SPESE: la
    # forma vietata era scritta con `invece di`, e il 2026-09-04 è rientrata come `invece che
    # decisa a occhio`, cioè la stessa coda con l'altra congiunzione. Il divieto sta sul MODO
    # SCARTATO che segue, quindi le due congiunzioni si trattano uguali e il participio conta
    # come l'infinito. Ancorare sulla congiunzione avrebbe lasciato aperto un terzo modo di
    # scriverla.
    # ⚠️ `guardare` NON entra in questa lista, ed è una misura: nel corpus `invece di
    # guardare` contrappone due MECCANISMI ('si risale la catena invece di guardare il solo
    # genitore', `Veil.kt`), che è contenuto e non una coda. La coda con quel verbo ha la
    # forma del gerundio, `non guardando`, e sta nella riga qui sotto.
    # ⚠️⚠️ E UN INFINITO PUÒ STARE IN MEZZO, che è il buco per cui la riga non ha visto
    # `guardo il dato invece di rispondere a memoria` (2026-09-18): il modo scartato non è
    # attaccato alla congiunzione, ci si arriva passando per un verbo. Il gruppo opzionale
    # lo assorbe, e resta stretto perché a decidere è sempre la parola DOPO, cioè il modo
    # scartato: `invece di guardare il solo genitore` non combacia, perché là dopo l'infinito
    # non c'è nessun modo di conoscere.
    (re.compile(r"invece (?:di|che) (?:\w+(?:are|ere|ire|arsi|ersi|irsi) )?"
                r"(?:indovinar|indovinat|andare a memoria|a memoria|"
                r"andare a tentativi|ragionarci|crederlo|stimar|stimat|dedurr|dedott|"
                r"decis\w*\s+a occhio|a occhio)", re.I),
     "coda su quello che NON si è fatto: scrivi il metodo (misurato sul file servito, "
     "letto nel sorgente, contato con grep)"),
    # ⚠️ La `e` è OPZIONALE, e il gerundio è la forma che è sfuggita: `, non guardando l'app`
    # non ha nessuna `e` davanti. A tenere la riga onesta è la parola che SEGUE `non`, che
    # nomina un modo di conoscere scartato: senza quel vincolo la riga bloccherebbe qualunque
    # `, non ...`, che in italiano è una struttura corrente e legittima.
    (re.compile(r"\b(?:e )?non (?:a memoria|dedott[oai]|stimat[oai]|a occhio|"
                r"per sentito dire|guardand\w*|indovinand\w*|tirando a indovinare)\b", re.I),
     "coda su quello che NON si è fatto: scrivi il metodo e basta"),
    (re.compile(r"\b(non dedotto|non stimato|non si stima|non tiro a indovinare)\b", re.I),
     "coda su quello che NON si è fatto: scrivi il metodo e basta"),
    # ⚠️⚠️ QUINTA RICADUTA DI 'NIENTE DA FARE', E IL PRESIDIO ARRIVA SOLO ADESSO: quella voce
    # di `Roccobot.md` § '🙂 Formule da non usare' ha quattro giri di rimedi scritti, tutti in
    # prosa, e tutti e quattro hanno ceduto. La riga qui è l'unica cosa che non era ancora
    # stata provata. ⚠️ COPRE I SINONIMI, perché il divieto è sul SENSO ('non c'è rimedio'
    # messo in apertura di un resoconto di routine) e la quarta ricaduta è stata proprio
    # 'Nulla da fare': una tabella che nomina una stringa si aggira senza accorgersene.
    # ⚠️ Le QUATTRO ALTERNATIVE SUE restano fuori dal controllo e devono restarne fuori
    # ('Niente da segnalare', 'Niente di nuovo', 'Niente di rilevante', 'Operazioni di
    # routine'): il divieto è su `da fare`, non su `niente`.
    # ⚠️⚠️ E VUOLE L'INIZIO DI FRASE, perché il senso legittimo è il più frequente del corpus:
    # `niente da fare` con un verbo davanti vuol dire 'non ha scopo' ed è italiano corretto
    # ('un tastino che lo apre non ha più niente da fare'). Misurato: 12 occorrenze sui tre
    # repo, tutte e 12 di quel tipo. Bloccarle sarebbe il rumore che spegne il canale, e il
    # criterio sta in `Roccobot.md` § '🙂 Formule da non usare'. La formula vietata è il
    # gruppo NUDO che apre una frase, senza soggetto e senza verbo: quella non ha nessun uso
    # legittimo in un resoconto.
    # ⚠️ Il caso in cui la formula apre la RIGA sta in `FORMULE_BLOCCA_IN_APERTURA`, che ha
    # bisogno di un dato che qui non si ha: se quella riga apre davvero una frase.
    (re.compile(r"[.!?]\s+(?:niente|nulla) da fare\b", re.I), MOTIVO_RESA),
    (re.compile(r"\broba\b", re.I),
     "'roba' è colloquiale: cose, contenuto, materiale, file"),
    # ⚠️⚠️ IL SENSO SPAZIALE DI `starci` È ITALIANO CORRETTO, e distinguerlo è la sola cosa
    # che rende questa riga utilizzabile: 'nella cella non ci sta la parola' vuol dire che non
    # entra, ed è giusto; 'sotto AIV/ ci sta un solo APK' vuol dire 'c'è', ed è colloquiale.
    # Il discrimine è la NEGAZIONE e le parole che accompagnano la misura: il senso spaziale
    # è quasi sempre negato ('non ci sta') o accompagnato ('ci sta dentro', 'a stento',
    # 'appena'). Senza questa distinzione il controllo bloccherebbe una frase corretta, e un
    # presidio che sbaglia in quel verso viene disattivato in due giorni.
    (re.compile(r"(?<!non )\bci st(?:a|anno)\s+(?!dentro|a stento|appena|bene)"
                r"(?:un|uno|una|il|lo|la|i|gli|le|dei|delle|degli)\b", re.I),
     "'ci sta' per 'c'è' è colloquiale: c'è, ci sono, resta, vive"),
    # ⚠️ `subito` NON è un participio, e senza questa esclusione sembra tale: la forma
    # legittima 'una funzione che esce subito' (cioè ritorna presto) finiva segnalata come
    # `esce` per `risulta`. Trovato in `earthsea/top/index.html`, dove la frase era corretta.
    (re.compile(r"\besce\s+(non |NON |già |comunque )?(?!subito\b)[a-zA-Zà-ù]+"
                r"(ato|ata|ati|ate|ito|ita|iti|ite|uto|uta)\b"),
     "'esce' per 'risulta': risulta, viene, si ottiene"),
    # ⚠️⚠️ `stare` PER `essere` (2026-09-07), E IL PRESIDIO ARRIVA DOPO UNA BONIFICA COMPLETA:
    # il 2026-09-06 quella forma è stata corretta in 412 punti su tutti e quattordici i file di
    # regole, e il giorno dopo era rientrata in cinque, scritta in tre commit diversi dello
    # stesso giorno. Cioè la bonifica non protegge niente: era la voce più grande delle quattro
    # cadute di lingua segnalate dall'utente, e la sola senza una macchina dietro.
    # ⚠️⚠️ L'AVVERBIO DI LUOGO PURO BLOCCA, LA PREPOSIZIONE AVVISA, e la divisione è misurata
    # sul corpus: `sta qui`, `sta sotto`, `sta accanto` non hanno nessun uso legittimo per dire
    # dove una cosa è collocata, mentre `sta in` e `sta su` ne hanno parecchi che sono stato
    # vero ('sta in coda', 'sta in primo piano') o capienza ('ci sta su una riga'). Le prime
    # bloccano, le seconde stanno in `FORMULE_AVVISA`.
    # ⚠️ La particella `ci` ESCLUDE, perché con lei il verbo dice 'entrarci' ed è italiano
    # corretto: quel senso lo governa già la riga di `ci sta` qui sopra, che distingue la
    # capienza dal `c'è` colloquiale. Senza questo vincolo le due righe si pesterebbero i piedi.
    (re.compile(r"(?<!ci )\bst(?:a|anno)\s+(?:qui|là|lì|accanto|dentro|sopra|sotto|"
                r"davanti|dietro|in cima|in fondo|a destra|a sinistra)\b", re.I),
     "'stare' per 'essere' dove una cosa è collocata: è qui, vive qui, va sotto"),
    # ⚠️⚠️ IL VERBO DEI DENTI IN SENSO FIGURATO (2026-09-08), E IL PRESIDIO ARRIVA ALLA SESTA
    # RICADUTA. La voce di `Roccobot.md` § '🙂 Formule da non usare' dichiarava che nessun
    # controllo automatico poteva prendere questo caso, perché le prime cinque volte la forma
    # era caduta in chat. La sesta è caduta nei FILE, e da lì è entrata in nove punti dei tre
    # repository: le regole delle prove, tre KDoc del banco, il brief e due note di Terramare.
    # Quella dichiarazione resta vera per la chat e non lo è più per i file, che sono
    # esattamente quello che questo script guarda.
    # ⚠️ IL SENSO LETTERALE NON ESISTE IN QUESTO CORPUS (nessuno di questi file parla di
    # denti), quindi le forme del verbo non hanno bisogno di guardie e `rimordere` entra con
    # loro, perché è la forma della quarta ricaduta.
    # ⚠️⚠️ MA IL PARTICIPIO VUOLE L'AUSILIARE, e senza quel vincolo la riga farebbe rumore
    # dove il corpus ha ragione: `morso` è anche un sostantivo, e nelle fonti tolkieniane di
    # 'I Grandi di Arda' i morsi dei lupi e dei draghi sono attestati alla lettera. Un
    # presidio che segnala una citazione del canone viene disattivato in due giorni.
    # ⚠️⚠️ E LE DESINENZE SI ELENCANO INVECE DI SCRIVERE `\w*`, PERCHÉ IL CANONE HA UN
    # TOPONIMO CHE COMINCIA COSÌ: la prima stesura di questa riga ha segnalato **Mordor** in
    # `JRRT.md`, cioè un nome proprio attestato, che è il genere di rumore per cui un presidio
    # viene disattivato. Trovato lanciando il verificatore, non leggendolo.
    (re.compile(r"\b(?:ri)?mord(?:e|i|o|ono|eva|evi|evo|evano|ere|esse|essi|essero|endo|"
                r"ente|enti|iamo|ete|erà|eranno|erebbe|erebbero|erei)\b|"
                r"\b(?:ha|hanno|aveva|avevano|avesse|avessero|avrebbe|"
                r"avrebbero)\s+(?:ri)?morso\b", re.I),
     "il verbo dei denti in senso figurato: una prova FALLISCE col difetto rimesso, un "
     "limite si applica o riguarda un caso, un errore si è ripetuto"),
]
# La sola formula rigida, per scelta del titolare.
FORMULE_BLOCCA = [
    # ⚠️⚠️ `'sta`/`'sto` PER `questa`/`questo` (2026-09-05), CON DUE GUARDIE, E SENZA LA
    # SECONDA IL CONTROLLO BLOCCA TESTO CORRETTO. La prima vuole uno spazio e una lettera dopo:
    # senza, il pattern prenderebbe la stringa `'sto'` di un sorgente, dove l'apostrofo di
    # chiusura è sintassi. La seconda esclude il VERBO `sto`/`sta`, perché un apostrofo che
    # APRE una citazione ha la stessa forma della contrazione: `dice 'sto usando il valore di
    # fabbrica'` è italiano corretto, e sta in `userscripts/CLAUDE.md`. A distinguerli è la
    # parola dopo: la contrazione regge un NOME, il verbo un gerundio o un avverbio.
    (re.compile(r"'st[ao]\s+(?!(?:per|bene|male|qui|qua|così|ancora|sempre|solo|già)\b"
                r"|[a-zà-ù]+(?:ando|endo)\b)[a-zà-ù]", re.I),
     "'sta/'sto per 'questa/questo' è una contrazione colloquiale: quest'ultima, questo"),
]
# ⚠️⚠️ QUESTA TABELLA VALE SOLO DOVE LA RIGA APRE UNA FRASE, e il perché sta sul calcolo di
# `apre` in `formula_defects`: una forma vietata **in apertura** non si può cercare in una riga
# presa da sola, perché una frase legittima spezzata a capo comincia la riga senza aprire
# niente. Chi ne aggiunge una la ancori con `^`.
# Preferenza come le altre (regole 7.70): avvisa anche quando apre la frase.
FORMULE_AVVISA_IN_APERTURA = [
    (re.compile(r"^\s*(?:[-*>|]\s*)?(?:niente|nulla) da fare\b", re.I), MOTIVO_RESA),
]
FORMULE_AVVISA = [
    # ⚠️⚠️ I DUE PUNTI AVVISANO INVECE DI BLOCCARE, e la ragione è una misura: in un commento
    # di codice `: niente da fare` vuol dire 'non c'è lavoro da fare' ed è il senso
    # legittimo ('già al limite: niente da fare', `DIVRoccobot.user.js`). Dopo un punto la
    # formula non ha nessun uso legittimo e blocca; dopo i due punti si guarda e si decide.
    (re.compile(r":\s+(?:niente|nulla) da fare\b", re.I), MOTIVO_RESA),
    # ⚠️ `è in linea` avvisa e non blocca: una pagina pubblicata è online, ma due pulsanti
    # possono essere in linea, cioè sulla stessa riga, e la frase da sola non lo dice.
    (re.compile(r"\b(?:è|sono|era|erano|sarà|saranno|mess[oaie])\s+in linea\b"
                r"(?!\s+(?:con|di)\b)", re.I),
     "se è pubblicato si dice online: in italiano 'in linea' è chi si raggiunge in chat o in "
     "chiamata (legittimo per due cose sulla stessa riga)"),
    (re.compile(r"\bci st(?:a|anno)\s+bene\b", re.I),
     "'ci sta bene' è colloquiale nel senso di 'è appropriato' (legittimo nel senso "
     "spaziale: il numero ci sta bene nella cella)"),
    # ⚠️ `a occhio` DA SOLO NON SI SEGNALA, ed è una misura e non una clemenza: sui due repo
    # ricorre 16 volte, e tutte e 16 nel senso corretto di 'senza strumenti, per valutazione
    # visiva' ('lo ha trovato il banco di prova, non la lettura a occhio'). Un controllo che
    # sbaglia su tutte le occorrenze del corpus non è severo: è rumore, e il rumore fa
    # spegnere il canale. Resta segnalato quello che vale davvero 'circa', cioè la forma
    # estesa e quella seguita da una quantità.
    (re.compile(r"\ba occhio e croce\b|\ba occhio\s+(?:circa|sono|fanno|una|un|due|tre|"
                r"quattro|cinque|dieci|\d)", re.I),
     "'a occhio' per 'approssimativamente' è colloquiale: circa, dell'ordine di, "
     "una stima di (legittimo nel senso ottico: verificato a occhio, non misurato)"),
    # ⚠️ `senza un telefono` vuole la NEGAZIONE che segue, perché da sola quella forma ha un
    # uso legittimo e in casa c'è: `SvgClean.refine` è pura, quindi 'si può provare senza un
    # file, senza un contesto e senza un telefono' è un pregio della funzione, non una scusa.
    # La scusa è sempre 'senza un telefono NON posso', ed è quella che si segnala.
    # ⚠️ Le varianti con l'accento scritto all'apostrofo NON si elencano qui, e non è una
    # dimenticanza: quella grafia la blocca già il controllo sugli accenti, quindi metterla
    # anche in queste espressioni sarebbe una seconda fonte da tenere allineata.
    (re.compile(r"\bnon (?:c'è|ho|abbiamo|si ha) un telefono\b|"
                r"\bsenza un telefono\s+non\b|\bnon l'ho potuto riprodurre\b", re.I),
     "il collaudo lo fa l'utente per patto: non si ripete (`Roccobot.md` § '🔁 Il giro del "
     "collaudo'). Si nomina UNA incognita specifica, non la mancanza di un telefono"),
    # ⚠️⚠️ `uscire` PER UNA COSA CANCELLATA AVVISA E NON BLOCCA, e la ragione è che il verbo ha
    # qui l'uso più legittimo di tutti: una VERSIONE esce, ed è il modo in cui si parla di ogni
    # rilascio ('la 1.69 è uscita'). A distinguerli è solo il soggetto, quindi il pattern lo
    # nomina invece di guardare il verbo, e il giudizio resta a chi legge la riga.
    (re.compile(r"\b(?:file|note|voce|voci|riga|righe|commento|commenti|tappa|tappe)\b"
                r"[^.\n]{0,30}?\b(?:è|sono)\s+uscit[oaie]\b", re.I),
     "'uscire' per una cosa cancellata è la famiglia di 'esce': non c'è più, "
     "è stata cancellata, è stata tolta (legittimo per una versione che si pubblica)"),
    # ⚠️ La metà che AVVISA di `stare` per `essere`: vedi la riga che blocca, in
    # `FORMULE_BLOCCA`. Qui il complemento è una preposizione, e gli stati veri si escludono
    # per nome perché sono di casa: un'app `sta in primo piano`, un run `sta in coda`, una
    # regola `sta in vigore`. Quello che resta da guardare è la collocazione ('il perché sta
    # nella voce sul velo') e la capienza senza particella ('le tre righe stanno su una riga').
    (re.compile(r"(?<!ci )\bst(?:a|anno)\s+(?!in piedi|in silenzio|in guardia|in equilibrio|"
                r"in ascolto|in attesa|in pausa|in primo piano|in coda|in scena|in vigore|"
                r"in errore|in mezzo|in bilico)"
                r"(?:in|nel|nella|nello|nei|negli|nelle|sul|sulla|sullo|sui|sugli|sulle|su|"
                r"presso|fra|tra)\b", re.I),
     "'stare' per 'essere' dove una cosa è collocata: è in, vive in, si trova in "
     "(legittimo per uno stato: sta in coda, sta in primo piano)"),
    # ⚠️ Il gerundio e `sta per` ESCLUDONO, perché là il verbo è un ausiliare e non dice dove
    # una cosa è: `dove sta andando il lavoro` è italiano corretto e vive in `Roccobot.md`.
    (re.compile(r"\bdove st(?:a|anno)\s+(?![a-zà-ù]+(?:ando|endo)\b|per\b)", re.I),
     "'dove sta' per 'dov'è': dov'è il cursore, in che punto è"),
    # ⚠️⚠️ L'ACCENTO CHE MANCA DEL TUTTO, e non quello scritto con l'apostrofo, che la lista
    # chiusa qui sopra già blocca (Vaglio, Regole-32, 2026-11-13: in `Roccobot.md` erano rimasti
    # 'piu', 'densita', 'e il giudice', 'Unita', 'ne i vicini'). Avvisa e non blocca, perché un
    # identificatore o un testo in un'altra lingua può avere la stessa forma. L'elenco tiene solo
    # parole che senza accento non esistono in italiano: fuori `meta` (la meta, il testo meta),
    # `unita` (participio di unire), `necessita` (il verbo), `e` e `ne`, che si leggono solo
    # nella frase.
    (re.compile(r"\b(?:piu|perche|poiche|affinche|benche|cioe|puo|gia|cosi|densita|qualita|"
                r"velocita|possibilita|attivita|proprieta|realta|verita|citta)\b", re.I),
     "parola italiana senza l'accento: più, perché, può, già, così, densità e simili (legittimo "
     "se è un identificatore o un'altra lingua)"),
]
# ⚠️ Una formula fra BACKTICK è una CITAZIONE, non un uso, ed è la stessa convenzione con cui
# i trattini lunghi si possono nominare nella regola che li vieta: il divieto, per esistere,
# deve poter scrivere la parola. Chi aggiunge una formula qui la scriva fra backtick anche
# nelle regole, o il controllo bloccherà il file che lo definisce.
FORMULE_ESENTI = (
    # Questo file: la tabella qui sopra contiene per forza le forme che vieta.
    ".memo/scripts/refcheck.py",
    # E le sue prove, che per la stessa ragione le scrivono per vederle respinte.
    ".memo/scripts/test_refcheck.py",
    # E il registro delle deroghe: i testi di UI scelti dall'utente vi si scrivono per intero, con
    # la parola che altrove si vieta (`approved_ui_spans`).
    ".memo/scripts/char-exceptions.json",
)
# ⚠️⚠️ UN FILE CHE È UNA CITAZIONE DA CIMA A FONDO NON SI CONTROLLA, e l'esenzione qui è per
# PEZZO di percorso invece che per suffisso, perché questi file portano una data nel nome.
# I riscontri consegnati dall'utente si archiviano **parola per parola** (`.memo/files/Giro-*.md`,
# il testo del giro come lui l'ha scritto): là dentro ci sono per forza le forme che le regole
# vietano, perché quasi sempre lui le cita per segnalarmele. Normalizzarle falsificherebbe la
# citazione, che è il danno che l'esenzione del corsivo evita nella prosa; qui il corsivo non
# si può usare, perché il file non è prosa mia con dentro le sue parole: è solo le sue parole.
FORMULE_ESENTI_PARTI = (
    ".memo/files/Giro-",
)

RE_MDLINK = re.compile(r"\[[^\]]*\]\(([^)#][^)]*)\)")
# ⚠️ Il nome del file ammette gli SPAZI, e non è pignoleria: fino al 2026-07-30 non li
# ammetteva, e il rimando a `RoccobotOS/Da fare.txt` non è mai stato controllato. Quando
# l'utente ha cancellato quel file, il verificatore ha risposto 'tutto in ordine' con un
# rimando morto in casa. Un controllo che non copre un caso non lo dichiara: dice che va tutto
# bene, ed è il modo peggiore di fallire.
RE_PATH = re.compile(r"`([\w./-]+/[\w.-]+(?: [\w.-]+)*\.(?:md|js|json|txt|py|css|html|toml))`")
# ⚠️⚠️ L'APOSTROFO DENTRO UN TITOLO NON CHIUDE LA CITAZIONE, e prima la chiudeva: con
# `'([^']{4,})'` un rimando a '⚙️ Dove va un'impostazione, e chi la deve trovare' veniva letto
# come il titolo '⚙️ Dove va un', che non esiste in nessun file, quindi il verificatore
# segnalava come rotto un rimando corretto. È il sintomo rovesciato già visto due volte con la
# copertura dei file, e taglia fuori una famiglia intera di titoli: quelli con un apostrofo,
# che in italiano sono tanti (`L'inglese dell'app è americano`, `quando un'altra app chiede
# un'immagine`, e altri).
# ⚠️ A distinguere i due casi è quello che SEGUE l'apice: un apostrofo è sempre attaccato a
# una lettera, mentre l'apice che chiude una citazione ha dopo di sé uno spazio, un segno di
# punteggiatura o la fine della riga. Il quantificatore è pigro perché su una riga con due
# citazioni la chiusura giusta è la PRIMA valida, non l'ultima.
RE_SECT = re.compile(r"(?:§|sezione|sezioni)\s*'((?:[^']|'(?=\w)){4,}?)'(?!\w)")
RE_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
# un titolo non deve contenere niente che cambi: date ISO o numeri di versione
RE_VOLATILE = re.compile(r"\d{4}-\d{2}-\d{2}|\bv?\d+\.\d+")


def norm(s):
    """Titolo confrontabile: via emoji, simboli, accenti e maiuscole."""
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = "".join(c for c in s if unicodedata.category(c)[0] in "LN" or c in " -/")
    return " ".join(s.lower().split())


# Prefissi con cui una riga di continuazione comincia in questi file: commento JS, citazione
# markdown, elenco, o solo rientro. Si togliono prima di ricucire, o finirebbero dentro il
# titolo citato.
RE_CONT = re.compile(r"^\s*(?://+\s*|>\s*|[-*]\s+)?")


def sect_refs(righe, i, max_cont=2):
    """I rimandi a sezione che cominciano sulla riga `i`, anche se vanno A CAPO.

    ⚠️⚠️ ESISTE PERCHÉ IL CONTROLLO RIGA-PER-RIGA TACEVA: `RE_SECT` girava su una riga
    sola, quindi un rimando spezzato dal ritorno a capo NON veniva controllato affatto, e
    il verificatore rispondeva 'tutto in ordine'. Misurato il 2026-08-23 su un rimando di
    `earthsea/top/dati.js` che puntava a una sezione RINOMINATA: passato liscio. In questi
    file le righe si fermano a ~100 caratteri, quindi un rimando a capo è la norma, non
    il caso raro. È la stessa lezione del commento su `RE_PATH` qui sopra: un controllo
    che non copre un caso non lo dichiara, dice che va tutto bene.
    """
    line = righe[i]
    fuori = RE_SECT.findall(line)
    # Apertura senza chiusura sulla stessa riga: si ricuce con le righe dopo.
    apre = re.search(r"(?:§|sezione|sezioni)\s*'((?:[^']|'(?=\w))*)$", line)
    if apre:
        pezzi = [apre.group(1)]
        for j in range(i + 1, min(i + 1 + max_cont, len(righe))):
            testo = RE_CONT.sub("", righe[j])
            # Come sopra: chiude l'apice che NON è seguito da una lettera.
            chiude = re.search(r"'(?!\w)", testo)
            fine = chiude.start() if chiude else -1
            if fine != -1:
                pezzi.append(testo[:fine])
                intero = " ".join(p.strip() for p in pezzi if p.strip())
                if len(intero) >= 4:
                    fuori.append(intero)
                break
            pezzi.append(testo)
    return fuori


def titolo_sopra(righe, i):
    """Il titolo Markdown più vicino sopra la riga `i` (indice da 0), o '' se non ce n'è.

    Nel brief è il titolo della voce (`### AIV: ...`), nelle regole quello della sezione: dice
    di quale progetto parla una riga che non lo nomina. Le righe dentro un blocco di codice
    non contano, perché là `# ...` è un commento: i recinti si contano risalendo, e un titolo
    vale solo con un numero pari di recinti fra lui e la riga.
    """
    recinti = 0
    for j in range(i - 1, -1, -1):
        riga = righe[j]
        if riga.lstrip().startswith("```"):
            recinti += 1
        elif recinti % 2 == 0 and RE_HEADING.match(riga):
            return riga
    return ""


def cita_aiv(righe, i, intorno=2):
    """Vero se il rimando che parte dalla riga `i` parla del repo `AIV`.

    Serve solo quando quel repo NON è agganciato, per distinguere un rimando rotto da uno
    non verificabile. Guarda la riga e le sue vicine perché il nome del repo sta quasi
    sempre nel percorso che precede il `§` (`AIV/CLAUDE.md`, § '...'), e un rimando lungo
    va a capo. ⚠️ Il falso positivo possibile è dichiarato: una riga che nomina AIV per
    altro e cita una sezione davvero inesistente di un altro file passerebbe come non
    verificabile. Costa un difetto non visto in una sessione senza AIV, mentre l'errore
    opposto (trattare per rotto ciò che non si può leggere) blocca ogni commit.
    ⚠️ Dal 2026-11-13 (`Vaglio`, Macchine-13) guarda anche il titolo più vicino
    sopra la riga: una voce del brief nomina il progetto nel titolo e cita i suoi file trenta
    righe più in basso (`docs/Editor.md`, sotto `### AIV: la 8.61`), e quel giorno il percorso
    giusto risultava rotto, perché `docs/` esiste anche nell'hub.
    """
    vicine = righe[max(0, i - intorno):i + intorno + 1] + [titolo_sopra(righe, i)]
    return any("AIV" in r for r in vicine)


def stato_in_repo(p):
    """Lo stato di un percorso scritto col nome del repo davanti, `Roccobot/<repo>/<file>`:
    `None` se `p` non ha quella forma o il repo non è dei nostri, altrimenti 'ok', 'rotto' o
    'assente' (il clone di quel repo non c'è, quindi il percorso è non verificabile).

    ⚠️ Fino al 2026-10-08 un percorso così si cercava come se `Roccobot/` fosse una cartella
    dell'hub, e passava solo perché, con un progetto non clonato, finiva fra i non
    verificabili. Con tutti i repo montati `Roccobot/tools/.memo/LATEST.md`, scritto giusto
    nelle regole di AIV, risultava inesistente e bloccava ogni commit su un file di regole.
    """
    testa, _, coda = p.partition("/")
    repo, _, resto = coda.partition("/")
    if testa != "Roccobot" or not resto:
        return None
    nome = repo.lower()
    if nome == "tools":
        radice = TOOLS
    elif nome == "roccobot.github.io":
        radice = SITO
    elif nome == "aiv":
        radice = AIV
    elif nome == "ai-memory":
        radice = OAM
    else:
        radice = next((r for k, r in PROGETTI.items() if k.lower() == nome), None)
    if radice is None:
        return None
    if not radice.exists():
        return "assente"
    return "ok" if (radice / resto).exists() else "rotto"


# I nomi con cui i testi chiamano un progetto, oltre a quello del repo: il brief e le regole
# scrivono 'Aomidori' o 'Terramare', non `Roccobot/Aomidori`. Senza, il 2026-10-16 `rules-check`
# di `tools`, dove sono clonati solo l'hub e `tools`, dava per inesistenti undici percorsi giusti
# di AIV e di Aomidori (`docs/Feedback-maintenance.md`, `docs/AppStore.md`), ed era rosso su ogni
# commit. Con la maiuscola e a parola intera, perché `arda` minuscolo compare anche altrove.
# ⚠️ Dal 2026-11-13 (`Vaglio`, Macchine-13) ogni progetto di `PROGETTI` ha qui i suoi nomi, e
# Aomidori anche `Aomidroid`, la sua versione per Android, che vive nel suo repo (`android/`).
NOMI_PROGETTI = {"earthsea": ("Terramare",), "arda": ("Arda",), "ratiolab": ("RatioLab",),
                 "CleanSVG": ("CleanSVG",), "ABP": ("ABP",), "RoccobotOS": ("RoccobotOS",),
                 "Aomidori": ("Aomidori", "Aomidroid"), "userscripts": ("userscript", "userscripts"),
                 "cheparolae": ("Ma che parola è", "cheparolae"), "rocco.bot": ("Roccobot.me", "rocco.bot"),
                 "Haul": ("Haul",), "CraftLook": ("ArtCraft Quick Look", "CraftLook"),
                 "Roccobot": ("profilo GitHub",),
                 "monochromenewtab": ("Monochrome New Tab", "monochromenewtab"),
                 "Difform": ("Difform",), "Nami": ("Nami",)}


def cita_progetto_assente(righe, i, intorno=1):
    """Vero se il rimando che parte dalla riga `i` nomina il repo di un progetto che questa
    sessione non monta (`Roccobot/earthsea`, e gli altri di `PROGETTI`), o il progetto col nome
    di `NOMI_PROGETTI`. Stesso criterio di `cita_aiv`, titolo più vicino sopra la riga compreso:
    un percorso davvero sbagliato in una riga che nomina quel progetto passa come non
    verificabile, e lo vede la sessione che ha il repo."""
    vicine = righe[max(0, i - intorno): i + intorno + 1] + [titolo_sopra(righe, i)]
    assenti = [n for n, r in PROGETTI.items() if not r.exists()]
    nomi = [re.compile(rf"\b{re.escape(a)}\b") for n in assenti for a in NOMI_PROGETTI.get(n, ())]
    return any(f"Roccobot/{n}" in r for r in vicine for n in assenti) \
        or any(nome.search(r) for r in vicine for nome in nomi)


def variants(title):
    """Il titolo intero e le sue forme troncate, che i rimandi citano di norma.

    Un rimando abbrevia: 'Test e verifiche' per 'Test e verifiche (siti e app
    web)'. È legittimo e leggibile, quindi il controllo lo accetta invece di
    imporre la citazione per esteso.
    """
    out = {norm(title)}
    for sep in (" (", ": ", " -> ", " → "):
        if sep in title:
            out.add(norm(title.split(sep)[0]))
    return out


def etichetta(ch):
    """Come si nomina il reperto: per codepoint se è un carattere, fra apici se è una parola.

    Serve perché il controllo sugli accenti segnala una PAROLA (`perché`), non un carattere,
    e `ord()` su due lettere va in errore: la prima versione del controllo è morta
    esattamente lì."""
    return f"U+{ord(ch):04X} {ch!r}" if len(ch) == 1 else repr(ch)


# ⚠️ L'impalcatura dei commenti di codice: `//`, `/*`, `/**`, `*/` e l'asterisco di
# continuazione di un KDoc o di un JSDoc. Si cancella PRIMA di cercare il corsivo, perché là
# l'asterisco è sintassi e non enfasi.
RE_IMPALCATURA = re.compile(r"^([ \t]*)(?://+|/\*+|\*+/|\*+)([ \t]?)")
RE_FINE_COMMENTO = re.compile(r"\*+/[ \t]*$")


def _senza_impalcatura(riga):
    """La riga con l'impalcatura del commento sostituita da spazi (le colonne non si muovono)."""
    m = RE_IMPALCATURA.match(riga)
    if m:
        riga = " " * m.end() + riga[m.end():]
    m = RE_FINE_COMMENTO.search(riga)
    if m:
        riga = riga[:m.start()] + " " * (len(riga) - m.start())
    return riga


def libere_di(paragrafo):
    """Le colonne libere di un paragrafo: `{numero di riga: set di colonne}`.

    Libere vuol dire FUORI dal codice inline e fuori dalle citazioni in corsivo. Le esclusioni
    sono due, entrambe necessarie:
    - i **backtick**, perché un divieto per esistere deve poter nominare la forma che vieta;
    - il **corsivo a un asterisco**, che in questi file è la convenzione con cui si riportano
      le parole dell'utente **verbatim**.
    ⚠️⚠️ LA SECONDA NON È UNA COMODITÀ: le parole dell'utente non sono un difetto di chi
    scrive, e un controllo che le segnalasse chiederebbe di **falsificare una citazione**, che
    è un danno molto peggiore di un colloquialismo. Il grassetto a due asterischi invece è
    enfasi nostra, quindi resta sotto controllo. ⚠️ E l'esenzione copre la FEDELTÀ della
    citazione, non la forma citata: dentro le sue parole può esserci un errore mio, e trovarlo
    esente qui non vuol dire che sia lecito altrove (`Roccobot.md` § '🙂 Formule da non usare').

    ⚠️⚠️ SI CERCANO COPPIE, NON UNO STATO APERTO E CHIUSO, e questa è la correzione del
    2026-09-03 dopo che la prima versione ha prodotto un falso negativo enorme. Con uno stato
    che si ribalta a ogni marcatore, un asterisco **spaiato** apre un corsivo che non si chiude
    mai, e da lì in poi il controllo non guarda più niente. Gli asterischi spaiati nel
    codice sono la norma: la moltiplicazione (`a * b`), e sopra tutto l'impalcatura di un
    commento a blocco, dove ogni riga di continuazione ne porta uno. Misurato sul documento di
    collaudo: un `roba` in un commento JavaScript passava indisturbato, e con lui tutto il
    resto del file. Ora un marcatore che non trova il suo compagno **nel paragrafo** è un
    carattere qualunque, e non nasconde nulla.
    ⚠️ Il paragrafo è l'unità giusta perché è quanto può durare al massimo una citazione
    andata a capo: in questi file il testo si spezza a un centinaio di caratteri, quindi le sue
    parole occupano tre o quattro righe, mai due paragrafi.

    Torna gli indici invece di ripulire il testo, così la colonna riportata resta quella vera
    del file.
    """
    testi = [_senza_impalcatura(r) for _, r in paragrafo]
    unito = "\n".join(testi)
    # Le posizioni di inizio di ogni riga dentro `unito`, per tornare a (riga, colonna).
    inizi, acc = [], 0
    for t in testi:
        inizi.append(acc)
        acc += len(t) + 1

    coperto = [False] * len(unito)

    def copri(a, b):
        for k in range(a, min(b, len(unito))):
            coperto[k] = True

    # 1) il codice inline: coppie di backtick
    i = 0
    while i < len(unito):
        if unito[i] == "`":
            j = unito.find("`", i + 1)
            if j < 0:
                break
            copri(i, j + 1)
            i = j + 1
        else:
            i += 1

    # 2) il corsivo a UN asterisco, fuori dal codice: coppie, e il grassetto non conta
    def marcatori():
        k = 0
        while k < len(unito):
            if unito[k] == "*" and not coperto[k]:
                if k + 1 < len(unito) and unito[k + 1] == "*":
                    k += 2
                    continue
                yield k
            k += 1

    # ⚠️⚠️ LE COPPIE SI CERCANO IN UNA FINESTRA DI POCHE RIGHE, e questa è la correzione del
    # 2026-09-18, che nasce da un falso positivo su `rules/Roccobot.md`. Il presupposto scritto
    # qui sopra, cioè che un paragrafo duri quanto una citazione andata a capo, **regge solo
    # dove i paragrafi sono corti**: in un elenco puntato fitto non c'è una riga vuota per
    # centinaia di righe, e là il paragrafo misurato era di **377**. Con l'accoppiamento
    # sequenziale su tutta quella lunghezza, un asterisco spaiato in cima sfasa ogni coppia che
    # segue: un corsivo vero risultava scoperto (falso positivo) e, peggio, tratti di prosa
    # risultavano dentro un corsivo che non c'era, quindi **non venivano controllati affatto**.
    # Quattro righe sono quanto dura una citazione spezzata a cento colonne, che è il numero
    # già dichiarato qui sopra: oltre quella distanza il marcatore torna a essere un carattere
    # qualunque, esattamente come uno spaiato.
    FINESTRA = 4

    def riga_di(pos):
        k = 0
        for k, ini in enumerate(inizi):
            if pos < ini:
                return k - 1
        return k

    aperti = list(marcatori())
    p = 0
    while p + 1 < len(aperti):
        if riga_di(aperti[p + 1]) - riga_di(aperti[p]) > FINESTRA:
            p += 1          # spaiato di fatto: nessun compagno abbastanza vicino
            continue
        copri(aperti[p], aperti[p + 1] + 1)
        p += 2

    fuori = {}
    for (n, riga), inizio, testo in zip(paragrafo, inizi, testi):
        fuori[n] = {c for c in range(len(testo)) if not coperto[inizio + c]}
    return fuori


# Il registro delle deroghe ai caratteri e al lessico. Una costante, così le prove possono dargli un
# registro loro: una prova che legge quello vero si rompe quando cambia il dato, come è successo il
# 2026-10-27, quando la frase con `roba` è uscita dal sito di Aomidori e con lei la sua deroga.
EXCEPTIONS = Path(__file__).with_name("char-exceptions.json")


def approved_ui_spans(text, path):
    """I tratti di testo di UI che l'utente ha scelto parola per parola: `{riga: [(da, a)]}`.

    ⚠️ Nasce con `Parola` (2026-10-19): nella frase d'apertura del sito di Aomidori l'utente ha
    scelto di tenere `roba` (sua scelta R3 del 2026-10-17), e un testo di interfaccia non può
    usare il corsivo che esenta le sue citazioni nei file di regole. La deroga vive nel registro
    `char-exceptions.json`, chiave `ui_texts`, accanto a quella dei caporali e con le stesse
    garanzie: vale nel solo file registrato e dentro il solo testo esatto, quindi una parola
    uguale altrove nello stesso file resta sotto controllo, e una frase riscritta anche di una
    parola perde la deroga. Ogni voce dice chi l'ha scelta e quando.
    """
    if path is None:
        return {}
    path = Path(path)
    path = (path if path.is_absolute() else Path.cwd() / path).resolve()
    manifest = EXCEPTIONS
    entries = json.loads(manifest.read_text(encoding="utf-8")).get("ui_texts", [])
    texts = [e["text"] for e in entries
             if path == (_clone(e["repository"]) / e["path"]).resolve()]
    spans = {}
    for n, riga in enumerate(text.splitlines(), 1):
        for approved in texts:
            start = riga.find(approved)
            while start >= 0:
                spans.setdefault(n, []).append((start, start + len(approved)))
                start = riga.find(approved, start + 1)
    return spans


def formula_defects(text, path=None):
    """Formule bandite e colloquialismi in un testo: (blocca, avvisa).

    Ogni elemento è `(riga, colonna, forma trovata, motivo)`. Vedi `FORMULE_BLOCCA` per il
    perché questo controllo esiste e per il perché ha due canali, e `approved_ui_spans` per i
    testi di UI scelti dall'utente, che non si segnalano.
    """
    if path and (any(str(path).endswith(e) for e in FORMULE_ESENTI)
                 or any(p in str(path) for p in FORMULE_ESENTI_PARTI)):
        return [], []
    approved = approved_ui_spans(text, path)
    blocca, avvisa = [], []
    # Si lavora a PARAGRAFI, perché è l'unità in cui vivono le coppie di marcatori: vedi
    # `libere_di`. Una riga di recinto ``` chiude il paragrafo come una riga vuota.
    paragrafi, corrente = [], []
    for n, riga in enumerate(text.splitlines(), 1):
        if not riga.strip() or riga.lstrip().startswith("```"):
            if corrente:
                paragrafi.append(corrente)
                corrente = []
            continue
        corrente.append((n, riga))
    if corrente:
        paragrafi.append(corrente)

    for paragrafo in paragrafi:
        fuori = libere_di(paragrafo)
        prima = None
        for n, riga in paragrafo:
            libere = fuori[n]
            # ⚠️⚠️ SE QUESTA RIGA APRE UNA FRASE lo sa solo chi ha visto la riga PRIMA, e la
            # tabella lavora riga per riga: senza questo dato una frase legittima spezzata a
            # capo (i file di regole vanno a capo a 100 colonne) sembra una frase nuova, e le
            # forme vietate solo in apertura darebbero un falso positivo a ogni andata a capo.
            # Misurato: `CleanSVG/CLAUDE.md` diceva 'in un file di disegno non hanno / niente
            # da fare' e veniva segnalato. Le tre ancore ammesse sono la prima riga del
            # paragrafo, un terminatore di frase in coda alla riga prima, e un elenco.
            apre = (prima is None
                    or prima.rstrip().endswith((".", "!", "?", ":", ";"))
                    or riga.lstrip()[:1] in ("-", "*", ">", "|"))
            prima = riga
            tabelle = [(FORMULE_BLOCCA, blocca), (FORMULE_PREFERENZE, avvisa), (FORMULE_AVVISA, avvisa)]
            if apre:
                tabelle.append((FORMULE_AVVISA_IN_APERTURA, avvisa))
            for tabella, dove in tabelle:
                # ⚠️ I doppioni si scartano: due forme della stessa famiglia possono coprire
                # lo stesso pezzo di riga ('e non dedotto' contiene 'non dedotto'), e
                # segnalarlo due volte fa credere a due difetti dove ce n'è uno. Si tiene il
                # primo che copre quel tratto, cioè il più esteso, perché le tabelle sono
                # in quest'ordine.
                presi = []
                for rx, motivo in tabella:
                    for m in rx.finditer(riga):
                        if m.start() not in libere:
                            continue
                        if any(a <= m.start() and m.end() <= b for a, b in approved.get(n, ())):
                            continue
                        if any(a <= m.start() < b for a, b in presi):
                            continue
                        presi.append((m.start(), m.end()))
                        dove.append((n, m.start() + 1, m.group(0), motivo))
    blocca.sort(key=lambda x: (x[0], x[1]))
    avvisa.sort(key=lambda x: (x[0], x[1]))
    return blocca, avvisa


def approved_quote_positions(text, path):
    """Return only delimiter positions belonging to explicitly registered source quotes.

    Paths and quote text are both required. Whitespace reflow is harmless, but changing
    even one word creates a new, unapproved quote. Other punctuation rules still apply.
    """
    if path is None:
        return set()
    path = Path(path).resolve()
    manifest = EXCEPTIONS
    entries = json.loads(manifest.read_text(encoding="utf-8"))["quotes"]
    allowed = set()
    for entry in entries:
        repo = _clone(entry["repository"])
        if repo is not None and path == (repo / entry["path"]).resolve():
            allowed.add(" ".join(entry["quote"].split()))
    positions = set()
    for match in re.finditer(r"\u00ab[^\u00ab\u00bb]*\u00bb", text):
        if " ".join(match.group().split()) in allowed:
            for offset in (match.start(), match.end() - 1):
                line = text.count("\n", 0, offset) + 1
                col = offset - text.rfind("\n", 0, offset)
                positions.add((line, col))
    return positions


def feedback_label_lines(text, path):
    """Line numbers of the label texts in a feedback document's source (`docs/Feedback.md`).

    A label of the `## Etichette testuali` section is the exact interface text the app will show,
    and there the single ellipsis character stays, as the system convention wants (`Roccobot.md`,
    § 'Caratteri', exception of 2026-10-11 and the rule of 2026-10-15 on feedback documents).
    Only the text lines count: the `###` heading that names and describes a label is prose.
    Until 2026-11-22 (card Puntini) the rule-file check refused the character there too.
    """
    if path is None or Path(path).name != "Feedback.md":
        return set()
    lines, inside = set(), False
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            inside = line.strip() == "## Etichette testuali"
        elif inside and line.strip() and not line.startswith("#"):
            lines.add(n)
    return lines


def char_defects(text, path=None):
    """Difetti di carattere che bloccano: [(riga, colonna, carattere, motivo)]."""
    return _char_scan(text, path)[0]


def _char_scan(text, path=None):
    """Caratteri fuori regola in un testo: (rigidi, preferenze), liste di (riga, colonna, carattere, motivo).

    Le preferenze (regole universali 7.70) sono l'ellissi unicode, il '+' fra due lettere e il
    carattere non previsto: si segnalano in `char_warnings` e non bloccano.

    Traccia il contesto 'codice' (fence ``` e backtick inline) perché i due divieti hanno
    portata diversa: quello tipografico vale FUORI dal codice, quello sulle lettere non
    latine vale SEMPRE. L'ordine dei casi conta: `VIETATI` si controlla prima degli
    intervalli, perché em-dash ed ellissi cadono dentro un blocco per il resto ammesso.
    """
    out, soft = [], []
    approved = approved_quote_positions(text, path)
    labels = feedback_label_lines(text, path)
    in_fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        in_code = in_fence
        for col, ch in enumerate(line, 1):
            if ch == "`" and not in_fence:
                in_code = not in_code
                continue
            # Un '+' fra due lettere non è mai legittimo fuori dal codice: è un refuso di
            # copia-incolla che prende il posto di un apostrofo (caso reale: 'dell+Aria' in
            # JRRT.md, 2026-08-01). È ASCII, quindi il filtro cp>=128 qui sotto non lo
            # vedrebbe mai: va controllato prima.
            if ch == "+" and not in_code:
                prev = line[col - 2] if col >= 2 else ""
                nxt = line[col] if col < len(line) else ""
                # Due forme legittime, che si riconoscono dal contesto invece di elencare i
                # casi: le scorciatoie da tastiera (Ctrl+L, Cmd+V) dal modificatore a
                # sinistra, e la notazione dei codepoint (U+0435), che queste stesse regole
                # PRESCRIVONO per nominare un omografo. La seconda l'ha trovata il controllo
                # segnalando 'U+F8FF' in un messaggio di commit: un verificatore che boccia
                # la forma che le regole impongono è rotto, non severo.
                mod = re.search(r"(Ctrl|Cmd|Alt|Shift|Fn|Opt|Option|Win|Super|Meta)$",
                                line[:col - 1])
                codepoint = prev == "U" and re.match(r"[0-9A-Fa-f]{4,6}\b", line[col:])
                # La terza forma legittima: il qualificatore BCP-47 delle cartelle di risorse
                # Android, che nomina una lingua con la sua regione. Si riconosce dal
                # GETTONE INTERO e non dai due caratteri intorno, che sono due lettere come
                # in un refuso: comincia per 'b' e porta uno o più sottotag separati.
                # Trovata dal controllo su un messaggio di commit che descriveva una cartella
                # nuova, e valgono le stesse parole del caso qui sopra: un verificatore che
                # boccia la forma che il sistema impone è rotto, non severo.
                gettone = (re.search(r"[A-Za-z0-9+-]*$", line[:col - 1]).group() + "+" +
                           re.match(r"[A-Za-z0-9+-]*", line[col:]).group())
                bcp = re.fullmatch(r"(?:values-)?b(?:\+[A-Za-z0-9]{1,8})+", gettone)
                if prev.isalpha() and nxt.isalpha() and not mod and not codepoint and not bcp:
                    soft.append((n, col, ch, "'+' fra due lettere: refuso da copia-incolla, "
                                            "probabile apostrofo mancato"))
                continue
            cp = ord(ch)
            if cp < 128:
                continue
            nome = unicodedata.name(ch, "?")
            if ch in CARATTERI_AVVISA:
                if not in_code and n not in labels:
                    soft.append((n, col, ch, CARATTERI_AVVISA[ch]))
                continue
            if ch in VIETATI:
                if not in_code and not (ch in "\u00ab\u00bb" and (n, col) in approved):
                    out.append((n, col, ch, VIETATI[ch]))
                continue
            if any(a <= cp <= b for a, b in SIMBOLI_OK):
                continue
            cat = unicodedata.category(ch)
            if cat.startswith("L"):
                if not nome.startswith("LATIN"):
                    out.append((n, col, ch, f"lettera non latina, {nome}: omografo. Nominalo per codepoint"))
                continue
            if cat.startswith("M"):
                out.append((n, col, ch, f"segno combinante, {nome}: usa la forma precomposta"))
                continue
            soft.append((n, col, ch, f"carattere non previsto, {nome}: dichiaralo in SIMBOLI_OK se serve"))
        if not in_fence:
            # Accenti scritti con l'apostrofo: si guarda la riga senza i segmenti inline di
            # codice, dove `è` può essere codice legittimo (una stringa shell, per dire).
            fuori = re.sub(r"`[^`]*`", "", line)
            for m in RE_ACCENTATE.finditer(fuori):
                sbagliata = m.group(0)
                giusta = ACCENTATE[m.group(1).lower()]
                out.append((n, line.find(sbagliata) + 1, sbagliata,
                            f"accento scritto con l'apostrofo: si scrive '{giusta}'"))
            for m in RE_ACCENTO_SBAGLIATO.finditer(fuori):
                out.append((n, line.find(m.group(0)) + 1, m.group(0),
                            f"accento su una parola che non lo vuole: {ACCENTO_SBAGLIATO[m.group(0)]}"))
    return out, soft


def char_warnings(text, path=None):
    """Caratteri che sono preferenze del titolare: [(riga, colonna, carattere, motivo)].

    È la corsia che NON blocca, accanto a `char_defects`: l'ellissi unicode (esente nelle righe
    delle etichette dei documenti di collaudo), il '+' fra due lettere e il carattere non previsto.
    """
    return _char_scan(text, path)[1]


def accent_warnings(text):
    """Avvisi che NON bloccano: [(riga, reperto, motivo)].

    Le due famiglie morfologiche e le cinque apocopi ambigue. Vivono qui e non in
    `char_defects` perché quella funzione alimenta controlli che bloccano, e mescolare i due
    gradi renderebbe impossibile bloccare l'uno senza bloccare l'altro. Il valore di questa
    corsia non è impedire il commit: è RENDERE VISIBILE un errore che oggi nessuno vede,
    perché nessun presidio guarda i sorgenti.
    """
    out = []
    in_fence = False
    for n, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        fuori = re.sub(r"`[^`]*`", "", line)
        for m in re.finditer(r"(?<![\w'])([a-zà-ÿ]{1,3})'(?![A-Za-zÀ-ÿ0-9])", fuori, re.I):
            w = m.group(1).lower()
            if w in APOCOPI_OK or w not in AMBIGUE:
                continue
            out.append((n, m.group(0), "apostrofo legittimo SE è imperativo (`da' retta`), "
                                      f"da correggere se è indicativo (`{AMBIGUE[w]}`): guarda la frase"))
        for pat, fam in ((FAM_TA, "nome in -tà/-ità"), (FAM_RA, "futuro in -rà")):
            for m in pat.finditer(fuori):
                w = m.group(1).lower()
                if w in ACCENTATE or w in APOCOPI_OK:
                    continue
                out.append((n, m.group(0), f"possibile {fam} scritto con l'apostrofo. "
                                           "Se invece è un nome che chiude una citazione, va bene così"))
    return out


def blocco_marcato(path):
    """Righe fra i due marcatori: lista, oppure 'assente' / 'senza-marcatori'.

    I tre esiti non si confondono: file che non c'è significa 'sessione con un repo solo',
    marcatori mancanti significa 'qualcuno li ha tolti', e sono due cose diverse.
    """
    if not path.exists():
        return "assente"
    righe = path.read_text(encoding="utf-8").splitlines()
    try:
        a = next(i for i, r in enumerate(righe) if r.strip() == MARCATORI[0])
        b = next(i for i, r in enumerate(righe) if r.strip() == MARCATORI[1])
    except StopIteration:
        return "senza-marcatori"
    corpo = [r.rstrip() for r in righe[a + 1:b]]
    while corpo and not corpo[0]:
        corpo.pop(0)
    while corpo and not corpo[-1]:
        corpo.pop()
    return corpo


def check_intro():
    """Confronta il riquadro del brief con la sua sorgente nella skill.

    Rende (difetti, nota): i difetti bloccano, la nota è solo informativa (un repo solo).
    """
    src, cop = blocco_marcato(INTRO_SORGENTE), blocco_marcato(INTRO_COPIA)
    for chi, val, path in (("sorgente", src, INTRO_SORGENTE), ("copia", cop, INTRO_COPIA)):
        if val == "senza-marcatori":
            return ([(path, 1, f"marcatori {MARCATORI[0]} / {MARCATORI[1]} mancanti nella "
                                f"{chi} del riquadro del brief")], None)
    if src == "assente" or cop == "assente":
        manca = INTRO_SORGENTE if src == "assente" else INTRO_COPIA
        return ([], f"riquadro del brief non confrontabile: manca {manca.name}")
    if src == cop:
        return ([], None)
    for i, (a, b) in enumerate(zip(src, cop), 1):
        if a != b:
            return ([(INTRO_COPIA, 1, f"riquadro del brief diverso dalla sorgente alla riga {i} "
                                      f"del blocco:\n       skill:  {a[:88]}\n       brief:  {b[:88]}")], None)
    return ([(INTRO_COPIA, 1, f"riquadro del brief lungo {len(cop)} righe, la sorgente {len(src)}: "
                              "una delle due è stata troncata")], None)


# ── Il brief non è un archivio: una voce fatta si cancella, non si annota ──
# La regola n. 3 della skill `handoff` lo diceva in prosa, e il 2026-10-10 il brief era arrivato
# a 2.479 righe, quasi tutte cronaca di versioni pubblicate: il giorno prima conteneva 126 segni
# ✅, scritti da sessioni che a ogni rilascio aggiungevano 'fatta e pubblicata' invece di
# cancellare la voce. Il segno di spunta è la firma di quella cronaca, e una voce aperta non ne
# ha bisogno; la formula 'fatta e pubblicata' è la stessa cosa scritta a parole.
# Dal 2026-12-11 anche lo stato fra parentesi, `(fatta)` o `(completata, ...)`: la sezione sulla
# migrazione a OAM ne aveva sei, scritte in minuscolo, che né la spunta né i titoli vedevano.
EVASA = re.compile(r"✅|\bfatt[aoie] e pubblicat[aoie]\b|\((?:fatt|completat)[aoie]\b",
                   re.IGNORECASE)
# Oltre questa lunghezza il brief non si blocca, ma lo si dice: è il sintomo che arriva prima.
BRIEF_RIGHE_AVVISO = 400
# Il titolo di una voce che dichiara il lavoro chiuso (`Contromisura-01`, 2026-11-04). Il
# confronto fra brief e bacheca di quel giorno ha trovato voci intitolate 'FATTA su dodici repo',
# 'ADOTTATO Trello', 'proposta RITIRATA', con la card in `Fatte` da giorni: la spunta e la formula
# di sopra non le vedevano. Il criterio è il maiuscolo, che nei titoli del brief segna lo stato
# della voce (`IN CORSO`, `IN ATTESA`): in minuscolo le stesse parole descrivono la cosa.
TITOLO_CHIUSO = re.compile(r"\b(?:FATT|ADOTTAT|RITIRAT|CHIUS)[AOIE]\b")
# Le decisioni dell'utente restano nel brief solo finché non vivono nelle regole: oltre questa
# età si avvisa, perché nessuno le potava e il 2026-11-04 ce n'erano di tre settimane prima.
DECISIONE_GIORNI = 7
RE_DECISIONE = re.compile(r"^- \*\*(\d{4}-\d{2}-\d{2})\*\*")


def check_brief_evase(path=None, oggi=None):
    """Cerca nel brief le voci marcate come fatte, che vanno cancellate.

    Rende (difetti, nota): i difetti bloccano, la nota avvisa di un brief troppo lungo e delle
    decisioni dell'utente più vecchie di `DECISIONE_GIORNI` giorni.
    """
    path = path or INTRO_COPIA
    if not path.exists():
        return ([], None)
    righe = path.read_text(encoding="utf-8").splitlines()
    difetti = [(path, n, f"voce marcata come fatta: {r.strip()[:80]}")
               for n, r in enumerate(righe, 1) if EVASA.search(r)]
    difetti += [(path, n, f"titolo di una voce chiusa, che si cancella: {r.strip()[:80]}")
                for n, r in enumerate(righe, 1)
                if r.startswith("### ") and TITOLO_CHIUSO.search(r)]
    note = []
    if len(righe) > BRIEF_RIGHE_AVVISO:
        note.append(f"brief lungo {len(righe)} righe (soglia {BRIEF_RIGHE_AVVISO}): cerca le voci "
                    "evase da cancellare")
    oggi = oggi or datetime.date.today()
    vecchie, in_decisioni = [], False
    for r in righe:
        if r.startswith("## "):
            in_decisioni = r.strip() == "## Decisioni dell'utente"
        elif in_decisioni and (m := RE_DECISIONE.match(r)):
            try:
                giorno = datetime.date.fromisoformat(m.group(1))
            except ValueError:
                continue
            if (oggi - giorno).days > DECISIONE_GIORNI:
                vecchie.append(m.group(1))
    if vecchie:
        note.append(f"decisioni dell'utente più vecchie di {DECISIONE_GIORNI} giorni: {len(vecchie)} "
                    f"(la più vecchia del {min(vecchie)}); se vivono nelle regole o sono superate, "
                    "si tolgono")
    return (difetti, "; ".join(note) or None)


# ── Ogni lavoro col nome in codice ha la sua card sulla bacheca ──
# Regola dell'utente del 2026-10-30 (`Roccobot.md` § '📌 La bacheca di lavoro', ciclo, passo 1):
# la card nasce nello stesso momento del nome in codice. Il 2026-10-31 lui ha trovato voci del
# brief senza card, e ha chiesto un presidio che non dipenda dalla memoria di chi scrive: una
# regola scritta in prosa, senza un controllo, nelle sessioni dopo una compattazione non c'è.
# Il criterio si legge dal titolo della voce: un nome fra backtick fatto di una sola parola con
# l'iniziale maiuscola, anche con una sigla numerica di qualunque lunghezza (`Travaso`,
# `Obolo-01`, `Nota-7`, `Icona-06a`), è un nome in codice, salvo che sia il nome di un
# repo o di una sessione (`AIV`, `Tools`, `Aomidori`), che l'elenco dei progetti già contiene.
# La voce deve contenere un collegamento alla card il cui testo comincia con quel nome:
# `[Travaso](https://trello.com/c/...)`. Guarda le sole voci di `## In sospeso`, dove vivono i
# lavori; le note di stato senza nome in codice (una versione pubblicata, la pulizia del lunedì)
# restano fuori.
RE_CODICE = re.compile(r"`([A-ZÀ-Ý][a-zà-ÿ]+(?:-\d+[a-z]?)?)`")
NOMI_DI_REPO = {n.lower() for n in (*PROGETTI, "AIV", "tools", "hub", "Tools")}


def check_brief_card(path=None):
    """Cerca nel brief le voci in sospeso con un nome in codice e senza la card collegata.

    Rende la lista dei difetti, che bloccano.
    """
    path = path or INTRO_COPIA
    if not path.exists():
        return []
    righe = path.read_text(encoding="utf-8").splitlines()
    difetti, in_sospeso, voce = [], False, None

    def chiudi(v):
        if not v:
            return
        n, codici, corpo = v
        for c in codici:
            card = re.compile(r"\[" + re.escape(c) + r"(?:[-:][^\]]*)?\]\(https://trello\.com/c/\w+")
            if not card.search(corpo):
                difetti.append((path, n, f"`{c}` senza il collegamento alla sua card: "
                                         f"[{c}](https://trello.com/c/...)"))

    for n, r in enumerate(righe, 1):
        if r.startswith("## "):
            chiudi(voce)
            voce, in_sospeso = None, r.strip() == "## In sospeso"
        elif r.startswith("### ") and in_sospeso:
            chiudi(voce)
            codici = [c for c in dict.fromkeys(RE_CODICE.findall(r))
                      if c.lower() not in NOMI_DI_REPO]
            voce = (n, codici, "")
        elif voce:
            voce = (voce[0], voce[1], voce[2] + "\n" + r)
    chiudi(voce)
    # Un impegno preso dentro la voce di un'altra sessione (`Attrezzi`, 2026-11-01: *lo
    # spostamento lo fa `Tools`, quando `Aomidroid` lo chiede*) non ha un titolo suo, quindi il
    # controllo qui sopra non lo vedeva, e il lavoro restava senza card. Una riga che dice chi
    # farà un lavoro deve avere sulla stessa riga il collegamento alla sua card.
    for n, r in enumerate(righe, 1):
        if RE_IMPEGNO.search(r) and "https://trello.com/c/" not in r:
            difetti.append((path, n, "impegno senza la card: chi farà il lavoro lo scrive con il "
                                     "nome in codice e il collegamento [Codice](https://trello.com/c/...)"))
    return difetti


# 'lo fa `Tools`', 'il lavoro lo fa la sessione `Aomidori`', 'lo faccio io': chi si prende un
# lavoro. Solo 'lo' e il nome di una sessione fra backtick, o la prima persona: 'la fa chi la
# riceve' e 'la fa entrare in 150 ms' sono regole e descrizioni, e non si toccano.
RE_IMPEGNO = re.compile(r"\blo (?:fa|farà) (?:la sessione )?`[A-Za-z]|\blo (?:faccio|farò)\b")


# Quanti secondi uno stdin aperto può tacere prima che l'ingresso valga come assente.
ATTESA_INGRESSO = 5


def leggi_ingresso(modo):
    """Il testo dei modi `--text` e `--diff`: i file nominati dopo il modo, altrimenti stdin.

    Restituisce `[(nome, testo)]`, con `nome` a `None` per stdin, oppure `None` quando non c'è
    niente da leggere: allora il modo esce 2, e non dichiara pulito un testo che non ha visto.
    ⚠️⚠️ NASCE DA UN FALSO VERDE, il 2026-10-08: una sessione ha lanciato `--text FILE`, il modo
    leggeva solo stdin e il percorso è stato ignorato. Con lo stdin vuoto della shell il controllo
    ha guardato zero caratteri e ha risposto 'nessun carattere fuori regola', esito 0; con uno
    stdin che non si chiude restava in attesa finché qualcuno non lo fermava. È la trappola che
    `Rules.md` dell'hub registrava già per `--diff` lanciato senza la pipe.
    ⚠️ Senza un file, i casi senza ingresso sono tre e si dichiarano allo stesso modo: un
    terminale (chi ha lanciato il comando non ha dato né un file né una pipe), uno stdin vuoto, e
    uno stdin aperto che tace per `ATTESA_INGRESSO` secondi. L'ultimo è una stima e non una
    certezza, quindi sbaglia solo nel verso sicuro: un produttore così lento dà un errore, mai un
    verde. I chiamanti (`hooks.py`, `githook.py`) passano il testo come ingresso e non chiamano
    il verificatore quando il testo è vuoto.
    """
    percorsi = [a for a in sys.argv[1:] if not a.startswith("-")]
    if percorsi:
        fonti = []
        for p in percorsi:
            f = Path(p)
            testo = f.read_text(encoding="utf-8") if f.is_file() else ""
            if not testo.strip():
                stato = "è vuoto" if f.is_file() else "non esiste"
                print(f"!! refcheck {modo}: nessun testo in ingresso, il file {p} {stato}")
                return None
            fonti.append((p, testo))
        return fonti
    testo = ""
    if (sys.stdin is not None and not sys.stdin.isatty()
            and select.select([sys.stdin], [], [], ATTESA_INGRESSO)[0]):
        testo = sys.stdin.read()
    if not testo.strip():
        print(f"!! refcheck {modo}: nessun testo in ingresso. Il testo si passa come file "
              f"(refcheck.py {modo} FILE) oppure su stdin (refcheck.py {modo} < FILE).")
        return None
    return [(None, testo)]


def main_text():
    """Modo `--text`: controlla i CARATTERI di un testo, da file o da stdin, e nient'altro.

    Serve all'hook che guarda i messaggi di commit, che nessun altro controllo vede: l'hook
    em-dash legge il diff, non il messaggio. Vive qui e non in una riga di shell a sé perché
    l'insieme dei caratteri ammessi deve avere UNA fonte: due liste divergerebbero.
    """
    fonti = leggi_ingresso("--text")
    if fonti is None:
        return 2
    # `--as=PERCORSO` dice a quale file il testo è destinato, quando non arriva da quel file: serve
    # alle scritture su One AI Memory (`hooks.py`, modo `text`), perché le deroghe del registro
    # (le citazioni di Terramare fra caporali) valgono per percorso. Dal 2026-12-11: senza, una
    # nota del canone in OAM non poteva riavere i caporali che la deroga le consente.
    come = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--as=")), None)
    esito = 0
    for nome, testo in fonti:
        di = f" di {nome}" if nome else ""
        bad = char_defects(testo, come)
        # ⚠️ Il lessico si controlla ANCHE qui, e questo modo è il più importante dei tre: un
        # messaggio di commit e il corpo di una PR non passano da nessun altro controllo, e sono
        # esattamente i posti in cui le formule bandite sono ricomparse il 2026-09-03.
        lex, avvisi = formula_defects(testo, come)
        car_avvisi = char_warnings(testo, come)
        if car_avvisi:
            print(f"\n~~ caratteri da guardare{di}, NON blocca: {len(car_avvisi)}")
            for n, col, ch, motivo in car_avvisi:
                print(f"   riga {n} colonna {col}: {etichetta(ch)} -> {motivo}")
        if avvisi:
            print(f"\n~~ registro da guardare{di}, NON blocca: {len(avvisi)}")
            for n, col, forma, motivo in avvisi:
                print(f"   riga {n}: {forma!r} -> {motivo}")
        if not bad and not lex:
            print(f"charcheck: {nome + ', ' if nome else ''}"
                  "nessun carattere e nessuna formula fuori regola")
            continue
        if bad:
            print(f"\n!! caratteri fuori regola nel testo{di}: {len(bad)}")
            for n, col, ch, motivo in bad:
                print(f"   riga {n} colonna {col}: {etichetta(ch)} -> {motivo}")
        if lex:
            print(f"\n!! formule fuori regola nel testo{di}: {len(lex)}")
            for n, col, forma, motivo in lex:
                print(f"   riga {n} colonna {col}: {forma!r} -> {motivo}")
        esito = 1
    return esito


RE_SORGENTE = re.compile(r"<(\w+)([^>]*\bid=[\"']sorgente[\"'][^>]*)>", re.I)


def senza_sorgente(html_grezzo):
    """La pagina senza il blocco `#sorgente`, cioè la copia del guscio che tiene di sé.

    ⚠️⚠️ SERVE PERCHÉ QUEL BLOCCO NON È TESTO VISIBILE, ED ERA L'UNICA COSA CHE `--html`
    SEGNALAVA. I documenti di collaudo portano dentro un `<div id="sorgente" hidden>` la
    propria sorgente **escapata**, che è il guscio da cui il giro dopo riparte. Il modo
    `--html` toglie i tag e poi decodifica le entità: in quell'ordine la sorgente escapata
    sopravvive allo spoglio dei tag e **ridiventa markup** dopo la decodifica, quindi il
    controllo si metteva a leggere un `<link>` di Google Fonts e due righe di JavaScript come
    se fossero prosa. Il 2026-09-03 gli 8 rilievi su `feedback145.html` erano tutti quelli, e
    non uno vero: cinque `+` fra i nomi dei font, due `＋` presi da `textContent`, e un `li`
    che era il nome di una variabile.
    ⚠️ Questo è il difetto che conta più di quegli 8: un presidio che a ogni giro stampa
    solo rilievi falsi insegna a non guardarlo, e a quel punto il giro in cui ne stampa uno
    vero passa insieme agli altri.
    ⚠️ Si tolgono i **soli** blocchi con quell'`id`, che è una convenzione di questi
    documenti, e non tutti gli elementi `hidden`: un pannello a schede si nasconde con
    `hidden` e porta testo vero, quindi spegnerlo in blocco costerebbe la copertura dove
    serve. L'`id` non si ricava a occhio dalla pagina: è quello che il generatore scrive.
    """
    fine = 0
    fuori = []
    for m in RE_SORGENTE.finditer(html_grezzo):
        if m.start() < fine:
            continue
        tag = m.group(1)
        # La chiusura si trova contando le annidature dello stesso tag: un `<div>` dentro
        # un `<div>` è la norma, e fermarsi al primo `</div>` taglierebbe a metà.
        livello, i = 1, m.end()
        apre = re.compile(rf"<{tag}\b", re.I)
        chiude = re.compile(rf"</{tag}\s*>", re.I)
        while livello and i < len(html_grezzo):
            a = apre.search(html_grezzo, i)
            c = chiude.search(html_grezzo, i)
            if not c:
                i = len(html_grezzo)
                break
            if a and a.start() < c.start():
                livello += 1
                i = a.end()
            else:
                livello -= 1
                i = c.end()
        fuori.append((m.start(), i))
        fine = i
    if not fuori:
        return html_grezzo
    pezzi, prec = [], 0
    for a, b in fuori:
        pezzi.append(html_grezzo[prec:a])
        prec = b
    pezzi.append(html_grezzo[prec:])
    return " ".join(pezzi)


def main_html():
    """Modo `--html FILE`: controlla i CARATTERI del testo VISIBILE di una pagina HTML.

    ⚠️⚠️ Esiste per gli ARTEFATTI, che erano il buco più grande dei presidi e nessuno lo
    vedeva: un artefatto non è un file del repo, quindi non passa dal diff, e non è un
    messaggio di commit, quindi non passa da `--text`. Il 2026-08-24 un report pubblicato
    portava 77 accenti scritti con l'apostrofo (`è`, `perché`, `regalita'`), tutte forme
    che la lista di `ACCENTATE` blocca da mesi: lo strumento c'era, il testo non gli era
    mai stato dato. Da qui un modo che prende il file com'è, così il controllo non
    dipende più da chi si ricorda di estrarre il testo a mano.

    ⚠️ Si controlla il testo VISIBILE: `<style>`, `<script>` e i tag spariscono, o il
    controllo annegherebbe nei valori CSS e nelle stringhe di codice (dove un apostrofo è
    sintassi, non un accento sbagliato).

    ⚠️⚠️ E le ENTITÀ SI DECODIFICANO, dal 2026-08-24, perché non decodificarle rifaceva
    lo stesso buco un livello più in basso. Il primo giro di questo modo le lasciava com'erano,
    col ragionamento che `&middot;` non è un carattere fuori regola: vero ma irrilevante, perché
    quello che conta è ciò che il lettore VEDE. Un generatore che scrive `più` produce a
    schermo `più`, cioè l'accento con l'apostrofo che questo strumento esiste per fermare, e il
    controllo lo dichiarava verde: misurato sull'artefatto delle citazioni, due occorrenze
    pubblicate. Stessa cosa per `&mdash;`, che a schermo è un em-dash.
    ⚠️ L'unica entità che NON si decodifica è `&nbsp;`: là il carattere insecabile è markup di
    impaginazione voluto, non un refuso, e decodificarlo darebbe un rilievo falso a ogni pagina
    che lo usa. Si sostituisce con uno spazio normale prima di decodificare il resto.
    """
    percorsi = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not percorsi:
        print("uso: refcheck.py --html FILE.html [ALTRO.html]")
        return 2
    esito = 0
    for p in percorsi:
        f = Path(p)
        if not f.exists():
            # 2 e non 1, come i modi che leggono un testo: un file che non c'è non è un difetto
            # trovato, è un controllo che non ha avuto niente da guardare.
            print(f"!! file assente: {p}")
            esito = 2
            continue
        sorgente = f.read_text(encoding="utf-8")
        sorgente = re.sub(r"<(style|script)\b[^>]*>.*?</\1>", " ", sorgente,
                          flags=re.S | re.I)
        sorgente = senza_sorgente(sorgente)
        testo = re.sub(r"<[^>]+>", " ", sorgente)
        testo = re.sub(r"&(nbsp|#160|#[xX]0*[aA]0);", " ", testo)
        testo = htmllib.unescape(testo)
        bad = char_defects(testo)
        avvisi = accent_warnings(testo)
        avvisi += [(n, etichetta(ch), motivo) for n, col, ch, motivo in char_warnings(testo)]
        if avvisi:
            print(f"\n~~ da guardare in {f.name}, NON blocca: {len(avvisi)}")
            for n, tok, motivo in avvisi:
                print(f"   {tok} -> {motivo}")
        if not bad:
            print(f"htmlcheck: {f.name}, nessun carattere fuori regola nel testo visibile")
            continue
        print(f"\n!! caratteri fuori regola nel testo visibile di {f.name}: {len(bad)}")
        for n, col, ch, motivo in bad:
            print(f"   riga {n} colonna {col}: {etichetta(ch)} -> {motivo}")
        esito = max(esito, 1)
    return esito


def main_fix():
    """Modo `--fix FILE`: corregge in loco gli accenti scritti con l'apostrofo.

    ⚠️ Tocca SOLO le parole di `ACCENTATE`, che è una lista chiusa di forme la cui grafia
    con l'apostrofo **non esiste in italiano** (`è`, `perché`, `più`, `già`): là la
    correzione è certa e non serve leggere la frase. Le due famiglie morfologiche (`-tà`,
    `-rà`) restano fuori di proposito, perché sono indistinguibili da un nome che chiude una
    citazione, e un fix automatico là rovinerebbe il testo: quelle si segnalano e basta.
    Nasce il 2026-08-24, dopo il terzo artefatto di fila che le portava: il presidio le
    fermava tutte, ma correggerle a mano a ogni giro è lavoro che una lista chiusa può fare.
    """
    percorsi = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not percorsi:
        print("uso: refcheck.py --fix FILE [ALTRO]")
        return 2
    esito = 0
    for p in percorsi:
        f = Path(p)
        if not f.exists():
            print(f"!! file assente: {p}")
            esito = 2
            continue
        testo = f.read_text(encoding="utf-8")
        tot = 0
        # ⚠️ Le ELISIONI vanno prima e a parte: dopo un apostrofo di elisione il
        # lookbehind del pattern generale (qui sotto) non scatta, perché esclude
        # l'apostrofo per non toccare le chiusure di citazione. Ma lì quella forma è
        # sempre il verbo essere, quindi la correzione è certa. Trovate in un artefatto che
        # il modo `--fix` aveva già ripulito: erano le due sole rimaste.
        # ⚠⚠ Le stringhe si COSTRUISCONO invece di scriverle: un sorgente che le
        # contenesse alla lettera verrebbe bloccato dal controllo sul diff, che non sa
        # distinguere l'uso dalla citazione. È la stessa politica degli omografi, che il
        # file nomina per codepoint.
        # \u26a0\ufe0f\u26a0\ufe0f L'apostrofo si riconosce anche nelle sue ENTIT\u00c0 HTML, perch\u00e9 su un artefatto
        # il testo arriva gi\u00e0 codificato: un generatore che scrive `più` mette in pagina
        # `più`, e quella forma passava indenne sia da qui sia da `--html`, che a sua volta
        # non decodificava. Due occorrenze pubblicate il 2026-08-24, in un file che entrambi i
        # modi avevano dichiarato pulito. Correggere il generatore non basta come rimedio: chi
        # passa di qui ha in mano il file finito, ed \u00e8 l\u00e0 che il presidio deve guardare.
        AP = chr(39)
        APOS = "(?:" + AP + r"|&#[xX]27;|&#39;|&apos;)"
        FINE = r"(?![A-Za-z\u00c0-\u00ff0-9]|&[a-zA-Z]+;|&#)"
        for pre in ("c", "C", "com", "Com", "dov", "Dov", "quand", "ch", "s"):
            forma = re.escape(pre) + APOS + "e" + APOS
            sost = pre + AP + "\u00e8"
            testo, n = re.subn(forma + FINE, sost, testo)
            tot += n
        for tronca, giusta in ACCENTATE.items():
            for forma, sost in ((tronca, giusta),
                                (tronca.capitalize(), giusta.capitalize()),
                                (tronca.upper(), giusta.upper())):
                pat = r"(?<![\w'])" + re.escape(forma) + APOS + FINE
                testo, n = re.subn(pat, sost, testo)
                tot += n
        f.write_text(testo, encoding="utf-8")
        print(f"fix: {f.name}, {tot} accenti corretti")
    return esito



# Le skill di terzi vivono in `.agents/skills/` dell'hub e la Routine mensile le sostituisce per
# intero: trattini lunghi, caporali e accenti di quei file sono degli autori e non si correggono a
# mano (Skill-01, scelta dell'utente del 2026-10-26, dopo che la corsa di ottobre si era fermata
# su 1.463 righe in 134 file). Restano nostre, e quindi controllate, le skill di casa.
# Dal 2026-11-25 le skill di casa vivono TUTTE in `tools` (scelta `Trasloco` dell'utente) e
# l'elenco è la cartella `.agents/skills/` di `tools`, letta al momento: una skill di casa nuova
# è controllata appena nasce, senza un nome da aggiungere a mano. ⚠️ Dove `tools` non è
# clonato accanto al repo (l'Action `rules-check` dell'hub, perché `tools` è privato) l'elenco è
# vuoto e ogni skill di quella cartella conta come di terzi: nell'hub è vero, perché ci stanno
# soltanto quelle.
def skill_di_casa():
    """I nomi delle skill di casa: le cartelle di `.agents/skills/` di `tools`."""
    cartella = TOOLS / ".agents" / "skills"
    if not cartella.is_dir():
        return ()
    return tuple(sorted(d.name for d in cartella.iterdir() if d.is_dir()))


def skill_di_terzi(percorso, casa=None):
    """Vero se il percorso (relativo alla radice del repo) è un file di una skill di terzi."""
    parti = percorso.split("/")
    casa = skill_di_casa() if casa is None else casa
    return (len(parti) >= 3 and parti[0] == ".agents" and parti[1] == "skills"
            and parti[2] not in casa)


def senza_terzi(diff):
    """Il diff senza i blocchi dei file delle skill di terzi.

    ⚠️ Il filtro sta qui e lo usano anche `hooks.py` e `githook.py`, che hanno il loro controllo dei
    trattini lunghi: un valore in un posto solo, o le tre copie divergono alla prima modifica.
    """
    righe, saltando = [], False
    casa = skill_di_casa()
    for riga in diff.splitlines():
        trovato = re.match(r"diff --git a/.+ b/(.+)$", riga) or re.match(r"\+\+\+ b/(.+)$", riga)
        if trovato:
            saltando = skill_di_terzi(trovato.group(1), casa)
        if not saltando:
            righe.append(riga)
    return "\n".join(righe)


def diff_quote_defects(text, path, added_lines):
    """Check delimiters also when an added line changes the body of an existing quote."""
    touched = set(added_lines)
    for match in re.finditer(r"\u00ab[^\u00ab\u00bb]*\u00bb", text):
        first = text.count("\n", 0, match.start()) + 1
        last = text.count("\n", 0, match.end() - 1) + 1
        if any(first <= line <= last for line in added_lines):
            touched.update((first, last))
    return [(n, col, ch, reason) for n, col, ch, reason in char_defects(text, path)
            if n in touched and "caporali" in reason]


# Curly apostrophes and quotes in the added lines of the files people read (Revisione-08): a
# page with a curly apostrophe went online because `--diff` checked only accents, caporali and
# formulas, and the straight apostrophe is a rule that admits no exception. Code spans and fenced
# blocks are skipped by `char_defects`, as for the dashes; three uses that name the character
# instead of writing with it are skipped here: a cell or element that holds the character alone
# (the character tables of RoccobotOS), a regex character class in a script, and test fixtures.
CURLY_QUOTES = ("\u2018", "\u2019", "\u201c", "\u201d")
CURLY_SUFFIXES = (".html", ".md", ".js", ".txt")


def curly_quote_defects(text, path):
    """Curly quotes in the added lines of a readable file: [(line, column, character, reason)]."""
    if not path.endswith(CURLY_SUFFIXES) or "/fixtures/" in "/" + path:
        return []
    lines = text.splitlines()
    out = []
    for n, col, ch, reason in char_defects(text):
        if ch not in CURLY_QUOTES:
            continue
        line = lines[n - 1]
        if re.search(r">\s*" + re.escape(ch) + r"\s*<", line):
            continue
        if path.endswith(".js") and re.search(r"\[[^\]\s]*" + re.escape(ch) + r"[^\]\s]*\]",
                                              line):
            continue
        out.append((n, col, ch, reason))
    return out


def main_diff():
    """Modo `--diff`: controlla le RIGHE AGGIUNTE di un `git diff` (file o stdin), in OGNI file.

    ⚠️ Esiste perché i tre presidi che c'erano guardavano altro, e il censimento del
    2026-08-17 l'ha misurato: `RULEFILES` contiene dodici file di REGOLE e nessun sorgente,
    l'hook sul diff cercava i soli trattini lunghi, e il terzo leggeva il messaggio di
    commit. Le 76 occorrenze stavano tutte fuori da quei tre insiemi: non erano sfuggite ai
    controlli, non erano mai state guardate.
    ⚠️ Solo le righe AGGIUNTE, e non è pigrizia: così il costo non dipende dalla dimensione
    del repo e il preesistente non blocca un commit che non lo tocca. La bonifica del
    preesistente è un lavoro a sé, che questo presidio non deve mescolare.
    """
    fonti = leggi_ingresso("--diff")
    if fonti is None:
        return 2
    corrente, aggiunte, contexts = None, {}, {}
    current_hunk, new_line = None, 0
    for riga in senza_terzi("\n".join(testo for _, testo in fonti)).splitlines():
        if riga.startswith("+++ b/"):
            corrente = riga[6:]
            aggiunte.setdefault(corrente, [])
            contexts.setdefault(corrente, [])
            current_hunk = None
        elif riga.startswith("@@ ") and corrente:
            match = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", riga)
            if match:
                new_line = int(match.group(1))
                current_hunk = []
                contexts[corrente].append(current_hunk)
        elif riga.startswith("+") and not riga.startswith("+++") and corrente:
            aggiunte[corrente].append(riga[1:])
            if current_hunk is None:
                current_hunk = []
                contexts[corrente].append(current_hunk)
            current_hunk.append((new_line, riga[1:], True))
            new_line += 1
        elif riga.startswith(" ") and current_hunk is not None:
            current_hunk.append((new_line, riga[1:], False))
            new_line += 1
        elif riga.startswith("diff --git "):
            corrente, current_hunk = None, None
    blocca, avvisi = [], []
    for f, righe in aggiunte.items():
        testo = "\n".join(righe)
        # ⚠️ Si passa il solo controllo ACCENTI, non tutto `char_defects`: su un sorgente
        # qualunque quello segnalerebbe simboli e lettere non latine legittime (una regex, un
        # nome proprio), e un presidio rumoroso viene disattivato. I trattini lunghi hanno
        # già il loro hook sul diff.
        # Check caporali separately with complete file/hunk context. Accent checks below
        # retain their existing source-language and string-literal filtering.
        path = Path.cwd() / f
        hunks = contexts[f]
        # A third-party source can be Latin-1 (Little CMS in AIV): its bytes that are not UTF-8
        # are replaced, as git's diff does, so the check reads the rest instead of stopping.
        source = (path.read_text(encoding="utf-8", errors="replace").splitlines()
                  if path.is_file() else [])
        added = [(number, line) for hunk in hunks for number, line, yes in hunk if yes]
        matches_file = all(0 < number <= len(source) and source[number - 1] == line
                           for number, line in added)
        if source and matches_file:
            added_numbers = {number for number, _ in added}
            caporali = [(source[n - 1], ch, motivo)
                        for n, col, ch, motivo in diff_quote_defects("\n".join(source), path,
                                                                 added_numbers)]
        else:
            caporali = []
            for hunk in hunks:
                context_text = "\n".join(line for number, line, yes in hunk)
                added_numbers = {i for i, entry in enumerate(hunk, 1) if entry[2]}
                for n, col, ch, motivo in diff_quote_defects(context_text, path, added_numbers):
                    caporali.append((hunk[n - 1][1], ch, motivo))
        for line, ch, motivo in caporali:
            blocca.append((f, line.strip()[:100], etichetta(ch), motivo))
        for n, col, ch, motivo in curly_quote_defects(testo, f):
            blocca.append((f, righe[n - 1].strip()[:100], etichetta(ch), motivo))
        for n, col, ch, motivo in char_defects(testo):
            # ⚠️ Due uscite, e stanno QUI e non in `char_defects` per la stessa ragione: il
            # modo a file intero gira sui soli file di REGOLE, che sono prosa italiana, e là
            # la copertura non si allenta di un millimetro. Il modo `--diff` invece gira su
            # qualunque sorgente. La riga in un'altra lingua salta le regole italiane sugli
            # accenti (vedi `altra_lingua`), e il token incollato a un identificatore non è
            # prosa (vedi `dentro_identificatore`).
            # ⚠️ La terza uscita è `dentro_stringa`, e vale nei soli file che non sono prosa:
            # il perché, e il caso misurato che l'ha fatta nascere, vivono là.
            if ("accento" in motivo and not altra_lingua(righe[n - 1])
                    and not dentro_identificatore(righe[n - 1], col)
                    and not (not f.endswith((".md", ".txt"))
                             and dentro_stringa(righe[n - 1], col))):
                blocca.append((f, righe[n - 1].strip()[:100], etichetta(ch), motivo))
        for n, tok, motivo in accent_warnings(testo):
            if altra_lingua(righe[n - 1]):
                continue
            avvisi.append((f, righe[n - 1].strip()[:100], tok, motivo))
        # Nel diff, che gira anche sui sorgenti, la sola preferenza tipografica: il '+' fra due
        # lettere e il carattere non previsto sarebbero rumore nel codice.
        for n, col, ch, motivo in char_warnings(testo):
            if ch in CARATTERI_AVVISA:
                avvisi.append((f, righe[n - 1].strip()[:100], etichetta(ch), motivo))
        # ⚠️ Il lessico gira sulle righe aggiunte di QUALUNQUE file, sorgenti compresi: le
        # formule bandite vivono nei commenti, e i commenti sono la metà del codice di questi
        # repo. ⚠️ La riga in un'altra lingua si salta come per gli accenti: queste sono regole
        # italiane, e una stringa tradotta non le riguarda.
        lex, lex_avvisi = formula_defects(testo, f)
        for n, col, forma, motivo in lex:
            if altra_lingua(righe[n - 1]):
                continue
            blocca.append((f, righe[n - 1].strip()[:100], repr(forma), motivo))
        for n, col, forma, motivo in lex_avvisi:
            if altra_lingua(righe[n - 1]):
                continue
            avvisi.append((f, righe[n - 1].strip()[:100], repr(forma), motivo))
    if avvisi:
        print(f"\n~~ da guardare, NON blocca: {len(avvisi)}")
        for f, riga, tok, motivo in avvisi:
            print(f"   {f}: {tok}\n      {riga}\n      {motivo}")
    if not blocca:
        print(f"diffcheck: nessun accento, caporale, apice curvo o formula fuori regola nelle "
              f"righe aggiunte "
              f"({sum(len(v) for v in aggiunte.values())} righe in {len(aggiunte)} file)")
        return 0
    print(f"\n!! accenti, caporali, apici curvi o formule fuori regola nelle righe aggiunte: "
          f"{len(blocca)}")
    for f, riga, tok, motivo in blocca:
        print(f"   {f}: {tok} -> {motivo}\n      {riga}")
    return 1


OAM_HOST = 'one-ai-memory.roccobot-b90.workers.dev'
# What the server refuses outright: a note past it cannot be read, so a link to it is broken.
# The size a note may reach is lower, and lives in shared.py with hooks.py.
OAM_MAX_BYTES = 200_000
# Chronicle in the rules (Cronaca-01): a date or a three-part version in a note of rules or in a
# project card is usually history that belongs to git. It is a warning, not a defect: a licence
# or an Apple guideline has a number too. Code spans and fenced blocks are skipped, and a line
# the owner keeps is listed in OAM_CHRONICLE_OK with the note it belongs to.
OAM_CHRONICLE_DIRS = ('regole-condivise/', 'regole-di-progetto/', 'progetti/', 'avvio-dei-progetti/')
OAM_CHRONICLE = re.compile(r'\b20\d\d-\d\d-\d\d\b|(?<![\w.])v?\d+\.\d+\.\d+(?!\w|\.\d)')
OAM_CHRONICLE_OK = {
    ('regole-di-progetto/difform/rules.md', 'PolyForm Shield 1.0.0'),
    ('regole-di-progetto/aomidori/rules.md', 'la regola 2.5.2 di Apple'),
    ('regole-di-progetto/haul/rules.md', 'SemVer da 0.1.0, con la 1.0.0'),
}
OAM_LINK = re.compile(r'\]\(\s*<?([^\s)>]+?\.md)>?(?:#[^)]*)?\s*\)', re.I)


def oam_notes(root, staged):
    def command(*args):
        return subprocess.check_output(['git', '-C', str(root), *args])

    if not root.is_dir():
        raise ValueError(f'cartella della memoria non trovata: {root}')
    def is_note(name):
        return name.lower().endswith('.md') and not any(part.startswith('.') for part in name.split('/'))

    if staged:
        entries = command('ls-files', '--stage', '-z').decode().rstrip('\0').split('\0')
        notes = {}
        for entry in filter(None, entries):
            fields, name = entry.split('\t', 1)
            if not is_note(name):
                continue
            mode, oid, stage = fields.split()
            if stage != '0' or mode not in ('100644', '100755'):
                raise ValueError(f'nota non regolare o in conflitto: {name}')
            notes[name] = command('cat-file', 'blob', oid)
        return notes

    notes = {}
    for path in root.rglob('*'):
        name = path.relative_to(root).as_posix()
        if is_note(name) and (path.is_file() or path.is_symlink()):
            if path.is_symlink():
                raise ValueError(f'nota collegata simbolicamente: {name}')
            notes[name] = path.read_bytes()
    return notes


def oam_target(url):
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc:
        if parsed.hostname != OAM_HOST or not parsed.path.startswith('/memory/'):
            return None
        return unquote(parsed.path.removeprefix('/memory/'))
    return unquote(parsed.path).removeprefix('./').lstrip('/')


def main_oam(args):
    if len(args) not in (1, 2) or (len(args) == 2 and args[1] != '--staged'):
        print('uso: refcheck.py --oam DIRECTORY [--staged]', file=sys.stderr)
        return 2
    try:
        notes = oam_notes(Path(args[0]), '--staged' in args)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f'refcheck OAM: {error}', file=sys.stderr)
        return 2

    if 'context.md' not in notes:
        print('refcheck OAM: context.md mancante', file=sys.stderr)
        return 1
    problems = []
    oversized = {name for name, data in notes.items() if len(data) > OAM_MAX_BYTES}
    for name, data in sorted(notes.items()):
        limit = shared.oam_note_limit(name)
        if len(data) > limit:
            problems.append(f'{name}: {len(data)} byte, oltre il limite di {limit} per una nota: '
                            f'va divisa in note più piccole')
    warnings = oam_chronicle(notes) + oam_balance(notes)
    count = 0
    for name, data in sorted(notes.items()):
        try:
            content = data.decode('utf-8')
        except UnicodeDecodeError:
            problems.append(f'{name}: codifica diversa da UTF-8')
            continue
        for match in OAM_LINK.finditer(content):
            try:
                target = oam_target(match[1])
            except ValueError:
                target = ''
            if target is None:
                continue
            count += 1
            if target not in notes or target in oversized:
                line = content.count('\n', 0, match.start()) + 1
                problems.append(f'{name}:{line}: rimando OAM non raggiungibile: {match[1]}')
    for problem in problems:
        print(f'!! {problem}', file=sys.stderr)
    for warning in warnings:
        print(f'(avviso) {warning}')
    print(f'refcheck OAM: {len(notes)} note, {count} rimandi interni, {len(problems)} problemi')
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as out:
            out.write('## One AI Memory\n\n')
            out.writelines(f'- {line}\n' for line in problems + warnings)
            out.write(f'\n{len(notes)} note, {len(problems)} problemi.\n')
    return int(bool(problems))


def oam_chronicle(notes):
    """Warnings for dates and three-part versions in the notes of rules and the project cards."""
    found = []
    for name, data in sorted(notes.items()):
        if not name.startswith(OAM_CHRONICLE_DIRS):
            continue
        fenced = False
        for number, line in enumerate(data.decode('utf-8', 'replace').splitlines(), 1):
            if line.lstrip().startswith('```'):
                fenced = not fenced
                continue
            if fenced or any(text in line for note, text in OAM_CHRONICLE_OK if note == name):
                continue
            prose = re.sub(r'`[^`]*`', '', line)
            hits = OAM_CHRONICLE.findall(prose)
            if hits:
                found.append(f'{name}:{number}: data o versione ({", ".join(hits)}): la storia vive '
                             f'in git, la regola dice com\'è adesso')
    return found


def oam_balance(notes):
    """The total size of the memory and of each top folder, with a warning past OAM_TOTAL_WARN."""
    folders = {}
    for name, data in notes.items():
        folder = name.split('/', 1)[0] if '/' in name else '(radice)'
        folders[folder] = folders.get(folder, 0) + len(data)
    total = sum(folders.values())
    parts = ', '.join(f'{folder} {size}' for folder, size in sorted(folders.items(), key=lambda x: -x[1]))
    lines = [f'bilancio: {total} byte in {len(notes)} note ({parts})']
    if total > shared.OAM_TOTAL_WARN:
        lines.append(f'la memoria pesa {total} byte, oltre la soglia di {shared.OAM_TOTAL_WARN}: '
                     f'cerca doppioni, storia e note da dividere o togliere')
    return lines


def main():
    if sys.argv[1:2] == ['--oam']:
        return main_oam(sys.argv[2:])
    if "--text" in sys.argv:
        return main_text()
    if "--html" in sys.argv:
        return main_html()
    if "--fix" in sys.argv:
        return main_fix()
    if "--diff" in sys.argv:
        return main_diff()
    present = [f for f in RULEFILES if f.exists()]
    missing_repo = not TOOLS.exists()

    titles = {}
    volatile = []
    for f in present:
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            m = RE_HEADING.match(line)
            if not m:
                continue
            for v in variants(m.group(2)):
                titles.setdefault(v, []).append(f)
            if f.name not in VOLATILE_SKIP and RE_VOLATILE.search(m.group(2)):
                volatile.append((f, n, m.group(2)))

    bad_links, bad_paths, bad_sects, bad_chars = [], [], [], []
    bad_lex, lex_avvisi = [], []
    # ⚠️ I riferimenti ad AIV in una sessione che non monta quel repo non sono ROTTI: sono
    # NON VERIFICABILI, ed è la stessa distinzione che il codice fa già per `TOOLS` assente
    # (un errore che risponde 'non trovato' non prova un'assenza). Il riconoscimento è
    # SORVEGLIATO invece di generale: per un percorso è il prefisso `AIV/`, per un rimando a
    # sezione è il nome del repo nelle righe intorno. Downgradare tutto, come si fa con
    # `TOOLS`, spegnerebbe il controllo dei rimandi nelle sessioni coi due repo classici,
    # che sono quelle in cui serve di più.
    non_verif = []
    aiv_missing = not AIV.exists()
    seen = {"link": 0, "path": 0, "sect": 0}

    for f in present:
        base = f.parent
        for n, col, ch, motivo in char_defects(f.read_text(encoding="utf-8"), f):
            bad_chars.append((f, n, f"{etichetta(ch)} -> {motivo}"))
        for n, col, ch, motivo in char_warnings(f.read_text(encoding="utf-8"), f):
            lex_avvisi.append((f, n, f"{etichetta(ch)} -> {motivo}"))
        # ⚠️ Il lessico sui file di REGOLE per intero, non solo sulle righe aggiunte: sono
        # prosa italiana e sono il posto da cui la forma sbagliata si propaga a tutto il
        # resto, perché chi scrive un commento nuovo imita il testo che ha intorno.
        lex, avvisi_f = formula_defects(f.read_text(encoding="utf-8"), f)
        for n, col, forma, motivo in lex:
            bad_lex.append((f, n, f"{forma!r} -> {motivo}"))
        for n, col, forma, motivo in avvisi_f:
            lex_avvisi.append((f, n, f"{forma!r} -> {motivo}"))
        righe = f.read_text(encoding="utf-8").splitlines()
        for n, line in enumerate(righe, 1):
            for url in RE_MDLINK.findall(line):
                if url.startswith(("http://", "https://", "mailto:")) or url in SKIP_LINKS:
                    continue
                seen["link"] += 1
                if not (base / url).resolve().exists():
                    bad_links.append((f, n, url))
            for p in RE_PATH.findall(line):
                if p in SKIP_PATHS or p.startswith(SKIP_PREFIXES):
                    continue
                seen["path"] += 1
                stato = stato_in_repo(p)
                if stato is None:
                    stato = stato_in_oam(p)
                if stato is not None:
                    if stato != "ok":
                        (non_verif if stato == "assente" else bad_paths).append((f, n, p))
                    continue
                testa, _, coda = p.partition("/")
                clone = next((r for n, r in PROGETTI.items() if n.lower() == testa.lower()), None)
                # Un percorso scritto nel CLAUDE.md di un progetto è relativo alla radice del
                # SUO repo (`worker/README.md`), o di quello del gemello che la riga nomina:
                # si cerca quindi anche nella radice di ogni clone dei progetti.
                if not (any((d / p).exists() for d in (base, SITO, TOOLS, SITO.parent))
                        or (clone is not None and coda and (clone / coda).exists())
                        or any((r / p).exists() for r in PROGETTI.values())
                        or (AIV.exists() and (AIV / p).exists())
                        # `AIV/CLAUDE.md` vuol dire la radice del repo di AIV: il prefisso è il
                        # nome del repo, come `Roccobot/earthsea` per i progetti, e dal
                        # 2026-09-27 nell'hub non c'è più una cartella con quel nome.
                        or (testa.lower() == "aiv" and coda and (AIV / coda).exists())):
                    # ⚠️ Un percorso che vive nel repo di un progetto NON clonato è non
                    # verificabile, non rotto (difetto trovato il 2026-09-27 da una sessione su
                    # AIV, senza `arda` né `earthsea`: sette percorsi giusti come `worker/` e
                    # `scripts/` davano 'inesistente' e l'hook bloccava ogni commit). Lo si
                    # riconosce dal repo nominato nelle righe intorno, dal nome del progetto in
                    # testa al percorso, o da una prima cartella che l'hub e `tools` non hanno.
                    # Il prezzo, dichiarato come per AIV: in una sessione senza quei repo un
                    # percorso davvero sbagliato con una cartella inventata non si vede.
                    # Vale anche per AIV, i cui percorsi il brief scrive senza il prefisso
                    # `AIV/` (`tools/feedback-check.py`, visto il 2026-09-27).
                    # ⚠️ Dal 2026-10-31 conta anche un percorso scritto in un file di `rules/`: le
                    # regole universali nominano file che vivono nel repo di OGNI progetto
                    # (`docs/Stores.md`, `docs/Removed.md`), e senza quei cloni il percorso non si
                    # può cercare. La cartella `docs/` dell'hub lo faceva passare per rotto, e il
                    # gancio bloccava ogni commit delle sessioni senza il clone di Aomidori.
                    progetto_assente = (aiv_missing or any(not r.exists() for r in PROGETTI.values())) and bool(coda) and (
                        f.is_relative_to(TOOLS / "rules")
                        or cita_progetto_assente(righe, n - 1, intorno=2)
                        or (aiv_missing and cita_aiv(righe, n - 1))
                        or (clone is not None and not clone.exists())
                        or not any((d / testa).exists() for d in (base, SITO, TOOLS)))
                    dove = (non_verif if (aiv_missing and p.startswith("AIV/")) or progetto_assente
                            else bad_paths)
                    dove.append((f, n, p))
            for s in sect_refs(righe, n - 1):
                if s in SKIP_SECTS:
                    continue
                seen["sect"] += 1
                if norm(s) not in titles:
                    assente = ((aiv_missing and cita_aiv(righe, n - 1))
                               or cita_progetto_assente(righe, n - 1))
                    dove = non_verif if assente else bad_sects
                    dove.append((f, n, s))

    def rel(p):
        for etichetta_repo, radice in (("SITO", SITO), ("TOOLS", TOOLS), ("AIV", AIV),
                                       *PROGETTI.items()):
            try:
                return f"{etichetta_repo}/{p.relative_to(radice)}"
            except ValueError:
                continue
        return str(p)

    def avviso(label, voci, hint):
        if not voci:
            return
        print(f"\n(avviso) {label}, non contato come difetto: {len(voci)}")
        for f, n, x in voci:
            print(f"   {rel(f)}:{n}  ->  {x}")
        print(f"   {hint}")

    def report(label, rotti, hint):
        if not rotti:
            return
        print(f"\n!! {label}: {len(rotti)}")
        for f, n, x in rotti:
            print(f"   {rel(f)}:{n}  ->  {x}")
        print(f"   {hint}")

    report("link markdown a file inesistenti", bad_links,
           "correggi il percorso, o aggiungi l'eccezione a SKIP_PATHS se il file non deve esistere")
    report("titoli con dentro date o versioni", volatile,
           "un titolo è un identificatore: sposta data e versione nel corpo, o i rimandi lo perderanno")
    report("caratteri fuori regola", bad_chars,
           "fuori dal codice l'em-dash e i suoi simili non si usano; una lettera non latina è "
           "sempre un difetto e si nomina per codepoint")

    report("formule fuori regola", bad_lex,
           "la forma bandita si riscrive: vedi `Roccobot.md` § '🙂 Formule da non usare'. "
           "Fra backtick è una citazione e non blocca")
    if lex_avvisi:
        print(f"\n(avviso) registro da guardare, non contato come difetto: {len(lex_avvisi)}")
        for f, n, det in lex_avvisi[:12]:
            print(f"   {f.name}:{n} {det}")

    # ⚠️ I tre controlli del brief sono PREFERENZE (regole universali 7.70): si segnalano e non
    # contano come difetti, perché la pulizia del brief non deve fermare il commit di chi scrive
    # altro.
    bad_intro, nota_intro = check_intro()
    avviso("riquadro del brief fuori sincrono", bad_intro,
           "la sorgente è la skill handoff: si modifica là e si ricopia nel brief, verbatim")
    if nota_intro:
        print(f"\n(avviso) {nota_intro}, non contato come difetto")

    bad_evase, nota_evase = check_brief_evase()
    avviso("voci evase rimaste nel brief", bad_evase,
           "una voce fatta si cancella, non si annota: skill handoff, regola n. 3")
    if nota_evase:
        print(f"\n(avviso) {nota_evase}, non contato come difetto")

    bad_card = check_brief_card()
    avviso("lavori del brief senza la card della bacheca", bad_card,
           "crea la card (titolo `Codice: che cosa`, etichetta del progetto) e scrivi il "
           "collegamento nella voce: `Roccobot.md` § '📌 La bacheca di lavoro (Trello)'")

    # ⚠️ Senza il repo sibling, un rimando ai suoi file non è ROTTO: è soltanto
    # NON VERIFICABILE, e i due casi non si confondono (regola universale: un
    # errore che risponde 'non trovato' non prova un'assenza). Trattarli come
    # difetti bloccherebbe ogni commit nelle sessioni che montano un solo repo.
    label = "non verificabili senza l'altro repo" if missing_repo else None
    if missing_repo:
        if bad_paths or bad_sects:
            print(f"\n(avviso) {len(bad_paths) + len(bad_sects)} riferimenti {label}, "
                  "non contati come difetti")
        bad_paths, bad_sects = [], []
    else:
        report("percorsi citati inesistenti", bad_paths,
               "un file citato che non c'è è un rimando morto")
        report("rimandi a sezioni inesistenti", bad_sects,
               "il titolo citato non esiste in nessun file di regole: aggiornalo alla nuova collocazione")
    if non_verif and not missing_repo:
        print(f"\n(avviso) {len(non_verif)} riferimenti ad AIV o ai repo dei progetti non "
              "verificabili senza quei repo, non contati come difetti")

    tot = sum(seen.values())
    rotti = (len(bad_links) + len(bad_paths) + len(bad_sects) + len(volatile)
             + len(bad_chars) + len(bad_lex))
    if missing_repo:
        print(f"\nNota: {TOOLS} non è agganciato a questa sessione, quindi il controllo è "
              "PARZIALE: restano i link interni, i titoli e i caratteri, non i rimandi ai file "
              "di regole universali. Per il controllo completo, aggancia il repo.")
    # ⚠️ Si DICHIARA anche l'altra assenza, invece di saltarla in silenzio: un controllo che
    # non guarda un repo e non lo dice si legge come 'là è tutto in ordine', che è il falso
    # negativo peggiore (regola universale sui controlli che non fanno prova).
    if aiv_missing:
        print(f"\nNota: {AIV} non è agganciato, quindi `AIV/CLAUDE.md` non è stato guardato "
              "e i suoi titoli non sono nell'indice: i rimandi che lo nominano restano non "
              "verificabili. Non è un difetto: è copertura mancante.")
    assenti = [n for n, r in PROGETTI.items() if not r.exists()]
    if assenti:
        print(f"\nNota: i repo dei progetti {', '.join(assenti)} non sono agganciati, quindi i "
              "loro `CLAUDE.md` non sono nell'indice e i rimandi che li nominano restano non "
              "verificabili. Non è un difetto: è copertura mancante.")
    if VERBOSE or rotti:
        print(f"\n{tot} riferimenti controllati in {len(present)} file "
              f"({seen['link']} link, {seen['path']} percorsi, {seen['sect']} rimandi a sezione), "
              f"{len(titles)} titoli indicizzati.")
    print("refcheck: tutto in ordine" if not rotti else "refcheck: DIFETTI TROVATI")
    return 1 if rotti else 0


if __name__ == "__main__":
    sys.exit(main())
