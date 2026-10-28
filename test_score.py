import os, requests
H = {"X-Auth-Token": os.environ["FOOTBALL_DATA_TOKEN"]}
r = requests.get("https://api.football-data.org/v4/competitions/PL/matches?status=FINISHED", headers=H)
m = r.json()["matches"][-1]
d = requests.get(f"https://api.football-data.org/v4/matches/{m['id']}", headers=H).json()
print(d["homeTeam"]["name"], d["score"]["fullTime"], d["awayTeam"]["name"])
print(d.get("goals"))
