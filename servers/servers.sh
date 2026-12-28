#!/bin/bash
# Serwery docelowe (kontenery Ubuntu z systemd i SSH, jak w Lab8) oraz baza PostgreSQL.
# Użycie: ./servers.sh up | down | status
set -euo pipefail
cd "$(dirname "$0")"
NET=lab09; IMAGE=lab09-host; KEY=~/.ssh/lab08_ed25519; PASS=~/.lab09_db_password; DB_IP=10.88.9.20
# nazwa:IP:port_na_komputerze:port_usługi
SERVERS=(manual1:10.88.9.5:8191:5000 dev1:10.88.9.31:8192:5000 test1:10.88.9.32:8193:5000
         lb1:10.88.9.10:8190:80 web1:10.88.9.11:: web2:10.88.9.12:: web3:10.88.9.13::)

up() {
    mkdir -p -m 700 ~/.ssh
    [ -f "$KEY" ]  || ssh-keygen -q -t ed25519 -N '' -C lab-ansible -f "$KEY"
    [ -f "$PASS" ] || (umask 077; openssl rand -hex 16 | tr -d '\n' > "$PASS")
    docker build -q -t $IMAGE --build-arg SSH_PUBLIC_KEY="$(cat $KEY.pub)" . >/dev/null
    docker network inspect $NET >/dev/null 2>&1 || docker network create --subnet 10.88.9.0/24 $NET >/dev/null
    # jedna instancja PostgreSQL, osobna baza dla każdego środowiska
    docker start lab09-db >/dev/null 2>&1 || docker run -d --name lab09-db --network $NET --ip $DB_IP \
        -e POSTGRES_USER=notes -e POSTGRES_PASSWORD="$(cat $PASS)" postgres:16 >/dev/null
    for s in "${SERVERS[@]}"; do
        IFS=: read -r name ip port target <<< "$s"
        docker start "lab09-$name" >/dev/null 2>&1 || docker run -d --name "lab09-$name" --hostname "$name" \
            --network $NET --ip "$ip" ${port:+-p $port:$target} --privileged --cgroupns private \
            --tmpfs /run --tmpfs /run/lock $IMAGE >/dev/null
    done
    until docker exec lab09-db pg_isready -q -h 127.0.0.1 -U notes; do sleep 1; done
    for db in notes_manual notes_dev notes_test notes_prod; do
        docker exec lab09-db createdb -U notes $db 2>/dev/null || true
    done
    for s in "${SERVERS[@]}"; do
        IFS=: read -r _ ip _ <<< "$s"
        for _ in $(seq 20); do ssh-keyscan -t ed25519 "$ip" 2>/dev/null | grep . && break; sleep 1; done
    done > ~/.ssh/known_hosts_lab09
    status
}
down()   { for s in "${SERVERS[@]}"; do docker rm -f "lab09-${s%%:*}"; done; docker rm -fv lab09-db; docker network rm $NET; }
status() { docker ps -a --filter name=lab09- --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'; }

case "${1:-}" in up|down|status) "$1" ;; *) echo "Użycie: $0 up|down|status"; exit 1 ;; esac
