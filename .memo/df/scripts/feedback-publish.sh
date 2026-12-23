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
#   --full, with either                    runs every check, even the ones already passed
#   --branch NAME, with either             the commit is the one of that branch on GitHub, not main's
#
# --branch is for a page already online that takes a change of the shared code while main holds the
# work of the next version, whose page is not ready: the branch is the commit of the page online
# plus that change. The next publication from main takes its place.
#
# The pages' checks in Playwright run in the background, one process a page, while the cloud's run
# in the foreground; their output is printed when each ends. A check that already passed on the
# same files is not run again: the cloud's (access, private archive, two devices) and each page's. What each one
# reads is listed below (`cloud_files`, `page_files`), and its key is the hash of those files as
# committed (`git ls-files -s`, the tree being clean) with the versions of Node and Playwright; the
# key of a check that passed is kept in this clone's git folder (`feedback-checks/`), never
# committed. Any change to one of those files, the check's own code included, runs it again. The
# Workers are always deployed and checked online: that costs seconds, and keeps what is online
# equal to the commit whatever else deployed in between.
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
full=false
branch=main
while [ $# -gt 0 ]; do
  case "$1" in
    --check) only_check=true ;;
    --full) full=true ;;
    --branch) shift; branch="${1:-}" ;;
    *) branch="" ;;
  esac
  [ -n "$branch" ] || { echo "Uso: $SCRIPTS/feedback-publish.sh [--check] [--full] [--branch RAMO]" >&2; exit 2; }
  shift
done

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
# One line per page: its profile, its page, then the sources it is built from (its text, the
# registry of approved texts, the app's strings and version), which its key includes.
PAGES=$(python3 -c "
import sys
sys.path.insert(0, '$SCRIPTS')
from feedback_profiles import PROFILES
for name, profile in PROFILES.items():
    sources = [profile['source'], profile['approved'], profile['strings'][1], profile['version'][1]]
    print(name, profile['output'], *sources)
") || fail "Non riesco a leggere $SCRIPTS/feedback_profiles.py."
OUTPUTS=$(awk '{print $2}' <<< "$PAGES")

# The checks already passed (see the head of this file).
STAMPS="$(git rev-parse --git-dir)/feedback-checks"
mkdir -p "$STAMPS"
# The tools, and the hub's browser.py, which the checks load from outside this repo.
TOOLS="node $(node --version); playwright $("$PY" -c 'import importlib.metadata as m; print(m.version("playwright"))'); browser.py $(shasum -a 256 < ../roccobot.github.io/.memo/scripts/browser.py | cut -c1-16)"
key() { { git ls-files -s -- "$@"; echo "$TOOLS"; } | shasum -a 256 | cut -c1-16; }
passed() { ! $full && [ "$(cat "$STAMPS/$1" 2>/dev/null)" = "$2" ]; }
remember() { echo "$2" > "$STAMPS/$1"; }
# The DF's own scripts, the checks among them; not the product's other scripts.
DF_SCRIPTS="$SCRIPTS/feedback* $SCRIPTS/hub.py"
# The cloud's checks read the Worker, the shared page scripts and the pages it serves.
cloud_files() { echo cloud/feedback publish $DF_SCRIPTS; }
# A page's check reads the page and the files it loads, its sources and the check's code; not the
# other documents' pages.
page_files() {
  local page=$1; shift
  echo publish $DF_SCRIPTS "$@"
  local other
  for other in $OUTPUTS; do [ "$other" = "$page" ] || echo ":(exclude)$other"; done
}

# What this script starts in the background is stopped when it ends, however it ends.
WORK=$(mktemp -d)
background=()
cleanup() { [ ${#background[@]} = 0 ] || kill "${background[@]}" 2>/dev/null || true; rm -rf "$WORK"; }
trap cleanup EXIT

# What goes online is the commit on GitHub: a clean tree, aligned with main, or with [branch].
step "Allineamento con GitHub"
git fetch -q origin "$branch" || fail "Il ramo $branch non è su GitHub."
published_head=$(git rev-parse FETCH_HEAD)
[ -z "$(git status --porcelain -- cloud/feedback publish docs "$SCRIPTS")" ] || fail "Ci sono modifiche non committate nelle fonti del DF."
read -r behind ahead < <(git rev-list --left-right --count "$published_head...HEAD")
[ "$behind" = 0 ] || fail "Il clone è indietro di $behind commit: allinealo prima."
$only_check || [ "$ahead" = 0 ] || fail "Ci sono $ahead commit non pushati: pubblica il commit su GitHub prima del DF."
echo "Commit $(git rev-parse --short HEAD), allineato a $branch."

# The code every DF shares has one source, .memo/df/ of the hub (Matrice): a copy that drifted
# from it is not published.
step "Codice comune dei DF uguale alla fonte unica dell'hub"
python3 ../roccobot.github.io/.memo/scripts/dfsync.py tree "$PWD" || fail "Il codice comune dei DF è diverso dalla fonte dell'hub (riallinea anche l'hub con GitHub)."

step "Strumenti bloccati dal lockfile"
npm ci --silent --prefix cloud/feedback

step "Pagine generate dalle fonti"
checks=()
while read -r name page sources <&3; do
  python3 "$SCRIPTS/feedback-build.py" --profile "$name" --check
  # shellcheck disable=SC2086
  page_key=$(key $(page_files "$page" $sources))
  if passed "page-$name" "$page_key"; then
    echo "$page: controlli già superati su questi file, saltati (--full per rifarli)."
  else
    "$PY" "$SCRIPTS/feedback-check.py" "$page" > "$WORK/page-$name.log" 2>&1 &
    background+=($!)
    checks+=("$! $name $page $page_key")
    echo "$page: controlli in Playwright avviati in parallelo."
  fi
done 3<<< "$PAGES"

cloud_key=$(key $(cloud_files))
if passed cloud "$cloud_key"; then
  step "Prove del cloud già superate su questi file: saltate (--full per rifarle)"
else
step "Accesso e archivio privato"
node cloud/feedback/test.mjs

step "Due dispositivi sul Worker locale con Supabase e PostgreSQL"
for port in 8787 8790; do
  ! lsof -nP -iTCP:$port -sTCP:LISTEN >/dev/null || fail "La porta $port è già occupata: chiudi il programma che la usa."
done
logs="$WORK/cloud"
mkdir -p "$logs"
node cloud/feedback/supabase-test-server.mjs 8790 > "$logs/postgres.log" 2>&1 &
postgres_pid=$!
background+=($postgres_pid)
"$WRANGLER" dev --config cloud/feedback/wrangler.toml --local --port 8787 --var OWNER_ID:0 --var SUPABASE_URL:http://127.0.0.1:8790 --var SUPABASE_SECRET_KEY:development-supabase-test-key --var GITHUB_CLIENT_ID:local-test-id --var GITHUB_CLIENT_SECRET:local-test-secret --var SESSION_SECRET:development-test-secret > "$logs/worker.log" 2>&1 &
worker_pid=$!
background+=($worker_pid)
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
remember cloud "$cloud_key"
fi

failed=()
for check in ${checks[@]+"${checks[@]}"}; do
  read -r pid name page page_key <<< "$check"
  step "Controlli di $page in Playwright"
  if wait "$pid"; then
    cat "$WORK/page-$name.log"
    remember "page-$name" "$page_key"
  else
    cat "$WORK/page-$name.log" >&2
    failed+=("$page")
  fi
done
[ ${#failed[@]} = 0 ] || fail "Controlli non superati: ${failed[*]}."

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

# The space every DF takes in Supabase, asked to the Worker just published with the Keychain's
# credential of the reader. The page is already online: a measure that fails is only said.
step "Spazio in Supabase"
node "$SCRIPTS/feedback-read.mjs" --usage || true
