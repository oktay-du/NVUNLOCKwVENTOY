#!/bin/sh
set -eu
if [ "$#" -eq 0 ]; then set -- capabilities; fi
exec "$(dirname "$0")/nvunlock" "$@"
