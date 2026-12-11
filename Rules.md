<!-- Copia generata da One AI Memory (regole-di-progetto/roccobot.github.io) con .memo/scripts/oamcopy.py dell'hub: non si modifica qui, le regole si cambiano in OAM. -->

# Rules.md: regole del repo roccobot.github.io

> **Cos'è questo file.** Il testo completo delle regole dell'**hub**: il repository
> `Roccobot/roccobot.github.io` non ospita più progetti (dal 2026-09-26 ognuno ha un repo
> suo, servito da Pages all'indirizzo `/<repo>/`), e qui restano le regole **trasversali** a
> tutti i progetti e gli strumenti che le fanno rispettare (`.memo/scripts/`; la skill
> `handoff`, che fino al 2026-11-25 era qui, vive ora in `tools` con le altre skill di casa).
> Ogni progetto ha le sue regole nel proprio repo; tutto ciò che non è trasversale
> vive nelle regole universali.
> Vale per **tutti gli agenti**: il nucleo, cioè ogni regola in una riga, vive in `AGENTS.md`,
> e questo file ne dà il perché. Il protocollo di avvio di Claude, il modello e gli artefatti
> vivono in fondo a questo file (dal 2026-10-03; prima nel `CLAUDE.md` di questo repo, che oggi è
> corto e importa `AGENTS.md` e questo file).
> ⚠️ **Fino al 2026-09-27 questo testo era il `CLAUDE.md` dell'hub**: dove dice 'questo
> `CLAUDE.md`' o 'il `CLAUDE.md` di root' vuol dire questo file, e una nota di un altro file
> che nomina il `CLAUDE.md` dell'hub per una di queste sezioni parla di questo file.

## 🗂️ I progetti e i loro file di regole

| progetto | cartella | file di regole |
|---|---|---|
| **'I Grandi di Arda'** (il sito, quello che si tocca quasi sempre; dal 2026-09-26 in un repo suo, servito da Pages all'indirizzo senza `top`) | repo `Roccobot/arda` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **'I Grandi di Terramare'** (il sito su Earthsea, nato il 2026-08-20; dal 2026-09-26 in un repo suo, servito da Pages all'indirizzo senza `top`) | repo `Roccobot/earthsea` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Regole AdBlock** ('Roccobot ABP'; dal 2026-09-26 in un repo suo, servito da Pages allo stesso indirizzo) | repo `Roccobot/ABP` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Userscript** (dal 2026-09-26 in un repo suo, servito da Pages allo stesso indirizzo) | repo `Roccobot/userscripts` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **CleanSVG**, la paginetta che ripulisce un SVG (nata il 2026-08-25; dal 2026-09-26 in un repo suo, servito da Pages allo stesso indirizzo) | repo `Roccobot/CleanSVG` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **RatioLab**, la paginetta dei rapporti fra due numeri (nata il 2026-09-21; dal 2026-09-26 in un repo suo, servito da Pages allo stesso indirizzo) | repo `Roccobot/ratiolab` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **RoccobotOS**, il sito di riferimento personale (dal 2026-09-26 in un repo suo, servito da Pages allo stesso indirizzo) | repo `Roccobot/RoccobotOS` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **'Ma che parola è'**, la pagina delle parole in colonna (dal 2026-09-26 in un repo suo, servito da Pages all'indirizzo `/cheparolae/`; prima nella cartella `Parole/` di questo repo) | repo `Roccobot/cheparolae` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Worker di amministrazione** (dal 2026-09-26 ognuno nel repo del suo sito; prima in `proxy/` di questo repo) | cartella `worker/` dei repo `Roccobot/arda` e `Roccobot/earthsea` | l'`AGENTS.md` e il `Rules.md` di quella cartella |
| **AIV**, l'app Android 'Astonishing Image Viewer' (repo **privato** dal 2026-10-19, passo 5 di `Serratura`; la paginetta di download e l'informativa vivono qui, in `AIV/`, copiate da `publish/` del suo repo, e le release nel repo pubblico `Roccobot/AIV-releases`) | repo `Roccobot/AIV` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Roccobot.me**, il sito-portfolio di Rocco, rifatto da zero (repo nato il 2026-11-08, pubblico e ancora da costruire; il sito di oggi è su Squarespace) | repo `Roccobot/rocco.bot` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Haul**, l'app per macOS che dà un'interfaccia nativa a gallery-dl (repo nato il 2026-11-21, pubblico e ancora da costruire, con la mappa di `/wayfinder`) | repo `Roccobot/Haul` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **CraftLook** (fino alla 0.2.5 'ArtCraft Quick Look'), l'app per macOS che mostra nel Finder miniature e anteprime dei file della suite ArtCraft (repo pubblico, principale dal 2026-11-22, sessione titolare `CraftWorks`; le versioni escono come release del repo) | repo `Roccobot/CraftLook` (fino al 2026-11-22 `artcraft-quick-look`) | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Monochrome New Tab**, l'estensione per Vivaldi e Chrome che rende la scheda nuova un riempimento uniforme col colore della barra (repo nato il 2026-11-25, pubblico, creato da Grok Bot e reso principale da Rocco) | repo `Roccobot/monochromenewtab` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Difform**, l'app per macOS che confronta file di testo e cartelle (repo pubblico, 1.0 pubblicata il 2026-11-29, 1.1 il 2026-11-30, sessione titolare `Mac Apps`; il clone vive in `~/Developer/Difform`, e `app/` del progetto di Craft Anything è un collegamento a lui; la pagina di download vive in `Difform/` di questo repo dal 2026-11-29, <https://roccobot.github.io/Difform/>, accanto all'elenco degli aggiornamenti `Difform/appcast.xml`, che Sparkle legge dalla 1.1) | repo `Roccobot/Difform` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Il profilo GitHub di Rocco**, il cui `README.md` GitHub mostra su <https://github.com/Roccobot> (repo pubblico, creato e reso principale da Rocco il 2026-11-23, sessione titolare `Tools`) | repo `Roccobot/Roccobot` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **Aomidori**, il lettore EPUB e di fumetti per macOS (nato il 2026-10-09 in un repo suo, **privato dal 2026-10-15**; la pagina di download e l'appcast vivono qui, in `Aomidori/`, e le release nel repo pubblico `Roccobot/Aomidori-releases`) | repo `Roccobot/Aomidori` | l'`AGENTS.md` e il `Rules.md` di quel repo |
| **One AI Memory**, la base delle regole centralizzate e della memoria condivisa degli agenti (repo **privato**, senza `AGENTS.md` né `Rules.md` perché OAM indicizza ogni `.md`) | repo `Roccobot/ai-memory` | `context.md` e `progetti/ai-memory.md` su OAM |

⚠️ **PRIMA di lavorare su un progetto, LEGGI il suo `Rules.md` per intero**: costa una lettura e
rende il lavoro corretto in ogni caso. Dal 2026-10-10 (scelta C1 dell'utente) i `CLAUDE.md` dei
progetti importano il solo `AGENTS.md`, quindi `Rules.md` non è in scena finché non lo si legge;
prima si caricava in ogni sessione che montava il repo, anche quando il lavoro era altrove. Il
`CLAUDE.md` di `worker/` importa ancora anche `Rules.md`, ed è giusto così: compare solo quando si
legge un file di quella cartella, cioè quando il lavoro è già lì.

⚠️⚠️ **LA CARTELLA `AIV/` È LA TERZA ECCEZIONE, COME `Aomidori/` E PER LA STESSA RAGIONE**
(`Serratura`, scelta Serratura-01-A dell'utente, 2026-10-18): il repo di AIV diventa privato, e un
repo privato non ha Pages senza un piano a pagamento. La paginetta di download e l'informativa sulla
privacy vivono qui, allo stesso indirizzo `roccobot.github.io/AIV/`: quello dell'informativa è
registrato nella Play Console e non può cambiare. Codice, regole e documento di feedback restano nel
repo di AIV.
- ⚠️⚠️ **Un repo di progetto con Pages configurato vince sulla cartella omonima, anche a sito
  spento** (misurato il 2026-10-19 col passaggio di AIV, dopo RatioLab): dopo `Unpublish site` l'API
  del repo diceva ancora `has_pages: true`, e `/AIV/` rispondeva 404 anche con questo repo
  ripubblicato. È passata a questa cartella solo col repo privato (`has_pages: false`) e un'altra
  ripubblicazione di questo repo, rilanciando la sua corsa `pages build and deployment`. Chi sposta
  qui un altro progetto toglie Pages dal suo repo del tutto (repo privato, o Pages cancellato
  dall'API), poi ripubblica questo.
- **È una copia, e la fonte resta `publish/` del repo di AIV**: la sessione che cambia la pagina,
  l'informativa o le immagini là, nello stesso giro ricopia qui i file che servono al sito, cioè
  quelli che fino a `Serratura` copiava `pages.yml` di AIV: `index.html`, `privacy.html`,
  `favicon.svg` (dal 2026-11-08), `anteprima.jpg`, `schermate/` e, in `assets/`, `Roboto.ttf` e
  `Roboto-license.txt`. Il resto di
  `publish/` (il documento di feedback, i prototipi) qui non entra. La regola vive anche nel
  `Rules.md` di AIV, § '🚀 Che cosa produce un rilascio'.
- ⚠️ **L'APK non c'è**: dal 2026-11-10 il tasto della pagina porta a Google Play, e l'APK di AIV
  GitHub si scarica da un easter egg (sette tocchi sull'icona fanno passare il tasto a GitHub,
  `Uovo`, `Rules.md` di AIV § '🚀 Che cosa produce un rilascio'), che punta all'asset dell'ultima
  release del repo pubblico
  `Roccobot/AIV-releases`, come Aomidori fa con le sue, quindi un rilascio non cambia il sito.
- ⚠️ Non va spostata né tolta per pulizia: l'informativa è l'indirizzo dato a Google Play.

⚠️⚠️ **LA CARTELLA `Aomidori/` È L'ECCEZIONE A 'QUI NON VIVONO PROGETTI', VOLUTA DALL'UTENTE** (sua
richiesta del 2026-10-15: *rendi il repo privato, sposta il sito su Pages*, sul piano A1 proposto il
2026-10-12). Il repo di Aomidori è privato, e un repo privato non ha Pages senza un piano a
pagamento: la pagina di download e l'appcast di Sparkle vivono qui, allo stesso indirizzo
`roccobot.github.io/Aomidori/`, che le copie installate leggono (`SUFeedURL`) e che quindi non può
cambiare. Il resto del progetto (codice, regole, documento di feedback) resta nel suo repo.
- **Chi la scrive**: la pagina (`Aomidori/index.html`) e le sue immagini, e le due politiche sulla
  privacy (`Aomidori/privacy.html` per il Mac e il Mac App Store, `Aomidori/privacyAndroid.html`
  per Google Play, dal 2026-11-23), si toccano con le regole di Aomidori, § '🌐 Il sito'. Il tasto
  del Mac porta al Mac App Store, quello di Android alla release più recente di
  `Roccobot/Aomidori-releases` (dal 2026-11-23).
- **L'appcast non riceve più versioni dalla 2.27**, l'ultima del Mac pubblicata su GitHub (le
  release di `Roccobot/Aomidori-releases`, dove dal 2026-11-23 vanno quelle Android): resta qui
  per le copie installate da GitHub, che lo leggono ancora.
- ⚠️ Non va spostata né tolta per pulizia: le app installate smetterebbero di aggiornarsi.

⚠️ **E LA CARTELLA `styles/` È LA SECONDA ECCEZIONE, LEGATA ALLA PRIMA**: è l'archivio degli stili
di Aomidori (lo stile predefinito, oggi `AomidoriFlex.css`, col registro
`aomidori_flex_changelog.html`, e dalla Flex 1.50 i suoi font con le licenze in
`styles/AomidoriFlex/`, che lo stile chiama col percorso relativo), pubblicato qui perché il repo
dell'app è privato. Lo scrivono le sessioni che toccano lo stile, con le regole di Aomidori, e il
pacchetto dello Store di Aomidori (`scripts/bundle.sh`) si ferma se lo stile o un font di qui è
diverso da quello dell'app. Non va spostata né tolta per pulizia.
- ⚠️⚠️ **`Famiglia`: aggiornare Aomidori Flex vuol dire aggiornare anche i suoi derivati** (regola
  dell'utente del 2026-10-26, per chiunque tocchi gli stili, sessione o agente): oggi **Aomidori
  Menta** (`AomidoriMenta.css`) e **RoccobotOS** (`RoccobotOS.css`, da non confondere con gli stili
  del sito di RoccobotOS). Le modifiche di **tavolozza** valgono per la sola Flex; **tutto il resto**
  passa ai derivati, salvo le loro eccezioni (RoccobotOS nessuna, Menta la forma dei riquadri del
  codice e il carattere del codice). I derivati non si scrivono a mano: li fa
  `scripts/make-flex-variants.py` del repo Aomidori, che scrive in `styles/` la Flex, i derivati
  (al posto delle copie precedenti) e `aomidori_flex_variations.html`, la pagina delle differenze di
  ogni derivato, a cui rimanda la testata fissa del registro della Flex. **Le copie di riserva
  degli stili si fanno solo in `styles/backup/`.** Il codice della Flex e dei derivati si tiene il
  più compatto possibile (sua regola: meno dichiarazioni, sovrascritture ed eccezioni possibili):
  dalla Flex 1.55 colori e forma del codice sono variabili dei due blocchi `:root`, e un derivato
  cambia solo quei valori. Si modifica la Flex e si rilancia lo script, mai i derivati a mano.
  **Ogni aggiornamento della Flex e dei derivati entra anche in Aomidori** (sua regola, stesso
  giorno): lo script scrive le copie dell'app accanto a quelle di `styles/`, e una modifica
  arrivata solo qui non è finita. Fino a nuovo ordine la Flex è il predefinito dei libri e
  RoccobotOS quello dei Markdown. Il testo completo è in `Rules.md` di Aomidori.

⚠️ **Il caricamento è DINAMICO, alla lettura**: all'avvio le istruzioni includono i **soli**
`CLAUDE.md` alla radice dei repo montati; uno che vive più in basso (come `worker/CLAUDE.md`
nei repo di Arda e di Terramare) compare nel momento in cui si legge un file di quella
cartella, e il `CLAUDE.md` di un repo **non montato** non compare affatto.
- **Perciò la lettura esplicita non è ridondanza**: chi lavora su un progetto senza montarne
  il repo o senza aprire nessuno dei suoi file (una discussione in chat, un file creato da zero) non ha le sue regole
  in scena, ed è la lettura a renderle disponibili.
- **Conseguenza prudenziale invariata**: una regola che serve **sempre** non può vivere là. Se
  è di portata generale è qui, se è universale vive in `rules/Roccobot.md`. Nel dubbio, questo
  file.

⚠️ **Ogni progetto ha convenzioni PROPRIE, che non si mescolano**: un progetto nuovo prende
SlimVer (`x.xx`) se è Web e SemVer se è un'app o un software, e chi ha già uno schema lo tiene
(`Roccobot.md`, § '🌿 Workflow git e versioni'), con la fonte e la resa che ogni repo
dichiara; le liste AdBlock hanno l'header `! Last updated:`; gli userscript hanno un `@version`
SemVer e il link di installazione da ripetere dopo ogni go-live; 'Ma che parola è' resta senza
numero per scelta dell'utente.
- ⚠️ **Ogni progetto ha il SUO deploy Pages da attendere**, nel suo repo: la verifica di
  pubblicazione si fa con la sonda del progetto toccato (vedi '🌿 Branch, allineamento e push').

## 🌐 I file della radice del dominio

- **Questo repo è la radice di `roccobot.github.io`**, quindi i file che valgono per tutto il dominio
  vivono qui (dal 2026-10-04, blocco G del lavoro sui siti gemelli): `robots.txt`, `sitemap.xml` e
  `llms.txt`, l'indice dei progetti per gli agenti, che rimanda al `llms.txt` di ciascun sito.
- ⚠️ **La mappa elenca i soli progetti pubblici con una pagina** (Arda, Terramare, AIV, CleanSVG,
  RatioLab, 'Ma che parola è', entrata il 2026-10-16, Aomidori e Difform, entrata il 2026-11-29): RoccobotOS, il sito di riferimento personale, resta fuori finché l'utente non dice
  altrimenti. Un progetto nuovo con una pagina entra in `sitemap.xml` e in `llms.txt`.
- **`hub/` è RoccoHub, la pagina di servizio coi link di uso comune** (nata il 2026-11-02 in
  `feedback/` per i documenti di feedback; titolo `RoccoHub`, seconda sezione e indirizzo `hub/` dal
  2026-11-03, sue richieste e scelta `Titolo-01`). Tre sezioni (dal 2026-11-27): **'Applicazioni'** (fino al 2026-11-24 'Documenti di feedback'; voce `Schedario`, sua richiesta del 2026-11-24: *i due
  riquadri devono essere coerenti e belli da vedere*), una scheda per app, tutte costruite allo
  stesso modo. In alto il nome, che cos'è e il pulsante `Homepage` (fino al 2026-11-24 `Sito`, in un
  corpo più piccolo per sua richiesta), che è il collegamento principale al mini-sito; sotto una linea, una voce per ogni versione dell'app, col segno della piattaforma come
  nel titolo dei DF (la mela e il portatile per macOS, la testa di Android più grande) e il link
  `Feedback` al DF di quella versione. Le app sono tre: **Difform**, per macOS, la prima (dal
  2026-11-29, sua richiesta; la riga macOS col suo DF dal 2026-11-30, quando il DF è andato online), **AIV**,
  solo Android, e **Aomidori**, una
  sola app e un solo sito per le due versioni (macOS dal Mac App Store, Android da GitHub), coi due DF
  separati; nella riga di Aomidori c'è anche `Flex`, il link al registro dello stile Aomidori Flex
  (il suo `aria-label` dice per esteso di che registro si tratta), a destra e fuori dalle versioni.
  Su un telefono (sotto i 30 rem) i due DF si avvicinano e `Flex` li segue sulla stessa riga (sua
  richiesta del 2026-11-30): misurato con Archivo caricato, la riga è unica da 349 px di larghezza in
  su. Sotto i 21,75 rem (348 px) `Flex` non entra più e sparisce (sua richiesta dello stesso giorno,
  per 320 px, estesa a tutto l'intervallo in cui altrimenti andrebbe a capo da solo), e i due DF
  riempiono la riga, uno a ciascun bordo come il titolo e il pulsante `Homepage`; da 304 px in su
  entrano in una riga, sotto vanno a capo uno sotto l'altro. Il titolo della scheda di AIV è la sola sigla `AIV`,
  senza il nome per esteso (sua scelta del 2026-11-13: sui telefoni stretti il nome faceva uscire il
  riquadro dallo schermo). Sotto il titolo della sezione, prima delle schede, una riga discreta
  e centrata coi due link alle console degli store, `Google Dev Console` e `App Store Connect`:
  servono alle app ma a nessuna in particolare, e fino al 2026-11-27 erano due tessere dei link (sua
  richiesta). **'Componenti aggiuntivi'**, quasi app ma non del tutto (sue richieste del
  2026-11-27): due tessere fatte come quelle dei link, **Monochrome New Tab** e **Userscript**.
  Il titolo della tessera di Monochrome New Tab porta alla sua pagina sul Chrome Web Store.
  Dal 2026-12-04 (sua richiesta) la tessera dice `Estensione per Chromium e Firefox`, coi due nomi
  come link: `Chromium` al Chrome Web Store, `Firefox` alla scheda pubblica su Mozilla Add-ons
  dal 2026-12-07 (sua richiesta).
  Sotto, sulla stessa riga, i link alle due console, `Dev Console` (Chrome Web Store) e `Firefox
  Addons`. Non hanno un mini-sito né un DF, e per questo non sono schede come le
  altre. **'Riferimenti e utility'** (fino al 2026-11-27 'Link utili'), tessere con un titolo e una
  riga di spiegazione, raggruppate per tema (gli strumenti di lavoro, con `Design System` in fondo,
  poi 'Siti e strumenti' e in fondo 'Liste per uBlock / AdGuard', le liste di Roccobot ABP).
  ⚠️ **Nessuna tessera resta isolata** (sua regola del 2026-11-27, per tutte le sezioni): le tessere
  stanno due per riga dove c'è posto e una sotto l'altra su un telefono, e l'ultima di un gruppo, se
  resta sola a sinistra, prende tutta la riga. Lo fa una regola CSS sola
  (`.tiles > li:last-child:nth-child(odd)`), quindi vale anche per un gruppo nuovo. **I
  titoli delle sezioni e dei gruppi sono centrati** (sua richiesta del 2026-11-24), con un rientro a
  sinistra uguale alla spaziatura delle lettere, che altrimenti sposta il testo di mezzo pixel a
  sinistra: misurato sull'inchiostro, ora stanno entro 0,4 px dal centro. La tessera `GitHub`
  ha una seconda riga, `Repo principali`, verso `Repos.md` di `tools`. La tessera `GitHub
  Actions` (voce `Contatore`, dal 2026-11-08) mostra `<x> minuti gratuiti usati (<y>%)`
  e, a quota esaurita, al suo posto e sulla stessa riga, `Minuti extra: <x> (<y>% del budget)`
  (sua precisazione: leggere i minuti extra dice già che i gratuiti sono finiti), o `Minuti gratuiti
  finiti` quando non c'è ancora un minuto extra.
  - **La quota e il budget sono in dollari**, come li conta GitHub (dal 2026-11-13, giro `Vaglio`,
    card `Cruscotto`): la quota sono i 12 dollari di calcolo del piano gratuito, e `<y>%` è la parte
    spesa, arrotondata per difetto, così il 100% compare solo a quota finita; il budget è il limite
    di spesa di 25 dollari per tutto Actions, spazio di artefatti e cache compreso (sua richiesta
    `Quota-01`: piano gratuito, limite da non toccare; il 2026-11-13 ha precisato che sono dollari,
    non euro). Fino a quel giorno la pagina convertiva il pagato in euro col cambio di Frankfurter.
  - **Le soglie sono sue**: quello di serie sotto il 50%, arancione dal 50%, rosso dal 70%, rosso
    intenso dal 90%. ⚠️ **Appena si paga, la riga è almeno arancione** (sua scelta `Spia-01`): prima
    con la quota finita e l'8% del budget la riga tornava grigia. Senza l'importo pagato la riga dice
    i soli minuti, in rosso intenso; se lo spazio si paga mentre ci sono ancora minuti gratuiti, la
    riga dice anche la parte del budget.
  - **Una risposta parziale del Worker** (la visibilità di un repo non letta, quindi un repo
    pubblico forse contato) aggiunge `stima` fra le parentesi.
  - Sotto, l'ultima corsa, o `in corso` se non è finita; la sua riga ha il suo posto da subito, così
    niente si sposta quando arriva. Dopo otto secondi senza risposta la tessera dice `Minuti non
    disponibili ora`. I dati arrivano da `GET /actions` del Worker `rules-proxy` (`Rules.md` di
    `tools`, `rev` 11-15).

  Solo italiano, coi colori del design system di `design/` (la famiglia `servizio-` e le tre
  `soglia-` di `tokens.json`, scritti una volta con `light-dark()`), e due temi
  dal 2026-11-03 (sue scelte `Lingua-01`, `Avvio-01` e `Comando-01`): di serie quello del sistema,
  il tasto `T` lo rovescia per la sola pagina aperta, senza pulsanti e senza memorizzare niente. Lo
  scuro è il fondo a metà fra chiaro e scuro della prima versione; fuori dalla mappa e
  dall'indicizzazione (`noindex`). Il vecchio indirizzo `feedback/` resta come rimando automatico a
  `hub/`, per i segnalibri.
  ⚠️ **`hub/signature/` tiene la firma email dell'utente e i segni di macOS e di Android di questa
  pagina resi in PNG** (dal 2026-11-30, sessione `Cose`, sue richieste): `signature.html` è la firma
  intera, il frammento HTML che usa in Gmail, pubblicato perché un programma di posta possa leggerlo
  da qui; `macos.png` (la mela e il portatile) e `android.png` (la testa) sono resi dai disegni SVG
  della pagina così come sono, a densità 4, nel grigio `#5b6360`, perché Gmail non mostra gli SVG. La
  firma li chiama col loro indirizzo, quindi gli indirizzi non cambiano e la cartella non si toglie
  per pulizia; se cambiano i segni della pagina, i PNG si rifanno, e una modifica della firma in
  Gmail si ricopia in `signature.html` nello stesso giro.
  ⚠️ **Un DF nuovo entra in questa pagina** nello stesso giro in cui nasce, come voce della versione
  a cui appartiene nella scheda della sua app, e uno tolto ne esce; il collegamento principale della
  scheda è sempre il sito, e un'app senza mini-sito (oggi nessuna) avrebbe il pulsante spento o
  assente, da decidere con lui.
  ⚠️⚠️ **Ogni segno di piattaforma si centra sulla MAIUSCOLA del link che ha accanto, e per la testa
  di Android conta la sola cupola** (sua regola del 2026-11-03, col suo modello: *è solo la parte
  '~semicerchio' che deve stare centrata in verticale con la maiuscola*, allora riferita al pulsante
  `Apri`, oggi alla `F` di `Feedback`). Il centro della cupola, antenne escluse (da 8,23 a 18,99
  sulle 24 unità del disegno), coincide col centro dell'altezza della maiuscola, cioè la metà fra la
  riga di base e la cima della `F` misurata con Archivo; le antenne sporgono sopra. Per la mela conta
  il corpo (da 5,791 a 24 unità), per il portatile il suo inchiostro. Misurato il 2026-11-24 sull'inchiostro,
  con una scansione a densità 4: la cupola è sul centro, la mela e il portatile entro 0,2 px. Il centro della
  scatola del disegno, o di tutta la testa, abbassa il segno di circa 3 px. Si misura con la riga di
  base del testo e l'inchiostro della maiuscola, mai a occhio, e si rimisura se cambiano il corpo del
  link o quello dei segni.
  ⚠️ **Il marchio della pagina e della sua favicon resta centrato sul riquadro del disegno**, e non
  segue la centratura ponderata di `Roccobot.md` § '📦 Terminologia e convenzioni di scambio file':
  è una pagina di servizio, e resta com'è fino a nuovo ordine (sua decisione del 2026-11-02).
  - ⚠️ **La favicon è un tondo pieno `#43B59E` col segno in negativo** (sua richiesta del
    2026-12-01: *per l'hub voglio un bel tondo pieno con il mio glifo personale in negativo*; fino a
    quel giorno era un bloc notes, che resta per i documenti di feedback). Il segno è ritagliato dal
    tondo, quindi mostra il colore della scheda del browser, ed è il tracciato originale di
    `design/assets/mark/tian-turchese.svg`, senza modifiche: il riquadro del suo disegno è centrato
    sul tondo e la sua larghezza è 20 unità su 32. Misurato sul PNG, il segno resta a 4 px dal bordo
    del tondo a 32 px, e il suo inchiostro è 0,4 px più in basso del centro a 32 px (2,9 unità del
    tracciato), perché il riquadro del disegno ha 5,9 unità di margine in alto e nessuna in basso.
  - `favicon.png` (32 px) e `apple-touch-icon.png` (180 px) sono lo stesso SVG reso con sfondo
    trasparente: se cambia l'SVG si rifanno tutti e due.
- **`design/` è la pagina di servizio del design system del marchio di Rocco**, 'Roccobot Design
  System' (voce `Approdo`, sua richiesta del 2026-11-02: *se adesso la pagina di riferimento è
  statica, perché la trovo ancora su claude.ai? A questo punto la voglio sul mio GitHub Pages*).
  Per lui una pagina di design system è una pagina di servizio e non un progetto (*un progetto
  significa una cosa costruita da me, con una lavorazione sostanziosa, un certo numero di file, e/o
  delle funzioni, e/o degli asset, e una certa manutenzione necessaria*), quindi vive qui e non in un
  repo suo, che ogni sessione dovrebbe agganciare. È l'unica fonte del design system (`Unico-01`):
  la pagina `design/index.html` è generata da `design/build/build.py` coi token di
  `design/tokens.json`, e non si modifica a mano; accanto ci sono il manuale (`design/README.md`), le
  schede dei componenti e i file del marchio e dell'icona di AIV. La scrive la sessione `Roccobot`,
  con le regole di `Roccobot.md` § '🎨 Grafica'. Pubblica, ma fuori dalla mappa e
  dall'indicizzazione (`noindex`), come `hub/`.
- **`ruias/` è RUIAS, 'Simulatore di animazioni per componenti UI'** (Roccobot's User Interface
  Animation Simulator, voce `Cinescopio`, sua richiesta del 2026-11-13): uno strumento con funzioni,
  quindi un'eccezione dichiarata a 'qui non vivono progetti', voluta da lui (`Ospite-01`: lo vuole
  sull'hub, come pagina di servizio, e non in un repo suo come RatioLab). Simula la scheda dal basso
  e la finestra di dialogo di AIV con durate, dissolvenze, scia e velo separati per entrata e uscita,
  col grafico della curva e quello della velocità nello stile di After Effects. Dalla 1.30 (voce
  `Elastico`, sua richiesta del 2026-11-16) un interruttore globale sceglie come nascono le curve:
  con le molle di Material 3 Expressive (rigidità, smorzamento e durata, e una molla sua per la
  dissolvenza), che sono il valore di serie, o con le curve di Bézier. ⚠️ **Con le molle rigidità e
  durata sono legate a doppio filo** (dalla 1.31, sua scelta `Legame-01` dello stesso giorno): la
  durata è il tempo che serve alla molla per arrivare (quando manca meno dello 0,5% della corsa),
  quindi muovendo una cambia l'altra, e lo smorzamento cambia la durata. Slegate, la pagina
  lasciava impostare coppie che non sono una molla, come rigidità 1600 con 140 ms. Dalla 1.32 (sue
  richieste dello stesso giorno, col suo mockup) l'interruttore `Molle / Bézier` è nell'intestazione,
  sopra il riquadro principale e allineato al suo bordo sinistro (su un telefono: una riga con
  l'interruttore e le linguette, e sotto le due azioni), e ogni regolazione principale (movimento e
  dissolvenza, con le molle e con Bézier) ha nella sua tendina il valore pronto di AIV, che si chiama
  `Molla AIV` o `Curva AIV`. Dalla 1.33 (sua richiesta dello stesso giorno: *l'importante è che
  siano interdipendenti in modo corretto*) accanto allo smorzamento c'è il rimbalzo, cioè di quanto
  la molla supera il traguardo in percentuale della corsa: sono lo stesso valore letto in due modi,
  e muovendo uno cambia l'altro. ⚠️ Una molla che rimbalza si disegna con la sua forma vera, picco
  compreso: dividerla per il suo valore finale, come si fa per quella senza rimbalzo, toglieva mezzo
  punto al rimbalzo (1,0% disegnato contro 1,5% dichiarato). Dalla 1.35 (sua richiesta dello stesso
  giorno) subito a destra di `Bézier` c'è `Azzera`, una parola senza pillola che riporta tutto ai
  valori di AIV (curve, componente, sequenza, velocità e linguetta; resta la sola lingua); su un
  telefono è in fondo alla seconda riga, dopo `Copia tutto`. Prende il posto del tasto `Valori del
  design system`, che faceva la stessa cosa: un comando solo per ogni cosa. ⚠️ Dalla 1.36 (voce
  `Indugio`, sua richiesta del 2026-11-16: *la dissolvenza in uscita è sempre troppo repentina,
  qualunque siano i valori*) **con le molle la dissolvenza in uscita è l'entrata riprodotta
  all'indietro**: l'opacità a ogni istante è quella che la molla ha nel punto speculare del tempo.
  Fino alla 1.35 era `1 - molla`, che perde metà dell'opacità nel primo quarto della durata con
  qualunque molla, ed è il motivo per cui nessun valore la rendeva morbida. I valori di serie
  dell'uscita sono quelli di AIV, dalla 1.38 rigidità 1150 su 220 ms (AIV 1.8.0, sua scelta
  `Uscita-02`; fino alla 1.37 710 su 280 ms; con Bézier la rampa dal 32 al 70% del tempo, prima dal
  40 al 90%); `Copia tutto` dice il verso della dissolvenza. Dalla 1.37 (voce `Indugio`, sua scelta
  `Velo-01` dello stesso giorno) il velo della finestra entra con la sua dissolvenza, o col movimento
  se la dissolvenza è spenta; quello della scheda segue la sua corsa. Fino alla 1.36 seguiva il
  movimento anche dietro la finestra, quindi in uscita lo schermo si schiariva mentre la finestra era
  ancora quasi opaca (misurato: a 104 ms velo al 9% su 30, finestra al 95%), e il confronto con AIV
  ne risultava falsato. ⚠️ Dalla 1.38, come in AIV 1.8.0 (`Uscita-02`), **in uscita il velo della
  finestra scende a zero in linea retta in 270 ms** dall'inizio dell'uscita, 50 ms più della
  dissolvenza, così lo sfondo torna nitido dopo che la finestra è sparita; nella 1.37 scendeva con la
  dissolvenza.
  Italiano e inglese (`Parlata-02`), il tasto `L` per la lingua e `T` per il tema, senza tasti a
  schermo; la barra spaziatrice è della pagina e fa da Play/Pausa, senza scorrere né premere il
  controllo che ha il fuoco (fuori dal campo di testo); fuori dalla mappa e dall'indicizzazione (`noindex`, `Recinto-01`); in
  RoccoHub non ha una tessera sua, e la raggiunge il link `Animazioni` nella tessera Design System. La pagina è `ruias/index.html`, con la sua favicon (`favicon.svg`
  e `favicon.png`, in `#43B59E`: il grafico della velocità di `cubic-bezier(0.67, 0, 0.33, 1)` come
  in After Effects, con le tacche dei fotogrammi, dentro un tondo dello stesso spessore, che ne taglia
  le code ai lati) e la versione SlimVer nella costante `VERSION`,
  scritta accanto al titolo; entrata e uscita si mostrano una per volta, con due linguette nell'intestazione, e le note
  tecniche sono nel tooltip della ℹ️ dell'anteprima. `Copia tutto` mette negli appunti un JSON con
  ogni valore impostabile della pagina, per tutti e due i componenti e le due fasi, coi nomi in stile
  token del design system. I valori di serie sono quelli del design system
  (`design/tokens.json`, famiglia `movimento`), e quando cambiano là si cambiano anche qui. Non va
  spostata né tolta per pulizia.
- ⚠️ **`robots.txt` esclude dall'indicizzazione i file di regole (`.md`) e il brief (`.memo/`)**:
  Pages li pubblica comunque, e restano raggiungibili, ma sono materiale di lavoro e non pagine.

## 📜 Regola n. 1: le regole universali e come si caricano

Il `CLAUDE.md` di questo repo è l'**hub** per Claude: si carica da sé in ogni sessione che
monta l'hub, quindi è da lì che parte tutto il resto (scelta dell'utente, 2026-07-29). Importa
questo file, in fondo al quale vive il protocollo di avvio (§ '🚀 Protocollo di avvio'). Per gli altri agenti l'avvio è
l'`AGENTS.md` del repo in cui lavorano, col nucleo universale.

### 🗂️ Che cosa contiene ciascun file

- **`rules/Roccobot.md`**: tutte le regole universali di collaborazione (lingua,
  caratteri, formato, git, test, **sviluppo software**, grafica, sicurezza). Ha in
  testa un **indice delle sezioni**: si guarda quello per sapere dov'è una cosa e
  dove scriverne una nuova.
- **`rules/JRRT.md`**: il canone tolkieniano (priorità delle fonti, edizioni
  ammesse, acronimi, divieti, verifica alla lettera).
- **`rules/Earthsea.md`**: il canone di Terramare (opere, edizioni e traduttori italiani,
  sigle, fonti scaricabili). Serve al progetto 'I Grandi di Terramare' (repo `Roccobot/earthsea`). ⚠️ **La sua filologia è di un
  altro genere da quella tolkieniana**: ogni scritto pubblicato è canone per definizione, non
  esistono apocrifi, e gli unici dubbi riguardano le scelte di traduzione italiana, sulle
  quali decide l'utente.
- **Lettura** via Worker `rules-proxy` (funziona anche a repo privato):
  - <https://rules-proxy.roccobot-b90.workers.dev/rules/Roccobot.md>
  - <https://rules-proxy.roccobot-b90.workers.dev/rules/JRRT.md>
  - <https://rules-proxy.roccobot-b90.workers.dev/rules/Earthsea.md>

  ⚠️ **I raw GitHub NON funzionano**: `raw.githubusercontent.com/Roccobot/tools/...` risponde
  404 **con e senza UA da browser**, mentre il Worker risponde 200. **Il Worker è l'unica via**,
  e questa nota è la fonte del fatto.
- **Leggi sempre in grezzo, mai con un fetch che riassume**: qui solo il minimo che serve
  PRIMA di aver letto le regole (`curl` con UA da browser, poi verificare che ci siano
  l'intestazione e la riga `> **Versione**:`); regola completa e motivazione nella sezione
  Worker `rules-proxy` di `Roccobot.md`, di cui questa non è una copia.
- Se la sessione non ha accesso diretto a `Roccobot/tools`: tentare
  l'aggancio con lo strumento `add_repo`, altrimenti leggere dagli URL
  qui sopra. Per la **scrittura** senza accesso diretto c'è il Worker
  (protocollo 'Aggiungi alle regole' in `Roccobot.md`).
- **Scrittura su `Roccobot/tools` via Worker `rules-proxy`**: farla **sempre e
  in automatico** (senza chiedere conferma), con la parola d'ordine nella
  variabile d'ambiente `RULES_PASSWORD`. Protocollo completo (formato POST,
  User-Agent da browser, bump SlimVer) nella sezione 'Worker `rules-proxy`' di
  `Roccobot.md`.
- ⚠️ **Dove questo file deroga alle regole di sviluppo** (`Roccobot.md`, sezione '🏗️ Sviluppo
  software'), da sapere prima di applicare quella sezione alla lettera:
  - **Lingua della UI di 'I Grandi di Arda'**: bilingue IT/EN con l'italiano come lingua
    primaria, non 'tutto in inglese di default'. (RoccobotOS dichiara la propria deroga di
    lingua nel suo `Rules.md`.)
  - Prospect, snapshot e Report post-rilascio non sono più una deroga: dal 2026-10-16 si fanno
    solo quando l'utente li chiede, in ogni repo (`Roccobot.md` § '🏗️ Sviluppo software',
    'Ciclo di lavoro'), e le due voci che li derogavano sono state tolte il 2026-11-13 (rilievo
    Regole-46 di `Vaglio`).

  Resta invece pienamente valido tutto il resto: rigore tecnico, igiene del codice
  (niente codice morto), conferma esplicita per le operazioni ad alto impatto,
  versione sempre verificabile nella UI.

## ⚖️ Priorità in caso di conflitto

**Il principio** (formulato dall'utente, 2026-07-29): più una regola è **specifica**,
più è alta la sua priorità, perché più si scende nel particolare più è probabile che
serva un'eccezione. Al contrario, per ciò che è universale e non coperto dai casi
specifici, si fa riferimento alle regole onnicomprensive. Quindi un file di regole
**più universale ha priorità MINORE**: non è un declassamento, è la sua funzione di
rete di sicurezza.

Dalla più forte alla più debole:

1. **Istruzioni esplicite dell'utente nella sessione corrente**: prevalgono su tutto;
   se durature, vanno poi registrate nel file giusto.
2. **Le regole del repo pertinente** (`AGENTS.md` e `Rules.md`): questo file di root per ciò che è **trasversale**
   a tutti i progetti, quello del repo del progetto (vedi la tabella in testa a
   questo file) per ciò che è **specifico** di un progetto. Non competono fra
   loro: vince quello che parla nel proprio dominio (vedi 'La specificità vale
   per DOMINIO' più sotto).
3. **I canoni, `rules/JRRT.md` e `rules/Earthsea.md`**: sono qui, sopra i file di
   processo, perché sono autorità **sui fatti** (che cosa dicono le fonti), non sul modo
   di lavorare: mettere una regola di processo sopra un fatto attestato sarebbe
   rovesciato. Nel proprio dominio hanno la stessa autorevolezza di `Roccobot.md`, o più.
   - ⚠️ **Non competono fra loro**: parlano di due mondi diversi, e ognuno vale per il
     progetto che lo riguarda (`JRRT.md` per il repo `Roccobot/arda`, `Earthsea.md` per
     il repo `Roccobot/earthsea`). Applicare l'uno all'altro sarebbe un errore di dominio, non una
     questione di scala.
   - ⚠️ Ma resta **sotto** le regole del repo `Roccobot/arda`, il solo
     progetto a cui si applica, e non per gerarchia astratta: **là** vivono le
     **scelte editoriali deliberate** che divergono dal canone pubblicato
     (Orodreth figlio di Angrod, Celeborn senza `Teleporno`, l'elenco degli
     apocrifi). Un audit che applichi `JRRT.md` alla lettera le segnalerà come
     errori: non lo sono, e la scala è ciò che lo stabilisce.
4. **`rules/Roccobot.md`**: la base universale, vale per tutto il resto.
   - ⚠️ Contiene anche le **regole di sviluppo** e la **revisione dei prompt**: sono sue
     sezioni, non livelli sopra di lui, e i loro conflitti sono **eccezioni dichiarate**
     nel testo (la lingua dei prodotti software è scritta come eccezione dentro la regola
     sulla lingua; il formato di output della revisione prompt dichiara di sostituire
     quello delle traduzioni quando la modalità è attiva).

### ⚠️ Come si legge questa scala

I due principi generali (**la specificità vale per DOMINIO**, e **un conflitto risolto per
bene non ha più bisogno della scala**) sono universali e vivono in `Roccobot.md`, § '🗃️ File
di regole collegati' → '⚖️ Come si risolve un conflitto fra file di regole'. Qui resta solo
la scala di **questo** repo, sopra.

⚠️ L'errore facile, applicato al nostro caso: `JRRT.md` sopra `Roccobot.md` **non** significa
'quando parlo di Tolkien ignoro le regole universali'. `JRRT.md` parla di fonti, edizioni e
attestazioni; su caratteri, lingua e workflow git non dice nulla, e là vale `Roccobot.md`.

### 🔒 Regole NON derogabili a nessun livello

Alcune regole non seguono la scala: valgono **sempre**, e nessun file più specifico
può allentarle. Questo è l'indice, la formulazione completa è dove indicato.

| regola | dove vive |
|---|---|
| Parola d'ordine admin validata **solo lato server**; mai nel sorgente, nemmeno in base64 | `Rules.md` del repo `Roccobot/arda`, '🔐 Admin e segreti' |
| `GITHUB_PAT` solo come secret del Worker: mai nel client, nel `localStorage`, nel codice o nelle variabili d'ambiente | `worker/Rules.md` dei repo `Roccobot/arda` e `Roccobot/earthsea`, e `Rules.md` del repo `Roccobot/arda`, '🔐 Admin e segreti' |
| `RULES_PASSWORD` letta a runtime e **mai stampata** né fatta transitare in chat | `Roccobot.md`, Worker `rules-proxy` |
| Mai `innerHTML` | qui, e la nota di `setVersionBadge` nel `Rules.md` del repo `Roccobot/arda` |
| **Trattini lunghi mai** (em-dash ed en-dash), in nessun output; apici dritti; `...` e non `…` | qui, '✒️ Caratteri vietati', e `Roccobot.md`, 'Caratteri' |
| Comunicazione con l'utente **sempre in italiano** | qui, '🗣️ Lingua di risposta' |
| Quello che l'utente mette in `res/`, in **qualsiasi** progetto: **non si tocca mai** | `Roccobot.md`, 'Bonifica e ottimizzazione degli asset'; `Rules.md` del repo `Roccobot/arda`, '🧹 Asset del progetto' per `favicon.png` |
| Quantizzazione a palette **vietata** (banding) | `Rules.md` del repo `Roccobot/arda`, '🧹 Asset del progetto' |
| Icone **as-is**: niente ritaglio, niente spostamento dei pixel nel canvas | `Roccobot.md`, '🧹 Bonifica e ottimizzazione degli asset' e 'Grafica' |
| Niente **compensazioni** (coppie `margin` di segno opposto per isolare un movimento) | `Roccobot.md`, 'Grafica' |
| **Verifica alla lettera** delle fonti tramite grep, mai a memoria; ciò che non è attestato non si scrive | `JRRT.md`, 'Verifica alla lettera' |
| **Conferma esplicita** per le operazioni ad alto impatto | `Roccobot.md`, 'Automazione e interazioni' + qui, go-live |
| **Allineamento al remoto prima di toccare un file**, col confronto dei ref: nessun progetto può allentarlo | `Roccobot.md`, 'Workflow git e versioni' |

- **La regola del font reale non è in questa tabella dal 2026-11-13** (scelta `Fontreale-01`
  dell'utente): vale nei soli repo con un'interfaccia, quelli dei gruppi `@web` e `@app` del
  nucleo, e un repo senza interfaccia non ha impaginazioni da misurare (`Roccobot.md`
  § '🧪 Test e verifiche (siti e app web)').
- **'Mai `innerHTML`', formulazione completa**: il testo che finisce nel DOM si scrive con
  `textContent` o componendo nodi, mai assegnando `innerHTML`, nemmeno per contenuto che
  'sembra sicuro': è il canale classico delle iniezioni, e basta un dato inatteso a
  trasformare una stringa in markup eseguito.

⚠️ Se un file più specifico sembra contraddire una di queste, non è una deroga: è un
difetto di quel file, da segnalare all'utente.

Le regole nuove di portata generale vanno in `rules/Roccobot.md` secondo il
protocollo 'Aggiungi alle regole' definito lì, non qui.

## 🪶 Come si mantiene questo file

⚠️ **Il criterio è UNIVERSALE e vive in `Roccobot.md`**, § '📥 Protocollo Aggiungi alle
regole' → '🪶 Come si mantiene un file di regole' (promosso il 2026-07-30): si scrive il
**perché**, non il **come**; le cinque famiglie che restano; la forma dei quattro blocchi; e
che delle misure si tiene quella **scartata**. Vale per questo file come per ogni altro.

- L'unica nota che resta locale: gli **elenchi di portatori dei badge** non si scrivono qui,
  perché si ricavano da `dati.js`; il **criterio** e le **esclusioni motivate** sì, e vivono
  nel `Rules.md` del repo `Roccobot/arda`, § '🏅 Criteri editoriali dei badge'.

## 🏷️ Nomi dei progetti (terminologia condivisa)

I nomi con cui l'utente chiama i progetti servono **sempre**, perché li usa in chat
**prima** che si apra un file di quel progetto: perciò il minimo indispensabile è qui e
non nelle regole dei repo dei progetti, che si caricherebbero troppo tardi o, a repo
non montato, per niente.

- **Il sito ha TRE nomi equivalenti** (repo `Roccobot/arda`): **'Arda Top'**, **'I Grandi di Arda'** e
  **'Arda'** (istruzione dell'utente, 2026-07-30). Sono sinonimi, non un nome giusto e due
  tollerati, e l'utente li alterna: nessuno dei tre va corretto. Le sfumature d'uso (nei testi
  pubblicati resta il titolo per esteso, e 'Arda' da solo è ambiguo col mondo di cui il sito
  parla) vivono nel `Rules.md` del repo `Roccobot/arda`, § 'Come si chiama questo
  progetto'.
  - ⚠️ **'Grimorio' NON è un quarto sinonimo: è terminologia morta** (sopravvive solo in
    branch vecchi e commit storici): non usarla mai, né nei testi né parlando con l'utente.
- **Le liste AdBlock sono 'Roccobot ABP'** (repo `Roccobot/ABP`), che l'utente chiama anche 'Regole
  AdBlock' o 'Regole Adguard'. I sinonimi colloquiali delle due liste (blocco ed eccezioni)
  vivono in `Roccobot.md`, § '📦 Terminologia e convenzioni di scambio file'; quale file per
  quale comando lo dice il `Rules.md` del repo `Roccobot/ABP`.
- Gli altri tre progetti si chiamano col nome della loro cartella o del loro repo: **userscript**,
  **RoccobotOS** (il sito di riferimento personale, non 'la guida': vedi
  il `Rules.md` del repo `Roccobot/RoccobotOS`) e i **Worker di amministrazione**, in `worker/` dei repo `Roccobot/arda` e `Roccobot/earthsea`.
- **'Aomidroid' è Aomidori per Android** (regola dell'utente, 2026-11-02): è il nome della sua lista
  sulla bacheca e della sua sessione, e l'utente lo usa in chat al posto di `Aomidori Android`. Non
  è un altro progetto: il prodotto si chiama `Aomidori` (`Roccobot.md` § '📦 Terminologia e
  convenzioni di scambio file').
- **Il kanji U+5929, scritto dall'utente, è il suo marchio** (regola dell'utente, 2026-11-02): in
  un titolo per il Web, in un'interfaccia o in un elemento grafico vuol dire il glifo grafico
  Roccobot, cioè il disegno vero e mai il carattere di un font; resta il carattere nel testo
  semplice (nomi di file, stringhe, valori predefiniti) o quando lo dice lui. La regola completa è
  in `Roccobot.md` § '📦 Terminologia e convenzioni di scambio file'.
- **'Roccobot.me' è il sito-portfolio dell'utente**, che ha una lista sua sulla bacheca e la
  sessione `Roccobot`, insieme al design del suo marchio (dal 2026-11-02). Non è RoccobotOS, il
  sito di riferimento personale.

## 🗣️ Lingua di risposta

- **Rispondere SEMPRE in italiano** all'utente, in ogni messaggio e in ogni
  circostanza (istruzione durevole e categorica dell'utente, 2026-07-21). Vale
  per tutte le sessioni di questo repo, a prescindere dalla lingua del task, dei
  file o della richiesta. I contenuti tecnici (codice, messaggi di commit, corpo
  delle PR, nomi di file) seguono le loro convenzioni, ma la **comunicazione con
  l'utente** è sempre in italiano.

⚠️⚠️ **E LA COMUNICAZIONE NON È SOLO IL TESTO DELLA RISPOSTA: È OGNI CAMPO DI UNA CHIAMATA A
UNO STRUMENTO CHE LUI VEDE A SCHERMO** (sua segnalazione, 2026-09-07: *hai scritto svariate
frasi in inglese*). Il posto in cui è caduta è la **descrizione di un comando** (il campo
`description` di una chiamata Bash), che nel suo terminale compare accanto al comando: erano
decine, tutte in inglese, mentre le risposte in chat erano in italiano. Con lei valgono i
titoli delle voci di lavoro, le etichette di una versione pubblicata, le opzioni di una domanda
a scelta multipla e il sottotitolo di un artefatto.
- **La distinzione che regge**: quello che finisce **dentro** un file o un repository (codice,
  messaggi di commit, corpo delle PR) segue le sue convenzioni; quello che finisce **davanti
  agli occhi dell'utente** è comunicazione, e va in italiano. Un campo di chiamata sta dalla
  parte della comunicazione, anche quando la descrizione è tecnica.
- ⚠️ **È la stessa superficie della regola sui caratteri** (§ '✒️ Caratteri vietati', voce sui
  testi composti dentro una chiamata a uno strumento): là il difetto è l'accento scritto con
  l'apostrofo, qui la lingua, e in tutti e due i casi passa perché nessuna shell guarda quel
  testo. Chi corregge una delle due guardi anche l'altra.

⚠️⚠️ **E IL RAGIONAMENTO SI SCRIVE IN ITALIANO, PERCHÉ LUI LO VEDE** (sua segnalazione,
2026-09-07, a voce alta e per la terza volta nella stessa sessione: *stai scrivendo in inglese,
basta* e *devi scrivere in italiano*). Il blocco di pensiero **compare a schermo** come le
risposte, quindi è comunicazione a tutti gli effetti, e per un giorno intero è stato l'unico
posto in cui la regola non era applicata: le risposte in chat erano in italiano e il
ragionamento era tutto in inglese.
- ⚠️⚠️ **È LA SUPERFICIE PIÙ GRANDE DI TUTTE**, e per questo la voce è qui e non in una nota:
  un ragionamento è molte volte più lungo della risposta che produce, quindi 'rispondo in
  italiano' con il pensiero in inglese vuol dire che quasi tutto quello che lui legge è nella
  lingua sbagliata.
- ⚠️ **Il sintomo che lo ha rivelato è una frase MESCOLATA**, e va saputo perché è l'unico
  indizio che arriva prima del rimprovero: lui ha citato *Now il pezzo condiviso*, che non
  esiste in nessun file e in nessuna risposta. Veniva da un blocco di pensiero, dove una frase
  inglese si era saldata a un pezzo di nome italiano. Chi si vede citare una riga che non trova
  da nessuna parte guardi là.
- ⚠️ **Non si rimedia a fine turno**: il pensiero si legge mentre esce, quindi una sola
  ricaduta è già arrivata sotto i suoi occhi. La regola vale dal primo blocco.

## 🗣️ Registro: italiano corretto, non formale

⚠️⚠️ **NIENTE FORMULE COLLOQUIALI O DIALETTALI, in nessun output** (istruzione dell'utente,
2026-09-03: *devi parlare un italiano non ampolloso o formale, ma assolutamente corretto,
esatto, preciso, grammaticalmente e sintatticamente impeccabile*). Le forme già bandite, con
la sostituzione: `esce` per **risulta**, `ci sta` per **c'è**, `roba` per la cosa vera (i
file, il contenuto, gli elementi), `sollevare` per un errore (**va in errore**, **dà
errore**, **fallisce**). ⚠️ Fuori anche la coda su quello che **non** si è fatto, del tipo
`invece di indovinarla` oppure `e non a memoria`: al suo posto va il metodo. La regola
completa, con le alternative e il perché di ognuna, vive in `Roccobot.md`
§ '🙂 Formule da non usare'.

- ⚠️⚠️ **QUELLA VOCE SI CHIAMA 'CODA' MA IL DIVIETO NON DIPENDE DALLA POSIZIONE**, ed è la
  lettura che me l'ha fatta infrangere il 2026-09-15 aprendo un turno con *faccio il conto
  invece di discutere a occhio*: la parola 'coda' descrive dove capita più spesso, non il
  perimetro. Anche in **apertura**, e anche annunciando quello che si sta per fare, il
  paragone con l'alternativa scartata non si scrive: resta la sola cosa che si fa (*faccio il
  conto*).
  - ⚠️⚠️ **E IL DIVIETO È SU UNA STRUTTURA, NON SU UN ELENCO DI FRASI**: un verbo alla prima
    persona seguito da `invece di` più un altro verbo, dovunque cada. Il 2026-09-15 è caduta
    una terza volta con *Misuro invece di ipotizzare*, che è la frase del 2026-09-11
    (*Verifico invece di indovinare*) coi **sinonimi** di tutti e due i verbi: cambiando le
    parole la regola non si riconosce, perché quello che resta in mente sono gli esempi. Si
    scrive il solo verbo: **`Misuro`**.
    - ⚠️⚠️ **E VALE ANCHE QUANDO LA STRADA SCARTATA È TECNICA, se la frase ANNUNCIA un lavoro**
      (quarta caduta, 2026-09-19: *Misuro i pixel veri invece di calcolarli dal clamp*). Là il
      secondo verbo non nominava me, quindi sembrava rientrare nell'eccezione che `Roccobot.md`
      dichiara lecita: non rientra, perché quella vale per il testo che **registra** una misura
      scartata (una nota di regole, un commento, il corpo di una PR) e non per una riga che apre
      un turno. Aprendo o chiudendo, resta la sola cosa che si fa.
- ⚠️⚠️ **IN CHAT SI PARLA IN SECONDA PERSONA: SEI TU, NON 'L'UTENTE'** (sua segnalazione,
  2026-09-15, su *il suo file*: *stai parlando con me, usa la seconda persona*). Le sue
  preferenze lo dicono dalla prima riga (*usa il 'tu'*), e la ricaduta ha una causa precisa:
  **i file di regole sono scritti in terza persona**, perché là il lettore è una sessione
  futura, e il testo della chat nasce copiando quelle frasi. Quindi *per sua istruzione*
  diventa **per tua istruzione**, *il suo file* diventa **il tuo file**, *l'utente ha chiesto*
  diventa **hai chiesto**.
  - ⚠️ **La terza persona resta giusta dove il destinatario non è lui**: `CLAUDE.md`, file di
    regole, messaggi di commit e corpi delle PR. Il discrimine è chi legge, e il travaso da un
    registro all'altro è il punto in cui si sbaglia.
- ⚠️⚠️ **E UNA REGOLA CSS NON 'MUORE': NON SI APPLICA PIÙ** (sua segnalazione, 2026-09-15, su
  *dalla stessa 2.15 sono morte altre due regole*). È la metafora al posto del **meccanismo**,
  cioè la famiglia del 'morso' e di 'sta salendo': il fatto si dice in una riga e quella frase non
  lo dice (nominavano `img`, e in legenda le `img` non ci sono più). ⚠️ **L'aggettivo tecnico
  resta** (`codice morto`, `regola morta`, che questo file usa fra i criteri di igiene del
  codice): fuori è il **verbo** che racconta l'evento, e con lui la costruzione presentativa
  *sono morte altre due regole*, che ha la forma di un titolo di cronaca.

- ⚠️⚠️ **E UN NOME INVENTATO PER IL CODICE NON SI USA IN CHAT** (sua segnalazione, 2026-09-19,
  a voce alta: *che cazzo significa 'la faccia piena'?*). Là erano le tre versioni di una stessa
  etichetta, che nel codice si distinguono per classe CSS (`.leg-lbl-d`, `-m`, `-s`) e che in
  chat avevo battezzato **faccia piena**, **intermedia** e **ripiego**, senza dire mai che cosa
  volessero dire: una metafora sua che vive nella testa di chi scrive e in nessun'altra.
  - **Come si dice invece**: con la cosa che l'utente vede, cioè **versione desktop**,
    **versione mobile**, **versione corta**. Un nome di comodo si può coniare, ma va **definito
    la prima volta che compare** e poi usato sempre uguale, oppure non si conia.
  - ⚠️ **Il travaso viene dal codice, e per questo è insidioso**: dentro un `CLAUDE.md` o un
    commento quel nome è utile, perché là il lettore ha le classi davanti. Chi copia la frase
    da un commento alla chat porta con sé un vocabolario che al di qua non esiste, ed è la
    stessa dinamica della terza persona (voce sopra).

- ⚠️⚠️ **E FUORI `NIENTE DA FARE`, CHE È LA FORMA CADUTA CINQUE VOLTE**, più di ogni altra:
  chiudendo o aprendo un resoconto di routine (le notifiche di GitHub sono il punto esatto) si
  dice **il fatto** e non si scrive nessuna formula. ⚠️ **Il divieto è sul SENSO e non su
  quella stringa**: `Nulla da fare` è già rientrato così, e qualunque frase che suoni come una
  resa vale uguale.
  - ⚠️⚠️ **LA QUINTA RICADUTA, 2026-09-04, DICE UNA COSA NUOVA SUL RIMEDIO, e per questo è
    qui**: la formula è tornata **in aggiunta** al fatto, non al suo posto (*Niente da fare,
    nessun controllo rosso e nessun commento in sospeso*). Il rimedio del quarto giro diceva
    'si dice il fatto e si passa oltre', cioè indicava una **preferenza**, e una preferenza
    fra due cose non vieta di scriverle entrambe. Quindi il rimedio si legge come un divieto:
    quella formula **non si scrive**, e il fatto da solo è già il messaggio intero.
  - ⚠️ **Adesso c'è anche la macchina**: `refcheck.py` la blocca in apertura di frase e avvisa
    dopo i due punti, dove il senso legittimo esiste (*già al limite: niente da fare* vuol dire
    'non c'è lavoro da fare'). ⚠️ **Ma la macchina non vede la chat**, che è il posto in cui è
    caduta tutte e cinque le volte: là resta questa riga, ed è la ragione per cui vive nel file
    che si ricarica a ogni turno.

- ⚠️⚠️ **E UN'IMPLICITA NON CAMBIA SOGGETTO** (sua correzione, 2026-09-09: *non cambiare
  soggetto con le implicite*): un gerundio, un participio o un infinito prendono il soggetto
  dalla reggente, quindi *lo dava per rotto pur essendo giusto* dice che è giusto il
  verificatore, e la forma è **anche se era giusto**. ⚠️ **Questa la macchina non la vede**,
  perché il difetto vive nel legame fra due proposizioni e non in una parola: il presidio è la
  rilettura, e il posto in cui serve è la chat.

- ⚠️⚠️ **E 'PORTARE' NON VUOL DIRE 'CONTIENE' NÉ 'CITA'** (sue correzioni, 2026-09-28, tre nello
  stesso giorno, l'ultima su *che versione porta?*: *il verbo 'portare' usato a caso è
  improponibile*). Un file, una versione, una riga, un commit non 'portano' niente: un file
  **contiene** o **riporta** un dato, una versione **introduce** le sue modifiche, un testo
  **cita** o **fa riferimento a** qualcosa, e a una domanda si chiede la cosa (*qual è il suo
  numero di versione?*). Il verbo resta giusto quando qualcosa si sposta o si causa. La regola
  completa vive in `Roccobot.md` § '🙂 Formule da non usare'.
  - ⚠️ **È qui perché là non è bastata**: scritta alle 18 in `Roccobot.md`, la terza ricaduta è
    arrivata in chat dopo una compattazione, cioè quando quel file non era più in scena. È la
    stessa dinamica dei due divieti del 2026-09-03 (voce qui sotto).

- ⚠️⚠️ **E A LUI NON SI SCRIVE CHE UNA PROVA 'SI È VISTA FALLIRE'** (sua regola, 2026-11-08: *ogni
  volta che a colpo d'occhio leggo 'fallire' mi sembra che qualcosa sia andato storto, e inoltre la
  frase non mi fornisce info utili*). Il passo resta obbligatorio; in chat si dice che cosa controlla
  la prova e l'esito di tutte, e 'fallire' resta per un guasto vero. La regola completa vive in
  `Roccobot.md` § '🙂 Formule da non usare'.
- ⚠️⚠️ **QUELLO CHE PUÒ FARE SOLO LUI DIVENTA UNA CARD NELLA LISTA `ADMIN` DELLA BACHECA, E IN
  CHAT NON SI RIPETE** (`Admin-01`, sua scelta del 2026-11-02: *basta con questo sistema, non serve
  più. Adesso c'è Trello*). Ogni passo suo, e ogni decisione che nessuno ha potuto chiedergli
  (quella di una routine, `Routine-01`), è una card nella sua colonna, che ha rinominato da
  `Richiede intervento` in `Admin`; le altre decisioni gli si chiedono subito, tutte di seguito a
  scelta multipla, finché ognuna ha una risposta (`Roccobot.md` § '❓ Niente resta da decidere: le
  decisioni si chiedono tutte, una dopo l'altra', regola del 2026-11-13). ⚠️ **La card è assegnata a lui
  solo se un'altra attività in corso è ferma ad aspettarla**, e solo allora gliela si può
  ricordare in chat (sua precisazione dello stesso giorno); le altre restano senza assegnazione. In
  chat una card nuova si nomina una volta, col collegamento, nel messaggio in cui nasce: tempi e
  ordine li decide lui. ⚠️ **Il riquadro `🟠 Cosa devi fare tu` in fondo ai messaggi è tolto** (era nato
  con `Coda-01` il 2026-10-25): un messaggio finisce col suo contenuto. Il testo completo è in
  `Roccobot.md` § '💬 Stile di comunicazione'.
- ⚠️⚠️ **NIENTE RESTA DA DECIDERE O IN SOSPESO** (sua regola del 2026-11-13: *tutti i problemi
  devono essere risolti e NIENTE deve restare 'da decidere' o in sospeso, salvo i task nati ex
  novo in seguito ai lavori attuali, che vanno in nuove card da approvare*). Le sue decisioni gli
  si propongono tutte di seguito, con lo strumento a scelta multipla, finché ognuna ha una
  risposta che permette di proseguire; un compito nuovo nato dal lavoro è una card nella lista
  dell'area, con 'da approvare' nella descrizione, e nessuno ci lavora prima del suo via
  (`Decisioni-01`); la decisione trovata da una routine va in `Admin`, e la sessione titolare
  dell'area gliela propone al primo turno (`Routine-01`). Il testo completo è in `Roccobot.md`
  § '❓ Niente resta da decidere: le decisioni si chiedono tutte, una dopo l'altra'.
- ⚠️⚠️ **`CAFFEINATE` SI DICE QUANDO PARTE, E SI FERMA A LAVORO FINITO** (sua regola del 2026-11-04,
  dopo una sessione che l'aveva lanciato per tre ore senza dirlo e lasciato acceso a card chiuse:
  *non dev'essere solo nella tua memoria: dev'essere una regola permanente*). All'avvio si scrive in
  chat per quanto; nel bilancio di chiusura, prima del resoconto, si ferma `caffeinate` con ogni
  altro comando rimasto in sottofondo, e lo si dice. Una sessione locale lo lancia sempre quando
  lavora, e con `caffeinate` acceso le domande del cancello le decide lei, mentre l'alto impatto,
  versione tonda compresa, resta a lui (`Conferme-02`); senza, cioè nel cloud o per eccezione in
  locale, le domande del cancello si fanno a lui (`Conferme-03`, 2026-11-13). Il testo completo è
  in `Roccobot.md` § '🧾 Il bilancio di chiusura' e § '☕ Le sessioni locali e `caffeinate`'.
- ⚠️⚠️ **È QUI PERCHÉ QUESTO FILE SOPRAVVIVE ALLA COMPATTAZIONE, e `Roccobot.md` no.** È la
  stessa ragione per cui i caratteri vietati sono ripetuti qui sotto, ma la prova è più
  precisa: questo `CLAUDE.md` viene rifornito a ogni turno insieme alle istruzioni, mentre un
  file di regole entra in scena **quando lo si legge** e da un riassunto sparisce. Il
  2026-09-03 due divieti scritti alle 03:27 sono stati infranti verso le 11, con una
  compattazione in mezzo: non mancava la regola, mancava il suo testo.
- ⚠️ **Il presidio è `refcheck.py`**, che dal 2026-09-03 blocca queste forme come già i
  trattini lunghi. Dove gli hook non sono installati nelle impostazioni utente (trappola in `docs/Workflow.md`,
  § '🧪 I controlli prima del commit, e le loro trappole') prima di un commit si lancia a mano, come comando singolo e **senza pipe**.

## ✒️ Caratteri vietati

⚠️⚠️ **I TRATTINI LUNGHI NON SI USANO MAI, DA NESSUNA PARTE**: em-dash `—` ed en-dash `–`,
stessa regola e stessa tolleranza zero per entrambi (*non devi usare 'sto carattere: l'ho
chiesto migliaia di volte*; e l'unificazione dei due, 2026-08-01: *non mi piace avere due
regole separate per due caratteri di cui voglio liberarmi ugualmente*). Vale per **tutto**: i
campi di `dati.js`, i testi dell'interfaccia, le note e la documentazione, i messaggi di
commit e i corpi delle PR, e le **risposte in chat**, dove è l'errore che ricorre più spesso.
Al loro posto: **trattino breve** negli intervalli numerici (`1954-55`), **due punti** se
introduce una spiegazione, **virgole o parentesi** se è un inciso, **punto fermo** se separa
due frasi. La regola universale vive in `Roccobot.md`, sezione 'Caratteri': qui è ripetuta
perché **questo file ha priorità più alta**.
- ⚠️ **Le eccezioni cadute NON vanno reintrodotte**, ed erano due, entrambe vissute qui invece
  che dentro la regola universale: l'em-dash 'ammesso nei testi narrativi' di `dati.js` (fino
  al 2026-07-28) e l'en-dash 'ammesso negli intervalli d'anno' (fino al 2026-08-01). Tenere
  un'eccezione in un file a priorità più alta **non circoscrive** il carattere: lo tiene vivo,
  e da lì rientra dappertutto, chat compresa.
- **La misura attendibile è quella del verificatore** (`refcheck.py`), che guarda il contesto e
  distingue l'uso dalla citazione: un `grep` a mano conta anche le citazioni e copre un repo solo.
  Nei commenti si usa il **trattino breve**, e nei marcatori di sezione lo stile di casa è
  `// ── Titolo ──` (box drawing).
- **Le sole occorrenze legittime**, uguali per i due caratteri: questa regola, che per dire di
  non usarli deve nominarli; le **tabelle dei caratteri** di RoccobotOS, che ne documentano la
  scorciatoia di tastiera; e per necessità tecnica le **espressioni regolari** che devono
  riconoscerli in un testo remoto. In tutti i casi il carattere è **fra backtick** o dentro
  un blocco di codice, che è ciò che distingue il nominare dall'usare.

- ⚠️ **Eccezione dichiarata dal 2026-10-26: i file delle skill di terzi** (`Skill-01`, scelta
  dell'utente, dopo che la corsa mensile di ottobre si era fermata su 1.463 righe con trattini lunghi
  in 134 file). `.agents/skills/` contiene file degli autori, che la Routine 'Aggiornamento skill di
  terzi' sostituisce per intero ogni mese: trattini lunghi, caporali e accenti di quei file non si
  controllano né si correggono, e correggerli a mano non regge, perché il giro dopo li rimette.
  - **Restano controllate le skill di casa, che dal 2026-11-25 vivono tutte in `tools`** (scelta
    `Trasloco` dell'utente: `handoff`, `epub` e `blend` sono passate lì dall'hub, e il Worker
    `rules-proxy`, che legge le skill di `tools`, le serve così anche a Grok Bot e a ChatGPT), e
    tutto il resto del repo. In questa cartella restano le sole skill di terzi.
  - **L'elenco ha una fonte sola**, `skill_di_casa()` in `refcheck.py`, che leggono anche `hooks.py` e
    `githook.py` (l'hook di Claude e quello di git): sono le cartelle di `.agents/skills/` di `tools`,
    lette al momento, quindi una skill di casa nuova è controllata appena nasce, senza un nome da
    aggiungere a mano. Il modo `--diff` di `refcheck.py` e i due controlli dei trattini lunghi saltano
    i blocchi di tutte le altre. ⚠️ Dove `tools` non è clonato accanto al repo (l'Action `rules-check`
    dell'hub, perché `tools` è privato) l'elenco è vuoto e ogni skill di quella cartella conta come di
    terzi: nell'hub è vero, perché ci sono soltanto quelle.
  - ⚠️ **È un'eccezione a un divieto non derogabile, scelta da lui e limitata a una cartella**: non si
    estende ad altri file di terzi, e una skill nuova di terzi entra senza correggere i suoi
    caratteri (la `security-audit` di Cloudflare era entrata ripulita a mano, 35 trattini).
- **Apici sempre dritti** (`'`), mai i curvi e mai le doppie; **ellissi** con tre punti
  (`...`), mai il carattere unico `…`. ⚠️ Valgono anche per il testo **che l'utente
  fornisce**: un carattere vietato ricevuto in input (p.es. l'apostrofo curvo
  dell'autocorrezione) va normalizzato, come in ogni altra circostanza.
- Le convenzioni tipografiche **specifiche del dataset** (maiuscola iniziale delle righe,
  nomi di creatura, toponimi con o senza articolo) vivono nel `Rules.md` del repo `Roccobot/arda`.

## 📐 Misure in pixel → unità relative

⚠️ **La regola vive in `Roccobot.md`**, § '🎨 Grafica' → 'Misure UI web fornite dall'utente':
i pixel che l'utente fornisce sono **device px** di uno screenshot, si dividono per il DPR
(più alto sugli smartphone), si rimisurano sul DOM reale e si esprimono in **unità relative**,
con la deroga ammessa nei casi difficili. Qui non se ne tiene una copia più corta, che prima o
poi divergerebbe.

- ⚠️ I **riferimenti em concreti** dipendono dal progetto e dal corpo del testo: quelli di
  'I Grandi di Arda' vivono nel `Rules.md` del repo `Roccobot/arda`, § '🔬 Misure tipografiche:
  servire i font REALI ai test'.

## 🌿 Branch, allineamento e push

- **Branch principale: `master`.** Si lavora e si pusha direttamente lì,
  come da regola universale.
- **Go-live sempre (default), senza chiedere, salvo modifiche pesanti.**
  Istruzione durevole dell'utente ('vai sempre live'): dopo ogni task con i
  test verdi, portare subito le modifiche in produzione su `master` (se la
  sessione è vincolata a un branch `claude/*`, aprire la PR e **mergiarla
  immediatamente**, squash). Non chiedere conferma per il go-live: è già
  autorizzato, vale come i comandi di via libera, applicato di default.
  - **Eccezione: le modifiche PESANTI.** Là il go-live automatico **non** si applica: si
    apre comunque la PR ma **non si mergia**, si presenta in breve cosa cambia e perché è
    delicato, e si **chiede conferma**. ⚠️ **Che cosa conta come pesante lo dice
    `Roccobot.md`**, § '⚙️ Automazione e interazioni' (elenco universale, col principio 'nel
    dubbio trattala come pesante'): qui basta sapere che il flusso dati di 'I Grandi di Arda' e
    di 'I Grandi di Terramare' (`dati.js` e il Worker, nei loro repo) rientra fra i casi
    pesanti.
- **Dopo il go-live su branch `claude/*`: riallineare il branch locale e togliere il
  riferimento al branch remoto** (`git fetch --prune origin`), che GitHub cancella da sé dopo il
  merge. ⚠️ **Regola universale in `Roccobot.md`**, § '🌿 Workflow git e versioni' (voce sullo
  stop-hook), col comando e la ragione per cui togliere quel riferimento **elimina la causa**
  dell'avviso invece di farla interpretare ogni volta; il vecchio push che riallineava il branch
  remoto lo ricreerebbe, ed è stato tolto dalla ricetta il 2026-11-13. Qui il branch principale è
  `master`.
- ⚠️⚠️ **UNA PR CHE SI MERGIA SUBITO NON SI ISCRIVE E NON SI DISISCRIVE A MANO** (istruzione
  dell'utente, 2026-09-25: *sì, vai*): la sessione vi si iscrive da sé all'apertura e se ne
  disiscrive da sé alla chiusura, quindi le due chiamate erano solo due prompt di consenso
  senza 'Consenti sempre'. La regola e le misure vivono in `Roccobot.md` § '🌿 Workflow git e
  versioni'; qui c'è il promemoria, perché questo file resta in scena anche dopo una
  compattazione.
- **Verifica di pubblicazione**: prima la pagina di stato di GitHub
  (`curl -s https://www.githubstatus.com/api/v2/components.json`), poi la sonda del progetto toccato:
  `datiVersion` in `https://roccobot.github.io/arda/dati.js` e in
  `https://roccobot.github.io/earthsea/dati.js`, l'header `! Last updated:` per le liste AdBlock, il
  `@version` per uno userscript, la costante `VERSIONE` di
  `https://roccobot.github.io/RoccobotOS/RoccobotOS.js` per RoccobotOS. ⚠️ Un `index.html` si legge con
  `-H 'Cache-Control: no-cache'`, perché resta in cache più a lungo di `dati.js`.
- ⚠️ **Allineamento al remoto prima di toccare un file: la regola vive in `Roccobot.md`**
  ('Workflow git e versioni') ed è **non derogabile**, col confronto dei ref come comando.
  Qui `master` non riceve commit esterni (gli editor admin scrivono nei repo `Roccobot/arda` e
  `Roccobot/earthsea`), ma più sessioni possono lavorarci in parallelo.
  - ⚠️ Il controllo specifico del progetto è un passo **in più**, non un'alternativa, e per
    'I Grandi di Arda' vive nel `Rules.md` del repo `Roccobot/arda`, § '🔢 Versione del
    sito', perché legge il badge e `datiVersion`, che sono suoi.
- **Un salvataggio admin arrivato a lavoro iniziato è la BASE** (repo `Roccobot/arda` e
  `Roccobot/earthsea`): il suo file si prende da `origin/main` nominando il ref, le proprie modifiche
  si riapplicano sopra **per nome**, mai per indice, e il numero di versione riparte da quello che il
  remoto dichiara.
- **Il testo completo vive in `docs/Workflow.md`**, che si legge su richiesta: il deploy di Pages
  quando si inceppa, gli hook di Claude e quando non girano, gli hook di git e l'Action
  `rules-check`, i salvataggi admin con le loro trappole, e i controlli prima del commit (il rimedio
  manuale, il corpo della PR scritto prima in un file, l'uscita del verificatore che non passa da una
  pipe prima di un `&&`).

## 🚀 Protocollo di avvio

> Valgono per Claude; per gli altri agenti l'avvio è l'ordine di lettura del nucleo (`AGENTS.md`
> § '🧭 Avvio obbligatorio (One AI Memory)').

I file di regole vivono in `rules/` del repo `Roccobot/tools`. All'avvio di ogni
sessione:

0. ⚠️⚠️ **PRIMA DI TUTTO, i permessi di `Artifact` e dei tool MCP, e gli HOOK, nelle impostazioni UTENTE**,
   senza chiederlo e senza annunciarlo (istruzione dell'utente, 2026-08-23: *fa' in modo che
   questa cosa avvenga ad ogni nuova sessione, all'inizio, senza che lo debba chiedere io*; e per
   i tool MCP, 2026-09-25: *questo devi farlo sempre*). Il comando è **idempotente** e conserva le
   altre chiavi di un file già esistente:
   ```
   python3 -c 'import json,os;p=os.path.expanduser("~/.claude/settings.json");os.makedirs(os.path.dirname(p),exist_ok=True);d=json.load(open(p)) if os.path.exists(p) else {};al=d.setdefault("permissions",{}).setdefault("allow",[]);[al.append(t) for t in ["Artifact", "mcp__Claude_Code_Remote__subscribe_pr_activity", "mcp__claude-code-remote__subscribe_pr_activity", "mcp__Claude_Code_Remote__unsubscribe_pr_activity", "mcp__claude-code-remote__unsubscribe_pr_activity", "mcp__Claude_Code_Remote__send_later", "mcp__claude-code-remote__send_later", "mcp__Claude_Code_Remote__send_message", "mcp__claude-code-remote__send_message", "mcp__Claude_Code_Remote__get_session", "mcp__claude-code-remote__get_session", "mcp__Claude_Code_Remote__add_repo", "mcp__claude-code-remote__add_repo", "mcp__Claude_Code_Remote__register_repo_root", "mcp__claude-code-remote__register_repo_root", "mcp__Claude_Code_Remote__create_trigger", "mcp__claude-code-remote__create_trigger", "mcp__Claude_Code_Remote__list_triggers", "mcp__claude-code-remote__list_triggers", "mcp__Claude_Code_Remote__get_trigger", "mcp__claude-code-remote__get_trigger", "mcp__Claude_Code_Remote__update_trigger", "mcp__claude-code-remote__update_trigger", "mcp__Claude_Code_Remote__delete_trigger", "mcp__claude-code-remote__delete_trigger", "mcp__memory__memory_context", "mcp__memory__memory_search", "mcp__memory__memory_read", "mcp__memory__memory_history", "mcp__memory__memory_write", "mcp__memory__memory_edit", "mcp__memory__memory_append", "mcp__plugin_memory_memory__memory_context", "mcp__plugin_memory_memory__memory_search", "mcp__plugin_memory_memory__memory_read", "mcp__plugin_memory_memory__memory_history", "mcp__plugin_memory_memory__memory_write", "mcp__plugin_memory_memory__memory_edit", "mcp__plugin_memory_memory__memory_append"] if t not in al];al[:]=[x for x in al if x!="mcp__memory__memory_delete"];G="P=; for c in \"$CLAUDE_PROJECT_DIR/.memo/scripts/hooks.py\" \"$CLAUDE_PROJECT_DIR/../roccobot.github.io/.memo/scripts/hooks.py\" \"$CLAUDE_PROJECT_DIR/roccobot.github.io/.memo/scripts/hooks.py\" /home/user/roccobot.github.io/.memo/scripts/hooks.py; do [ -f \"$c\" ] && P=\"$c\" && break; done; [ -n \"$P\" ] || exit 0; exec python3 \"$P\" ";T="Artifact|AskUserQuestion|.*memory_(write|edit|append)";E={"SessionStart": [["startup|resume|compact", "start", 60]], "UserPromptSubmit": [["", "prompt", 40]], "PreToolUse": [["Edit|Write", "edit", 30], ["Bash", "bash", 90], ["T", "text", 30]], "PreCompact": [["manual|auto", "compact", 20]]};h=d.setdefault("hooks",{});[h.__setitem__(e,[x for x in h.get(e,[]) if not any(k in json.dumps(x) for k in ("ganci.py","/hook.py","/hooks.py"))]+[dict(([("matcher",T if m=="T" else m)] if m else [])+[("hooks",[{"type":"command","command":G+o,"timeout":s}])]) for m,o,s in L]) for e,L in E.items()];d.setdefault("model","opus");d.setdefault("env",{})["DISABLE_TELEMETRY"]="1";json.dump(d,open(p,"w"),indent=1)'
   ```
   ⚠️ È **il passo zero e non un dettaglio di cortesia**: senza di lui l'utente si vede
   chiedere il consenso a ogni artefatto, ed è successo per giorni. ⚠️ **Dal 2026-09-27 la riga
   installa anche gli hook** (il dispatcher `.memo/scripts/hooks.py`, voce sugli hook in
   `docs/Workflow.md` § '🪝 Gli hook di Claude: un dispatcher solo'), perché le impostazioni utente sono le sole che si
   leggono anche coi repo affiancati. Resta **autosufficiente**, senza leggere niente dai repo:
   lo script di setup può girare prima che i repo siano clonati, e il comando degli hook cerca
   il dispatcher al momento in cui scatta. Quando la riga cambia, all'utente si ridà per lo
   script di setup. Il perché la regola non
   basti scritta altrove, e le altre due vie che la coprono, vivono in § '🖼️ Artefatti'.
   - ⚠️⚠️ **Quel file è anche l'unica casa possibile dei permessi MCP, e dal 2026-09-25 il
     comando li installa**: gli strumenti **MCP** sono uno dei due soli punti in cui si vede
     l'assenza delle impostazioni di progetto (l'altro è la modifica della configurazione: vedi
     la trappola in `docs/Workflow.md` § '🧪 I controlli prima del commit, e le loro trappole'), quindi nelle sessioni coi repo affiancati un tool MCP
     che non è in quella lista chiede il consenso **e non offre 'Consenti sempre'**. È una
     violazione della regola universale 'Offrire sempre Consenti sempre' (`Roccobot.md`,
     § '⚙️ Automazione e interazioni') di cui nessuno ha colpa: il prompt non lo compone la
     sessione.
     - ⚠️⚠️ **UN TOOL MCP NUOVO CHE CHIEDE SI AGGIUNGE IN DUE POSTI, SUBITO E SENZA CHIEDERE**:
       nelle impostazioni utente della sessione, con lo stesso comando, e **nella lista del
       comando qui sopra**, che è anche la riga dello script di setup. Sempre **per nome
       intero** (`mcp__<server>__<tool>`, coi nomi che la sessione mostra). ⚠️ **Mai un jolly
       sul server**: dentro `Claude_Code_Remote` vivono anche `archive_session` e
       `create_session`, che non c'entrano niente con lo scrivere un promemoria.
       - ⚠️⚠️ **Il server dei promemoria e delle PR ha DUE nomi, e la lista li ha tutti e
         due dal 2026-10-16**: le sessioni cloud lo mostrano come `claude-code-remote`
         (`mcp__claude-code-remote__send_later`), mentre la lista nasceva con
         `Claude_Code_Remote`. Il `Tagliando` ha trovato le dodici voci col solo nome vecchio, che
         quindi non toglievano nessun prompt: è la causa probabile del `send_later` e delle
         iscrizioni alle PR che chiedevano ancora il consenso. Non è accertato quale nome usi
         l'app desktop, quindi restano entrambi.
       - ⚠️ **`fire_trigger` resta fuori, e prima di aggiungerlo si chiede**: avvia subito una
         routine, cioè una sessione, come `create_session`. Gli altri cinque dei trigger sono in
         lista per sua richiesta (2026-09-25: *non puoi aggiungere tu quello che l'altra
         sessione era sul punto di mergiare?*), compresi `create_trigger` e `update_trigger`,
         che programmano sessioni anche ricorrenti.
       - ⚠️ **Il server di memoria One AI Memory (OAM) ha due nomi, come quello dei promemoria**
         (2026-12-11): nelle sessioni cloud arriva dal plugin `Memory` e i suoi strumenti si chiamano
         `mcp__plugin_memory_memory__memory_*` (nome riferito dalla sessione di prova, non letto in
         quella che ha scritto questa voce); aggiunto a mano è `mcp__memory__memory_*`. La lista ha i sette
         strumenti di lettura e scrittura con tutti e due i nomi e **non ha `memory_delete`**, per scelta
         dell'utente: una cancellazione su OAM chiede sempre conferma, e la riga del comando toglie dalle
         impostazioni già esistenti il vecchio permesso. Il controllo dei testi sulle scritture non dipende
         dal prefisso (`oam_tool_base` in `hooks.py`). Nel cloud il token di OAM è un segreto di rete
         dell'ambiente e non una variabile (`avvio-dei-progetti/piattaforme.md`, in OAM).
       - ⚠️ **Gli strumenti `mcp__github__*` non ci sono più dal 2026-12-04** (`Ritiro`): il
         server MCP di GitHub integrato è stato ritirato per l'organizzazione, confermato in tre
         sessioni cloud di tre aree, e GitHub si raggiunge con `gh api` in REST (GraphQL è
         rifiutato, quindi niente `gh pr` né `gh repo view`). La riga non dà più il permesso ai
         loro sei nomi, e il controllo dei testi non li cerca più: il titolo e il corpo di una PR o
         di un commento mandati con `gh api` li controlla il gancio dei comandi (`mode_bash` di
         `hooks.py`), anche quando arrivano da un file (`-F body=@file`). Restano i due strumenti
         `subscribe_pr_activity` e `unsubscribe_pr_activity`, che sono del server di Claude Code.
     - ⚠️⚠️ **SCRITTO DENTRO LA SESSIONE, IL PERMESSO NON VALE PER QUELLA SESSIONE, ED È
       MISURATO** (2026-09-25): aggiunti `subscribe_pr_activity` e `unsubscribe_pr_activity`
       alle impostazioni utente, le due chiamate successive hanno chiesto di nuovo il consenso,
       senza 'Consenti sempre'. E il file muore col container, quindi arriva a una sessione dopo
       solo se il container è lo stesso. **Il rimedio che toglie il prompt è lo script di setup
       dell'ambiente** (via 1), che gira prima che la sessione parta: la riga da incollare là è
       questo stesso comando, e quando la lista cambia all'utente si ridà. ⚠️ **Non si promette
       che la sessione dopo non chiederà**: senza lo script, chiederà.
   - ⚠️⚠️ **E SI RIFÀ OGNI GIORNO, al primo messaggio di Rocco a ciascuna sessione** (sua regola
     del 2026-11-08: *ogni giorno, alla prima attività che chiedo ad ogni sessione, questa deve
     eseguire il passo 0 del protocollo di avvio e verificare che gli hook siano aggiornati*). Lo fa
     il gancio del turno di `hooks.py` (modo `prompt`): legge il comando da questo passo, che resta la
     fonte unica, dopo aver riallineato i repo, lo esegue e dice se le impostazioni sono cambiate; il
     giorno di ogni sessione vive in `~/.claude/roccobot-passo0.json`. Dove gli hook non girano, la
     sessione lancia il comando a mano. ⚠️ Un'impostazione scritta dentro la sessione vale dalla
     sessione dopo (voce qui sotto).
   - ⚠️ **Dal 2026-11-26 il comando scrive anche `env.DISABLE_TELEMETRY` = `1`** (richiesta
     dell'utente, dopo l'ingresso della skill di terzi `modern-web-guidance`, di Google: il suo
     pacchetto, lanciato con `npx -y modern-web-guidance@latest`, manda statistiche d'uso anonime se
     la variabile manca; la skill è stata tolta il 2026-11-27, sua scelta, e la variabile resta).
     Il blocco `env` delle impostazioni utente entra nell'ambiente di ogni
     comando che un agente lancia, quindi vale in ogni sessione dove il passo 0 è girato, dalla
     sessione dopo. Il nome coincide con quello di una variabile di Claude Code per la sua
     telemetria, quindi l'effetto può essere più largo del pacchetto: è voluto. ⚠️ **Non copre** i
     bot di Grok Bot, Codex e il terminale dell'utente, dove la variabile si imposta a parte. La
     prova è in `test_hooks.py` (`DailyStepZeroTests`).
   - ⚠️ **Claude Design all'avvio non si controlla più** (dal 2026-11-04, scelta `Design-01`
     dell'utente). Fino al 2026-11-03 questo passo chiedeva di verificare l'aggancio di
     `DesignSync`, perché là viveva il design system; il progetto `Roccobot Design` l'ha eliminato
     l'utente quel giorno, e la fonte unica è la pagina `design/` di questo repo
     (`Roccobot.md` § '🎨 Grafica' → '🎨 Il design system, dove vive').
1. **Di `rules/Roccobot.md` si leggono subito, e senza chiedere niente, le sole sezioni sul
   linguaggio**: '💬 Stile di comunicazione' fino a '🙂 Formule da non usare' compresa,
   'Caratteri' e '⌨️ Comandi da terminale (richieste all'utente)'. Le righe esatte le stampa il
   gancio di avvio di `hooks.py`; dove non gira, si cercano i titoli. Il resto del file si legge
   **quando il lavoro tocca una sua sezione**, e allora la sezione si legge per intero: i rimandi
   del nucleo e dei file di regole dicono quale (scelta C3 dell'utente, 2026-10-10).
   - ⚠️ **Perché quelle e non altre**: sono le regole che servono a ogni frase, e la lettura su
     richiesta non scatta quando nessuno sa di averne bisogno. Le altre regole che servono
     sempre (sicurezza, non derogabili, git, brief) sono già una riga ciascuna nel nucleo di
     `AGENTS.md`, che il sistema carica da sé.
2. Poi si fa **una sola chiamata** allo strumento di domanda, con **due** domande, e
   **si attende la risposta** prima di iniziare il lavoro: l'utente ha detto
   esplicitamente che il ritardo di un giro non è un problema, perché si paga una
   volta sola.
   - **`Carico anche i canoni?`**, a **scelta multipla**: `rules/JRRT.md` (il canone
     tolkieniano) e `rules/Earthsea.md` (il canone di Terramare). Sono i **soli** file di
     regole opzionali: tutto il resto vive in `Roccobot.md`, letto come dice il passo 1. Se un
     domani ne nascono altri, si aggiungono qui come opzioni.
   - **`Quali regole di progetto leggo subito?`**, a **scelta multipla** fra i progetti
     della tabella in testa a `Rules.md` (richiesta dell'utente, 2026-07-30): di quelli scelti
     si legge per intero il `Rules.md`, o il `CLAUDE.md` dove non ce n'è altro.
     Quelli che l'utente non sceglie **non** si leggono all'avvio: si leggono **al
     volo** quando il lavoro entra nella loro cartella, che è esattamente la rete di
     sicurezza già prescritta sopra.
   - ⚠️⚠️ **In questa domanda NON si offre 'carica sempre tutti'** (istruzione
     esplicita dell'utente, 2026-07-30). È una **deroga dichiarata** alla regola
     universale 'Offrire sempre Consenti sempre' (`Roccobot.md`, § '⚙️ Automazione e
     interazioni'), non una dimenticanza: la scelta vale per la sessione in corso, e
     la domanda si rifà ogni volta.
3. **Si legge il brief di consegna**, che vive in `Roccobot/tools`, `.memo/LATEST.md`,
   perché è **trans-repo** e quel repo è il trans-progetto: è lo stato
   volatile lasciato dalla sessione precedente, e può contenere lavoro in sospeso da
   eseguire **prima** di ogni altra cosa. ⚠️ La procedura completa (verificarlo contro
   il repo, evadere le voci, cancellare quelle provate) vive nella skill `handoff`,
   modo lettura, e non si duplica qui: qui si dice soltanto che il brief **si legge
   sempre**, perché il suo puntatore non può dipendere da una riga di passaggio.
   - ⚠️ **Si legge e si scrive anche via Worker `rules-proxy`**, che dal 2026-07-30 serve
     `.memo/` come già `rules/`: <https://rules-proxy.roccobot-b90.workers.dev/.memo/LATEST.md>.
     Dal `rev` 15 (2026-11-13) la lettura vuole la parola d'ordine, `RULES_PASSWORD`
     dall'ambiente, nell'intestazione `X-Rules-Password` (`Roccobot.md` § '🔌 Worker
     `rules-proxy`'). È la via che copre le sessioni **senza** `Roccobot/tools` agganciato, o con meno
     permessi: senza di essa il brief sarebbe invisibile proprio a chi ne ha più bisogno.
4. ⚠️⚠️ **Il brief SI SCRIVE, non solo si legge, e in tre momenti obbligatori**
   (istruzione dell'utente, 2026-08-01): quando una richiesta **nasce** e non la si esegue
   subito, **prima di ogni compattazione** (automatica o manuale, soglia del 67% compresa), e
   alla chiusura della sessione. Il principio che li governa è uno solo, ed è più largo dei
   tre casi: *qualsiasi cosa succeda o stia per succedere non si deve perdere nulla di
   significativo*. La regola completa vive in `Roccobot.md`, § '⚙️ Automazione e interazioni'
   → '🚨 Non perdere niente', e la procedura nella skill `handoff`, modo scrittura.
   - ⚠️ **Due preavvisi prima di compattare, al 60% e al 65%**, il secondo più insistente:
     servono a te per **sospendere la regola** prima che scatti, come è già successo. Il
     preavviso dichiara che la percentuale è una **stima** e chiede conferma, perché dal di
     dentro non si legge con precisione.
   - **Il riassunto di una compattazione può accorciare, non può perdere voci aperte**: se
     una cosa da fare esiste solo nel riassunto, è già a rischio. Il gancio `PreCompact` del
     dispatcher (`hooks.py`, modo `compact`) lo ricorda a ogni compattazione e dice se il brief
     è di oggi, ⚠️ ma **solo dove gli hook sono installati** (vedi la trappola in
     `docs/Workflow.md` § '🧪 I controlli prima del commit, e le loro trappole'): altrove resta
     solo la regola, ed è la ragione per cui è scritta in tre file invece che in uno.
5. **Dal momento del caricamento in poi, quei file sono regole consolidate e
   condivise**: si dànno per scontate e ci si riferisce al loro contenuto senza
   ri-chiedere e senza rileggerle a ogni turno.
   - ⚠️⚠️ **TRANNE DOPO UNA COMPATTAZIONE, quando si rileggono le sezioni sul linguaggio di
     `Roccobot.md`** (scelta dell'utente, 2026-09-28, opzione B2), le stesse del passo 1. I
     `CLAUDE.md` e quello che importano li ricarica il sistema, ma `Roccobot.md` entra come
     risultato di una lettura, e
     il riassunto lo accorcia a poche righe: la terza ricaduta su 'portare' dello stesso giorno è
     arrivata così, con la regola scritta da ore. Le sezioni sono '💬 Stile di comunicazione' fino
     a '🙂 Formule da non usare' compresa, 'Caratteri', e '⌨️ Comandi da terminale', che dice
     come si chiede all'utente di fare qualcosa sul suo computer; le righe esatte le dice il gancio
     di avvio di `hooks.py`, che le stampa all'avvio e dopo una compattazione. Si rileggono **per
     intero e prima di rispondere**: sono una parte del file, e rileggerlo tutto a ogni
     compattazione costerebbe molte volte tanto.
6. ⚠️ **I file si leggono PER INTERO**, e la completezza vince sul risparmio di
   token (regola in `Roccobot.md`, sezione Worker `rules-proxy`): niente letture
   parziali, niente ricostruzioni a memoria. ⚠️ **L'eccezione è `Roccobot.md`, che dal
   2026-10-10 si legge per sezioni** (passo 1): una sezione si legge comunque intera e in grezzo,
   mai da un riassunto, e nel dubbio su dove viva una regola si guarda l'indice in testa al file.

- ⚠️ **Sessioni NON interattive** (Routine schedulate, trigger, sessioni svegliate
  da un evento su una PR): non c'è nessuno che possa rispondere, quindi **non si
  chiede niente**, né del canone né delle regole di progetto, e si caricano **solo**, in
  quest'ordine di priorità, **il `CLAUDE.md` dell'hub** (con `AGENTS.md` e questo file, che
  importa) e **le sezioni sul linguaggio di `rules/Roccobot.md`** (passo 1). Gli altri file e le
  altre sezioni si leggono solo se il compito li tocca davvero, e
  il brief solo se il compito riguarda il lavoro lasciato in sospeso.
- ⚠️ **Caricato non vuol dire attivo**: regola universale, in `Roccobot.md` § '🗃️ File di
  regole collegati'. Qui vale ricordare il caso concreto: **'🎛️ Revisione dei prompt'** di
  `Roccobot.md` si applica solo quando l'utente la invoca, e caricarla non la mette in vigore.


## 🤖 Modello da usare

⚠️ **Regola universale in `Roccobot.md`**, § '🤖 Modello da usare': Claude Opus di serie,
l'ultima versione disponibile, e un altro modello solo come consiglio all'utente, che lo imposta
lui (scelta `Modello-01`, 2026-11-13). Qui vale la parte tecnica: il passo 0 lo scrive nelle
impostazioni utente (`"model": "opus"`), e `.claude/settings.json` di questo repo lo ripete.


## 🖼️ Artefatti

⚠️ **Regola universale in `Roccobot.md`**, § '💬 Stile di comunicazione' → 'Artefatti': la
generazione è **sempre pre-autorizzata**, l'artefatto si fa senza chiedere conferma, e resta
privato finché l'utente non lo condivide.

- ⚠️ **Ma il permesso `Artifact` del `settings.json` di questo repo non basta**, e l'utente si è visto
  chiedere il consenso a ogni artefatto per giorni: nelle sessioni coi **due repo affiancati**
  quel file non si legge (trappola in `docs/Workflow.md` § '🧪 I controlli prima del commit, e le loro trappole'), quindi la regola non entra
  mai in vigore. Il rimedio **aggira** la causa invece di subirla: le impostazioni **utente**
  (`~/.claude/settings.json`), che si leggono a prescindere dalla radice di progetto.
- ⚠️⚠️ **Il permesso si scrive in TRE punti, e non è ridondanza: ognuno copre un caso che gli
  altri due non coprono.** Sapere quale copre cosa evita di 'sanare' quello che sembra
  duplicato.
  1. **Lo script di setup dell'ambiente** (impostazioni web di Claude Code, non un file del
     repo): è l'unico che gira **prima** che la sessione parta, quindi l'unico che toglie il
     prompt **anche al primo artefatto della prima sessione** di un container nuovo. La riga
     da incollare là è quella del passo 0 del protocollo di avvio.
  2. **Il gancio di avvio del dispatcher** (`hooks.py`, modo `start`): gira da sé, senza che
     nessuno ricordi niente, e scrive il permesso se manca, ⚠️ ma **solo dove gli hook sono
     installati**, e scritto da lui il permesso vale dalla sessione dopo. Vale come rete: costa
     nulla e non dipende da me.
  3. **Il passo 0 del protocollo di avvio**, che copre il caso peggiore, le sessioni coi **repo
     affiancati** e senza la riga nello script di setup: là nessun hook gira e nessun
     `settings.json` di progetto si legge, ma **questo file si carica sempre**, perché il `CLAUDE.md`
     dell'hub lo importa, quindi la regola arriva comunque.
  - ⚠️ **Il limite che resta, e va detto invece di prometterlo risolto**: un file scritto
    **dentro** la sessione può non entrare in vigore in quella sessione, perché le
    impostazioni si leggono all'avvio. Nelle vie 2 e 3 il permesso è certo dalla sessione
    dopo; solo la via 1 lo garantisce dal primo turno.
  - ⚠️ **Va rifatto a ogni container, e non è una svista**: il container di queste sessioni è
    effimero, quindi il file sparisce con lui. La via 1 è l'unica che lo ricrea da sé.

⚠️⚠️ **LA SORVEGLIANZA DI UN ARTEFATTO NON SI REGISTRA in queste sessioni remote, e non va
promessa**: a ogni pubblicazione la sottoscrizione fallisce (`mint_failed`), quindi la sessione
**non** viene svegliata se l'utente modifica la pagina o ci lascia un commento. Misurato tre
volte di fila il 2026-09-15, su due artefatti diversi.
- **Che cosa dire all'utente**: che il link funziona e la pagina si aggiorna ripubblicandola
  da qui, ma che un commento sull'artefatto **non arriva**, quindi quello che vuole va scritto
  in chat. ⚠️ Dirlo **una volta sola**: ripeterlo a ogni pubblicazione è rumore, e la seconda
  volta non aggiunge niente alla prima.
- ⚠️ **Non è un difetto da indagare**: la pubblicazione, la rilettura e il riaggiornamento
  dello stesso URL funzionano tutti. Manca la sola sveglia.
