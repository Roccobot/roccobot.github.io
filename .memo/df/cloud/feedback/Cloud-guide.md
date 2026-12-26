# Il servizio cloud dei documenti di feedback

> **Cos'è questo file.** Com'è fatto e come si usa il servizio che pubblica e salva un documento di
> feedback (DF): la parte uguale in tutti i prodotti. La sua fonte è `.memo/df/cloud/feedback/`
> dell'hub `roccobot.github.io`, e `dfsync.py` lo copia in ogni repo. Nomi, indirizzi e preparazione
> del prodotto sono nel [README.md](README.md) accanto.

I comandi partono dalla radice del repo del prodotto. `scripts/` è la cartella degli script del DF,
quella che contiene `feedback_profiles.py`: in AIV si scrive `tools/`.

## Com'è fatto

- **Supabase Free** conserva database PostgreSQL e allegati, in un bucket privato; **Cloudflare
  Workers Free** serve pagina, API e accesso GitHub sulla stessa origine. R2 non va attivato.
  Il codice vive su GitHub, che non conserva le risposte private. Questo servizio è separato dal
  Worker delle regole, `rules-proxy`, e non lo modifica.
- **Perché due servizi**: Supabase richiede un dominio personalizzato a pagamento per servire HTML
  dalle funzioni ([limiti delle funzioni](https://supabase.com/docs/guides/functions/limits),
  [domini personalizzati](https://supabase.com/docs/guides/platform/custom-domains)). Il Worker
  gratuito tiene pagina e API insieme, con cookie riservati al server e senza problemi di cookie
  tra siti su Safari.
- **I DF di tutti i prodotti usano lo stesso progetto Supabase**, con tabelle, funzioni e bucket che
  cominciano col nome di ogni documento: i dati restano separati per nome, e lo script SQL di un
  prodotto non tocca quelli degli altri. I limiti del piano gratuito sono invece comuni.
- **I nomi vivono in un posto solo**, [feedback-name.mjs](feedback-name.mjs): dal nome del documento
  (per esempio `aiv`) derivano il Worker e il bucket (`aiv-feedback`), le tabelle e le funzioni
  (`aiv_feedback_*`), il progetto che una bozza deve dichiarare e la pagina servita a `/feedback`.
  La variabile `FEEDBACK_NAME` di `wrangler.toml` sceglie il documento. `worker-test.mjs` controlla
  che i nomi siano quelli di `wrangler.toml` e degli script SQL, dove restano scritti per esteso.
- **L'accesso GitHub ammette soltanto l'ID pubblico `10722164`** (Roccobot). Non chiede accesso ai
  repository: serve solo a riconoscere il proprietario. Il cookie di sessione è Secure, HttpOnly,
  SameSite=Lax; scade dopo sette giorni senza visite, e le visite lo rinnovano fino a sessanta
  giorni dall'accesso. Token e secret rimangono sul server: nessuna credenziale di GitHub o
  Cloudflare entra nei file pubblicati o nella memoria persistente del browser. Le scritture
  richiedono l'origine corretta e una versione ETag.
- **Il cloud è l'unica memoria della bozza.** Il browser ne tiene una copia di sicurezza, che serve
  solo a recuperare un salvataggio perso. L'esportazione è un file ZIP con `feedback.json` (le
  risposte) e gli allegati interi accanto, e si può importare di nuovo. Feedback personali e
  allegati non entrano mai nei commit di un repository, pubblico o privato.

## Pubblicazione

**Si pubblica dal Mac del titolare**, dopo il push del commit, con `scripts/feedback-publish.sh`:
verifica SQL, accesso e archivio, due sessioni del browser su un Worker locale, le pagine generate
dalle fonti e il codice comune uguale a quello dell'hub; poi distribuisce il Worker con l'accesso di
Wrangler del Mac, controlla la pagina online e mostra lo spazio occupato in Supabase. I secret del
Worker restano quelli che ha. Con `--check` si ferma dopo i controlli, senza pubblicare. Con
`--branch <ramo>` il commit è quello di un ramo su GitHub, e non di `main`: serve per una modifica al
codice comune su una pagina già online, quando `main` contiene già il lavoro della versione dopo. Se
un controllo non passa, online resta la versione precedente.

**Il workflow `Feedback cloud` pubblica solo se avviato a mano**, per ciò che richiede le chiavi di
GitHub e Supabase: la prima pubblicazione, un secret da aggiungere o cambiare, le verifiche sul
progetto Supabase reale. Nei repo pubblici ne partono anche le prove sulle pull request, senza
pubblicare. Prima di distribuire verifica le credenziali dell'app GitHub e salvataggio, conflitti e
allegati sul progetto reale, e pubblica la versione candidata su un Worker Cloudflare temporaneo:
Chromium apre la pagina, salva una risposta di prova e la rilegge in una seconda sessione.
La prova usa il proprietario 0, una chiave di sessione separata e credenziali GitHub finte, quindi
nessuno può accedere al Worker di prova. Il Worker di prova è rimosso anche se il controllo non
riesce; se la rimozione non è confermata, la corsa si ferma, e la corsa successiva rimuove per prima
cosa ogni Worker di prova rimasto, o si ferma prima di pubblicarne un altro.

## Comportamento

- Salvataggio automatico dopo la scrittura, dischetto e Cmd/Ctrl+S. Il testo e i riferimenti
  viaggiano separati dagli allegati; gli originali sono caricati una volta, identificati da
  SHA-256 e verificati al recupero. Tre trasferimenti paralleli al massimo.
- Aggiornamento all'ingresso nella scheda e ogni 15 secondi quando non ci sono modifiche
  locali. Se due dispositivi modificano la stessa versione, il secondo salvataggio riceve
  un conflitto: il server conserva la nuova bozza e il campo conserva il testo locale. Dopo il
  ricaricamento la pagina offre quel testo in un file ZIP; nessuna sovrascrittura silenziosa.
- Connessione necessaria per salvare. Un errore o una sessione scaduta non si indicano come
  salvataggio riuscito, e la modifica parte da sé al ritorno della rete o della sessione, anche
  quando l'accesso si fa in un'altra scheda. Per conservarla prima di chiudere, esporta le risposte.
- Una richiesta senza risposta fallisce dopo 30 secondi, e dopo 120 un allegato, come una
  connessione persa: lo stato non resta su `Salvataggio in corso...`. Se un salvataggio arriva al
  cloud e la sua risposta si perde, la pagina ritrova il proprio salvataggio nel cloud e riparte
  dalla sua revisione, anche dopo un ricaricamento; il salvataggio dopo non riceve un conflitto.
- Una copia nel browser mai arrivata al cloud si offre alla riapertura: da ripristinare se il cloud
  contiene ancora le risposte da cui è partita, in un file ZIP se nel frattempo ne sono state salvate
  altre o se è di un altro giro. Una copia di un'altra scheda, o di un'esportazione non riuscita, si
  mette da parte prima di scrivere la nuova. `Invia` tocca il cloud una volta sola, anche con due
  tocchi.
- **Scrive solo la pagina del giro in vigore**, quello del DF che il Worker serve. Una pagina di un
  giro precedente rimasta aperta, e quella di un giro pubblicato per errore e poi ritirato, si
  bloccano con l'invito a ricaricare, e il Worker rifiuta il loro salvataggio (409, col giro in
  vigore). `Esporta` e `Copia il riepilogo` restano attivi.
- **Un giro si ritira** ripubblicando il DF giusto: la pagina offre in un file ZIP le risposte del
  giro ritirato e riparte dalle sue. Un giro inviato e poi ritirato non si legge più dopo che si è
  inviato di nuovo quello precedente.
- Un giro lasciato con risposte non inviate, che il DF nuovo non prosegue, si offre in un file ZIP
  prima di ripartire: all'apertura, o alla prima modifica se la pagina era già aperta. La domanda si
  fa una volta per giro in ogni browser, e di nuovo solo se quelle risposte cambiano.
- Per revocare ogni sessione aperta (un dispositivo perso, un cookie rubato) si cancella il secret
  `SESSION_SECRET` del Worker e si rilancia il workflow `Feedback cloud`, che ne crea uno nuovo;
  ogni dispositivo dovrà accedere di nuovo con GitHub. `Esci` toglie solo il cookie di quel browser,
  e la sessione firmata resterebbe valida fino alla sua scadenza.
- Il salvataggio cloud conserva la bozza, senza consegnare automaticamente il giro all'agente.
  `Invia` rende leggibile il giro, senza avviare letture o lavori. Il proprietario può modificare e
  inviare di nuovo fino alla presa in carico; lo ZIP esportato a mano rimane una copia facoltativa.
  La procedura è nel
  [manuale dei DF](https://one-ai-memory.roccobot-b90.workers.dev/memory/regole-condivise/manuale-df-pubblicare.md).
- Limiti: 8 MB per file, 20 MB di allegati nella bozza, 30 file per riquadro. `Azzera tutto`, con
  la sua conferma, riguarda la bozza su tutti i dispositivi.

## Spazio e conservazione

- Ogni salvataggio mantiene nel database una revisione del testo e dei riferimenti agli allegati,
  e gli originali scollegati restano privati nel bucket. Il database cancella da sé, ogni settimana,
  le revisioni automatiche più vecchie di 30 giorni, tranne l'ultima di ogni giro; i giri inviati e
  gli originali restano, quindi lo spazio occupato supera quello della bozza. Le revisioni si
  recuperano dal database, non dall'editor.
- **Lo spazio si misura a ogni lettura vera di un giro e a fine pubblicazione** (`usage-report.mjs`):
  il database intero, che ha un limite di 500 MB, e gli allegati di tutti i bucket dei DF, che
  insieme hanno 1 GB. Oltre il primo limite il progetto passa in sola lettura e nessun DF salva più,
  quindi sopra la metà di uno dei due compare un avviso da riferire al titolare: è lui a decidere una
  potatura.
  - Nella lettura diretta e dopo `feedback-publish.sh` la fa il Worker, con la chiave che ha già e
    dietro la credenziale del lettore, e il comando la stampa. Una misura che non riesce si dice e
    non tocca il giro, che è già scritto. Da sola: `node scripts/feedback-read.mjs --usage`.
  - Nei due flussi di Actions la fa `supabase-usage.mjs`, nel riepilogo della corsa.
  - La misura del database richiede la funzione `<documento>_feedback_usage`, che arriva rilanciando
    lo script SQL; senza, compare l'invito a rilanciarlo e si misurano i soli allegati.
- La pausa di Supabase non equivale a cancellazione. La
  [guida al recupero](https://github.com/supabase/supabase/blob/master/apps/docs/content/troubleshooting/restore-project-after-90-days-pause.mdx)
  indica che oltre un anno di pausa serve scaricare database e oggetti Storage e migrarli in
  un nuovo progetto. Una cancellazione elimina anche i backup. Le revisioni nello stesso progetto
  aiutano a recuperare modifiche precedenti, ma non sono un backup indipendente, e la conservazione
  non è garantita senza limiti.

## Verifica locale riproducibile

Con Node 24 e Python con Playwright e Chromium:

```sh
npm ci --prefix cloud/feedback
npm --prefix cloud/feedback test
node cloud/feedback/supabase-test-server.mjs 8790
```

`npm test` lancia [test.mjs](test.mjs), che trova ed esegue tutte le prove del servizio e del
lettore; lo richiamano anche `feedback-publish.sh` e il workflow `Feedback cloud`, quindi una prova
nuova (`*-test.mjs`) entra in tutti e tre da sé. In un secondo terminale:

```sh
cloud/feedback/node_modules/.bin/wrangler dev --config cloud/feedback/wrangler.toml --local --port 8787 --var OWNER_ID:0 --var SUPABASE_URL:http://127.0.0.1:8790 --var SUPABASE_SECRET_KEY:development-supabase-test-key --var GITHUB_CLIENT_ID:local-test-id --var GITHUB_CLIENT_SECRET:local-test-secret --var SESSION_SECRET:development-test-secret
```

In un terzo terminale:

```sh
python3 scripts/feedback-cloud-check.py
FEEDBACK_RELEASE_SESSION=development-test-secret python3 scripts/feedback-release-check.py http://127.0.0.1:8787/feedback
python3 scripts/feedback-check.py publish/feedback.html
```

Il controllo cloud accetta solo localhost, firma una sessione di prova con la chiave fittizia della
riga sopra e usa il servizio HTTP locale con PostgreSQL reale e un archivio di file fittizio. Non
avvia OAuth di produzione e non tocca risposte del proprietario. La chiave di prova non si configura
mai su un servizio pubblico.

## Lettura diretta del giro inviato

Solo su richiesta esplicita del titolare, esegui `node scripts/feedback-read.mjs`.
Usa `--version` per scegliere il giro e `--output` per un file privato fuori dal repo; un prodotto
col documento di Android lo legge con `--android`. `--verify-only` controlla autenticazione e
documento senza leggere dati personali. Il Worker legge solo la cronologia degli invii. Ogni
allegato richiede la stessa revisione e viene verificato con SHA-256: se la revisione cambia, ripeti
la lettura. La bozza corrente e la sessione del browser restano separate.

**Il giro esce solo con l'intestazione `X-DF-Read: round`**, che manda il lettore. Nelle sessioni
cloud il proxy aggiunge la credenziale a ogni richiesta verso il Worker, e senza quella intestazione
un controllo qualunque aprirebbe i commenti del titolare: il Worker risponde invece HTTP 428, col
nome del documento e il motivo, senza interrogare l'archivio. Se è `feedback-read.mjs` a dire
`Lettura diretta non riuscita (HTTP 428)`, il clone è di prima dell'intestazione: allinealo a GitHub
e ripeti. Un lettore aggiornato legge anche da un Worker che non la conosce ancora.

Sul Mac del titolare, con Wrangler autenticato, `node cloud/feedback/configure-reader.mjs <documento>`
(il nome in `feedback-name.mjs`; senza, il primo) registra nel Portachiavi una credenziale casuale
per il documento e invia al Worker solo la sua impronta (secret `DF_READER_SHA256`). Ripetere riusa
la stessa voce. Per revocare l'accesso, elimina il secret dal Worker. Per rinnovarlo, elimina anche
la voce del Portachiavi `it.roccobot.df.reader` relativa a quel Worker e riconfigura.

In un ambiente autorizzato senza Portachiavi, il lettore accetta `DF_READER_TOKEN` dall'ambiente.
Nelle sessioni cloud di Claude Code la credenziale è invece un segreto di rete dell'ambiente per
l'host del Worker (`<worker>.roccobot-b90.workers.dev`, intestazione `Authorization`, tipo Bearer):
il proxy della sessione la scrive nella richiesta, e il lettore, senza `DF_READER_TOKEN`, manda un
segnaposto che il proxy sostituisce. Il valore è quello della voce `it.roccobot.df.reader` del
Portachiavi per quel Worker, e lo salva il titolare nel modulo dei segreti dell'ambiente. Le
credenziali non si salvano mai nel repo o nei log.

Il recupero con GitHub Actions richiede la scelta esplicita `--actions` oppure la procedura manuale
`--prepare` e `--open`; per un documento oltre il primo se ne scrive il nome nel campo `document`
del workflow. Un errore non avvia mai un workflow.
