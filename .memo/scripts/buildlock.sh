#!/bin/sh
# buildlock.sh: runs one heavy build at a time on this Mac, across every agent and session.
# Usage: buildlock.sh <command> [arguments...]
#   e.g. buildlock.sh xcodebuild -jobs 4 -project App.xcodeproj -scheme App build
# The lock is a directory (mkdir is atomic) holding the PID of the build that owns it; a lock
# whose process is gone is taken over. The command's exit code is passed through.
L="$HOME/Library/Caches/roccobot-buildlock"
mkdir -p "$(dirname "$L")"
said=
while ! mkdir "$L" 2>/dev/null; do
  P=$(cat "$L/pid" 2>/dev/null)
  if [ -n "$P" ] && ! kill -0 "$P" 2>/dev/null; then
    rm -rf "$L"
    continue
  fi
  [ -z "$said" ] && echo "buildlock: un'altra build è in corso (PID ${P:-?}), aspetto il mio turno" >&2 && said=1
  sleep 5
done
echo $$ > "$L/pid"
trap 'rm -rf "$L"' EXIT
trap 'rm -rf "$L"; exit 130' INT TERM
"$@"
