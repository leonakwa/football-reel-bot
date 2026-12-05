"""Checks every league slug in config.py against ESPN. Run this first: python check_leagues.py"""
import requests
from datetime import date
from config import LEAGUES

for slug, name in LEAGUES.items():
    try:
        r = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard",
                         params={"dates": date.today().strftime("%Y%m%d")}, timeout=30)
        if r.status_code != 200:
            print(f"FAIL {slug:22} {name:18} HTTP {r.status_code}")
            continue
        j = r.json()
        espn_name = (j.get("leagues") or [{}])[0].get("name", "?")
        print(f"ok   {slug:22} {name:18} ESPN calls it: {espn_name}")
    except Exception as ex:
        print(f"FAIL {slug:22} {name:18} {type(ex).__name__}")
