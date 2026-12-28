#!/bin/bash
# Aktualizacja "ręczna": te same kroki, które administrator wpisuje po kolei. Użycie: ./manual/aktualizacja.sh 1.1.0
set -e
cd "$(dirname "$0")/.."; V=$1
scp -q -F ssh_config "dist/notes-app-$V.tar.gz" manual1:/tmp/
ssh -F ssh_config manual1 "sudo systemctl stop notes-app \
  && sudo tar xzf /tmp/notes-app-$V.tar.gz -C /opt/notes-app \
  && sudo /opt/notes-app/venv/bin/pip install -q --disable-pip-version-check -r /opt/notes-app/requirements.txt \
  && sudo systemctl start notes-app"
echo "Zaktualizowano manual1 do $V"
