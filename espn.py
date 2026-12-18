"""Data layer: finished matches from ESPN -> structured Match objects."""
import json, re, time, requests
from dataclasses import dataclass, field
from datetime import date, timedelta

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}"


@dataclass
class Goal:
    minute: str
    minute_num: int
    scorer: str
    team: str
    kind: str = "goal"          # goal | pen | og
    assist: str | None = None


@dataclass
class RedCard:
    minute: str
    minute_num: int
    player: str
    team: str


@dataclass
class Match:
    id: str
    date: str
    home: str
    away: str
    hs: int
    aws: int
    goals: list = field(default_factory=list)
    reds: list = field(default_factory=list)
    tags: list = field(default_factory=list)   # filled in by analysis.story_tags
    home_logo: str = ""
    away_logo: str = ""
    home_color: str = ""
    away_color: str = ""
    home_alt: str = ""
    away_alt: str = ""
    yellows: list = field(default_factory=list)       # RedCard objects used for yellow cards too (player, team, minute)
    team_stats: dict = field(default_factory=dict)    # {"home": {stat: number}, "away": {...}} from ESPN's box score
    player_stats: dict = field(default_factory=dict)  # {player: {"team": name, "stats": {stat: number}}}


def _get(url, params=None, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    return {}


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def _minute_num(s):
    m = re.match(r"\s*(\d+)", s or "")
    return int(m.group(1)) if m else 0


def _names(ev):
    out = []
    for p in ev.get("participants") or ev.get("athletesInvolved") or []:
        a = p.get("athlete", p)
        n = a.get("displayName") or a.get("fullName")
        if n:
            out.append(n)
    return out


def _kind(type_text):
    t = (type_text or "").lower()
    if "own goal" in t:
        return "og"
    if "penalty" in t:
        return "pen"
    return "goal"


_ASSIST = re.compile(r"Assisted by (.+?)(?: with | following | from | after | on |\.?\s*$)", re.I)
_SCORER = re.compile(r"^(?:Goal|Own Goal|Penalty)[^.]*\.\s*([^()]+?)\s*\(", re.I)


def _goal(ev):
    ty = (ev.get("type") or {}).get("text", "")
    text = ev.get("text") or ev.get("shortText") or ""
    clock = (ev.get("clock") or {}).get("displayValue", "")
    names = _names(ev)
    kind = _kind(ty)
    scorer = names[0] if names else None
    if not scorer:
        m = _SCORER.match(text)
        scorer = m.group(1).strip() if m else "Unknown player"
    assist = None
    m = _ASSIST.search(text)
    if m:
        assist = m.group(1).strip()
    elif kind == "goal" and len(names) > 1:
        assist = names[1]
    if kind == "og":
        assist = None
    team = (ev.get("team") or {}).get("displayName", "")
    return Goal(clock, _minute_num(clock), scorer, team, kind, assist)


def _red(ev):
    clock = (ev.get("clock") or {}).get("displayValue", "")
    names = _names(ev)
    team = (ev.get("team") or {}).get("displayName", "")
    return RedCard(clock, _minute_num(clock), names[0] if names else "Unknown player", team)


def _logo(team):
    if team.get("logo"):
        return team["logo"]
    for lg in team.get("logos") or []:
        if lg.get("href"):
            return lg["href"]
    return ""


def _hex(team, key):
    v = (team.get(key) or "").strip().lstrip("#")
    return v if len(v) == 6 and all(c in "0123456789abcdefABCDEF" for c in v) else ""


def _num(v):
    try:
        return float(str(v).replace("%", "").replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _team_stats(summary, m):
    out = {"home": {}, "away": {}}
    for t in (summary.get("boxscore") or {}).get("teams", []):
        side = t.get("homeAway")
        if side not in out:
            name = (t.get("team") or {}).get("displayName")
            side = "home" if name == m.home else "away" if name == m.away else None
        if not side:
            continue
        for s in t.get("statistics", []):
            v = _num(s.get("displayValue", s.get("value")))
            if s.get("name") and v is not None:
                out[side][s["name"]] = v
    return out


def _player_stats(summary):
    out = {}
    for r in summary.get("rosters") or []:
        team = (r.get("team") or {}).get("displayName", "")
        for it in r.get("roster") or []:
            a = it.get("athlete") or {}
            name = a.get("displayName") or a.get("fullName")
            if not name:
                continue
            rec = {"team": team, "stats": {}}
            for s in it.get("stats") or []:
                v = _num(s.get("value", s.get("displayValue")))
                if s.get("name") and v is not None:
                    rec["stats"][s["name"]] = v
            out[name] = rec
    return out


def build_match(e, summary, d):
    """One finished ESPN event (scoreboard entry + summary) -> Match."""
    c = e["competitions"][0]
    t = {x["homeAway"]: x for x in c["competitors"]}
    m = Match(
        id=e["id"], date=(e.get("date") or d)[:10],
        home=t["home"]["team"]["displayName"], away=t["away"]["team"]["displayName"],
        hs=_int(t["home"].get("score")), aws=_int(t["away"].get("score")),
        home_logo=_logo(t["home"]["team"]), away_logo=_logo(t["away"]["team"]),
        home_color=_hex(t["home"]["team"], "color"), away_color=_hex(t["away"]["team"], "color"),
        home_alt=_hex(t["home"]["team"], "alternateColor"), away_alt=_hex(t["away"]["team"], "alternateColor"))
    for ev in summary.get("keyEvents", []):
        ty = ((ev.get("type") or {}).get("text") or "").lower()
        if ev.get("scoringPlay"):
            m.goals.append(_goal(ev))
        elif "red card" in ty:
            m.reds.append(_red(ev))
        elif "yellow card" in ty:
            m.yellows.append(_red(ev))
    if not m.goals and m.hs + m.aws > 0:       # fallback: scoreboard details
        for ev in c.get("details", []):
            if ev.get("scoringPlay"):
                m.goals.append(_goal(ev))
    m.goals.sort(key=lambda g: g.minute_num)   # stable, keeps ESPN order for ties
    m.team_stats = _team_stats(summary, m)
    m.player_stats = _player_stats(summary)
    return m


def fetch_matches(slug, days, dump_dir=None):
    """Finished matches from the last `days` days (plus today), oldest first."""
    base = BASE.format(slug=slug)
    matches, seen = [], set()
    for i in range(days, -1, -1):
        d = (date.today() - timedelta(days=i)).strftime("%Y%m%d")
        sb = _get(base + "/scoreboard", {"dates": d})
        for e in sb.get("events", []):
            c = e["competitions"][0]
            if not c["status"]["type"]["completed"] or e["id"] in seen:
                continue
            seen.add(e["id"])
            summary = _get(base + "/summary", {"event": e["id"]})
            if dump_dir:   # raw JSON for debugging field names
                with open(f"{dump_dir}/{e['id']}.json", "w") as fh:
                    json.dump({"competition": c, "summary": summary}, fh, indent=1)
            matches.append(build_match(e, summary, d))
            time.sleep(0.3)
    return matches


def match_from_dict(d):
    d = dict(d)
    d["goals"] = [Goal(**g) for g in d.get("goals", [])]
    d["reds"] = [RedCard(**r) for r in d.get("reds", [])]
    d["yellows"] = [RedCard(**r) for r in d.get("yellows", [])]
    return Match(**d)


def load_matches(path):
    """Load matches from a JSON file (used for offline tests)."""
    return [match_from_dict(d) for d in json.load(open(path))]


STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings"


def fetch_standings(slug):
    """ESPN's official table as {team: {"p": played, "pts": points}}, or {} if unavailable. Used to catch point deductions."""
    data = _get(STANDINGS.format(slug=slug), tries=2)
    out = {}
    try:
        for child in (data.get("children") or [data]):
            for ent in ((child.get("standings") or {}).get("entries") or []):
                name = (ent.get("team") or {}).get("displayName")
                st = {s.get("name"): s.get("value") for s in ent.get("stats", [])}
                if name and st.get("points") is not None and st.get("gamesPlayed") is not None:
                    out[name] = {"p": int(st["gamesPlayed"]), "pts": int(st["points"])}
    except (AttributeError, TypeError, ValueError):
        return {}
    return out
