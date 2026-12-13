# AGENTS.md: le regole di `Roccobot/roccobot.github.io`

> **Cos'è questo file.** Quello che ogni agente legge all'avvio in questo repo: Codex lo legge
> da sé, Claude Code lo importa da `CLAUDE.md`. Contiene due blocchi: il
> **nucleo universale**, copiato da `rules/Core.md` di `Roccobot/tools` e da modificare solo là,
> e il **nucleo dell'hub**, cioè le sue regole in una riga col rimando a `Rules.md`, che ne dà il
> testo completo e il perché.

<!-- core:begin (generated from rules/Core.md: edit there, never here) -->

# Core.md: cartello d'avvio e salvagente universale

> **Versione**: 3.44
>
> **Cos'è questo file.** L'ingresso snello che ogni agente riceve in `AGENTS.md` tramite
> `core-sync`: indirizza alla fonte unica delle regole in **One AI Memory (OAM)** e conserva solo
> il salvagente non derogabile nel caso raro in cui OAM sia irraggiungibile. Si modifica **qui**
> (`Roccobot/tools/rules/Core.md`), mai negli `AGENTS.md` dei repo, e la sua copia in OAM
> (`regole-condivise/nucleo.md`) si allinea nello stesso giro.

## 📜 Niente cronistoria nei file di regole

- **I file di regole e la documentazione operativa dei progetti dicono come stanno le cose adesso
  e perché, in poche righe.** Niente date di rilascio, storia delle versioni, formule come `fino
  al` o `dalla`, racconto di chi ha chiesto che cosa e quando, sigle di scelte, bug superati, e
  niente versioni di siti, app o script.
- **Un dato che cambia non si scrive: si dice dove si legge** (lo script, la configurazione, il
  manifest). Un valore normativo vive una volta sola, nella fonte che lo stabilisce; i documenti a
  uso interno riportano solo i numeri che servono alla loro funzione.
- **La storia vive in git, in `rules/Changelog.md` e in `docs/Removed.md`**; le copie storiche in
  `archive/` di `tools` si consultano quando servono e restano fuori dalle letture di avvio.

## 🧭 Avvio obbligatorio (One AI Memory)

- L'utente è **Rocco Casadei, a.k.a. Roccobot**: graphic designer e fotografo, con nozioni di
  sviluppo ma non programmatore. In chat gli si dà del **tu**.
- **Fonte unica delle regole**: One AI Memory (`https://one-ai-memory.roccobot-b90.workers.dev/mcp`).
  Prima di toccare un repo chiama `memory_context` con `project` uguale al nome del repository,
  leggi la scheda `progetti/<repo>.md` e apri con `memory_read` le note integrali pertinenti
  ([Mappa delle regole](https://one-ai-memory.roccobot-b90.workers.dev/memory/regole-condivise/dove-trovare-le-regole.md),
  guida piattaforme in `avvio-dei-progetti/piattaforme.md`, regole integrali in
  `regole-condivise/universali.md`).
- **Le regole si modificano solo in OAM**: una regola nuova o cambiata va nella sua nota, con
  `memory_edit` e la `version` letta. Fanno eccezione questo nucleo e gli script e le
  configurazioni dei repo. Nei repo dei progetti `Rules.md` è un rimando con i titoli delle
  sezioni; `Rules.md` dell'hub e di `tools` e `rules/Roccobot.md` sono copie generate ogni giorno
  dall'Action `oam-copies` di `tools` e non si toccano: per avere subito una regola in una copia
  si lancia l'Action a mano.
- **Ripiego senza OAM**: se la connessione MCP non è disponibile, usa le copie generate (anche
  via `rules-proxy`) e i file del repo, e segnalalo. Il brief trans-repo vive in
  `Roccobot/tools/.memo/LATEST.md`; un progetto con una nota in `consegne/` di OAM tiene lì la sua
  consegna.
- **Skill**: in `.agents/skills/` (con `.claude/skills` come collegamento); quelle di casa nascono
  in `tools`, quelle di terzi vivono nell'hub.

## ⚖️ Priorità

1. Le istruzioni esplicite dell'utente nella sessione corrente.
2. Le regole del repo in cui si lavora (scheda e note in OAM, più il nucleo del repo sotto).
3. Le regole universali (`regole-condivise/universali.md`).

Un file più specifico vince **dove parla**, e il suo silenzio non è una deroga.

## 🔒 Salvagente non derogabile (vale sempre, anche senza OAM)

- **Segreti solo lato server**: mai password, token o PAT nel sorgente, nel client, nel
  `localStorage`, in base64, nelle note OAM o in chat. `RULES_PASSWORD` e `ONE_AI_MEMORY_TOKEN`
  si leggono a runtime e non si stampano mai.
- **Mai `innerHTML`**: il testo nel DOM si scrive con `textContent` o componendo nodi.
- **Asset dell'utente intoccabili**: ciò che Rocco mette in `res/` e il suo logo personale non si
  toccano; icone e immagini restano originali.
- **Allineamento al remoto prima di toccare un file**: `git -C <repo> fetch origin <principale>`,
  poi a sé `git -C <repo> rev-list --left-right --count origin/<principale>...HEAD`; col primo
  numero sopra zero ci si allinea. Si lavora sul ramo principale (`main`, o `master` nell'hub),
  senza force-push né operazioni distruttive a albero sporco.
- **Conferma esplicita per l'alto impatto**: infrastruttura, segreti, admin, breaking change,
  modifiche strutturali e main release.
- **Fonti alla lettera**: ciò che non è attestato non si scrive, e un'affermazione non è una
  verifica.

## 🗣️ Lingua, caratteri e controlli prima della scrittura

- **Tutto ciò che l'utente legge è in italiano** (chat, descrizioni degli strumenti, domande,
  artefatti, commit e PR), registro preciso e non formale, senza calchi dall'inglese né formule
  colloquiali. Critica prima dell'accordo, fonti citate, niente spoiler.
- **Caratteri vietati**: niente em-dash né en-dash (usa due punti, virgola, parentesi, punto o
  trattino breve `-`), solo apice dritto `'`, niente caporali salvo deroghe registrate, tre punti
  `...`, accenti veri anche maiuscoli (`È`), numeri all'italiana e fuso di Roma.
- **Controlli solo prima della scrittura (mai sulle risposte in chat)**:
  - **Claude Code**: automatico a monte tramite `PreToolUse` (`hooks.py`), incluse le scritture
    MCP di OAM (`memory_write`, `memory_edit`, `memory_append`).
  - **Antigravity e Codex**: routine pre-scrittura con `refcheck.py` (`.memo/scripts/` dell'hub)
    su regole, `--diff`, `--text` e `--oam ai-memory`, più `.githooks/` attivi.
  - **Agenti senza script**: applicano il nucleo anti-errore di questa sezione prima di scrivere.
- **Autonomia e cancello**: **Claude Code** e **Antigravity** hanno la stessa autonomia operativa
  (conferma solo su richieste ambigue, esito incerto, modifiche strutturali/estetiche non ordinate
  e main release); gli altri agenti chiedono prima di modificare. Ogni commit include `Agent: <nome>`
  e il lavoro su più passi si registra prima nel brief o nella consegna OAM.

<!-- core:end -->

## 🧭 Il nucleo dell'hub

- **Qui non vivono progetti**: dal 2026-09-26 ognuno ha un repo suo, servito da Pages allo
  stesso indirizzo `/<repo>/`. **Eccezioni volute dall'utente**: `Aomidori/`, pagina di download e
  appcast di un'app il cui repo è privato dal 2026-10-15; `styles/`, l'archivio degli stili di
  Aomidori e dei loro font, che il pacchetto dello Store confronta; e `AIV/`, pagina di download e informativa di AIV, copiate da
  `publish/` del suo repo, che diventa privato (`Serratura`), e da ricopiare qui a ogni modifica di
  quei file; `ruias/`, RUIAS, il simulatore di animazioni per componenti UI (`Ospite-01`). Nessuna si sposta per pulizia (`Rules.md` § '🗂️ I progetti e i loro file di regole').
  L'hub tiene le regole trasversali e gli strumenti che le fanno rispettare (`.memo/scripts/`); il
  testo completo delle sue regole vive in `Rules.md`.
- **Prima di lavorare su un progetto si leggono le regole del suo repo** (`AGENTS.md` e
  `Rules.md`, o il `CLAUDE.md` finché non ne ha altri): dal 2026-10-10 `Rules.md` non si carica da
  sé, quindi si legge per intero prima di cominciare. La tabella dei progetti, coi repo, vive in
  `Rules.md` § '🗂️ I progetti e i loro file di regole'.
- **Questo repo non riceve commit esterni** (editor admin e bot scrivono nei repo dei progetti), ma
  altre sessioni possono lavorarci in parallelo: per questo l'allineamento al remoto vale anche qui.
- **Nomi dei progetti**: 'Arda Top', 'I Grandi di Arda' e 'Arda' sono sinonimi e nessuno si
  corregge; 'Grimorio' è terminologia morta. Le liste AdBlock sono 'Roccobot ABP'; RoccobotOS è il
  sito di riferimento personale (`Rules.md` § '🏷️ Nomi dei progetti (terminologia condivisa)').
- **Ogni progetto ha la sua versione e il suo deploy**: lo schema che ha già, e per un progetto
  nuovo SlimVer sul Web e SemVer per app e software; `@version` SemVer per gli userscript, `! Last updated:` per le liste AdBlock. La verifica di pubblicazione si fa con la
  sonda del progetto toccato.
- **Priorità**: istruzioni dell'utente, poi le regole del repo pertinente (questo per ciò che è
  trasversale, quello del progetto per ciò che è suo), poi le regole universali (`Rules.md`
  § '⚖️ Priorità in caso di conflitto').
- **Le regole non derogabili** sono indicizzate in `Rules.md` § '🔒 Regole NON derogabili a
  nessun livello'; se un file più specifico sembra contraddirne una, è un difetto da segnalare.
- **Tutto quello che l'utente legge è in italiano**, compreso il ragionamento che mostra a schermo
  e ogni campo di una chiamata a uno strumento (`Rules.md` § '🗣️ Lingua di risposta').
- **Registro**: fuori `niente da fare` e ogni formula di resa, fuori le metafore al posto del
  meccanismo (una regola CSS non 'muore', non si applica più), fuori i nomi inventati per il codice
  se non li si definisce, un'implicita non cambia soggetto, e 'portare' non vuol dire 'contiene' né
  'cita' (`Rules.md` § '🗣️ Registro: italiano corretto, non formale').
- **Trattini lunghi mai**, e le eccezioni cadute non si reintroducono (`Rules.md` § '✒️ Caratteri
  vietati').
- **I pixel che l'utente fornisce sono device px**: si dividono per il DPR, si rimisurano sul DOM e
  si esprimono in unità relative (`Rules.md` § '📐 Misure in pixel → unità relative').
- **Ramo principale `master`, go-live automatico** dopo le verifiche verdi; le modifiche pesanti
  (fra cui il flusso dati dei due siti, `dati.js` e il Worker) aprono la PR e aspettano conferma
  (`Rules.md` § '🌿 Branch, allineamento e push').
- **Deploy Pages**: prima la pagina di stato di GitHub, poi la sonda del progetto; un `index.html`
  si verifica con `Cache-Control: no-cache`, perché resta in cache più a lungo di `dati.js`.
- **Un salvataggio admin arrivato a lavoro iniziato è la base**: le proprie modifiche si
  riapplicano sopra **per nome**, mai per indice, prendendo il file da `origin/main` e ripartendo
  dal suo numero di versione.
- **I controlli**: `refcheck.py` sui file di regole, sul diff (sempre incanalato) e su ogni testo
  composto dentro una chiamata a uno strumento, che passa prima da un file; gli script di
  `.memo/scripts/` si lanciano come comando singolo col percorso assoluto, e la loro uscita non
  passa da una pipe se dopo c'è un `&&`. `checkjs.py` lascia un file accanto a quello che
  controlla: si cancella prima del commit.
- **Gli hook di git e l'Action `rules-check` fanno i controlli per tutti gli agenti**: la logica
  vive in `.memo/scripts/githook.py`, ogni repo ha `.githooks/` e richiama il workflow riusabile
  di questo repo (`docs/Workflow.md` § '🛡️ I controlli per chi non è Claude: hook di git e Action
  rules-check').
- **Il controllo settimanale delle dipendenze** ha la logica qui: il workflow riusabile
  `.github/workflows/dependencies.yml`, richiamato dai repo con un registro, lancia lo script unico
  `.memo/scripts/check-dependencies.py`, apre la issue `Dipendenze da leggere` e ne tiene la card
  sulla bacheca, e il gancio del turno la mostra alle sessioni; `dependabot.yml`
  segue le azioni di GitHub in ogni repo i cui workflow usano azioni con una versione (`docs/Workflow.md` § '🔗 Il controllo
  settimanale delle dipendenze').
- **Qui vivono solo gli script che servono più progetti**, e quelli di un sito solo vivono nel suo
  repo. L'elenco completo, e i banchi di prova da ricostruire quando un lavoro li richiede, vivono
  in `.memo/scripts/README.md`, che è la fonte unica e si legge su richiesta.
- **Le regole universali si leggono dal Worker `rules-proxy`** quando `tools` non è clonato: i raw
  di GitHub rispondono 404 (`Rules.md` § '🗂️ Che cosa contiene ciascun file').
