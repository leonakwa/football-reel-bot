"""Tests the player-photo lookup on a real league.  Usage: python check_commons.py eng.1 5
Shows, for scorers of recent matches, whether a licence-checked Wikimedia Commons photo was found."""
import sys
import commons, espn

slug = sys.argv[1] if len(sys.argv) > 1 else "eng.1"
days = int(sys.argv[2]) if len(sys.argv) > 2 else 5
ms = espn.fetch_matches(slug, days)
players = {}
for m in ms:
    for g in m.goals:
        if g.kind != "og":
            players.setdefault(g.scorer, g.team)
found = 0
for name, team in list(players.items())[:12]:
    r = commons.find_photo(name, team)
    found += bool(r)
    print(("PHOTO  " + r["short"]) if r else "none   (a designed card will be used)", "|", name, f"({team})")
print(f"\n{found} of {min(12, len(players))} players have a usable licensed photo")
