#!/bin/zsh
set -eu
cd "${0:A:h}"
exec /bin/bash ./start.sh "$@"
