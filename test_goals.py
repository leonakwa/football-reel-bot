import requests
url = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"
r = requests.get(url, params={"dates": "20261024-20261026"})
print("status:", r.status_code)
j = r.json()
print("keys:", list(j.keys()))
ev = j.get("events", [])
print("events:", len(ev))
for e in ev[:6]:
    c = e["competitions"][0]
    print(e["name"], "|", c["status"]["type"]["description"])
    for d in c.get("details", []):
        names = [a.get("displayName") for a in d.get("athletesInvolved", [])]
        print("   ", d.get("clock", {}).get("displayValue"), d.get("type", {}).get("text"), names)
