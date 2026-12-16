"""Shows which statistics ESPN provides for a league, and which parts of the stats video will be built.
Usage: python check_stats.py eng.1"""
import sys
from collections import Counter
import analysis, espn

slug = sys.argv[1] if len(sys.argv) > 1 else "eng.1"
days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
ms = espn.fetch_matches(slug, days)
print(f"{len(ms)} recent matches checked for {slug}\n")
if not ms:
    sys.exit("No finished matches found. Try more days: python check_stats.py eng.1 14")
tk, pk = Counter(), Counter()
for m in ms:
    for side in ("home", "away"):
        tk.update((m.team_stats.get(side) or {}).keys())
    for rec in m.player_stats.values():
        pk.update(rec.get("stats", {}).keys())
print("TEAM statistics ESPN gives (name: matches with it):")
print("  " + (", ".join(f"{k} ({v // 2})" for k, v in sorted(tk.items())) or "none"))
print("\nPLAYER statistics ESPN gives:")
print("  " + (", ".join(sorted(pk)) or "none"))
print("\nWhat the stats video will include:")
yellow = sum(len(m.yellows) for m in ms); red = sum(len(m.reds) for m in ms)
print(f"  cards from match events ........ {yellow} yellow, {red} red", "OK" if yellow else "NOT FOUND (box score may still have them)")
xg = analysis.team_xg(ms)
print("  expected goals (xG) ............ " + (f"FOUND ({analysis.team_metric(ms, analysis.XG_KEYS)['key']})" if xg else "NOT FOUND, this part is skipped"))
tl = analysis.tackle_leaders(ms)
print("  tackles ........................ " + (f"FOUND ({tl['level']} level: {tl['label']})" if tl else "NOT FOUND, this part is skipped"))
lead = analysis.team_leaders(ms)
print("  team stat leaders .............. " + (", ".join(a for a, _, _ in lead) if lead else "NOT FOUND, this part is skipped"))
