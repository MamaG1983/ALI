"""Summarise `grocerybot benchmark --json` files (one per town) as a Markdown table.

Usage: python3 bench_summary.py DIR
Prints per-town mean and worst score, deliveries and missed ticks, then the total mean.
"""
import json
import pathlib
import sys

rows = []
for f in sorted(pathlib.Path(sys.argv[1]).glob("*.json")):
    try:
        data = json.loads(f.read_text())
        rs = data["rows"]
        if not isinstance(rs, list) or not rs:
            raise ValueError("rows is missing or empty")
        sc = [r["score"] for r in rs]
        for r in rs:
            r["delivered"]
            r["onTime"]
            r["missedTicks"]
    except (OSError, ValueError, KeyError, TypeError):
        print(f"| {f.stem} | feilet | | | | |")
        continue
    rows.append(sc)
    print_row = (
        f"| {f.stem} | {sum(sc) / len(sc):,.0f} | {min(sc):,} "
        f"| {sum(r['delivered'] for r in rs) / len(rs):.0f} "
        f"| {sum(r['onTime'] for r in rs) / len(rs):.0f} "
        f"| {sum(r['missedTicks'] for r in rs)} |"
    )
    if len(rows) == 1:
        print("| By | Snitt | Dårligste | Levert | I tide | Bommede ticks |")
        print("|---|---:|---:|---:|---:|---:|")
    print(print_row.replace(",", " "))

flat = [s for sc in rows for s in sc]
if flat:
    print(f"\n**Totalt snitt: {sum(flat) / len(flat):,.0f}** over {len(flat)} kamper "
          f"(dårligste {min(flat):,}).".replace(",", " "))
else:
    print("Ingen resultater.")
    sys.exit(1)
