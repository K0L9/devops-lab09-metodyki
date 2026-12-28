#!/bin/bash
# Ta sama paczka przechodzi kolejno DEV -> TEST -> PROD. Błąd zatrzymuje promocję.
# Użycie: ./scripts/promote.sh 1.1.0
set -euo pipefail
cd "$(dirname "$0")/.."; source ./env.sh
V=${1:?Podaj wersję}
./scripts/build.sh "$V"
for ENV in dev test prod; do
    if [ $ENV = prod ]; then
        echo "DEV i TEST zaliczone. Wdrożyć $V na PROD? [tak/nie]"; read -r ok
        [ "$ok" = tak ] || { echo "Przerwano przed PROD"; exit 1; }
    fi
    echo "=== ${ENV^^} ==="
    if ! ansible-playbook -i ansible/inventories/$ENV ansible/deploy.yml -e version="$V" \
            > /tmp/lab09-$ENV.log 2>&1; then
        grep -E "msg: ." /tmp/lab09-$ENV.log | tail -1
        echo "Wdrożenie na ${ENV^^} nieudane – promocja zatrzymana (log: /tmp/lab09-$ENV.log)"; exit 1
    fi
    grep -E "ok=" /tmp/lab09-$ENV.log
done
