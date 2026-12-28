#!/bin/sh
# Makes the animated logo in giant letters, for dark and for light backgrounds. macOS only: it needs
# swiftc, and img2webp from the webp package.
#   design/build/logoanim.sh <folder> [versions]
# Versions: dark light dark-playful light-playful, all of them if none is given.
# The animated WebP and the stills go in assets/logo-anim/; the 4K videos stay in <folder>, because
# GitHub refuses files over 100 MB: they are the assets of the release roccobot-logo-animated.
# Author: Rocco Casadei, a.k.a. Roccobot
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=$1
shift
versions=${*:-dark light dark-playful light-playful}
mkdir -p "$out"
swiftc -O "$here/logoanim.swift" -o "$out/logoanim"
for v in $versions; do
  case $v in *-playful) kind=playful-; web=playful ;; *) kind=; web=giant ;; esac
  c=${v%-playful}
  "$out/logoanim" "$here/../assets/letters/roccobot-lockup-dark.svg" "$v" export "$out/$v"
  mv "$out/$v/prores.mov" "$out/roccobot-logo-4k-${kind}prores-$c.mov"
  mv "$out/$v/hevc.mp4" "$out/roccobot-logo-4k-${kind}hevc-$c.mp4"
  set -- -loop 0 -kmax 0
  n=0
  for f in "$out/$v"/f_*.png; do      # 60 frames per second in whole milliseconds: 17, 17, 16
    if [ $((n % 3)) -eq 2 ]; then d=16; else d=17; fi
    set -- "$@" -d "$d" -lossless -m 4 "$f"
    n=$((n + 1))
  done
  cp "$f" "$here/../assets/logo-anim/roccobot-logo-$web-$c-still.png"
  img2webp "$@" -o "$here/../assets/logo-anim/roccobot-logo-$web-$c.webp" > /dev/null
done
