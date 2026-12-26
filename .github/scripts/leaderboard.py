"""Read the ranked standing from grocerybot.no with the API key (GET only, never plays).

The repository and its Actions logs are public, so this prints numbers only: rank, rating and
games for the top rows and for our own row. Names, ids, e-mail and every other field are left
out. Each response's key names (never values) are printed once so the parser can be refined.
Exit 0 when a standing was found, 1 otherwise."""
import json
import os
import sys
import urllib.error
import urllib.request

ORIGIN = "https://grocerybot.no"
ENDPOINTS = ["/api/me", "/api/leaderboard", "/api/me/matches?limit=20"]
RANK = ("rank", "position", "placement", "place")
RATING = ("rating", "elo", "mmr", "ratingAfter")
GAMES = ("games", "matches", "played", "gamesPlayed", "matchCount", "rankedGames")
SELF = ("you", "isYou", "me", "isMe", "self", "own", "mine", "isSelf", "current")


def fetch(path, key):
    req = urllib.request.Request(ORIGIN + path, headers={"Accept": "application/json"})
    # A redirect must never carry the key to another host.
    req.add_unredirected_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, None
    except (OSError, ValueError):
        return None, None


def shape(x, depth=0):
    """Key names and types only, never values."""
    if depth > 3:
        return "…"
    if isinstance(x, dict):
        if len(x) > 40 or any("@" in str(k) for k in x):
            return f"<{len(x)} nøkler>"     # keyed by names or addresses: show the count only
        return {k: shape(v, depth + 1) for k, v in x.items()}
    if isinstance(x, list):
        return [shape(x[0], depth + 1), f"×{len(x)}"] if x else []
    return type(x).__name__


def pick(row, names):
    for n in names:
        v = row.get(n)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return v
    for v in row.values():          # one level down, e.g. {"stats": {"rating": ...}}
        if isinstance(v, dict):
            got = pick(v, names)
            if got is not None:
                return got
    return None


def rows_in(x):
    """The longest list of dicts anywhere in the response."""
    best = []
    stack = [x]
    while stack:
        y = stack.pop()
        if isinstance(y, list):
            if len(y) > len(best) and all(isinstance(r, dict) for r in y):
                best = y
            stack.extend(y)
        elif isinstance(y, dict):
            stack.extend(y.values())
    return best


def ident(x):
    if isinstance(x, dict):
        for k in ("id", "playerId", "userId", "accountId"):
            if isinstance(x.get(k), (str, int)):
                return x[k]
        for k, v in x.items():
            if isinstance(v, dict) and k != "season":     # a season id is not a player id
                got = ident(v)
                if got is not None:
                    return got
    return None


def is_self(row, my_id):
    if any(row.get(k) is True for k in SELF):
        return True
    return my_id is not None and ident(row) == my_id


def fmt(v):
    return "–" if v is None else f"{v:g}" if isinstance(v, float) else str(v)


def main():
    key = os.environ.get("GROCERYBOT_API_KEY", "").strip()
    if not key:
        print("::error::GROCERYBOT_API_KEY mangler.")
        return 1
    got = {}
    for path in ENDPOINTS:
        status, data = fetch(path, key)
        print(f"{path}: HTTP {status}")
        if data is not None:
            print("  felter:", json.dumps(shape(data), ensure_ascii=False)[:1500])
            got[path] = data
    me = got.get("/api/me") if isinstance(got.get("/api/me"), dict) else {}
    my_id = ident(me)
    out = []
    mine = {"rank": pick(me, RANK), "rating": pick(me, RATING), "games": pick(me, GAMES)}
    rows = rows_in(got.get("/api/leaderboard"))
    if rows:
        table = []
        for i, r in enumerate(rows, 1):
            table.append({"rank": pick(r, RANK) or i, "rating": pick(r, RATING), "games": pick(r, GAMES), "self": is_self(r, my_id)})
        own = next((t for t in table if t["self"]), None)
        if own:
            mine = {k: own[k] if own[k] is not None else mine[k] for k in ("rank", "rating", "games")}
        out.append(f"Spillere på listen: {len(table)}")
        out.append("| Plass | Rating | Kamper | |")
        out.append("|---:|---:|---:|---|")
        shown = table[:10] + ([own] if own and own not in table[:10] else [])
        for t in shown:
            out.append(f"| {fmt(t['rank'])} | {fmt(t['rating'])} | {fmt(t['games'])} | {'oss' if t['self'] else ''} |")
        if len(table) >= 3 and table[2]["rating"] is not None:
            out.append(f"Rating for 3. plass: {fmt(table[2]['rating'])}")
            if mine["rating"] is not None:
                out.append(f"Avstand til 3. plass: {table[2]['rating'] - mine['rating']:+g}")
    out.insert(0, f"Vår plass: {fmt(mine['rank'])}, rating {fmt(mine['rating'])}, kamper {fmt(mine['games'])}")
    text = "\n".join(out)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write("## Toppliste\n\n" + text + "\n")
    if mine["rank"] is None and mine["rating"] is None and not rows:
        print("::warning::Fant ingen plassering. Endepunktene godtar kanskje bare innlogging i nettleser (se HTTP-kodene over).")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
