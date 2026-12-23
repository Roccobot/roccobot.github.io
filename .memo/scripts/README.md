# Gli script dell'hub

> **Cos'è questo file.** L'indice degli script di questa cartella e le istruzioni per i banchi di
> prova che non vivono qui e vanno ricostruiti quando un lavoro li richiede. Non si carica da solo:
> si legge quando serve uno script o un banco. Le regole su come si lanciano gli script (comando
> singolo, percorso assoluto, niente pipe prima di un `&&`) vivono in `docs/Workflow.md` di questo repo,
> § '🧪 I controlli prima del commit, e le loro trappole'.
> Nato il 2026-10-10 dalla scelta D1 dell'utente: la sezione 'Strumenti da rifare' del brief non
> era lavoro in sospeso, era documentazione, e qui non si perde quando il brief si accorcia.

## 📂 Che cosa c'è

| script | a che cosa serve |
|---|---|
| `refcheck.py` | i controlli sui file di regole, sulle righe aggiunte (`--diff`), su un testo (`--text`) e sulle note One AI Memory (`--oam DIRECTORY`: rimandi, limite di dimensione di ogni nota, avvisi su date e versioni nelle regole, peso della memoria per cartella) |
| `test_refcheck.py` | le prove di `refcheck.py`, che girano anche nell'Action `rules-check` |
| `char-exceptions.json` | il registro delle citazioni autorizzate a contenere caratteri altrimenti vietati |
| `oamcopy.py` | ricostruisce da One AI Memory i file di regole che gli strumenti leggono ancora dal disco (`Rules.md` dell'hub e di `tools`, `rules/Roccobot.md`), come copie generate; `--check` confronta senza scrivere. Lo lancia ogni giorno l'Action `oam-copies` di `tools`. La nota indice di ogni copia (`universali.md`, `rules.md`) può dare l'ordine delle note con un elenco `## Composizione`; senza, valgono le parti numerate o la nota sola |
| `test_oamcopy.py` | le prove di `oamcopy.py`: le righe che OAM aggiunge in testa a ogni nota si tolgono, le note si uniscono nell'ordine dell'elenco `## Composizione` o dei numeri, un elenco sbagliato ferma la copia senza scrivere, i rimandi fra note diventano indirizzi del sito di OAM, e `--check` trova una modifica fatta a mano |
| `stub.py` | riscrive il `Rules.md` di un repo di progetto come rimando alle sue note di One AI Memory: i titoli delle sezioni, ciascuno con la nota che lo contiene (`--from-notes` li prende dalle note, `--content-index` per una nota indice che contiene anche regole); si lancia dalla radice del clone del progetto dopo che le note cambiano |
| `test_stub.py` | le prove di `stub.py`: titoli presi dalle note e non dai blocchi di codice, rimando alla nota giusta, indice che contiene regole, titolo vecchio tenuto apposta |
| `hooks.py` | il dispatcher degli hook di Claude per tutti i repo clonati accanto all'hub |
| `test_hooks.py` | le prove di `hooks.py`, che girano anche nell'Action `rules-check`: il blocco dei comandi che stampano l'ambiente o un segreto, la lettura della bacheca col segno per sessione, il promemoria sulla lingua, il passo 0 giornaliero, il riallineamento del turno e i suoi tempi, i controlli al commit lasciati agli hook di git |
| `dfsync.py` | la fonte unica del codice comune dei documenti di feedback (Matrice): i file di `.memo/df/` si copiano nei cloni accanto all'hub che hanno un DF, trovati da sé (`push`), si confrontano (`check`, e `tree` per un clone solo), si riprendono da un repo (`pull`); il controllo prima del commit di quei repo (`staged`, da `githook.py`) ferma una copia cambiata senza la fonte, e `feedback-publish.sh` non pubblica una copia diversa |
| `test_dfsync.py` | le prove di `dfsync.py` su un hub e cloni finti: repo trovati da sé, cartella degli script, repo nuovo, secondo clone, copia, confronto, ripresa da un repo, fermo su due modifiche diverse, blocco al commit |
| `buildlock.sh` | fa girare sul Mac una build pesante alla volta, fra tutti gli agenti, i sottoagenti e le sessioni: `buildlock.sh <comando> [argomenti]` aspetta che si liberi il lucchetto (`~/Library/Caches/roccobot-buildlock`, col PID di chi compila; un lucchetto il cui processo non c'è più si riprende), poi esegue il comando e ne restituisce l'uscita |
| `githook.py` | i controlli degli hook di git e dell'Action `rules-check`, per tutti gli agenti; prima di un commit di solo testo avvisa dei flussi di prove che farebbe partire (`Freno`) |
| `test_githook.py` | le prove dell'avviso `Freno` (un filtro per esclusione si sveglia su `.scratch/`, uno per inclusione no) e dell'avviso sul brief cambiato senza il timbro `Last turn` rifatto |
| `shared.py` | i valori e i due aiuti di git che servono a più script, scritti una volta sola: quali file sono di regole, la bacheca, Rocco e il Worker, il ramo principale di un clone e il suo `fetch`, il limite di dimensione delle note di One AI Memory con le sue eccezioni |
| `catchup.py` | che cosa è arrivato dopo il timbro `Last turn` del brief, comprese le modifiche Markdown nel clone `ai-memory`, e il timbro stesso (`--stamp`) |
| `closecard.py` | chiude una card della bacheca in un comando solo: in cima a `Fatte`, spuntata, senza l'assegnazione all'utente e col commento dell'esito (`Contromisura-03`) |
| `test_closecard.py` | le prove delle scelte di `closecard.py`, senza chiamare Trello |
| `rules_password.py` | dove gli script trovano la parola delle regole del Worker: prima il file `~/.config/roccobot/rules-password` del Mac di Rocco, poi la variabile `RULES_PASSWORD`; la restituisce e non la stampa mai (`Parola-01`) |
| `test_rules_password.py` | le prove di `rules_password.py`, che girano anche nell'Action `rules-check` |
| `checkjs.py` | la sintassi dello script finale di un documento generato |
| `fixcomments.py` | gli accenti scritti con l'apostrofo, corretti solo dentro i commenti di un sorgente |
| `testpage.py` | la prova di una pagina HTML prima di pubblicarla: sintassi e disegno |
| `realfont.js` | serve i due siti ai test coi caratteri veri |
| `fonts-fetch.mjs` | scarica in casa i caratteri dei due siti gemelli |
| `fcp-probe.js` | la sonda del primo disegno, con gli script ritardati |
| `test-zoom-gesture.js` | il banco del gesto 'doppio tocco e trascina' del visualizzatore, sui due siti |
| `test-site-search.js` | il banco della ricerca del sito dal tocco lungo sul FAB, sui due siti |
| `skills-update.sh` | riscarica le skill di terzi di `.agents/skills/` e cancella quelle che gli autori hanno ritirato (`RIMOSSA`, salvo un pacchetto fallito); alle skill di `SOLO_A_MANO` rimette `disable-model-invocation: true`, che le tiene fuori dall'elenco letto all'avvio e le lascia chiamare con `/nome` (`--solo-a-mano` la riapplica senza riscaricare); una skill ferma ma ancora fornita si rivaluta ogni sei mesi (scelta dell'utente, 2026-10-26); i controlli sui caratteri non guardano quei file, e le skill di casa non sono qui: vivono in `tools` dal 2026-11-25, e `refcheck.py` le ricava da quella cartella (`skill_di_casa`) |
| `check-dependencies.py` | confronta il registro `docs/Dependencies.json` di un repo con le ultime versioni pubblicate; lo lancia ogni lunedì il workflow `dependencies.yml` |
| `test_check_dependencies.py` | le prove della soglia delle patch di `check-dependencies.py` (`Soglia-01`), che girano anche nell'Action `rules-check` |
| `dependency-card.py` | crea o aggiorna sulla bacheca la card `Dipendenze: <repo>` quando la issue delle dipendenze nasce, cambia o si chiude, con la parola d'ordine delle card (`Campanello`); lo lancia il workflow `dependencies.yml` |
| `test_dependency_card.py` | le prove delle scelte di `dependency-card.py`, senza chiamare Trello, che girano anche nell'Action `rules-check` |
| `resume.mjs` | rifà i due curriculum in PDF di `cv/`, una pagina A4 per lingua: i testi sono nello script, le lettere e il ritratto li legge da `index.html` della radice |
| `browser.py` | il Chromium degli strumenti che aprono una pagina, cercato da tutti nello stesso modo; lo caricano i controlli dei DF di AIV e di Aomidori e `og-image.py` di AIV, dall'hub clonato accanto o, su GitHub, da `.roccobot-hub` (dalla `Attrezzi`, 2026-11-07) |
| `android_project.py` | il repo di un'app Android che i tre controlli qui sotto guardano: `--repo DIR`, e le parti proprie dell'app in `android-checks.json` alla sua radice (cartella delle risorse, disegni intoccabili, chiavi uguali di proposito) |
| `icon-check.py` | le icone vettoriali di un'app Android: grammatica dei tracciati, vincoli di Android, e la resa con Chromium (linee guida Material, avvolgimento, cucitura) |
| `icon-round.py` | gli spigoli vivi delle icone di un'app Android, col raggio da usare; esclude i disegni intoccabili, i glifi di Material e i disegni dell'utente entrati senza toccarli |
| `i18n-check.py` | le traduzioni di un'app Android contro l'inglese: chiavi, segnaposto, plurali, caratteri vietati, apostrofi e chiavi mai tradotte; lo lancia il banco di AIV su GitHub |

Il perché di ognuno vive nell'intestazione del file. Un file nuovo di questa cartella entra nella
tabella nello stesso commit: lo controlla `test_refcheck.py` (`ScriptsReadmeTests`, dal 2026-11-13,
`Vaglio`, Macchine-24).

## 🧰 I banchi da ricostruire

Questi strumenti non sono committati: vivevano nello scratchpad di una sessione, e si ricostruiscono
solo quando il lavoro li richiede.

- **Banchi temporanei dei due siti**: cinque voci, palette, badge e senza nome, spaziature, bump,
  salto nel FAB e velo oro. Le specifiche complete sono nel
  [brief prima della pulizia](https://github.com/Roccobot/tools/blob/e62d8c9072706ce752b65237a363e2cc1c163b96/.memo/LATEST.md#strumenti-da-rifare);
  i conteggi che riporta sono misure storiche, da ricalcolare. Il banco del salto nel FAB non si
  rifà per ora (scelta B2 dell'utente, 2026-10-10).
- **Base dei banchi nel browser**: `realfont.js` e la variabile `PROVA_SITO`. Si forza il locale
  italiano, si distinguono le gemelle nascoste dalla faccia visibile, e si misura il giro vero oltre
  all'iniezione delle classi.
- **Ambiente di AIV**: SDK, JDK e cache si ricostruiscono secondo il clone e la piattaforma in uso; i
  percorsi `/root` e `/home/user` di un container vecchio non descrivono la sessione attuale. Dove
  Maven Central risponde `429`, il mirror di Google
  (`https://maven-central.storage-download.googleapis.com/maven2/`) si dichiara in uno script di
  inizializzazione di Gradle, per primo in `settingsEvaluated`, e Robolectric lo vuole anche nella
  proprietà di sistema `robolectric.dependency.repo.url`.
- **Playwright e certificati**: servono a `testpage.py`, `AIV/tools/feedback-check.py` e
  `AIV/tools/og-image.py`. Si usano una versione e un browser compatibili e il certificato della
  sessione; le istruzioni di un proxy vecchio non si riapplicano a uno diverso.
- **Banco JVM dei filtri del manifest di AIV**: si rifà se si toccano gli `intent-filter`, con le
  specifiche del brief storico collegato sopra. I pattern si leggono dal manifest e il confronto da
  AOSP, con gli escape XML sciolti e `Uri.getPath()` senza query.
- **Lighthouse dal container**: `npx lighthouse` con `CHROME_PATH` sul Chromium di Playwright,
  `--form-factor=mobile --throttling-method=devtools`, e l'audit `forced-reflow-insight` per il
  riflusso forzato. Il nome della funzione si ricava dalla riga e dalla colonna di `app.js`, quindi
  serve la stessa copia di `app.js` che la corsa ha caricato. Per un confronto prima e dopo si
  servono le due versioni in locale e si alternano le corse.
