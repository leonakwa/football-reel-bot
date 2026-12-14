"""Narration for the weekly goal-scorer analysis video (Gemini, with a plain template fallback)."""
import config
import script_writer
from analysis import opponent, label


def player_facts(p, rank):
    L = [f"{rank}. {p['name']} ({p['team']}): {p['goals']} goals ({p['pens']} penalties), {p['assists']} assists"]
    for m, g in p["goal_events"]:
        extra = ", penalty" if g.kind == "pen" else ""
        extra += f", assisted by {g.assist}" if g.assist else ""
        L.append(f"   goal {g.minute} v {opponent(m, g.team)} (final {m.hs}-{m.aws}){extra}")
    for m, g in p["assist_events"]:
        L.append(f"   assist {g.minute} for {g.scorer} v {opponent(m, g.team)} (final {m.hs}-{m.aws})")
    return "\n".join(L)


def week_facts(stats, players, buckets, brk, teams):
    first = sum(v for (lab, v) in buckets[:3])
    second = sum(v for (lab, v) in buckets[3:])
    L = [f"{stats['matches']} matches, {stats['total_goals']} goals ({stats['avg_goals']} per match).",
         "Top scorers: " + ", ".join(f"{p['name']} ({p['team']}) {p['goals']}" for p in
                                      sorted(players, key=lambda p: (-p["goals"], -p["assists"], p["name"]))[:8] if p["goals"]),
         "Top assists: " + (", ".join(f"{n} ({t}) {v}" for n, t, v in stats["top_assists"]) or "none"),
         "Most goal involvements (goals + assists): " + ", ".join(
             f"{p['name']} {p['goals']}+{p['assists']}" for p in players[:6]),
         "Goals by minute: " + ", ".join(f"{lab}: {v}" for lab, v in buckets) +
         f". First half {first}, second half {second}.",
         f"Open play {brk['open_play']}, penalties {brk['penalties']}, own goals {brk['own_goals']}, "
         f"after the 80th minute {brk['late']}.",
         "Teams by goals scored: " + ", ".join(f"{t} {v}" for t, _, v in teams),
         "Braces and hat-tricks: " + ("; ".join(f"{n} {k} goals ({lab})" for n, k, t, lab in stats["multi_goal"]) or "none")]
    return "\n".join(L)


def word_plan(n_spot, has_assists, has_invol):
    target = int(config.TARGET_MINUTES * config.WORDS_PER_MIN)
    fixed = 45 + 140 + (140 if has_assists else 0) + (110 if has_invol else 0) + 140 + 110 + 130 + 40
    per = max(80, min(170, (target - fixed) // max(1, n_spot)))
    return {"target": target, "per_spot": per}


def build_prompt(league, stats, players, spot, buckets, brk, teams, plan, has_assists, has_invol):
    spots = "\n".join(player_facts(p, i) for i, p in enumerate(spot, 1))
    return f"""You are the narrator of a football YouTube channel called {config.CHANNEL}.
Write the spoken script of a weekly goal-scorer analysis video for the {league}.
Return ONLY JSON in this exact shape:
{{"intro": "...", "scorers": "...", "spotlights": ["..."], "assists": "...", "involvements": "...", "timing": "...", "breakdown": "...", "teams": "...", "outro": "..."}}

Rules:
- "spotlights" has exactly {len(spot)} items, one per player in the SPOTLIGHT list, same order, about {plan['per_spot']} words each:
  their goals and assists with minutes and opponents, how they scored, and what it says about their week.
- "intro" about 45 words. "scorers" about 140 words: who led the scoring race this week and how close it was.
- "assists" about 140 words{'' if has_assists else ' (empty string, assist data is missing)'}.
- "involvements" about 110 words, the players with the most goals plus assists{'' if has_invol else ' (empty string)'}.
- "timing" about 140 words: when goals came, first half against second half, late goals.
- "breakdown" about 110 words: open play against penalties and own goals, and braces or hat-tricks.
- "teams" about 130 words: which teams scored the most. "outro" about 40 words and asks viewers to subscribe.
- Use ONLY the facts below. Never invent statistics, injuries, quotes, positions, transfers, season totals or earlier weeks.
  If an assist is not listed, do not name one.
- Plain spoken English. No emojis, no markdown, no stage directions.

SPOTLIGHT PLAYERS:
{spots}

WEEK FACTS:
{week_facts(stats, players, buckets, brk, teams)}"""


def template(league, stats, players, spot, buckets, brk, teams):
    top = sorted(players, key=lambda p: (-p["goals"], -p["assists"], p["name"]))
    best = max(buckets, key=lambda b: b[1])
    return {
        "intro": f"Welcome to the {league} goal analysis for the week. {stats['total_goals']} goals in "
                 f"{stats['matches']} matches. Let's look at who scored them.",
        "scorers": "The top scorers this week were " + ", ".join(
            f"{p['name']} with {p['goals']}" for p in top[:5] if p["goals"]) + ".",
        "spotlights": [f"{p['name']} of {p['team']} scored {p['goals']} and set up {p['assists']}." for p in spot],
        "assists": "The top assist providers were " + ", ".join(
            f"{n} with {v}" for n, t, v in stats["top_assists"][:5]) + "." if stats["top_assists"] else "",
        "involvements": "Most goal involvements: " + ", ".join(
            f"{p['name']} with {p['goals'] + p['assists']}" for p in players[:5]) + ".",
        "timing": f"The busiest period was minutes {best[0]} with {best[1]} goals.",
        "breakdown": f"{brk['open_play']} goals came from open play, {brk['penalties']} from penalties "
                     f"and {brk['own_goals']} were own goals.",
        "teams": "The highest scoring teams were " + ", ".join(f"{t} with {v}" for t, _, v in teams[:5]) + ".",
        "outro": "Thanks for watching. Subscribe for a new analysis every week."}


def make_script(league, stats, players, spot, buckets, brk, teams, has_assists, has_invol):
    plan = word_plan(len(spot), has_assists, has_invol)
    got = script_writer.call_gemini(build_prompt(league, stats, players, spot, buckets, brk, teams, plan,
                                                 has_assists, has_invol))
    base = template(league, stats, players, spot, buckets, brk, teams)
    if not got:
        return base, plan
    out = {}
    for k in ("intro", "scorers", "assists", "involvements", "timing", "breakdown", "teams", "outro"):
        v = got.get(k)
        out[k] = v.strip() if isinstance(v, str) and v.strip() else base[k]
    sp = got.get("spotlights") if isinstance(got.get("spotlights"), list) else []
    out["spotlights"] = [str(sp[i]).strip() if i < len(sp) and str(sp[i]).strip() else base["spotlights"][i]
                         for i in range(len(spot))]
    return out, plan
