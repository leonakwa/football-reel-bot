"""The parts of the analysis video. Each part has a slide, the facts to narrate, a plain fallback text and a word weight.
A part is only built when the data for it exists (for example no xG segment if ESPN has no xG)."""
import analysis, render


def build(league, season, week, prev, feat, span, target_words):
    stats = analysis.weekly_stats(week)
    Pw, Ps, Pp = analysis.player_profiles(week), analysis.player_profiles(season), analysis.player_profiles(prev)
    wk_goals = {p["name"]: p["goals"] for p in Pw}
    wk_assists = {p["name"]: p["assists"] for p in Pw}
    segs = []

    def add(key, chapter, paint, facts, template, base):
        segs.append({"key": key, "chapter": chapter, "paint": paint, "facts": facts, "template": template, "base": base})

    # ---- intro
    sg = sum(m.hs + m.aws for m in season)
    add("intro", "Intro", lambda p: render.title_slide(p, league, span, "Season Stats", featured=feat),
        f"{league}. This week: {len(week)} matches and {stats['total_goals']} goals. "
        f"Season so far: {len(season)} matches and {sg} goals ({sg / max(1, len(season)):.2f} per match).",
        f"Welcome to the {league} stats review. {stats['total_goals']} goals this week, {sg} so far this season. "
        f"Here is who is leading the charts.", 40)

    # ---- season top scorers, with movement since last weekend
    rows, moves, ranks = analysis.with_movement(Ps, Pp, "goals")
    has_prev = bool(prev)
    if rows:
        before = analysis.rank_table(Pp, "goals")
        L = ["Season top scorers after this week's matches" + (" (movement is against the table before this week):" if has_prev else ":")]
        for (name, team, v), mv, rk in zip(rows, moves, ranks):
            L.append(f"{rk}. {name} ({team}): {v} goals" + (f", {analysis.move_words(mv)}" if has_prev else "") + f"; scored {wk_goals.get(name, 0)} this week")
        if before and has_prev:
            L.append(f"The leader before this week was {before[0][0]} with {before[0][2]} goals.")
        if len(rows) > 1:
            L.append(f"Gap between first and second: {rows[0][2] - rows[1][2]} goals.")
        add("season_scorers", "Season top scorers",
            lambda p, r=rows, m=moves, k=ranks: render.leaderboard_slide(p, league, "Top scorers: season so far", r, "goals", moves=m if has_prev else None, ranks=k),
            "\n".join(L),
            f"{rows[0][0]} of {rows[0][1]} leads the {league} scoring chart this season with {rows[0][2]} goals"
            + (f", followed by {rows[1][0]} on {rows[1][2]}." if len(rows) > 1 else "."), 150)

    # ---- this week's top scorers
    top_w = [(n, t, v) for n, t, v in stats["top_scorers"]]
    if top_w:
        L = ["Top scorers this week only: " + ", ".join(f"{n} ({t}) {v}" for n, t, v in top_w)]
        for n, k, t, lab in stats["multi_goal"][:4]:
            L.append(f"{n} scored {'a hat-trick' if k == 3 else 'a brace' if k == 2 else f'{k} goals'} in {lab}")
        add("week_scorers", "This week's scorers",
            lambda p, r=top_w: render.leaderboard_slide(p, league, "Top scorers: this week", r, "goals"),
            "\n".join(L), f"This week {top_w[0][0]} scored {top_w[0][2]}.", 90)

    # ---- season assists
    if sum(p["assists"] for p in Ps) >= 10 and sum(1 for p in Ps if p["assists"]) >= 3:
        rows_a, moves_a, ranks_a = analysis.with_movement(Ps, Pp, "assists")
        before = analysis.rank_table(Pp, "assists")
        L = ["Season top assist providers after this week's matches:"]
        for (name, team, v), mv, rk in zip(rows_a, moves_a, ranks_a):
            L.append(f"{rk}. {name} ({team}): {v} assists" + (f", {analysis.move_words(mv)}" if has_prev else "") + f"; {wk_assists.get(name, 0)} this week")
        if before and has_prev:
            L.append(f"The leader before this week was {before[0][0]} with {before[0][2]} assists.")
        add("season_assists", "Season top assists",
            lambda p, r=rows_a, m=moves_a, k=ranks_a: render.leaderboard_slide(p, league, "Top assists: season so far", r, "assists", moves=m if has_prev else None, ranks=k),
            "\n".join(L), f"{rows_a[0][0]} leads the assist chart with {rows_a[0][2]}.", 110)

    # ---- this week's assists
    if stats["assists_known"] >= 3 and len(stats["top_assists"]) >= 2:
        add("week_assists", "This week's assists",
            lambda p, r=stats["top_assists"]: render.leaderboard_slide(p, league, "Top assists: this week", r, "assists"),
            "Top assists this week only: " + ", ".join(f"{n} ({t}) {v}" for n, t, v in stats["top_assists"]),
            f"This week {stats['top_assists'][0][0]} led the assists.", 70)

    # ---- cards
    for kind, word, label in (("yellows", "yellow", "Yellow cards"), ("reds", "red", "Red cards")):
        cw, cs = analysis.team_cards(week, kind), analysis.team_cards(season, kind)
        if sum(cs.values()) == 0:
            continue
        use_week = sum(cw.values()) >= 3
        rows_c = analysis.counter_rows(cw if use_week else cs)
        title = f"{label} by team ({'this week' if use_week else 'season so far'})"
        L = [f"{label} this week by team: " + (", ".join(f"{t} {v}" for t, _, v in analysis.counter_rows(cw)) or "none"),
             f"{label} this season by team: " + ", ".join(f"{t} {v}" for t, _, v in analysis.counter_rows(cs, 5))]
        pc = analysis.player_cards(week, kind).most_common(3)
        if pc:
            L.append(f"Players with {word} cards this week: " + ", ".join(f"{p} ({t}) {n}" for (p, t), n in pc))
        add(f"{word}_cards", label, lambda p, r=rows_c, ti=title: render.leaderboard_slide(p, league, ti, r, "cards"),
            "\n".join(L), f"{rows_c[0][0]} had the most {word} cards with {rows_c[0][2]}.", 100 if kind == "yellows" else 80)

    # ---- expected goals
    xg = analysis.team_xg(week)
    if xg:
        rows_x = [(r["team"], "", r["xg"]) for r in xg[:7]]
        over, under = max(xg, key=lambda r: r["diff"]), min(xg, key=lambda r: r["diff"])
        L = ["Expected goals (xG) this week, by team:"] + [
            f"{r['team']}: xG {r['xg']} for and {r['xga']} against, scored {r['goals']} and conceded {r['conceded']}, goals minus xG {r['diff']:+.2f}"
            for r in xg[:8]]
        L.append(f"Biggest overperformer against xG: {over['team']} ({over['diff']:+.2f}). Biggest underperformer: {under['team']} ({under['diff']:+.2f}).")
        add("xg", "Expected goals (xG)",
            lambda p, r=rows_x: render.leaderboard_slide(p, league, "Expected goals (xG): this week", r, "xG"),
            "\n".join(L), f"{xg[0]['team']} had the highest xG this week with {xg[0]['xg']}.", 110)

    # ---- tackles
    tk = analysis.tackle_leaders(week)
    if tk:
        who = "Players" if tk["level"] == "player" else "Teams"
        add("tackles", f"Most {tk['label']}",
            lambda p, t=tk: render.leaderboard_slide(p, league, f"Most {t['label']}: this week", t["rows"], "tackles"),
            f"{who} with the most {tk['label']} this week: " + ", ".join(
                f"{n} ({t}) {v}" if t else f"{n} {v}" for n, t, v in tk["rows"]),
            f"{tk['rows'][0][0]} made the most {tk['label']} with {tk['rows'][0][2]}.", 100)

    # ---- team stat leaders
    tl = analysis.team_leaders(week)
    if len(tl) >= 2:
        add("team_stats", "Team stat leaders",
            lambda p, t=tl: render.breakdown_slide(p, league, "Team stat leaders: this week", [(f"Most {a}|{b}", c) for a, b, c in t]),
            "Team stat leaders this week: " + "; ".join(f"most {a}: {b} ({c})" for a, b, c in tl),
            "Here are the team stat leaders of the week.", 90)

    # ---- goal timing, how goals came, team attacks
    buckets, brk = analysis.timing_buckets(week), analysis.goal_breakdown(week)
    first, second = sum(v for _, v in buckets[:3]), sum(v for _, v in buckets[3:])
    add("timing", "When the goals came", lambda p: render.timing_slide(p, league, buckets),
        "Goals this week by minute: " + ", ".join(f"{a}: {b}" for a, b in buckets) + f". First half {first}, second half {second}.",
        f"{first} goals came in the first half and {second} in the second.", 90)
    items = [("Open-play goals", brk["open_play"]), ("Penalties", brk["penalties"]), ("Own goals", brk["own_goals"]),
             ("Late goals (80+ min)", brk["late"]), ("Braces or hat-tricks", len(stats["multi_goal"])), ("Goals per match", stats["avg_goals"])]
    add("breakdown", "How the goals came", lambda p: render.breakdown_slide(p, league, "How the goals came", items),
        f"This week: open play {brk['open_play']}, penalties {brk['penalties']}, own goals {brk['own_goals']}, after the 80th minute {brk['late']}, "
        f"braces or hat-tricks {len(stats['multi_goal'])}.", f"{brk['open_play']} goals came from open play.", 70)
    teams = analysis.team_attacks(week)
    add("teams", "Team attacks", lambda p: render.leaderboard_slide(p, league, "Highest scoring teams: this week", teams, "goals"),
        "Teams by goals scored this week: " + ", ".join(f"{t} {v}" for t, _, v in teams),
        f"{teams[0][0]} scored the most goals this week with {teams[0][2]}.", 70)
    outro = {"key": "outro", "chapter": "Outro", "paint": lambda p: render.outro_slide(p, league), "facts": "Ask viewers to subscribe.",
             "template": "Thanks for watching. Subscribe for a new stats review every week.", "base": 35}

    # ---- spotlight players: as many as the video length needs (3 to 6), placed after the week's scorers
    base = sum(s["base"] for s in segs) + outro["base"]
    n = 3
    while n < min(6, len(Pw)) and base + n * 90 < 0.9 * target_words:
        n += 1
    ranks_s = {name: rk for name, _, _, rk in analysis.rank_table(Ps, "goals")}
    by_season = {p["name"]: p for p in Ps}
    spots = []
    for i, p in enumerate(Pw[:n], 1):
        sp = by_season.get(p["name"], p)
        L = [f"{i}. {p['name']} ({p['team']}): this week {p['goals']} goals ({p['pens']} penalties), {p['assists']} assists"]
        for m, g in p["goal_events"]:
            L.append(f"   goal {g.minute} v {analysis.opponent(m, g.team)} (final {m.hs}-{m.aws})" + (", penalty" if g.kind == "pen" else "")
                     + (f", assisted by {g.assist}" if g.assist else ""))
        for m, g in p["assist_events"]:
            L.append(f"   assist {g.minute} for {g.scorer} v {analysis.opponent(m, g.team)} (final {m.hs}-{m.aws})")
        L.append(f"   season so far: {sp['goals']} goals, {sp['assists']} assists"
                 + (f", number {ranks_s[p['name']]} in the scoring chart" if p["name"] in ranks_s else ""))
        spots.append({"key": f"spotlight{i}", "chapter": f"Spotlight: {p['name']}",
                      "paint": (lambda path, p=p, i=i: render.spotlight_slide(path, league, p, i)),
                      "facts": "\n".join(L), "base": 90,
                      "template": f"{p['name']} of {p['team']} scored {p['goals']} and set up {p['assists']} this week."})
    at = next((i for i, s in enumerate(segs) if s["key"] == "week_scorers"), 0) + 1
    segs[at:at] = spots
    segs.append(outro)
    return segs
