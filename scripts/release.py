"""
Wdrożenia kontenerowe: Blue-Green i Canary z automatycznym rollbackiem.

    python scripts/release.py init 1.0.0        # pierwsze uruchomienie (blue)
    python scripts/release.py bluegreen 1.1.0   # nowa wersja w drugim kolorze, przełączenie 100% ruchu
    python scripts/release.py canary 1.1.0      # 10% -> 50% -> 100% użytkowników, decyzja na podstawie metryk
    python scripts/release.py rollback          # natychmiastowy powrót do poprzedniego koloru
    python scripts/release.py status
"""
import json
import os
import pathlib
import secrets
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent / "containers"
STATE, SPLIT, ENV = ROOT / "state.json", ROOT / "gateway" / "split.conf", ROOT / ".env"
PROM = "http://127.0.0.1:9099"

CANARY_STEPS = [10, 50]     # procent użytkowników, potem 100%
STEP_SECONDS = 16           # obserwacja na każdym etapie
MAX_ERROR_RATE = 0.05       # ponad 5% błędów 5xx = rollback
T0 = time.time()
sys.stdout.reconfigure(encoding="utf-8")    # polskie znaki w konsoli Windows


def log(msg):
    print(f"[{time.time() - T0:5.1f} s] {msg}", flush=True)


def load():
    return json.loads(STATE.read_text())


def save(state):
    STATE.write_text(json.dumps(state, indent=2))


def compose(*args, check=True):
    s = load()
    env = os.environ | {"BLUE_VERSION": s["blue"] or "1.0.0", "GREEN_VERSION": s["green"] or "1.0.0"}
    return subprocess.run(["docker", "compose", "--profile", "green", *args], cwd=ROOT, env=env,
                          check=check, capture_output=True, text=True, encoding="utf-8")


def other(color):
    return "green" if color == "blue" else "blue"


def route(active, new=None, percent=0):
    """Ustawia podział ruchu. split_clients liczy hash użytkownika, więc ta sama osoba widzi stale tę samą wersję."""
    lines = f"    {percent}% {new};\n" if new and percent else ""
    SPLIT.write_text(f'split_clients "$user_key" $color {{\n{lines}    * {active};\n}}\n', newline="\n")
    compose("exec", "-T", "gateway", "nginx", "-t")      # błędna konfiguracja nie zostanie wczytana
    compose("exec", "-T", "gateway", "nginx", "-s", "reload")


def start(color, version):
    """Uruchamia wersję w podanym kolorze i czeka na healthcheck. Ruch jeszcze tam nie trafia."""
    s = load(); s[color] = version; save(s)
    log(f"Uruchamiam {version} w środowisku {color}")
    r = compose("up", "-d", "--wait", "--wait-timeout", "25", f"app-{color}", check=False)
    return r.returncode == 0


def stop(color):
    compose("stop", "-t", "3", f"app-{color}")


def prom(query):
    url = f"{PROM}/api/v1/query?" + urllib.parse.urlencode({"query": query})
    result = json.load(urllib.request.urlopen(url, timeout=5))["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0


def metrics_ok(color, seconds):
    """Obserwuje błędy 5xx nowej wersji w Prometheusie. Brak ruchu = brak podstaw do decyzji = porażka."""
    end, total = time.time() + seconds, 0
    sel = f'app_requests_total{{color="{color}",path="/api/notes"'
    while time.time() < end:
        time.sleep(2)
        total = prom(f"sum(rate({sel}}}[8s]))")
        errors = prom(f'sum(rate({sel},status=~"5.."}}[8s]))')
        if total and errors / total > MAX_ERROR_RATE:
            log(f"  {color}: {total:.1f} żądań/s, błędy 5xx: {100 * errors / total:.0f}%  -> ZA DUŻO")
            return False
    if not total:
        log(f"  {color}: brak ruchu, nie można ocenić wersji")
        return False
    log(f"  {color}: {total:.1f} żądań/s, błędy 5xx poniżej progu -> OK")
    return True


def abort(active, new, routed):
    t = time.time()
    if routed:
        route(active)
        log(f"ROLLBACK: 100% ruchu wraca do {active} ({load()[active]}), przełączenie trwało {time.time() - t:.1f} s")
    else:
        log(f"PRZERWANO: ruch cały czas obsługuje {active} ({load()[active]})")
    stop(new)
    s = load(); s[new] = None; save(s)      # wadliwa wersja nie może być celem późniejszego rollbacku
    sys.exit(1)


def finish(active, new):
    s = load(); s["active"] = new; save(s)
    log(f"GOTOWE: aktywne {new} ({s[new]}); {active} ({s[active]}) czeka na ewentualny rollback")


def init(version):
    if not ENV.exists():
        ENV.write_text(f"POSTGRES_PASSWORD={secrets.token_hex(16)}\n")
    save({"blue": version, "green": None, "active": "blue"})
    SPLIT.write_text('split_clients "$user_key" $color {\n    * blue;\n}\n', newline="\n")
    r = compose("up", "-d", "--wait", "db", "app-blue", "gateway", "prometheus", check=False)
    if not r.returncode:
        route("blue"); stop("green")
    print(r.stderr if r.returncode else "Środowisko działa: http://localhost:8095")


def bluegreen(version):
    active = load()["active"]; new = other(active)
    if not start(new, version):
        log(f"Healthcheck {new} nieudany"); abort(active, new, routed=False)
    route(new)
    log(f"Healthcheck OK -> 100% ruchu przełączone na {new}")
    if not metrics_ok(new, STEP_SECONDS):
        abort(active, new, routed=True)
    finish(active, new)


def canary(version):
    active = load()["active"]; new = other(active)
    if not start(new, version):
        log(f"Healthcheck {new} nieudany"); abort(active, new, routed=False)
    for percent in CANARY_STEPS:
        route(active, new, percent)
        log(f"Canary: {percent}% użytkowników na {version}")
        if not metrics_ok(new, STEP_SECONDS):
            abort(active, new, routed=True)
    route(new)
    log(f"Canary zakończone: 100% użytkowników na {version}")
    finish(active, new)


def rollback():
    s = load(); active, prev = s["active"], other(s["active"])
    if not s[prev]:
        sys.exit("Brak poprzedniej wersji")
    if not start(prev, s[prev]):      # zwykle już działa, więc trwa to chwilę
        sys.exit("Poprzednia wersja nie działa")
    route(prev); s["active"] = prev; save(s)
    log(f"ROLLBACK: aktywne {prev} ({s[prev]})")


def status():
    s = load()
    for c in ("blue", "green"):
        print(f"{c:<6} {s[c] or '-':<8} {'<- AKTYWNE' if c == s['active'] else ''}")
    print(SPLIT.read_text())


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["status"]
    {"init": init, "bluegreen": bluegreen, "canary": canary, "rollback": rollback, "status": status}[cmd](*rest)
