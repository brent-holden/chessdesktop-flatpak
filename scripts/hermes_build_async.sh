#!/usr/bin/env bash
# Start the Chess Desktop host build in the background and return immediately.
set -euo pipefail

WORK=/opt/nomad/volumes/7d7e8e61-9e7f-7dbf-7eb4-a6aaf4069161/chessdesktop-flatpak
mkdir -p "$WORK"

exec 9>"$WORK/.build.lock"
if ! flock -n 9; then
    exit 0
fi

nohup /home/brent/.local/bin/chessdesktop-flatpak-build \
    >"$WORK/build.log" 2>&1 </dev/null &