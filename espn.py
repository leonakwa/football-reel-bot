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
            t = {x["homeAway"]: x for x in c["competitors"]}
            m = Match(
                id=e["id"], date=(e.get("date") or d)[:10],
                home=t["home"]["team"]["displayName"], away=t["away"]["team"]["displayName"],
                hs=_int(t["home"].get("score")), aws=_int(t["away"].get("score")),
                home_logo=_logo(t["home"]["team"]), away_logo=_logo(t["away"]["team"]),
                home_color=_hex(t["home"]["team"], "color"), away_color=_hex(t["away"]["team"], "color"),
                home_alt=_hex(t["home"]["team"], "alternateColor"), away_alt=_hex(t["away"]["team"], "alternateColor"))
            summary = _get(base + "/summary", {"event": e["id"]})
            if dump_dir:   # raw JSON for debugging field names
                with open(f"{dump_dir}/{e['id']}.json", "w") as fh:
                    json.dump({"competition": c, "summary": summary}, fh, indent=1)
            for ev in summary.get("keyEvents", []):
                ty = ((ev.get("type") or {}).get("text") or "").lower()
                if ev.get("scoringPlay"):
                    m.goals.append(_goal(ev))
                elif "red card" in ty:
                    m.reds.append(_red(ev))
            if not m.goals and m.hs + m.aws > 0:       # fallback: scoreboard details
                for ev in c.get("details", []):
                    if ev.get("scoringPlay"):
                        m.goals.append(_goal(ev))
            m.goals.sort(key=lambda g: g.minute_num)   # stable, keeps ESPN order for ties
            matches.append(m)
            time.sleep(0.3)
    return matches


def load_matches(path):
    """Load matches from a JSON file (used for offline tests)."""
    out = []
    for d in json.load(open(path)):
        d["goals"] = [Goal(**g) for g in d.get("goals", [])]
        d["reds"] = [RedCard(**r) for r in d.get("reds", [])]
        out.append(Match(**d))
    return out
