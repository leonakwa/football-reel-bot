"""Season data: every finished match of the season so far, cached on disk so only new matches are downloaded.

Each match is saved once in cache/<league>/<id>.json (finished matches never change). The days already checked are
remembered in cache/<league>/days.json, so a normal run only looks at the last few days."""
import json, os, time
from dataclasses import asdict
from datetime import date, timedelta
import espn

CACHE = "cache"
RECHECK_DAYS = 3            # always look at the most recent days again (late results, corrections)
MAX_SEASON_DAYS = 400


def _dir(slug):
    p = os.path.join(CACHE, slug)
    os.makedirs(p, exist_ok=True)
    return p


def _read(path, default):
    try:
        with open(path) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def season_start(slug, today=None):
    """First day of the season: SEASON_START env, else ESPN's league season data, else 1 August."""
    today = today or date.today()
    env = os.environ.get("SEASON_START")
    if env:
        return date.fromisoformat(env)
    sb = espn._get(espn.BASE.format(slug=slug) + "/scoreboard", {"dates": today.strftime("%Y%m%d")})
    s = (((sb.get("leagues") or [{}])[0].get("season")) or {}).get("startDate", "")
    try:
        start = date.fromisoformat(s[:10])
    except ValueError:
        start = date(today.year - 1 if today.month < 8 else today.year, 8, 1)
    return max(start, today - timedelta(days=MAX_SEASON_DAYS))


def fetch_season(slug, today=None, say=print):
    today = today or date.today()
    base = espn.BASE.format(slug=slug)
    folder = _dir(slug)
    days_path = os.path.join(folder, "days.json")
    days = _read(days_path, {})
    start = season_start(slug, today)
    total = (today - start).days + 1
    say(f"Season data: {start} to {today} ({total} days). The first run downloads everything, later runs only what is new.")
    downloaded, fails, day, n = 0, 0, start, 0
    while day <= today:
        key = day.isoformat()
        n += 1
        if key in days and day < today - timedelta(days=RECHECK_DAYS):
            ids = days[key]
        else:
            sb = espn._get(base + "/scoreboard", {"dates": day.strftime("%Y%m%d")}, tries=2)
            if not sb:                                   # network problem: do not record this day as empty
                fails += 1
                if fails >= 5:
                    say("ESPN is not answering. Using the matches saved so far.")
                    break
                day += timedelta(days=1)
                continue
            fails = 0
            ids = []
            for e in sb.get("events", []):
                if not e["competitions"][0]["status"]["type"]["completed"]:
                    continue
                ids.append(e["id"])
                path = os.path.join(folder, f"{e['id']}.json")
                if not os.path.exists(path):
                    summary = espn._get(base + "/summary", {"event": e["id"]})
                    if not summary:
                        ids.pop()                         # try again next run
                        continue
                    with open(path, "w") as fh:
                        json.dump(asdict(espn.build_match(e, summary, key)), fh)
                    downloaded += 1
                    time.sleep(0.15)
            days[key] = ids
            time.sleep(0.1)
        if n % 30 == 0:
            say(f"  ...{n} of {total} days checked, {downloaded} new matches downloaded")
            json.dump(days, open(days_path, "w"))
        day += timedelta(days=1)
    json.dump(days, open(days_path, "w"))
    matches = []
    # the saved list of days is the source of truth, so a network problem never drops matches we already have
    ids_all = [i for k in sorted(days) if k >= start.isoformat() for i in days[k]]
    for i in dict.fromkeys(ids_all):
        d = _read(os.path.join(folder, f"{i}.json"), None)
        if d:
            matches.append(espn.match_from_dict(d))
    matches.sort(key=lambda m: (m.date, m.id))
    say(f"Season so far: {len(matches)} finished matches ({downloaded} downloaded this run).")
    return matches
