"""Turns a list of matches into the facts the video talks about. Everything here is computed from data."""
from collections import Counter
from datetime import timedelta


def label(m):
    return f"{m.home} {m.hs}-{m.aws} {m.away}"


def goal_sides(m):
    """'home'/'away' for every goal, or None when the data can't be trusted (score doesn't add up)."""
    if not m.goals:
        return [] if m.hs + m.aws == 0 else None
    if len(m.goals) != m.hs + m.aws:
        return None
    for flip_og in (True, False):          # ESPN may list an own goal under either team
        sides, h, a, ok = [], 0, 0, True
        for g in m.goals:
            if g.team == m.home:
                s = "home"
            elif g.team == m.away:
                s = "away"
            else:
                ok = False
                break
            if g.kind == "og" and flip_og:
                s = "away" if s == "home" else "home"
            sides.append(s)
            h += s == "home"
            a += s == "away"
        if ok and (h, a) == (m.hs, m.aws):
            return sides
    return None


def story_tags(m):
    """Short factual notes about one match (comeback, late winner, red card...)."""
    tags = []
    diff = abs(m.hs - m.aws)
    winner = "home" if m.hs > m.aws else "away" if m.aws > m.hs else None
    wname = m.home if winner == "home" else m.away if winner == "away" else None
    if m.hs + m.aws == 0:
        tags.append("Goalless draw.")
    if diff >= 3:
        tags.append(f"{wname} won by {diff} goals.")
    if winner and min(m.hs, m.aws) == 0 and m.hs + m.aws > 0:
        tags.append(f"{wname} kept a clean sheet.")
    sides = goal_sides(m)
    if sides:
        h = a = 0
        trailed = {"home": False, "away": False}
        for s in sides:
            h += s == "home"
            a += s == "away"
            if h > a:
                trailed["away"] = True
            if a > h:
                trailed["home"] = True
        if winner and trailed[winner]:
            tags.append(f"{wname} came from behind to win.")
        last = m.goals[-1]
        before = sides[:-1]
        if winner and sides[-1] == winner and before.count("home") == before.count("away") \
                and last.minute_num >= 80:
            og = " (own goal)" if last.kind == "og" else ""
            tags.append(f"Late winner: {last.scorer}{og} at {last.minute}.")
    if m.goals and 0 < m.goals[0].minute_num <= 5:
        g = m.goals[0]
        tags.append(f"Early opener: {g.scorer} at {g.minute}.")
    for r in m.reds:
        tags.append(f"Red card: {r.player} ({r.team}) at {r.minute}.")
    return tags


def _top(counter, teams, n=8):
    rows = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
    return [(name, teams.get(name, ""), v) for name, v in rows]


def weekly_stats(matches):
    for m in matches:
        m.tags = story_tags(m)
    scorers, assists, teams = Counter(), Counter(), {}
    multi, late, all_goals, assisted = [], [], [], 0
    for m in matches:
        per = Counter()
        for g in m.goals:
            if g.kind == "og":
                continue
            scorers[g.scorer] += 1
            per[g.scorer] += 1
            teams[g.scorer] = g.team
            all_goals.append((g, m))
            if g.assist:
                assists[g.assist] += 1
                assisted += 1
            if g.minute_num >= 80:
                late.append((g, m))
        for name, n in per.items():
            if n >= 2:
                multi.append((name, n, teams.get(name, ""), label(m)))
    # who set up goals is usually from the other players' team; look up their team where we know it
    assist_teams = {}
    for g, m in all_goals:
        if g.assist:
            assist_teams[g.assist] = g.team
    n = len(matches)
    total = sum(m.hs + m.aws for m in matches)
    timed = [(g, m) for g, m in all_goals if g.minute_num > 0]
    fastest = min(timed, key=lambda x: x[0].minute_num) if timed else None
    big = max(matches, key=lambda m: (abs(m.hs - m.aws), m.hs + m.aws)) if matches else None
    high = max(matches, key=lambda m: m.hs + m.aws) if matches else None
    return {
        "matches": n, "total_goals": total, "avg_goals": round(total / n, 2) if n else 0,
        "draws": sum(m.hs == m.aws for m in matches),
        "clean_sheets": sum((m.hs == 0) + (m.aws == 0) for m in matches),
        "top_scorers": _top(scorers, teams),
        "top_assists": _top(assists, assist_teams),
        "assists_known": assisted,
        "multi_goal": sorted(multi, key=lambda x: (-x[1], x[0])),
        "late_goals": [(g.minute, g.scorer, g.team, label(m)) for g, m in late],
        "fastest": (fastest[0].minute, fastest[0].scorer, fastest[0].team, label(fastest[1])) if fastest else None,
        "biggest_win": label(big) if big and abs(big.hs - big.aws) >= 2 else None,
        "highest_scoring": label(high) if high and high.hs + high.aws >= 4 else None,
        "reds": [(r.player, r.team, r.minute, label(m)) for m in matches for r in m.reds],
    }


def highlight_lines(s):
    """Short bullet lines for the highlights slide and the highlights narration."""
    out = []
    for name, n, team, lab in s["multi_goal"][:4]:
        word = {2: "a brace", 3: "a hat-trick"}.get(n, f"{n} goals")
        out.append(f"{name} ({team}) scored {word} in {lab}")
    if s["fastest"]:
        mn, who, team, lab = s["fastest"]
        out.append(f"Fastest goal: {who} at {mn} in {lab}")
    if s["late_goals"]:
        out.append(f"{len(s['late_goals'])} goals came after the 80th minute")
    if s["biggest_win"]:
        out.append(f"Biggest win: {s['biggest_win']}")
    if s["highest_scoring"]:
        out.append(f"Most goals in one match: {s['highest_scoring']}")
    for who, team, mn, lab in s["reds"][:3]:
        out.append(f"Red card: {who} ({team}) at {mn} in {lab}")
    return out


# ---------- goal-scorer analysis ----------
BUCKETS = [("1-15", 1, 15), ("16-30", 16, 30), ("31-45", 31, 45), ("46-60", 46, 60), ("61-75", 61, 75), ("76-90+", 76, 999)]


def opponent(m, team):
    if team == m.home:
        return m.away
    if team == m.away:
        return m.home
    return ""


def player_profiles(matches):
    """Every player who scored or assisted, best goal involvements first."""
    P = {}

    def get(name, team):
        p = P.setdefault(name, {"name": name, "team": team, "goals": 0, "pens": 0, "assists": 0,
                                "goal_events": [], "assist_events": []})
        if team and not p["team"]:
            p["team"] = team
        return p
    for m in matches:
        for g in m.goals:
            if g.kind == "og":
                continue
            p = get(g.scorer, g.team)
            p["goals"] += 1
            p["pens"] += g.kind == "pen"
            p["goal_events"].append((m, g))
            if g.assist:
                q = get(g.assist, g.team)
                q["assists"] += 1
                q["assist_events"].append((m, g))
    return sorted(P.values(), key=lambda p: (-(p["goals"] + p["assists"]), -p["goals"], p["name"]))


def timing_buckets(matches):
    counts = [0] * len(BUCKETS)
    for m in matches:
        for g in m.goals:
            if g.minute_num <= 0:
                continue
            for i, (_, lo, hi) in enumerate(BUCKETS):
                if lo <= g.minute_num <= hi:
                    counts[i] += 1
                    break
    return [(BUCKETS[i][0], counts[i]) for i in range(len(BUCKETS))]


def goal_breakdown(matches):
    goals = [g for m in matches for g in m.goals]
    return {
        "open_play": sum(g.kind == "goal" for g in goals),
        "penalties": sum(g.kind == "pen" for g in goals),
        "own_goals": sum(g.kind == "og" for g in goals),
        "late": sum(g.minute_num >= 80 and g.kind != "og" for g in goals),
        "total": len(goals),
    }


def team_attacks(matches, n=7):
    from collections import Counter
    c = Counter()
    for m in matches:
        c[m.home] += m.hs
        c[m.away] += m.aws
    rows = sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
    return [(t, "", v) for t, v in rows]


# ---------- season analysis ----------
def split_window(matches, ref, days):
    """(this week's matches, everything before the week) for a window of `days` days ending on ref."""
    start = (ref - timedelta(days=days)).isoformat()
    return [m for m in matches if m.date >= start], [m for m in matches if m.date < start]


def rank_table(players, key):
    """[(name, team, value, rank)]: highest first, players on the same value share a rank. Only values above 0."""
    rows = sorted([p for p in players if p[key] > 0], key=lambda p: (-p[key], p["name"]))
    out, prev, rank = [], None, 0
    for i, p in enumerate(rows, 1):
        if p[key] != prev:
            rank, prev = i, p[key]
        out.append((p["name"], p["team"], p[key], rank))
    return out


def with_movement(now_players, before_players, key, n=7):
    """Top n of the season table, and how each player moved since the table before this week.
    Returns rows [(name, team, value)], moves ["▲2", "▼1", "=", "NEW"], ranks [1, 2, 2, ...]."""
    now = rank_table(now_players, key)[:n]
    before = {name: rank for name, _, _, rank in rank_table(before_players, key)}
    rows, moves, ranks = [], [], []
    for name, team, v, rank in now:
        b = before.get(name)
        rows.append((name, team, v))
        ranks.append(rank)
        moves.append("NEW" if b is None else f"▲{b - rank}" if b > rank else f"▼{rank - b}" if b < rank else "=")
    return rows, moves, ranks


def move_words(move):
    if move == "NEW":
        return "new in the table this week"
    if move == "=":
        return "same place as last weekend"
    n = int(move[1:])
    return f"{'up' if move[0] == '▲' else 'down'} {n} place{'s' if n != 1 else ''} since last weekend"


def team_cards(matches, kind):
    """Cards per team. kind is 'yellows' or 'reds'. Uses the match events, or the box score if events are missing."""
    c = Counter()
    stat = "yellowCards" if kind == "yellows" else "redCards"
    for m in matches:
        events = getattr(m, kind)
        if events:
            for r in events:
                if r.team:
                    c[r.team] += 1
        else:
            for side, team in (("home", m.home), ("away", m.away)):
                v = (m.team_stats.get(side) or {}).get(stat)
                if v:
                    c[team] += int(v)
    return c


def player_cards(matches, kind):
    c = Counter()
    for m in matches:
        for r in getattr(m, kind):
            c[(r.player, r.team)] += 1
    return c


def counter_rows(counter, n=7):
    return [(t, "", v) for t, v in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]


def _find_key(keys, wanted):
    low = {k.lower(): k for k in keys}
    for w in wanted:
        for lk, k in low.items():
            if w in lk:
                return k
    return None


XG_KEYS = ["expectedgoals", "xgoals", "xg"]
TACKLE_WON = ["tackleswon", "effectivetackles", "wontackles"]
TACKLE_ANY = ["totaltackles", "tackles"]


def team_metric(matches, wanted, exclude=("pct", "against", "conceded")):
    """Total of one team stat per team, picking whichever ESPN stat name matches. None if no data."""
    keys = set()
    for m in matches:
        for side in ("home", "away"):
            keys |= set((m.team_stats.get(side) or {}).keys())
    key = _find_key({k for k in keys if not any(x in k.lower() for x in exclude)}, wanted)
    if not key:
        return None
    tot, have = Counter(), 0
    for m in matches:
        got = False
        for side, team in (("home", m.home), ("away", m.away)):
            v = (m.team_stats.get(side) or {}).get(key)
            if v is not None:
                tot[team] += v
                got = True
        have += got
    return {"key": key, "totals": tot, "coverage": have / len(matches) if matches else 0}


def team_xg(matches):
    """Expected goals for and against, with goals scored, per team (this week). None if ESPN has no xG for most matches."""
    mt = team_metric(matches, XG_KEYS)
    if not mt or mt["coverage"] < 0.5:
        return None
    f, a, gf, ga = Counter(), Counter(), Counter(), Counter()
    for m in matches:
        h, w = (m.team_stats.get("home") or {}).get(mt["key"]), (m.team_stats.get("away") or {}).get(mt["key"])
        if h is None or w is None:
            continue
        f[m.home] += h; a[m.home] += w; gf[m.home] += m.hs; ga[m.home] += m.aws
        f[m.away] += w; a[m.away] += h; gf[m.away] += m.aws; ga[m.away] += m.hs
    rows = [{"team": t, "xg": round(f[t], 2), "xga": round(a[t], 2), "goals": gf[t], "conceded": ga[t],
             "diff": round(gf[t] - f[t], 2)} for t in f]
    return sorted(rows, key=lambda r: (-r["xg"], r["team"]))


def tackle_leaders(matches, n=7):
    """Most tackles won this week: players if ESPN has player tackle data, otherwise teams. None if neither."""
    keys = set()
    for m in matches:
        for rec in m.player_stats.values():
            keys |= set(rec.get("stats", {}))
    keys = {k for k in keys if "pct" not in k.lower()}
    key = _find_key(keys, TACKLE_WON) or _find_key(keys, TACKLE_ANY)
    if key:
        label = "tackles won" if _find_key({key}, TACKLE_WON) else "tackles"
        tot, team_of = Counter(), {}
        for m in matches:
            for name, rec in m.player_stats.items():
                v = rec.get("stats", {}).get(key)
                if v:
                    tot[name] += v
                    team_of[name] = rec.get("team", "")
        rows = [(nme, team_of[nme], int(v)) for nme, v in sorted(tot.items(), key=lambda kv: (-kv[1], kv[0]))[:n]]
        if len(rows) >= 3:
            return {"label": label, "rows": rows, "level": "player"}
    mt = team_metric(matches, TACKLE_WON) or team_metric(matches, TACKLE_ANY)
    if mt and mt["coverage"] >= 0.5:
        label = "tackles won" if _find_key({mt["key"]}, TACKLE_WON) else "tackles"
        return {"label": label, "rows": [(t, "", int(v)) for t, v in sorted(mt["totals"].items(), key=lambda kv: (-kv[1], kv[0]))[:n]],
                "level": "team"}
    return None


TEAM_LEADERS = [("shots", ["totalshots"], "sum"), ("shots on target", ["shotsontarget"], "sum"),
                ("possession", ["possessionpct"], "avg"), ("saves", ["saves"], "sum"),
                ("fouls", ["foulscommitted", "fouls"], "sum"), ("corners", ["woncorners", "corners"], "sum")]


def team_leaders(matches):
    """[(label, team, value text)]: which team led each stat this week, for the stats ESPN provides."""
    out = []
    for label, wanted, how in TEAM_LEADERS:
        mt = team_metric(matches, wanted, exclude=("against", "conceded") if how == "avg" else ("pct", "against", "conceded"))
        if not mt or mt["coverage"] < 0.5 or not mt["totals"]:
            continue
        vals = dict(mt["totals"])
        if how == "avg":
            n = Counter()
            for m in matches:
                for side, team in (("home", m.home), ("away", m.away)):
                    if (m.team_stats.get(side) or {}).get(mt["key"]) is not None:
                        n[team] += 1
            vals = {t: v / n[t] for t, v in vals.items() if n[t]}
        team = max(vals, key=lambda t: (vals[t], t))
        out.append((label, team, f"{vals[team]:.0f}%" if how == "avg" else f"{vals[team]:.0f}"))
    return out


# ---------- league table ----------
def league_table(matches):
    """Standings from results: 3 points for a win, 1 for a draw; sorted by points, goal difference, goals scored."""
    t = {}
    for m in matches:
        for team, gf, ga in ((m.home, m.hs, m.aws), (m.away, m.aws, m.hs)):
            r = t.setdefault(team, {"team": team, "p": 0, "w": 0, "d": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0, "adj": 0})
            r["p"] += 1
            r["gf"] += gf
            r["ga"] += ga
            if gf > ga:
                r["w"] += 1
                r["pts"] += 3
            elif gf == ga:
                r["d"] += 1
                r["pts"] += 1
            else:
                r["l"] += 1
    for r in t.values():
        r["gd"] = r["gf"] - r["ga"]
    rows = sorted(t.values(), key=lambda r: (-r["pts"], -r["gd"], -r["gf"], r["team"]))
    for i, r in enumerate(rows, 1):
        r["pos"] = i
    return rows


def apply_official(rows, official):
    """Use ESPN's official points where they differ (point deductions). Only when its played counts match our results."""
    notes = []
    if not official or {r["team"] for r in rows} - set(official):
        return rows, notes
    if any(official[r["team"]]["p"] != r["p"] for r in rows):
        return rows, notes                                   # the official table is out of step with our results
    for r in rows:
        diff = official[r["team"]]["pts"] - r["pts"]
        if diff:
            r["pts"] += diff
            r["adj"] = diff
            notes.append(f"{r['team']} have {abs(diff)} point{'s' if abs(diff) != 1 else ''} "
                         f"{'added' if diff > 0 else 'deducted'} in the official table")
    if notes:
        rows.sort(key=lambda r: (-r["pts"], -r["gd"], -r["gf"], r["team"]))
        for i, r in enumerate(rows, 1):
            r["pos"] = i
    return rows, notes


def table_with_movement(season_matches, before_matches, official=None):
    """(rows, notes): the table after this week, each row with a 'move' (▲2, ▼1, =) against the table before this week."""
    rows, notes = apply_official(league_table(season_matches), official)
    prev = {r["team"]: r["pos"] for r in league_table(before_matches)} if before_matches else {}
    for r in rows:
        b = prev.get(r["team"])
        r["move"] = "" if b is None else f"▲{b - r['pos']}" if b > r["pos"] else f"▼{r['pos'] - b}" if b < r["pos"] else "="
    return rows, notes


def table_facts(rows, notes):
    """(facts text for the narration, plain fallback for the top slide, plain fallback for the bottom slide)."""
    n = len(rows)

    def line(r):
        mv = move_words(r["move"]).replace(" since last weekend", "") if r["move"] else ""
        return f"{r['pos']}. {r['team']}: {r['p']} played, {r['pts']} points, goal difference {r['gd']:+d}" + (f", {mv}" if mv else "")
    L = ["League table after this week's matches (movement is against the table before this week):"]
    L += [line(r) for r in rows[:10]]
    if n > 10:
        L += ["...", ] + [line(r) for r in rows[-4:]]
    if n > 1:
        L.append(f"Gap between first and second: {rows[0]['pts'] - rows[1]['pts']} points.")
    if n > 4:
        L.append(f"Points between the team in position {n - 3} and the team in position {n - 2}: {rows[n - 4]['pts'] - rows[n - 3]['pts']}.")
        L.append("Bottom three: " + ", ".join(f"{r['team']} ({r['pts']})" for r in rows[-3:]))
    L += notes
    top = f"{rows[0]['team']} lead the table with {rows[0]['pts']} points" + (
        f", {rows[0]['pts'] - rows[1]['pts']} clear of {rows[1]['team']}." if n > 1 and rows[0]['pts'] != rows[1]['pts'] else ".")
    bottom = "At the bottom of the table are " + ", ".join(r["team"] for r in rows[-3:]) + "." if n > 3 else ""
    return "\n".join(L), top, bottom
