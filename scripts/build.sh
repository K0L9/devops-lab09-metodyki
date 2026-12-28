#!/bin/bash
# Paczka wydania z taga git: ./scripts/build.sh 1.1.0  ->  dist/notes-app-1.1.0.tar.gz
set -euo pipefail
cd "$(dirname "$0")/.."; mkdir -p dist
for v in "$@"; do
    git archive --format=tar.gz -o "dist/notes-app-$v.tar.gz" "v$v" app requirements.txt VERSION
    ls -lh "dist/notes-app-$v.tar.gz" | awk '{print $NF, $5}'
done
