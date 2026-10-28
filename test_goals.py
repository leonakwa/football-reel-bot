import requests
url = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"
r = requests.get(url, params={"dates": "20261023-20261027"}).json()
for e in r.get("events", [])[:6]:
    c = e["competitions"][0]
    print(e["name"], "|", c["status"]["type"]["description"])
    for d in c.get("details", []):
        if d.get("scoringPlay"):
            names = [a.get("displayName") for a in d.get("athletesInvolved", [])]
            print("   ", d.get("clock", {}).get("displayValue"), d.get("type", {}).get("text"), names)
