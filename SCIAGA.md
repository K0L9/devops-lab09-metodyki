# Ściąga – Lab9: Metodyki wdrażania

Repo: https://github.com/K0L9/devops-lab09-metodyki · Sprawozdanie: `Sprawozdania\DEVOPS_Lab9_Koval_Mykola_22887.pdf`

## Co zrobiliśmy (w 30 sekund)
- Jedna aplikacja, wersje jako tagi git: 1.0.0 i 1.1.0 dobre, **1.2.0** = błąd 500 w API (health OK), **1.3.0** = nie startuje.
- **Ręcznie** (`manual1`): scp + venv + systemd. **Ansible**: `releases/<wersja>` + symlink `current`. **Kontenery**: compose z blue, green, nginx i Prometheusem.
- **Rolling** (Ansible, 3 serwery za load balancerem), **Blue-Green** i **Canary** (`scripts/release.py`), każda z automatycznym rollbackiem.
- DEV → TEST → PROD: `scripts/promote.sh`. Pomiar pod ruchem: `scripts/traffic.py`.

## Wyniki do zapamiętania
| | Ręcznie | Rolling | Blue-Green | Canary |
|---|---|---|---|---|
| Błędy przy dobrej wersji | 55 | 0 | 0 | 0 |
| Dwie wersje naraz | 0 s | 12 s | 0,5 s | 35 s |
| Zła wersja: użytkownicy z błędem (z 200) | – | 0 | 200 | 30 |
| Powrót do starej wersji | – | 24,3 s | 2,8 s | ok. 1 s |

Uwaga: Rolling ma 0, bo playbook testuje też `/api/notes` przed przywróceniem serwera do ruchu. Blue-Green i Canary sprawdzają wcześniej tylko `/health` (celowo).

## Najważniejsze komendy
```bash
# WSL
source env.sh; ./servers/servers.sh up | status | down
ansible-playbook -i ansible/inventories/prod ansible/deploy.yml   -e version=1.1.0
ansible-playbook -i ansible/inventories/prod ansible/rollback.yml -e version=1.0.0
./scripts/promote.sh 1.1.0
```
```powershell
# Windows
python scripts/release.py init 1.0.0 | bluegreen 1.1.0 | canary 1.1.0 | rollback | status
python scripts/traffic.py http://127.0.0.1:8095 --run python scripts/release.py canary 1.2.0   # pokaz awarii
```
`canary` i `bluegreen` wymagają ruchu (stąd `traffic.py --run`), bez niego skrypt przerwie wdrożenie.
Adresy: PROD :8190, ręczny :8191, DEV :8192, TEST :8193, kontenery :8095, Prometheus :9099.

## Pytania, które może zadać prowadzący
1. **Czym różnią się Rolling, Blue-Green i Canary?**
   Rolling: wymiana serwerów po kolei. Blue-Green: dwa pełne środowiska i przełączenie całego ruchu naraz. Canary: najpierw mała grupa użytkowników, potem coraz większa.
2. **Która metoda jest najbezpieczniejsza?**
   Canary, bo błąd widzi mała grupa (u nas 30 zamiast 200 osób). Wymaga jednak podziału ruchu, metryk i odpowiednio dużego ruchu.
3. **Jak działa automatyczny rollback?**
   Ansible: `block/rescue` przestawia symlink i restartuje, a `any_errors_fatal` zatrzymuje resztę serwerów. Kontenery: ponad 5% błędów 5xx w Prometheusie → nginx wraca do starego koloru.
4. **Skąd wiadomo, że ten sam użytkownik widzi tę samą wersję?**
   nginx `split_clients` liczy skrót z nagłówka `X-User` (lub IP), więc wynik jest stały dla danej osoby.
5. **Co z bazą danych przy rollbacku?**
   Rollback cofa tylko kod. Migracje muszą być zgodne wstecz: najpierw dodać kolumnę, potem jej używać, a stare usuwać dopiero w kolejnym wydaniu.

## Napotkane problemy (krótko)
- Brak `packaging` na serwerze → `python3-packaging` w `setup.yml`.
- `--no-deps` w compose odtwarzało działający kontener → rollback 9,9 s → 2,8 s.
- Zła wersja zostawała jako „poprzednia” → usuwana ze stanu.
