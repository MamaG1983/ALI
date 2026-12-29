"""Turn the job log of one ranked run into one row of grocerybot_v2_town/RANKED_LOG.md.

Usage: python3 ranked_log.py <job log> [<job log> ...] [--sha <commit>]
Fetch a job log with: gh api repos/MamaG1983/ALI/actions/jobs/<job_id>/logs > job.log
Prints one Markdown table row per log that contains a played match, oldest first.
"""
import re
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

STAMP = re.compile(r"^\S+Z ")  # GitHub's timestamp at the start of each log line


def parse(text):
    lines = [STAMP.sub("", l) for l in text.splitlines()]
    row = {}
    for l in lines:
        if m := re.search(r"Ranked starts (\d{4}-\d\d-\d\d)T(\d\d:\d\d)", l):
            row.setdefault("when", f"{m[1]} {m[2]}")
        if m := re.search(r"slot=scheduled-(\d+)", l):
            t = datetime.fromtimestamp(int(m[1]) / 1000, timezone.utc).astimezone(ZoneInfo("Europe/Oslo"))
            row.setdefault("slot", t.strftime("%Y-%m-%d %H:%M"))
        if m := re.match(r"Game over: (-?\d+) points, (\d+) delivered", l):
            row["score"], row["delivered"] = int(m[1]), int(m[2])
        if m := re.match(r"DIAG town: (\S+) \((\d+) players\)", l):
            row["town"], row["n_diag"] = m[1], int(m[2])
        if m := re.match(r"DIAG truck time: docked_empty (\d+)%\s+docked_loading (\d+)%\s+docked_ready (\d+)%", l):
            row["dock"] = sum(int(x) for x in m.groups())
        if m := re.match(r"DIAG score vs best rival:.*t600: (-?\d+)/(-?\d+)", l):
            row["t600"] = int(m[1])
        if m := re.match(r"Rating ([+-]?\d+) → (\d+)", l):
            row["delta"], row["rating"] = int(m[1]), int(m[2])
    standings = []
    for i, l in enumerate(lines):
        if l.strip() == "Match standings":
            for s in lines[i + 1:]:
                m = re.match(r"\s+(\d+)\. (.+?) \| (-?\d+) points", s)
                if not m:
                    break
                standings.append((int(m[1]), m[2], int(m[3])))
    row.setdefault("when", row.get("slot"))
    if "score" not in row or not standings:
        return None
    row["n"] = len(standings)
    row["place"] = next((p for p, name, _ in standings if name.endswith("(you)")), None)
    row["best"] = max(s for _, name, s in standings if not name.endswith("(you)"))
    return row


def fmt(row, sha=""):
    dash = "–"
    end = row["score"] - row["t600"] if "t600" in row else None
    cells = [
        row.get("when", dash), sha or dash, row.get("town", dash), str(row["n"]), f"{row['place']}/{row['n']}",
        f"{row['score']:,}".replace(",", " "), f"{row['best']:,}".replace(",", " "),
        f"{row['score'] - row['best']:+,}".replace(",", " "), str(row["delivered"]),
        f"{end:+d}" if end is not None else dash, f"{row['dock']} %" if "dock" in row else dash,
        f"{row['delta']:+d} → {row['rating']}" if "rating" in row else dash,
    ]
    return "| " + " | ".join(cells) + " |"


if __name__ == "__main__":
    args = sys.argv[1:]
    sha = ""
    if "--sha" in args:
        i = args.index("--sha")
        sha = args[i + 1]
        del args[i:i + 2]
    rows = []
    for path in args:
        r = parse(open(path, encoding="utf-8", errors="replace").read())
        if r:
            rows.append(r)
    for r in sorted(rows, key=lambda r: r.get("when", "")):
        print(fmt(r, sha))
