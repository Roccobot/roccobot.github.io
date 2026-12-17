#!/bin/bash
# Publish the product's feedback documents (DF) from the Mac, without GitHub Actions.
#
# It runs the checks of the `check` job of .github/workflows/feedback-cloud.yml on this machine,
# then deploys the Worker of every document with the Mac's Wrangler (its OAuth sign-in, no token in
# the repo) and checks the pages online. The Workers keep the secrets they have: a deploy does not
# touch them. What needs the GitHub and Supabase keys (the preflights, release-check.mjs with its
# temporary candidate, a secret to add or change) stays in the workflow, started by hand.
#
# What belongs to the product is read from its profiles, never written here: the product and its
# documents (with the Wrangler environment of every document after the first) from
# cloud/feedback/feedback-name.mjs, the pages to build and check from feedback_profiles.py, next to
# this script. The folder of the scripts is the one this script lives in (`tools/` in AIV).
#
# Use, from the root of the repo, after the push of the commit to publish:
#   scripts/feedback-publish.sh            checks, then publishes every DF of the product
#   scripts/feedback-publish.sh --check    checks only
#
# Needs: Node with npm, Python 3 with Playwright (FEEDBACK_PYTHON, by default
# ~/.venvs/df-playwright/bin/python) and Chromium in the Playwright cache, Wrangler signed in
# (`cloud/feedback/node_modules/.bin/wrangler login`), the hub cloned next to this repo.
#
# Author: Rocco Casadei, a.k.a. Roccobot
set -euo pipefail
SCRIPTS=$(basename "$(cd "$(dirname "$0")" && pwd)")
cd "$(dirname "$0")/.."

only_check=false
case "${1:-}" in
  '') ;;
  --check) only_check=true ;;
  *) echo "Uso: $SCRIPTS/feedback-publish.sh [--check]" >&2; exit 2 ;;
esac

PY="${FEEDBACK_PYTHON:-$HOME/.venvs/df-playwright/bin/python}"
WRANGLER=cloud/feedback/node_modules/.bin/wrangler
export WRANGLER_SEND_METRICS=false
fail() { echo "❌ $*" >&2; exit 1; }
step() { echo; echo "▶ $*"; }

[ -x "$PY" ] || fail "Python con Playwright non trovato in $PY: python3 -m venv ~/.venvs/df-playwright && ~/.venvs/df-playwright/bin/pip install playwright"
[ -d ../roccobot.github.io/.memo/scripts ] || fail "L'hub (roccobot.github.io) deve essere clonato accanto a questo repo."

# The product's profile. Line 1: the product; line 2: the bucket of the first document, which the
# local Worker serves; then one line per document: name, Wrangler environment, project.
profile=$(node --input-type=module -e "
const m = await import('./cloud/feedback/feedback-name.mjs');
console.log(m.PRODUCT);
console.log(m.feedbackOf().bucket);
for (const [name, doc] of Object.entries(m.FEEDBACKS)) console.log([name, doc.env || '-', doc.project].join('\t'));
") || fail "Non riesco a leggere cloud/feedback/feedback-name.mjs."
PRODUCT=$(sed -n 1p <<< "$profile")
BUCKET=$(sed -n 2p <<< "$profile")
DOCUMENTS=$(sed -n '3,$p' <<< "$profile")
[[ "$PRODUCT" =~ ^[A-Za-z]+$ && "$BUCKET" =~ ^[a-z0-9-]+$ && -n "$DOCUMENTS" ]] || fail "Il profilo di cloud/feedback/feedback-name.mjs non è valido."
PAGES=$(python3 -c "
import sys
sys.path.insert(0, '$SCRIPTS')
from feedback_profiles import PROFILES
for name, profile in PROFILES.items():
    print(name, profile['output'])
") || fail "Non riesco a leggere $SCRIPTS/feedback_profiles.py."

# What goes online is the commit on GitHub: a clean tree, aligned with origin/main.
step "Allineamento con GitHub"
git fetch -q origin main
[ -z "$(git status --porcelain -- cloud/feedback publish docs "$SCRIPTS")" ] || fail "Ci sono modifiche non committate nelle fonti del DF."
read -r behind ahead < <(git rev-list --left-right --count origin/main...HEAD)
[ "$behind" = 0 ] || fail "Il clone è indietro di $behind commit: allinealo prima."
$only_check || [ "$ahead" = 0 ] || fail "Ci sono $ahead commit non pushati: pubblica il commit su GitHub prima del DF."
echo "Commit $(git rev-parse --short HEAD), allineato."

# The code every DF shares has one source, .memo/df/ of the hub (Matrice): a copy that drifted
# from it is not published.
step "Codice comune dei DF uguale alla fonte unica dell'hub"
python3 ../roccobot.github.io/.memo/scripts/dfsync.py tree "$PWD" || fail "Il codice comune dei DF è diverso dalla fonte dell'hub (riallinea anche l'hub con GitHub)."

step "Strumenti bloccati dal lockfile"
npm ci --silent --prefix cloud/feedback

step "Accesso e archivio privato"
node cloud/feedback/worker-test.mjs
node cloud/feedback/supabase-sql-test.mjs
node cloud/feedback/supabase-test.mjs
node cloud/feedback/feedback-transfer-test.mjs
node cloud/feedback/submitted-api-test.mjs
node "$SCRIPTS/feedback-read-test.mjs"

step "Due dispositivi sul Worker locale con Supabase e PostgreSQL"
for port in 8787 8790; do
  ! lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null || fail "La porta $port è già occupata: chiudi il programma che la usa."
done
logs=$(mktemp -d)
node cloud/feedback/supabase-test-server.mjs 8790 > "$logs/postgres.log" 2>&1 &
postgres_pid=$!
"$WRANGLER" dev --config cloud/feedback/wrangler.toml --local --port 8787 --var OWNER_ID:0 --var SUPABASE_URL:http://127.0.0.1:8790 --var SUPABASE_SECRET_KEY:development-supabase-test-key --var GITHUB_CLIENT_ID:local-test-id --var GITHUB_CLIENT_SECRET:local-test-secret --var SESSION_SECRET:development-test-secret > "$logs/worker.log" 2>&1 &
worker_pid=$!
trap 'kill "$worker_pid" "$postgres_pid" 2>/dev/null || true; rm -rf "$logs"' EXIT
ready=false
for _ in $(seq 1 60); do
  if curl --fail --silent "http://127.0.0.1:8790/storage/v1/bucket/$BUCKET" -H 'apikey: development-supabase-test-key' > /dev/null &&
     curl --fail --silent http://127.0.0.1:8787/feedback-cloud-config.js > /dev/null; then ready=true; break; fi
  sleep 1
done
$ready || { tail -20 "$logs/worker.log" >&2; fail "Il Worker locale non è partito."; }
"$PY" "$SCRIPTS/feedback-cloud-check.py"
FEEDBACK_RELEASE_SESSION=development-test-secret "$PY" "$SCRIPTS/feedback-release-check.py" http://127.0.0.1:8787/feedback
kill "$worker_pid" "$postgres_pid" 2>/dev/null || true

step "Pagine generate dalle fonti e controllate"
while read -r name page <&3; do
  python3 "$SCRIPTS/feedback-build.py" --profile "$name" --check
  "$PY" "$SCRIPTS/feedback-check.py" "$page"
done 3<<< "$PAGES"

if $only_check; then
  echo; echo "✅ Controlli superati. Niente pubblicato (--check)."
  exit 0
fi

"$WRANGLER" whoami 2>/dev/null | grep -q "logged in" || fail "Wrangler non ha l'accesso: lancia $WRANGLER login."

published=()
while IFS=$'\t' read -r name env project <&3; do
  step "Pubblicazione del DF di $project"
  if [ "$env" = - ]; then
    "$WRANGLER" deploy --config cloud/feedback/wrangler.toml
  else
    "$WRANGLER" deploy --config cloud/feedback/wrangler.toml --env "$env"
  fi
  published+=("$project: $(FEEDBACK_NAME="$name" node cloud/feedback/publish-check.mjs)")
done 3<<< "$DOCUMENTS"

echo
echo "✅ Pubblicato dal commit $(git rev-parse --short HEAD):"
for line in "${published[@]}"; do echo "   $line"; done
