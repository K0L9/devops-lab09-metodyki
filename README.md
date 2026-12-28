# Lab 9 – Metodyki wdrażania usług

Mykola Koval, 22887. Ta sama aplikacja (Flask + PostgreSQL) wdrażana ręcznie, przez Ansible i w kontenerach,
z trzema strategiami aktualizacji: Rolling Update, Blue-Green i Canary. Każda ma automatyczny rollback.

## Wersje (tagi git)

| Tag | Opis |
|---|---|
| `v1.0.0`, `v1.1.0` | działające wydania |
| `v1.2.0` (gałąź `demo/awarie`) | `/health` działa, `/api/notes` zwraca 500 (zapomniana migracja bazy) |
| `v1.3.0` | aplikacja nie startuje (brakująca zależność) |

## Struktura

| Ścieżka | Rola |
|---|---|
| `app/`, `tests/`, `Dockerfile` | aplikacja i obraz |
| `servers/` | serwery docelowe (kontenery Ubuntu z systemd i SSH) i baza |
| `manual/` | wdrożenie ręczne: unit systemd, przykład konfiguracji, kroki aktualizacji |
| `ansible/` | `setup.yml`, `deploy.yml` (rolling + rollback), `rollback.yml`, środowiska DEV/TEST/PROD |
| `containers/` | docker-compose: blue, green, brama nginx, baza, Prometheus z alertami |
| `scripts/release.py` | Blue-Green i Canary z decyzją na podstawie metryk |
| `scripts/promote.sh` | promocja DEV → TEST → PROD |
| `scripts/traffic.py` | generator ruchu i pomiar dostępności |

## Uruchomienie

```bash
# WSL: serwery i Ansible (instalacja Ansible: patrz lab08)
source env.sh && ./servers/servers.sh up && ./scripts/build.sh 1.0.0 1.1.0
for e in dev test prod; do ansible-playbook -i ansible/inventories/$e ansible/setup.yml; done
./scripts/promote.sh 1.1.0
ansible-playbook -i ansible/inventories/prod ansible/rollback.yml -e version=1.0.0
```
```powershell
# Windows: kontenery (Docker Desktop, Python 3)
git archive v1.0.0 -o dist/obraz.tar; cmd /c "docker build -t lab09-app:1.0.0 - < dist\obraz.tar"   # tak samo 1.1.0
python scripts/release.py init 1.0.0
python scripts/traffic.py http://127.0.0.1:8095 --run python scripts/release.py canary 1.1.0
python scripts/release.py rollback
```
Adresy: PROD http://localhost:8190, kontenery http://localhost:8095, Prometheus http://localhost:9099.

Hasła są losowe i leżą poza repozytorium: `~/.lab09_db_password` (serwery) i `containers/.env` (kontenery).
