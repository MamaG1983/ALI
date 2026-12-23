"""Play one ranked match with the official client, and be honest about the outcome.

Usage: python3 play_ranked.py CLIENT.pyz     (from the bot folder, GROCERYBOT_API_KEY set)

Exit 0 only when the client reported "Game over". Temporary failures are retried, one client at a
time. Final refusals (invalid token, seat taken, closed on purpose) are never retried: the protocol
says so, and two clients would fight over the seat.
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

RETRY_WINDOW = 45 * 60      # no new attempt later than this after the job step started
EARLY_WINDOW = 15 * 60      # how long to wait when check-in is more than an hour away
TEMPORARY_CODES = {1001, 1006, 1012, 1013}      # the client's own retry codes, and a dropped socket
CLOSED = re.compile(r"Connection closed \((\d+)\)")
NO_SLOT = ("Ranked is disabled or no slot", "no longer accepting check-ins")


def say(kind, text):
    """A GitHub annotation in the log, and the same line in the run summary."""
    print(f"::{kind}::{text}", flush=True)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n\n")


def run_client(command):
    """Run the client once, stream its log, and return (exit code, log)."""
    lines = []
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace") as proc:
        for line in proc.stdout:
            print(line, end="", flush=True)
            lines.append(line)
    return proc.returncode, "".join(lines)


def classify(log):
    """played | token | refused | no_slot | early | retry"""
    if re.search(r"^Game over: ", log, re.M):
        return "played"
    codes = CLOSED.findall(log)
    if codes and int(codes[-1]) not in TEMPORARY_CODES:
        return "token" if "API token" in log[log.rindex("Connection closed ("):] else "refused"
    if any(text in log for text in NO_SLOT):
        return "no_slot"
    if "when check-in opens" in log:
        return "early"
    return "retry"


def play(command, sleep=time.sleep, clock=time.monotonic):
    start, attempt, reached_slot = clock(), 0, False
    while True:
        attempt += 1
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S %Z')}] Ranked-forsøk {attempt}", flush=True)
        code, log = run_client(command)
        result = classify(log)
        elapsed = clock() - start
        if result == "played":
            say("notice", f"Ranked-kampen er spilt ({attempt} forsøk).")
            return 0
        if result == "token":
            say("error", "API-nøkkelen er ugyldig eller trukket tilbake. INGEN KAMP SPILT. Lag en ny på "
                         "https://grocerybot.no/account, legg den i Actions-secreten GROCERYBOT_API_KEY "
                         "og start jobben på nytt før kampstart.")
            return 1
        if result == "refused":
            say("error", "Serveren avviste boten for godt (se «Connection closed» i loggen). Ingen fullført kamp. "
                         "Prøver ikke igjen, for en annen klient kan ha plassen.")
            return 1
        if result == "no_slot":
            say("error", "Ingen åpen ranked-kamp å melde seg på. Ingen kamp spilt.")
            return 1
        if result == "early":
            if reached_slot:
                say("error", "Kampen gikk uten at boten fullførte den. Neste kamp er senere.")
                return 1
            if elapsed >= EARLY_WINDOW:
                say("error", "Innsjekkingen er over en time unna. Ingen kamp spilt.")
                return 1
            wait = 60
        else:
            reached_slot = reached_slot or "Waiting for check-in" in log or "Checked in" in log
            wait = min(10 * attempt, 30)
        if elapsed + wait > RETRY_WINDOW:
            say("error", f"Ga opp etter {attempt} forsøk (siste kode {code}). Ingen fullført kamp.")
            return 1
        if result == "retry":
            say("warning", f"Forsøk {attempt} feilet (kode {code}). Prøver igjen om {wait} sekunder.")
        sleep(wait)


def check_key(key, url="https://grocerybot.no/api/me"):
    """Early hint only. It is not documented that /api/me accepts bot tokens, so a miss proves nothing
    and must never stop a match."""
    try:
        request = urllib.request.Request(url)
        request.add_unredirected_header("Authorization", f"Bearer {key}")
        with urllib.request.urlopen(request, timeout=10) as response:
            ok = json.load(response).get("signedIn") is True
    except Exception as exc:
        print(f"Nøkkelsjekk: ikke mulig ({type(exc).__name__}). Fortsetter.", flush=True)
        return
    print("Nøkkelsjekk: nøkkelen er godkjent." if ok else
          "Nøkkelsjekk: kunne ikke bekrefte nøkkelen på forhånd. Fortsetter; svaret kommer ved innsjekking.", flush=True)


if __name__ == "__main__":
    token = os.environ.get("GROCERYBOT_API_KEY", "").strip()
    if not token:
        say("error", "GROCERYBOT_API_KEY mangler i Actions secrets. Ingen kamp spilt.")
        sys.exit(1)
    check_key(token)
    sys.exit(play([sys.executable, "-u", sys.argv[1], "ranked"]))
