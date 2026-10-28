import os, json, time, requests
from datetime import date, timedelta

TOKEN = os.environ["FOOTBALL_DATA_TOKEN"]
LEAGUES = {
    "PL": "Premier League", "CL": "Champions League",
    "PD": "La Liga", "BL1": "Bundesliga",
    "FL1": "Ligue 1", "SA": "Serie A",
}
end = date.today()
start = end - timedelta(days=7)
out = {}

for code, name in LEAGUES.items():
    r = requests.get(
        f"https://api.football-data.org/v4/competitions/{code}/matches",
        headers={"X-Auth-Token": TOKEN},
        params={"dateFrom": start.isoformat(), "dateTo": end.isoformat(), "status": "FINISHED"},
    )
    if r.status_code != 200:
        print(name, "error", r.status_code, r.text[:100])
        out[name] = []
    else:
        out[name] = [
            {"home": m["homeTeam"]["name"], "away": m["awayTeam"]["name"],
             "home_goals": m["score"]["fullTime"]["home"],
             "away_goals": m["score"]["fullTime"]["away"],
             "date": m["utcDate"][:10]}
            for m in r.json()["matches"]
        ]
    print(name, len(out[name]), "matches")
    time.sleep(7)  # free tier allows 10 requests/minute

json.dump(out, open("results.json", "w"), indent=2)
