"""Turns a list of matches into the facts the video talks about. Everything here is computed from data."""
from collections import Counter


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
