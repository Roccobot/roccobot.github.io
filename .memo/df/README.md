# La fonte unica del codice comune dei DF

> **Cos'è questa cartella.** Il codice che i documenti di feedback (DF) di tutti i prodotti hanno
> in comune, scritto una volta sola. Ogni repo ne tiene una copia, perché pubblica il suo
> Worker e fa i suoi controlli; `.memo/scripts/dfsync.py` tiene le copie uguali a questa fonte.

- **Ogni file di questa cartella è comune**, tranne questo `README.md`: aggiungere un file qui lo
  rende comune a tutti i DF. I percorsi sono quelli del repo di un prodotto, con `scripts/` come
  cartella degli script: in un repo è quella che contiene `feedback_profiles.py` (in AIV `tools/`),
  e lo script lo traduce.
- **Anche i due flussi di GitHub Actions dei DF sono comuni** (`.github/workflows/`):
  `feedback-cloud.yml` (prove, pagine e pubblicazione a mano) e `feedback-read.yml` (lettura di un
  giro e misura dello spazio in Supabase). Ricavano dal repo quello che è del prodotto: i documenti
  da `feedback-name.mjs` (una pubblicazione per documento, coi segreti `FEEDBACK_*` del primo e
  `FEEDBACK_<AMBIENTE>_*` degli altri), le pagine da `feedback_profiles.py`, la cartella degli
  script da dove vive quel file. Nei repo pubblici le prove partono anche sulle PR, in quelli
  privati no, perché lì costano minuti.
- **I repo non sono elencati: si trovano.** Ogni clone accanto all'hub con
  `cloud/feedback/feedback-name.mjs` ha un DF, e `check` e `push` lo vedono da sé. Un secondo clone
  dello stesso repo di GitHub (una cartella che non si chiama come il repo, come `Difform-release`)
  resta fuori da `check` e `push`; lo controllano `dfsync.py tree <cartella>`, che
  `feedback-publish.sh` lancia sul clone da cui pubblica, e il controllo prima del commit.
- **Sono comuni anche due hook di git** (`.githooks/pre-commit`, che controlla le pagine generate, e
  `commit-msg`): il loro messaggio, quando l'hub manca, vale nei repo pubblici e in quelli privati.
  `pre-push` resta di ogni repo, perché quello di Aomidori lancia prove sue.
- **E due guide**: `docs/Feedback-maintenance.md`, l'indice del manuale, e
  `cloud/feedback/Cloud-guide.md`, il servizio cloud. Nel `README.md` di `cloud/feedback/` di ogni
  repo restano nomi, indirizzi e preparazione del prodotto.
- **Le prove del servizio le elenca solo `cloud/feedback/test.mjs`**, che le trova per nome
  (`*-test.mjs`): lo richiamano `npm test`, `feedback-publish.sh` e `feedback-cloud.yml`.
- **Una modifica si fa qui e si sparge**: `python3 .memo/scripts/dfsync.py push` dalla radice
  dell'hub copia nei cloni accanto; poi si committa l'hub e ogni repo. Se la modifica è nata in
  un repo, `dfsync.py pull <repo>` la porta qui, e si ferma se lo stesso file è cambiato in un altro
  repo in un altro modo.
- **`dfsync.py check`** dice quali copie sono diverse dalla fonte. Il controllo prima del commit di
  ogni repo (`githook.py`) ferma un commit che cambia una copia senza la fonte.
- **Quello che è di un prodotto non entra qui**: profili (`feedback_profiles.py`), fonti e pagine
  generate, e i file che fanno da profilo del servizio in `cloud/feedback/`: `feedback-name.mjs` (il
  prodotto, i suoi documenti col loro ambiente di Wrangler dopo il primo, e ogni nome che ne
  deriva), `versions.mjs` (lo
  schema dei giri, con gli esempi per le prove), lo SQL da lanciare in Supabase, `wrangler.toml`,
  `package.json` e il suo lockfile. Il codice comune legge nomi e schema da lì: un nome scritto a
  mano in un file di questa cartella è un errore. Anche `scripts/feedback-publish.sh` è comune:
  legge prodotto e documenti da `feedback-name.mjs` e le pagine da `feedback_profiles.py`.
- **Nella pagina il nome del prodotto** è `PRODUCT_KEY` di `publish/feedback-data.js`, la prima
  parola del progetto dei dati in minuscolo; nel servizio è `PRODUCT_KEY` di `feedback-name.mjs`,
  cioè `PRODUCT` in minuscolo. I due valori coincidono (`worker-test.mjs` controlla che il progetto
  cominci col prodotto) e non cambiano mai: ne dipendono le bozze nei browser, i cookie di accesso e
  la cifratura dei trasferimenti. Il manuale dei DF, in One AI Memory
  (`regole-condivise/manuale-df.md`), dice che cosa è comune e che cosa no.
