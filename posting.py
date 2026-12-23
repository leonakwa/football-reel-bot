"""Title options, tags, hashtags and the YouTube description, built from the video's own data (no AI guessing)."""
from collections import Counter
import config

HASHTAGS = {
    "eng.1": ["#PremierLeague", "#EPL"], "esp.1": ["#LaLiga"], "ger.1": ["#Bundesliga"], "ita.1": ["#SerieA"],
    "fra.1": ["#Ligue1"], "uefa.champions": ["#ChampionsLeague", "#UCL"], "ksa.1": ["#SaudiProLeague", "#SPL"],
    "eng.fa": ["#FACup"], "eng.league_cup": ["#CarabaoCup"], "esp.copa_del_rey": ["#CopaDelRey"],
    "ger.dfb_pokal": ["#DFBPokal"], "fra.coupe_de_france": ["#CoupeDeFrance"], "ita.coppa_italia": ["#CoppaItalia"]}


def season_label(d):
    start = d.year if d.month >= 7 else d.year - 1
    return f"{start}/{str(start + 1)[-2:]}"


def matchweek(table_rows):
    """The round the league is on: the most common number of games played among the teams."""
    if not table_rows:
        return None
    return Counter(r["p"] for r in table_rows).most_common(1)[0][0]


def nice_span(span):
    """'2026-12-12 to 2026-12-14' -> '12-14 Dec 2026'."""
    from datetime import date
    parts = [date.fromisoformat(x.strip()) for x in span.split(" to ")]
    a, b = parts[0], parts[-1]
    if a == b:
        return f"{a.day} {a:%b %Y}"
    return f"{a.day}-{b.day} {b:%b %Y}" if (a.month, a.year) == (b.month, b.year) else f"{a.day} {a:%b} - {b.day} {b:%b %Y}"


def titles(league, kind, mw, season, span, has_table):
    when = season if mw else nice_span(span)
    base = f"{league} Matchweek {mw}" if mw else f"{league} Weekly"
    if kind == "recap":
        t = [f"{base} Recap: All Results, Goals, Assists" + (" & League Table" if has_table else "") + f" ({when})",
             f"{base} | Every Goal & Assist" + (" + Table Moves" if has_table else "") + f" | {when}",
             f"{base}: Results, Top Scorers" + (" & Who Moved in the Table" if has_table else " & Assists")]
    else:
        wk = f"Matchweek {mw}" if mw else nice_span(span)
        t = [f"{league} Stats Review: Top Scorers, Assists & Cards ({wk}, {season})",
             f"{league} {season} Top Scorer Race: Who Moved Up After {wk}?",
             f"{base} Stats: Season Top Scorers, Assists, Cards & More"]
    return [x if len(x) <= 100 else x[:99].rstrip() + "\u2026" for x in t]


def hashtags(slug, league, kind, mw):
    base = HASHTAGS.get(slug) or ["#" + "".join(w.capitalize() for w in league.replace("&", "").split())]
    return base + (["#FootballRecap"] if kind == "recap" else ["#FootballStats"]) + ([f"#Matchweek{mw}"] if mw else [])


def tags(league, kind, mw, season):
    lg = league.lower()
    t = [lg, f"{lg} results" if kind == "recap" else f"{lg} top scorers", f"{lg} table",
         "football recap" if kind == "recap" else "football stats", "football", "soccer", f"{lg} {season}"]
    if mw:
        t.insert(3, f"matchweek {mw}")
    out, n = [], 0
    for x in t:                                  # YouTube allows about 500 characters of tags in total
        if n + len(x) + 1 <= 480:
            out.append(x)
            n += len(x) + 1
    return out


def story_lines(stats, table_rows):
    L = []
    if stats.get("top_scorers"):
        n, t, v = stats["top_scorers"][0]
        L.append(f"Top scorer of the week: {n} ({t}), {v} goal{'s' if v != 1 else ''}")
    if stats.get("biggest_win"):
        L.append(f"Biggest win: {stats['biggest_win']}")
    if table_rows:
        L.append(f"Top of the table: {table_rows[0]['team']} with {table_rows[0]['pts']} points")
    return L[:3]


def make(slug, league, kind, ref_date, span, stats, table_rows, chapters, credits, uses_crests, parts):
    """Returns {title, titles, description, tags, hashtags}. `parts` are the 'In this video' bullet points."""
    mw = matchweek(table_rows)
    season = season_label(ref_date)
    ts = titles(league, kind, mw, season, span, bool(table_rows))
    tg = hashtags(slug, league, kind, mw)
    hook = (f"{league} {'Matchweek ' + str(mw) + ' ' if mw else 'weekly '}{'recap' if kind == 'recap' else 'stats review'}: "
            + ("every result, goal scorer and assist" if kind == "recap"
               else "season top scorers and assists with movement since last week, plus this week's leaders")
            + (", the league table with who moved up and down" if table_rows and kind == "recap" else "") + f". {nice_span(span)}")
    L = [hook, "", "IN THIS VIDEO"] + [f"\u2022 {p}" for p in parts]
    story = story_lines(stats, table_rows)
    if story:
        L += ["", "THIS WEEK'S STORY"] + [f"\u2022 {s}" for s in story]
    L += ["", "CHAPTERS"] + chapters
    cr = ["\u2022 Match data: ESPN (espn.com)"]
    if uses_crests:
        cr.append("\u2022 Club crests: sourced from ESPN. Club names and crests are trademarks of their respective owners.")
    for c in credits:
        cr.append(f"\u2022 Player photo: {c}")
    if config.MUSIC_CREDIT:
        cr.append(f"\u2022 Music: {config.MUSIC_CREDIT}")
    cr.append("\u2022 Narration: AI-generated voice. Script drafted with AI from the match data.")
    L += ["", "CREDITS AND SOURCES"] + cr
    L += ["", f"Subscribe to {config.CHANNEL_NAME} for a new video every week.",
          f"Not affiliated with, endorsed by or connected to the {league} or any club.", "", " ".join(tg)]
    return {"title": ts[0], "titles": ts, "description": "\n".join(L) + "\n", "tags": tags(league, kind, mw, season), "hashtags": tg}
