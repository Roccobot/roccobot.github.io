#!/usr/bin/env bash
# Riscarica le skill di terzi che vivono in .agents/skills/ e le ricopia come file veri.
#
# Perché esiste: quelle skill sono file committati, quindi restano alla versione del giorno in
# cui sono entrate. Le aggiorna la Routine mensile 'Aggiornamento skill di terzi', che lancia
# questo script e apre una PR SENZA mergiarla: sono file di terzi che girano coi permessi
# dell'agente, e un aggiornamento si accetta guardando il diff (istruzione dell'utente,
# 2026-09-25: una volta al mese, e il commit entra solo col suo via libera).
#
# Perché non `skills update`: nel repo non c'è `skills-lock.json`, perché i file sono copiati
# veri e non come collegamenti simbolici. (`.agents/skills/` c'è dal 2026-09-27, ma è la cartella
# vera delle skill, con `.claude/skills` che la collega: non è lo stato che `skills` tiene.)
# Quindi ogni pacchetto si reinstalla da capo in una cartella di lavoro, UNO PER VOLTA: con più
# argomenti insieme il comando tiene solo l'ultimo (misurato il 2026-09-23).
#
# Ogni skill si sostituisce per intero, così un file tolto a monte esce anche da qui. Le skill di
# casa non sono in questa cartella, che dal 2026-11-25 tiene le sole skill di terzi (le nostre
# vivono in `tools`), e quelle che nessun pacchetto fornisce più, perché gli autori le hanno
# ritirate, si cancellano e si segnalano con `RIMOSSA` (scelta dell'utente, 2026-10-26: una skill
# ritirata dagli autori non si tiene nell'archivio, mentre una ancora fornita ma ferma si
# rivaluta ogni sei mesi). Per recuperarne una si guarda `docs/Removed.md`.
#
# I file di queste skill sono degli autori: i controlli sui caratteri (trattini lunghi, caporali,
# accenti) non li guardano (`refcheck.py`, `skill_di_casa`: sono di terzi tutte le skill che non
# sono in `tools`; scelta Skill-01 dell'utente, 2026-10-26, dopo che la corsa di ottobre si era
# fermata su 1.463 righe).
set -euo pipefail

RADICE="$(cd "$(dirname "$0")/../.." && pwd)"
DEST="$RADICE/.agents/skills"
# Copiate a mano da un repo che non è in PACCHETTI: lo script non le aggiorna e non le segnala come
# 'ritirate' e non le cancella (la corsa del 2026-10-26 segnalò così `security-audit`, di Cloudflare).
MANUALI=(security-audit)
# Skill che partono solo quando l'utente le chiama per nome (`/nome`): l'intestazione riceve
# `disable-model-invocation: true`, così la descrizione esce dall'elenco che ogni sessione legge
# all'avvio. Gli autori non la scrivono, quindi la rimette lo script a ogni aggiornamento. Una
# skill che deve restare automatica non entra qui (scelta dell'utente).
SOLO_A_MANO=(
  answer-first voiceprint humanizer stop-slop
  hallmark frontend-slides slides banner-design brand design design-system ui-styling
  tdd-red-green-refactor typed-service-contracts
  understand understand-chat understand-dashboard understand-diff understand-domain
  understand-explain understand-figma understand-knowledge understand-onboard archify-pr
  grilling
)
# Skill di un pacchetto che non si vogliono: si scaricano col pacchetto e si scartano prima della
# copia, quindi non entrano nel repo. `understand-publish` carica il grafo di un progetto su un
# servizio esterno a pagamento (understand-anything.com).
ESCLUSE=(understand-publish)
# 'VoltAgent/awesome-design-md' non c'è di proposito: non porta nessun SKILL.md, quindi non è
# una skill ma una raccolta di documenti.
PACCHETTI=(
  nextlevelbuilder/ui-ux-pro-max-skill
  Leonxlnx/taste-skill
  pbakaus/impeccable
  google-labs-code/design.md
  Nutlope/hallmark
  cathrynlavery/diagram-design
  tt-a1i/archify
  blader/humanizer
  charlie947/voiceprint
  charlie947/answer-first
  hardikpandya/stop-slop
  Egonex-AI/Understand-Anything
  ayghri/i-have-adhd
  zarazhangrui/frontend-slides
  # Di Google (GoogleChrome), voluto dall'utente il 2026-11-26: la sola `chrome-extensions`. La
  # `modern-web-guidance` dello stesso pacchetto è stata tolta il 2026-11-27 (sua scelta): ordinava
  # di lanciare `npx -y modern-web-guidance@latest`, cioè codice di npm non fissato a una versione.
  GoogleChrome/modern-web-guidance:chrome-extensions
  # 'repo:nome1,nome2' installa solo quelle skill: il pacchetto intero di Matt Pocock contiene anche
  # una 'handoff' con lo stesso nome della nostra, che vive in `tools` (scelta dell'utente,
  # 2026-10-30, Wayfinder-01).
  mattpocock/skills:wayfinder,grilling,domain-modeling,research,prototype,setup-matt-pocock-skills
)

# Dopo la copia: la riga che tiene fuori dall'elenco le skill di SOLO_A_MANO. Si può lanciare da
# sola, con `--solo-a-mano`, per riapplicarla senza riscaricare niente.
solo_a_mano() {
  for n in "${SOLO_A_MANO[@]}"; do
    f="$DEST/$n/SKILL.md"
    if [ ! -f "$f" ]; then echo "SOLO A MANO: manca   $n"; continue; fi
    python3 - "$f" <<'PY'
import re, sys
p = sys.argv[1]
t = open(p, encoding='utf-8').read()
m = re.match(r'---\n(.*?)\n---\n', t, re.S)
if not m:
    print(f'SOLO A MANO: intestazione non trovata   {p}')
    sys.exit(0)
head = m.group(1)
if re.search(r'^disable-model-invocation:\s*true\s*$', head, re.M):
    sys.exit(0)
head = re.sub(r'^disable-model-invocation:.*\n?', '', head, flags=re.M).rstrip('\n')
open(p, 'w', encoding='utf-8').write('---\n' + head + '\ndisable-model-invocation: true\n---\n' + t[m.end():])
PY
  done
}

if [ "${1:-}" = "--solo-a-mano" ]; then
  solo_a_mano
  exit 0
fi

LAVORO="$(mktemp -d)"
trap 'rm -rf "$LAVORO"' EXIT
cd "$LAVORO"

FALLITI=0
for p in "${PACCHETTI[@]}"; do
  repo="${p%%:*}"
  scelte=()
  if [[ "$p" == *:* ]]; then IFS=',' read -r -a nomi <<< "${p#*:}"; scelte=(-s "${nomi[@]}"); fi
  if npx -y skills add "$repo" ${scelte[@]+"${scelte[@]}"} -y >/dev/null 2>&1; then echo "ok        $p"; else echo "FALLITO   $p"; FALLITI=$((FALLITI + 1)); fi
done

FRESCHE="$LAVORO/.agents/skills"
if [ ! -d "$FRESCHE" ] || [ -z "$(ls -A "$FRESCHE")" ]; then
  echo "nessuna skill scaricata: il repo non è stato toccato" >&2
  exit 1
fi

for n in "${ESCLUSE[@]}"; do rm -rf "${FRESCHE:?}/$n"; done

for d in "$FRESCHE"/*/; do
  n="$(basename "$d")"
  rm -rf "${DEST:?}/$n"
  cp -rL "$d" "$DEST/$n"
done

for d in "$DEST"/*/; do
  n="$(basename "$d")"
  [[ " ${MANUALI[*]} " == *" $n "* ]] && continue
  [ -d "$FRESCHE/$n" ] && continue
  # Con un pacchetto fallito la skill potrebbe mancare solo perché non è stata scaricata: si
  # segnala e non si cancella.
  if [ "$FALLITI" -gt 0 ]; then echo "NON PIÙ FORNITA (forse: pacchetto fallito, non rimossa)   $n"; else rm -rf "${DEST:?}/$n"; echo "RIMOSSA   $n"; fi
done

solo_a_mano
