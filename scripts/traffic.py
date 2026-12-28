"""
Generator ruchu i pomiar dostępności (tylko biblioteka standardowa).
Udaje 200 użytkowników (nagłówek X-User) i liczy, która wersja odpowiedziała i ile było błędów.

    python scripts/traffic.py http://127.0.0.1:8095 --seconds 40
    python scripts/traffic.py http://127.0.0.1:8095 --run python scripts/release.py canary 1.1.0
        (ruch trwa przez całe wdrożenie oraz 3 s przed nim i po nim)
"""
import argparse
import collections
import http.client
import subprocess
import sys
import threading
import time
import urllib.parse

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("url")
ap.add_argument("--seconds", type=float, default=40)
ap.add_argument("--threads", type=int, default=5)
ap.add_argument("--rps", type=float, default=50, help="łączna liczba żądań na sekundę")
ap.add_argument("--run", nargs=argparse.REMAINDER, help="komenda wdrożenia mierzona pod ruchem")
args = ap.parse_args()
if args.run:
    args.seconds = 600         # skracane po zakończeniu komendy

url = urllib.parse.urlparse(args.url)
start, lock, rows = time.time(), threading.Lock(), []


def worker(n):
    i = n
    while time.time() - start < args.seconds:
        t = time.time()
        user = f"user{i % 200}"
        i += args.threads
        try:
            c = http.client.HTTPConnection(url.hostname, url.port, timeout=5)
            c.request("GET", "/api/notes", headers={"X-User": user})
            r = c.getresponse(); r.read(); c.close()
            row = (t - start, r.status, r.getheader("X-App-Version") or "brak (brama)", user)
        except OSError as e:
            row = (t - start, 0, f"brak ({type(e).__name__})", user)
        with lock:
            rows.append(row)
        time.sleep(max(0, args.threads / args.rps - (time.time() - t)))


threads = [threading.Thread(target=worker, args=(n,)) for n in range(args.threads)]
[t.start() for t in threads]
if args.run:
    time.sleep(3)
    subprocess.run(args.run)
    print(f"--- pomiar pod ruchem (komenda trwała {time.time() - start - 3:.1f} s)")
    args.seconds = time.time() - start + 3
[t.join() for t in threads]
rows.sort()

bad = [r for r in rows if r[1] != 200]
print(f"Żądania: {len(rows)}   błędy: {len(bad)} ({100 * len(bad) / len(rows):.2f}%)")
print(f"Użytkownicy, którzy zobaczyli błąd: {len({r[3] for r in bad})} z {len({r[3] for r in rows})}")
print(f"{'wersja':<24}{'żądania':>8}{'błędy':>7}{'użytk.':>8}   widoczna od-do [s]")
span = {}
for v in sorted({r[2] for r in rows}):
    sel = [r for r in rows if r[2] == v]
    span[v] = (sel[0][0], sel[-1][0])
    print(f"{v:<24}{len(sel):>8}{sum(r[1] != 200 for r in sel):>7}{len({r[3] for r in sel}):>8}"
          f"   {sel[0][0]:.1f} - {sel[-1][0]:.1f}")
# ile sekund działały dwie wersje naraz (liczone w oknach 0,5 s)
bins = collections.defaultdict(set)
for r in rows:
    if not r[2].startswith("brak"):
        bins[int(r[0] * 2)].add(r[2])
print(f"Czas mieszania wersji: {sum(len(b) > 1 for b in bins.values()) / 2:.1f} s")
