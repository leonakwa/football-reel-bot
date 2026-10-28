import os, requests
H = {"X-Auth-Token": os.environ["FOOTBALL_DATA_TOKEN"]}
r = requests.get("https://api.football-data.org/v4/competitions/PL/matches?status=FINISHED", headers=H)
ms = [x for x in r.json()["matches"] if (x["score"]["fullTime"]["home"] or 0) + (x["score"]["fullTime"]["away"] or 0) > 0]
m = ms[-1]
d = requests.get(f"https://api.football-data.org/v4/matches/{m['id']}", headers=H).json()
print(d["homeTeam"]["name"], d["score"]["fullTime"], d["awayTeam"]["name"])
print(list(d.keys()))
print(d.get("goals"))
