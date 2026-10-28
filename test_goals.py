import requests
base = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"
tests = [{}, {"dates": "20261025"}, {"dates": "20261024-20261026"}]
for p in tests:
    r = requests.get(base, params=p)
    j = r.json()
    print("PARAMS:", p, "| status:", r.status_code)
    if r.status_code != 200:
        print("   message:", j.get("message"))
        continue
    ev = j.get("events", [])
    print("   events:", len(ev))
    for e in ev[:3]:
        c = e["competitions"][0]
        print("  ", e["name"], "|", c["status"]["type"]["description"])
        for d in c.get("details", []):
            names = [a.get("displayName") for a in d.get("athletesInvolved", [])]
            print("      ", d.get("clock", {}).get("displayValue"), d.get("type", {}).get("text"), names)
