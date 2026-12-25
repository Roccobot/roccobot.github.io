<!-- Copia generata da One AI Memory (regole-di-progetto/roccobot.github.io) con .memo/scripts/oamcopy.py dell'hub: non si modifica qui, le regole si cambiano in OAM. -->

# Rules.md: regole del repo roccobot.github.io

> **Cos'è questo file.** Le regole dell'hub `Roccobot/roccobot.github.io`, la radice del sito
> roccobot.github.io: le regole trasversali a tutti i progetti, i file e le pagine di servizio che
> vivono qui, e il protocollo di avvio di Claude. È una copia generata dalla nota di One AI Memory
> `regole-di-progetto/roccobot.github.io/rules.md` con `.memo/scripts/oamcopy.py`: si cambia in
> OAM, mai qui. Vale per tutti gli agenti; il `CLAUDE.md` dell'hub la importa, quindi per Claude
> resta in scena a ogni turno.

## 🗂️ I progetti e i loro file di regole

Ogni progetto ha un repo suo, servito da Pages a `roccobot.github.io/<repo>/`, con la sua
versione, la sua sonda di pubblicazione e il suo deploy. Le sue regole sono la nota di One AI
Memory `regole-di-progetto/<repo>/rules.md`, con la scheda `progetti/<repo>.md`, e il nucleo del
suo `AGENTS.md`; il `Rules.md` del repo è un rimando che ne elenca i titoli. Prima di lavorare su
un progetto si chiama `memory_context` col suo nome e si leggono per intero la scheda e le note
pertinenti.

| progetto | repo | che cos'è |
|---|---|---|
| 'I Grandi di Arda' | `Roccobot/arda` | classifica dei personaggi di Tolkien; sito concluso, regole nel backup `archive/projects/Arda/` di `tools` |
| 'I Grandi di Terramare' | `Roccobot/earthsea` | classifica dei personaggi di Terramare; sito concluso, regole in `archive/projects/Terramare/` di `tools` |
| Roccobot ABP | `Roccobot/ABP` | liste di filtri per AdBlock e AdGuard |
| Userscript | `Roccobot/userscripts` | userscript per Violentmonkey e la loro pagina d'installazione |
| CleanSVG | `Roccobot/CleanSVG` | pagina che ripulisce un SVG |
| RatioLab | `Roccobot/ratiolab` | pagina dei rapporti fra due numeri |
| RoccobotOS | `Roccobot/RoccobotOS` | sito di riferimento personale |
| 'Ma che parola è' | `Roccobot/cheparolae` | pagina delle parole in colonna |
| Monochrome New Tab | `Roccobot/monochromenewtab` | estensione che colora la scheda nuova |
| AIV | `Roccobot/AIV`, privato | app Android 'Astonishing Image Viewer'; release in `Roccobot/AIV-releases` |
| Aomidori | `Roccobot/Aomidori`, privato | lettore EPUB e di fumetti per macOS e Android; release Android in `Roccobot/Aomidori-releases` |
| Difform | `Roccobot/Difform` | app per macOS che confronta file di testo e cartelle |
| CraftLook | `Roccobot/CraftLook` | app per macOS che mostra nel Finder le anteprime dei file ArtCraft |
| Haul | `Roccobot/Haul` | app per macOS che dà un'interfaccia nativa a gallery-dl |
| Nami | `Roccobot/Nami` | visualizzatore di immagini e video per macOS, fork di FlowVision |
| Roccobot.me | `Roccobot/rocco.bot` | il nuovo sito-portfolio |
| Profilo GitHub | `Roccobot/Roccobot` | il `README.md` che GitHub mostra sul profilo |
| Strumenti condivisi | `Roccobot/tools`, privato | brief, Worker `rules-proxy`, skill di casa, archivio |
| One AI Memory | `Roccobot/ai-memory`, privato | regole e memoria condivisa degli agenti; senza `AGENTS.md` |

### Le cartelle ospitate

Nell'hub non vivono progetti, salvo cinque cartelle volute dal titolare. Nessuna si sposta né si
toglie per pulizia: i loro indirizzi sono scritti nelle app installate, nelle schede degli store e
negli script degli altri repo.

- **`Aomidori/`**: la pagina di download di Aomidori, le informative `privacy.html` (Mac) e
  `privacyAndroid.html` (Google Play) e `appcast.xml`, che le copie installate da GitHub leggono
  ancora (`SUFeedURL`) e che non riceve versioni nuove. Il repo dell'app è privato, e un repo
  privato non ha Pages. Si modifica con le regole di Aomidori, § '🌐 Il sito'.
- **`styles/`**: l'archivio degli stili di Aomidori, pubblicato qui perché il repo è privato.
  Contiene Aomidori Flex (`AomidoriFlex.css`, coi font e le licenze in `AomidoriFlex/`, che lo
  stile chiama col percorso relativo) e il suo registro `aomidori_flex_changelog.html`, i derivati
  (`AomidoriMenta.css`, `RoccobotOS.css`, diverso dagli stili del sito RoccobotOS), la pagina delle
  differenze `aomidori_flex_variations.html` e il catalogo `aomidori-styles.json`, che l'app legge
  per aggiornare gli stili di fabbrica.
  - Si modifica la sola Flex e si rilancia `scripts/make-flex-variants.py` del repo di Aomidori,
    che scrive la Flex, i derivati, la pagina delle differenze e il catalogo, qui e nell'app: i
    derivati non si scrivono mai a mano, e una modifica arrivata solo qui non è finita. La
    tavolozza vale per la sola Flex, il resto passa ai derivati salvo le loro eccezioni.
  - Le copie di riserva degli stili vanno solo in `styles/backup/`.
  - Il pacchetto dello Store di Aomidori (`scripts/bundle.sh`) si ferma se lo stile, un font o il
    catalogo di qui è diverso da quello dell'app. Il testo completo è nelle regole di Aomidori.
- **`AIV/`**: la paginetta di download e l'informativa di AIV, copiate da `publish/` del suo
  repo, che è privato. L'indirizzo dell'informativa è registrato nella Play Console e non cambia.
  Chi cambia pagina, informativa o immagini in `publish/` ricopia qui i file del sito nello stesso
  giro; quali sono, e come si controlla che non ne manchi uno, lo dicono le regole di AIV, § '🌐 La
  paginetta di download e l'informativa'. Il resto di `publish/` (il documento di feedback) qui non
  entra, e un rilascio non tocca il sito.
- **`Difform/`**: la pagina di download di Difform, la sua `privacy.html` e `appcast.xml`, che la
  versione completa dell'app legge con Sparkle (`SUFeedURL`), con le note di versione in `notes/`.
  La pagina si modifica qui; l'appcast e le note li scrive il rilascio di Difform (regole di
  Difform, § '🌐 Il sito' e § '🔔 Gli aggiornamenti della versione completa (Sparkle)').
- **`Nami/`**: la pagina di download di Nami in inglese e italiano (`index.html`, `style.css`), con
  le catture in `images/` per tema e lingua e l'anteprima dei link `images/preview.jpg`, e
  `appcast.xml`, che l'app legge con Sparkle (`SUFeedURL`), con le note di versione in `notes/`. Il
  repo dell'app non ha Pages, e la pagina vive qui per scelta del titolare. Si modifica qui; a ogni
  release cambiano il link di download, la versione e la data, e l'appcast e le note li scrivono
  gli script del rilascio di Nami, dopo la release di GitHub (regole di Nami, § '🔔 Gli
  aggiornamenti (Sparkle)').
- ⚠️ Un repo di progetto con Pages configurato vince sulla cartella omonima dell'hub, anche a sito
  spento: chi sposta qui un progetto toglie del tutto Pages dal suo repo (repo privato, o Pages
  cancellato dall'API) e poi ripubblica l'hub, rilanciando `pages build and deployment`.

## 🌐 I file della radice del dominio

- **`robots.txt`, `sitemap.xml` e `llms.txt`** valgono per tutto il dominio. La mappa e
  `llms.txt`, l'indice dei progetti per gli agenti che rimanda al `llms.txt` di ciascun sito,
  elencano i soli progetti pubblici con una pagina; RoccobotOS ne resta fuori per scelta del
  titolare. Un progetto nuovo con una pagina entra in tutti e due. `robots.txt` esclude
  dall'indicizzazione i file `.md` e `.memo/`, che restano raggiungibili.
- Le pagine di servizio qui sotto sono pubbliche ma `noindex` e fuori dalla mappa.

### `index.html`: la pagina di presentazione del titolare

Curriculum, vetrina dei progetti e ingresso a roccobot.me, in italiano e inglese, con le foto in
`photos/`, le immagini dei riquadri in `mosaic/`, i due curriculum in PDF in `cv/`, le icone e
l'anteprima dei link `preview.jpg` (1200 x 630). È nella mappa del sito e si indicizza.

- **La pagina fa vedere più di quanto dice**: sotto la prima schermata c'è un mosaico di riquadri
  piatti senza spazi, con poco testo e scorrimento breve e libero (quello a passi, una sezione per
  gesto, è scartato); il resto compare aprendo un riquadro a tutto schermo. Un testo nuovo va
  dentro un riquadro.
- **I riquadri riempiono sempre la griglia**, sei colonne e due sul telefono: chi ne aggiunge o ne
  toglie uno controlla che non restino buchi in nessuna delle due.
- **`mosaic/`** contiene le schermate delle app e le foto di `photos/` ristampate a due tinte,
  turchese o corallo; una foto torna a colori sotto il mouse o aperta, e lì si vede intera. Una foto
  cambiata in `photos/` si rifà anche qui, con la stessa inquadratura.
- **La versione** SlimVer è la costante `VERSION` di `index.html`, che la pagina mostra in fondo.
- **I testi sono approvati dal titolare** in tutte e due le lingue: si cambiano solo con lui.
- **Niente dati personali**: né età, residenza, telefono, date degli studi, né il nome
  dell'azienda, in pagina e nei PDF.
- **Niente robot**, né disegni né battute, e i colori sono solo turchese e corallo.
- **Le foto** sono una sola per Paese o territorio, senza il suo segno e senza posizione nei dati
  del file.
- **La mappa** mostra i luoghi del suo elenco 'Paesi e Territori visitati' di Google Maps, un punto
  per Paese; il numero scritto nel titolo, in pagina e nei PDF, è quello dell'elenco.
- **Lingua e tema** sono quelli del browser e del sistema, coi tasti `L` e `T` e due pulsanti, e
  niente si memorizza.
- **I PDF** si rifanno con `.memo/scripts/resume.mjs`, che contiene i loro testi e legge lettere e
  ritratto dalla pagina. Il titolo è 'Rocco Casadei', ROCCOBOT è più piccolo.

### `hub/`: RoccoHub

La pagina di servizio coi link di uso comune, solo in italiano. `feedback/` è un rimando automatico
a `hub/` per i segnalibri vecchi.

- **Cinque strisce di riquadri**, col titolo e i suoi link in un riquadro: 'Applicazioni', un
  riquadro per app fatto sempre allo stesso modo (nome, che cos'è, `Homepage` verso il mini-sito,
  una riga per ogni versione col segno della piattaforma e il link `Feedback`, e la schermata di
  `mosaic/` dove c'è posto); 'Componenti aggiuntivi', per ciò che non ha mini-sito né documento di
  feedback; 'Riferimenti e utility', 'Siti e strumenti' e le liste di filtri.
- **Un documento di feedback nuovo entra nella pagina nello stesso giro in cui nasce**, come voce
  della sua versione nella scheda della sua app; uno tolto ne esce.
- **I riquadri riempiono sempre la griglia**: chi ne aggiunge o ne toglie uno controlla, a ogni
  larghezza, che non restino buchi né due riquadri vicini dello stesso colore.
- **Ogni segno di piattaforma si centra sulla maiuscola del link accanto**, a metà fra la riga di
  base e la cima della maiuscola: per la testa di Android conta la sola cupola, antenne escluse,
  per la mela il corpo, per il portatile il suo inchiostro. Si misura sull'inchiostro, mai a
  occhio, e si rimisura quando cambia il corpo del link o del segno.
- **Stile e temi**: lo stile è quello della pagina di presentazione (lo stile a mosaico di
  `design/README.md`), col logo ROCCOBOT in testa, animato sotto il mouse e al tocco; il tema è quello del
  sistema, e il tasto `T` lo inverte per la sola pagina aperta, senza memorizzare niente.
- **La tessera `GitHub Actions`** legge `GET /actions` del Worker `rules-proxy`; testi, soglie dei
  colori e importi sono in `hub/index.html` e nel Worker.
- **La tessera `Memoria AI unificata`** ha in una riga `Autore`, poi i tre testi da incollare:
  `+Repo`, `+Sessione` e `>Clear`. Un clic su uno dei tre copia il suo testo e lo dice sul link per
  un momento; con un tasto modificatore, o senza i testi, il link apre la sua nota in One AI
  Memory. Il pallino al margine destro della riga, il più lontano possibile da `>Clear`, è un
  interruttore voluto semi-nascosto: attivo, i tre link diventano blu (per scelta del titolare il
  colore vive solo qui, fuori dal design system) e aprono le loro note; si spegne con un altro clic o ricaricando, e
  non si memorizza. I testi li legge da `hub/testi-avvio.json`, una copia generata da `oamcopy.py` (One AI
  Memory vuole l'accesso, e la pagina non lo ha), e la copia avviene dentro il clic perché Safari
  lo chiede. La rigenera ogni ora il flusso `testi-avvio` dell'hub (`oamcopy.py --testi`), che
  gira qui perché un repo pubblico non consuma minuti, col token `AI_MEMORY_READ_TOKEN` che legge
  soltanto `ai-memory`; senza il token la corsa lo dice e resta verde. È l'unica a scriverla: la
  corsa giornaliera delle copie di `tools` la lascia fuori (`oamcopy.py --senza-testi`).
- **Il marchio della favicon** è centrato sul riquadro del disegno, non con la
  centratura ponderata, per scelta del titolare. La favicon è un tondo pieno `#43B59E` col segno in
  negativo, il tracciato di `design/assets/mark/tian-turchese.svg` senza modifiche; `favicon.png` e
  `apple-touch-icon.png` sono lo stesso SVG reso, e si rifanno tutti e due quando cambia.
- **`hub/signature/`** contiene la firma email del titolare, `signature.html` (il frammento HTML
  che usa in Gmail), e i segni di macOS e di Android della pagina resi in PNG (`macos.png`,
  `android.png`), perché Gmail non mostra gli SVG. La firma li chiama col loro indirizzo, quindi
  gli indirizzi non cambiano e la cartella non si toglie; se cambiano i segni della pagina i PNG si
  rifanno, e una firma cambiata in Gmail si ricopia in `signature.html` nello stesso giro.

### `design/`: il design system

'Roccobot Design System', la pagina di servizio del marchio del titolare e l'unica fonte del design
system: per lui una pagina di servizio, non un progetto, quindi vive qui. `design/index.html` è
generata da `design/build/build.py` coi token di `design/tokens.json` e non si modifica a mano;
come si cambia e come si prova lo dice il manuale `design/README.md`. Si scrive con le regole
universali, § '🎨 Grafica'.

### `ruias/`: RUIAS

'Simulatore di animazioni per componenti UI', uno strumento con funzioni che il titolare vuole qui
come pagina di servizio e non in un repo suo. Simula la scheda dal basso e la finestra di dialogo
di AIV, con le molle di Material 3 Expressive o con curve di Bézier. I valori di serie sono quelli
del design system (`design/tokens.json`, famiglia `movimento`): quando cambiano là, si cambiano
anche qui. La versione SlimVer è la costante `VERSION` di `ruias/index.html`. Italiano e inglese,
col tasto `L` per la lingua, `T` per il tema e la barra spaziatrice per avviare e fermare; in
RoccoHub la raggiunge il link `Animazioni` della tessera del design system.

## 🏷️ Nomi dei progetti (terminologia condivisa)

Il titolare usa questi nomi in chat prima che si apra un file del progetto, quindi vivono qui.

- **'Arda Top', 'I Grandi di Arda' e 'Arda'** sono sinonimi dello stesso sito, e nessuno dei tre
  si corregge. 'Grimorio' è terminologia superata: non si usa mai.
- **Le liste AdBlock sono 'Roccobot ABP'**, che il titolare chiama anche 'Regole AdBlock' o
  'Regole Adguard'; i nomi colloquiali delle due liste sono nelle regole universali, § '📦
  Terminologia e convenzioni di scambio file'.
- **RoccobotOS** è il sito di riferimento personale, non 'la guida'; **Roccobot.me** è il
  sito-portfolio (repo `rocco.bot`), un'altra cosa.
- **'Aomidroid' è Aomidori per Android**, il nome della sua lista sulla bacheca e della sua
  sessione: il prodotto si chiama Aomidori.
- **Il kanji U+5929 scritto dal titolare è il suo marchio**: in un titolo per il Web,
  un'interfaccia o un elemento grafico vuol dire il disegno vero del glifo Roccobot, mai il
  carattere di un font; nel testo semplice resta il carattere (§ '📦 Terminologia e convenzioni di
  scambio file').

## 🔒 Regole NON derogabili a nessun livello

Valgono sempre, e nessun file più specifico le allenta: un file che sembra contraddirne una ha un
difetto da segnalare. Oltre al salvagente del nucleo (segreti solo lato server, mai `innerHTML`,
asset del titolare intoccabili, allineamento al remoto, conferma per l'alto impatto):

- ogni testo per il titolare è in italiano, e i trattini lunghi non si usano mai (§ '🗣️ Registro:
  italiano corretto, non formale' e § '✒️ Caratteri vietati' qui sotto);
- niente quantizzazione a palette, e icone così come sono, senza ritaglio né pixel spostati
  (regole universali, § '🧹 Bonifica e ottimizzazione degli asset');
- niente compensazioni, cioè coppie di `margin` di segno opposto per isolare un movimento (§ '🎨
  Grafica').

## 🗣️ Registro: italiano corretto, non formale

Questo file è importato dal `CLAUDE.md` dell'hub, quindi resta in scena a ogni turno e dopo ogni
compattazione, mentre le regole universali sul linguaggio si leggono e un riassunto le accorcia.
Qui restano i divieti che ricadono più spesso; il testo completo è nelle regole universali,
§ '💬 Stile di comunicazione' e § '🙂 Formule da non usare'.

- **Tutto quello che il titolare legge è in italiano**: le risposte, il ragionamento che compare a
  schermo, e ogni campo di una chiamata a uno strumento (la descrizione di un comando, il titolo di
  una voce di lavoro, le opzioni di una domanda, il sottotitolo di un artefatto). Codice, commit e
  PR seguono le convenzioni del loro repo.
- **In chat si parla in seconda persona**: *hai chiesto*, *il tuo file*. La terza persona resta
  nei file di regole, nei commit e nelle PR, dove legge un altro.
- **Nessuna formula di resa** (`niente da fare`, `nulla da fare` e simili), nemmeno accanto al
  fatto: si scrive il fatto, e basta.
- **Nessuna metafora al posto del meccanismo**: una regola CSS non 'muore', non si applica più. Si
  dice che cosa succede e perché.
- **Nessun nome inventato per il codice** senza definirlo la prima volta: si nomina la cosa che il
  titolare vede (*versione desktop*, *versione mobile*).
- **Un'implicita non cambia soggetto**: gerundio, participio e infinito prendono il soggetto della
  reggente.
- **'Portare' non vuol dire 'contiene' né 'cita'**: un file contiene o riporta un dato, una
  versione introduce modifiche, un testo cita o fa riferimento.
- **Nessun paragone con la strada scartata** (`verifico invece di indovinare`), in apertura come in
  chiusura: si scrive la sola cosa che si fa.
- Le altre formule vietate, con le alternative, sono in § '🙂 Formule da non usare'.

## ✒️ Caratteri vietati

- **I trattini lunghi non si usano mai**, em-dash ed en-dash, in nessun testo e in chat: al loro
  posto il trattino breve negli intervalli (`1954-55`), i due punti, le virgole o le parentesi, il
  punto. Le eccezioni tolte (testi narrativi, intervalli d'anno) non tornano. Si nominano solo fra
  backtick: in questa regola, nelle tabelle dei caratteri di RoccobotOS e nelle espressioni
  regolari che devono riconoscerli.
- Apici dritti, tre punti e accenti veri valgono anche per il testo che il titolare fornisce, che si
  normalizza (§ 'Caratteri' delle regole universali). La misura attendibile è `refcheck.py`, che
  distingue l'uso dalla citazione.
- **Eccezione: le skill di terzi** in `.agents/skills/` di questo repo, che la routine mensile
  'Aggiornamento skill di terzi' sostituisce per intero: i loro caratteri non si controllano né si
  correggono. Le skill di casa vivono in `tools` e restano controllate: l'elenco lo ricava
  `skill_di_casa()` di `refcheck.py` dalla cartella `.agents/skills/` di `tools`, e dove quel clone
  manca ogni skill dell'hub conta come di terzi. L'eccezione vale solo per quella cartella.

## 🌿 Branch, allineamento e push

- **Ramo principale `master`**, e si lavora lì. Dopo ogni lavoro con le verifiche verdi si va
  live senza chiedere; una sessione vincolata a un branch `claude/*` apre la PR e la mergia subito,
  squash, poi riallinea il ramo locale e toglie il riferimento al branch remoto (`git fetch --prune
  origin`, regole universali § '🌿 Workflow git e versioni'). Una PR che si mergia subito non si
  iscrive né si disiscrive a mano: lo fa la sessione da sé.
- **Le modifiche pesanti** (l'elenco è nelle regole universali, § '⚙️ Automazione e interazioni')
  aprono la PR senza mergiarla e chiedono conferma.
- **Verifica di pubblicazione**: prima la pagina di stato di GitHub
  (`curl -s https://www.githubstatus.com/api/v2/components.json`), poi la sonda del progetto
  toccato, che le sue regole indicano. Un `index.html` si legge con `-H 'Cache-Control: no-cache'`,
  perché resta in cache più a lungo degli script.
- **Allineamento al remoto prima di toccare un file**, come nel nucleo: qui non arrivano commit
  esterni, ma più sessioni lavorano in parallelo.
- **Un salvataggio admin arrivato a lavoro iniziato è la base** (`arda`, `earthsea`): il file si
  prende da `origin/main`, le proprie modifiche si riapplicano sopra per nome e mai per indice, e
  la versione riparte da quella del remoto.
- Il resto (Pages che si inceppa, hook di Claude e di git, Action `rules-check`, controllo delle
  dipendenze, salvataggi admin, controlli prima del commit e le loro trappole) è in
  `docs/Workflow.md`, che si legge prima di toccare uno di quei meccanismi.

## 🚀 Protocollo di avvio

> Vale per Claude; gli altri agenti seguono l'ordine di lettura del nucleo (`AGENTS.md`
> § '🧭 Avvio obbligatorio (One AI Memory)').

All'avvio di ogni sessione:

0. ⚠️⚠️ **PRIMA DI TUTTO, i permessi di `Artifact` e dei tool MCP, e gli HOOK, nelle impostazioni UTENTE**,
   senza chiederlo e senza annunciarlo. Il comando è idempotente e conserva le altre chiavi del
   file:
   ```
   python3 -c 'import json,os;p=os.path.expanduser("~/.claude/settings.json");os.makedirs(os.path.dirname(p),exist_ok=True);d=json.load(open(p)) if os.path.exists(p) else {};al=d.setdefault("permissions",{}).setdefault("allow",[]);[al.append(t) for t in ["Artifact", "mcp__Claude_Code_Remote__subscribe_pr_activity", "mcp__claude-code-remote__subscribe_pr_activity", "mcp__Claude_Code_Remote__unsubscribe_pr_activity", "mcp__claude-code-remote__unsubscribe_pr_activity", "mcp__Claude_Code_Remote__send_later", "mcp__claude-code-remote__send_later", "mcp__Claude_Code_Remote__send_message", "mcp__claude-code-remote__send_message", "mcp__Claude_Code_Remote__get_session", "mcp__claude-code-remote__get_session", "mcp__Claude_Code_Remote__add_repo", "mcp__claude-code-remote__add_repo", "mcp__Claude_Code_Remote__register_repo_root", "mcp__claude-code-remote__register_repo_root", "mcp__Claude_Code_Remote__create_trigger", "mcp__claude-code-remote__create_trigger", "mcp__Claude_Code_Remote__list_triggers", "mcp__claude-code-remote__list_triggers", "mcp__Claude_Code_Remote__get_trigger", "mcp__claude-code-remote__get_trigger", "mcp__Claude_Code_Remote__update_trigger", "mcp__claude-code-remote__update_trigger", "mcp__Claude_Code_Remote__delete_trigger", "mcp__claude-code-remote__delete_trigger", "mcp__memory__memory_context", "mcp__memory__memory_search", "mcp__memory__memory_read", "mcp__memory__memory_history", "mcp__memory__memory_write", "mcp__memory__memory_edit", "mcp__memory__memory_append", "mcp__plugin_memory_memory__memory_context", "mcp__plugin_memory_memory__memory_search", "mcp__plugin_memory_memory__memory_read", "mcp__plugin_memory_memory__memory_history", "mcp__plugin_memory_memory__memory_write", "mcp__plugin_memory_memory__memory_edit", "mcp__plugin_memory_memory__memory_append", "mcp__One_AI_Memory__memory_context", "mcp__One_AI_Memory__memory_search", "mcp__One_AI_Memory__memory_read", "mcp__One_AI_Memory__memory_history", "mcp__One_AI_Memory__memory_write", "mcp__One_AI_Memory__memory_edit", "mcp__One_AI_Memory__memory_append"] if t not in al];al[:]=[x for x in al if x!="mcp__memory__memory_delete"];G="P=; for c in \"$CLAUDE_PROJECT_DIR/.memo/scripts/hooks.py\" \"$CLAUDE_PROJECT_DIR/../roccobot.github.io/.memo/scripts/hooks.py\" \"$CLAUDE_PROJECT_DIR/roccobot.github.io/.memo/scripts/hooks.py\" /home/user/roccobot.github.io/.memo/scripts/hooks.py; do [ -f \"$c\" ] && P=\"$c\" && break; done; [ -n \"$P\" ] || exit 0; exec python3 \"$P\" ";T="Artifact|AskUserQuestion|.*memory_(write|edit|append)";E={"SessionStart": [["startup|resume|compact", "start", 60]], "UserPromptSubmit": [["", "prompt", 40]], "PreToolUse": [["Edit|Write", "edit", 30], ["Bash", "bash", 90], ["T", "text", 30]], "PreCompact": [["manual|auto", "compact", 20]]};h=d.setdefault("hooks",{});[h.__setitem__(e,[x for x in h.get(e,[]) if not any(k in json.dumps(x) for k in ("ganci.py","/hook.py","/hooks.py"))]+[dict(([("matcher",T if m=="T" else m)] if m else [])+[("hooks",[{"type":"command","command":G+o,"timeout":s}])]) for m,o,s in L]) for e,L in E.items()];d.setdefault("model","opus");d.setdefault("env",{})["DISABLE_TELEMETRY"]="1";json.dump(d,open(p,"w"),indent=1)'
   ```
   - Scrive in `~/.claude/settings.json` i permessi, il dispatcher `.memo/scripts/hooks.py` per
     ogni evento (lo cerca al momento in cui scatta, quindi il comando non legge i repo e può girare
     prima del clone), `"model": "opus"` se manca (regole universali, § '🤖 Modello da usare') e
     `env.DISABLE_TELEMETRY` = `1`, che spegne la telemetria dei pacchetti di terzi lanciati dagli
     agenti. Toglie le voci di hook coi nomi vecchi del dispatcher e il permesso `memory_delete`:
     una cancellazione in One AI Memory chiede sempre conferma.
   - È anche la riga dello script di setup dell'ambiente cloud, l'unico punto che gira prima della
     sessione: un'impostazione scritta dentro una sessione vale da quella dopo, e il file sparisce
     col container. Quando la riga cambia, la sessione `Oracolo` aggiorna lo script di setup
     dell'ambiente con `update_environment`, che chiede l'approvazione del titolare.
   - Il gancio del turno (`hooks.py`, modo `prompt`) legge il comando da qui, che ne è la fonte
     unica, e lo esegue al primo messaggio di ogni giorno in ogni sessione; il giorno è in
     `~/.claude/roccobot-passo0.json`. Dove gli hook non girano, lo si lancia a mano.
   - **Un tool MCP che chiede il consenso** si aggiunge per nome intero (`mcp__<server>__<tool>`),
     mai con un jolly sul server, nelle impostazioni della sessione e nella lista qui sopra.
     `fire_trigger`, `create_session` e `archive_session`, che avviano o chiudono sessioni, restano
     fuori: prima di aggiungerli si chiede.
   - **Un server ha nomi diversi secondo come è collegato**, e la lista li ha tutti: quello delle
     sessioni remote è `claude-code-remote` o `Claude_Code_Remote`; One AI Memory è
     `mcp__One_AI_Memory__*` come connettore nativo, `mcp__plugin_memory_memory__*` col plugin
     Memory e `mcp__memory__*` aggiunto a mano, sempre senza `memory_delete`. ⚠️ In alcune sessioni
     `mcp__memory__*` è la memoria propria di Claude Code, un server diverso da One AI Memory. Il
     controllo dei testi sulle scritture vale con ogni nome (`oam_tool_base` in `hooks.py`).
   - GitHub si raggiunge con `gh api` in REST; il titolo e il corpo di una PR o di un commento
     mandati così li controlla il gancio dei comandi (`mode_bash` di `hooks.py`).
1. **Delle regole universali si leggono subito, per intero, le sole sezioni sul linguaggio**:
   '💬 Stile di comunicazione' (l'introduzione), 'Grammatica', '🙂 Formule da non usare',
   'Caratteri' e '⌨️ Comandi da terminale (richieste all'utente)'. Le righe esatte le stampa il
   gancio di avvio di `hooks.py` (`RILEGGERE`); dove non gira, si cercano i titoli nella nota
   `regole-condivise/universali.md` di One AI Memory o in `rules/Roccobot.md` di `tools`. Il resto
   si legge quando il lavoro tocca una sezione, e allora la sezione si legge intera.
2. **Si chiama `memory_context`** di One AI Memory, con `project` uguale al nome del repo quando
   il lavoro ne tocca uno, e si leggono la scheda `progetti/<repo>.md` e le note pertinenti, senza
   domande. Un progetto toccato più tardi si legge allora, prima di lavorarci.
3. **Si legge il brief**, `.memo/LATEST.md` di `Roccobot/tools`, e per un progetto che ne ha una
   la sua consegna in `consegne/` di One AI Memory: possono contenere lavoro da fare prima di ogni
   altra cosa. La procedura (verifica contro il repo, voci evase, cancellazione) è nella skill
   `handoff`, modo lettura. Senza il clone di `tools` il brief si legge e si scrive via Worker
   `rules-proxy` (<https://rules-proxy.roccobot-b90.workers.dev/.memo/LATEST.md>), con
   `RULES_PASSWORD` nell'intestazione `X-Rules-Password` (§ '🔌 Worker `rules-proxy`').
4. **Il brief si scrive in tre momenti**: quando una richiesta nasce e non si esegue subito, prima
   di ogni compattazione e alla chiusura; un lavoro su più passi ci entra prima della prima
   modifica. Il riassunto di una compattazione può accorciare, non perdere voci aperte. La regola
   completa è in § '🚨 Non perdere niente: il brief prima di ogni evento che azzera la memoria', la
   procedura nella skill `handoff`, modo scrittura; dove gli hook sono installati, il gancio
   `PreCompact` (`hooks.py`, modo `compact`) lo ricorda.
5. **Dopo una compattazione si rileggono per intero, prima di rispondere, le sezioni del passo 1**:
   i `CLAUDE.md` e quello che importano tornano da sé, le regole lette no, e il gancio di avvio
   stampa le righe anche allora. Per il resto, le regole caricate valgono senza rileggerle a ogni
   turno.
6. **I file si leggono per intero**, mai da un riassunto né a memoria; le regole universali si
   leggono per sezioni, ognuna intera.

- **Sessioni non interattive** (routine, trigger, risvegli da una PR): non chiedono niente, fanno i
  passi da 0 a 2 e leggono il brief solo se il compito riguarda il lavoro in sospeso.
- **Caricato non vuol dire attivo** (§ '⚠️ Caricato non vuol dire attivo'): una sezione modale,
  come '🎛️ Revisione dei prompt', vale solo quando il titolare la invoca.

## 🖼️ Artefatti

Un artefatto si fa senza chiedere conferma e resta privato finché il titolare non lo condivide
(regole universali, § 'Artefatti'). Il permesso `Artifact` vive nelle impostazioni utente, perché
coi repo affiancati il `.claude/settings.json` di un repo non si legge, e arriva da tre vie che si
completano: lo script di setup dell'ambiente, l'unica che vale dal primo turno di un container
nuovo; il gancio di avvio di `hooks.py` (modo `start`), che lo scrive se manca; il passo 0. Nessuna
delle tre è un doppione da togliere.

⚠️ Nelle sessioni remote la sorveglianza di un artefatto può non registrarsi: la pagina si aggiorna
ripubblicandola, ma un commento lasciato sull'artefatto non sveglia la sessione. Lo si dice al
titolare una volta, perché scriva in chat quello che vuole.
