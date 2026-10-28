import requests
base = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1"
ev = requests.get(base + "/scoreboard", params={"dates": "20261025"}).json()["events"]
for e in ev[:2]:
    s = requests.get(base + "/summary", params={"event": e["id"]}).json()
    print(e["name"], "| keys:", list(s.keys()))
    for k in s.get("keyEvents", []):
        if k.get("scoringPlay"):
            print("  ", k.get("clock", {}).get("displayValue"), "|", k.get("text") or k.get("shortText"))
