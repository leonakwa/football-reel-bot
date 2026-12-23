"""Weekly league recap (long-form YouTube video, about 8 to 10 minutes).

Usage:
  LEAGUE=eng.1 DAYS=7 GEMINI_API_KEY=... python weekly_recap.py
  python weekly_recap.py --league eng.1 --days 7
  python weekly_recap.py --mock sample_week.json --dry     # offline test, no network, silent audio
Outputs: video.mp4, chapters.txt, title.txt, description.txt, script.json
"""
import argparse, json, os, sys
import config, analysis, pipeline, render, script_writer, season
from datetime import date, timedelta
from espn import fetch_matches, fetch_standings, load_matches

ap = argparse.ArgumentParser()
ap.add_argument("--league", default=os.environ.get("LEAGUE") or "eng.1")
ap.add_argument("--days", type=int, default=int(os.environ.get("DAYS") or 7))
ap.add_argument("--mock", help="JSON file of matches instead of calling ESPN")
ap.add_argument("--season-mock", help="JSON file of a whole season (offline test of the league table)")
ap.add_argument("--dry", action="store_true", help="silent audio, for offline tests")
ap.add_argument("--upload", action="store_true", help="upload the finished video to YouTube (see README)")
ap.add_argument("--dump", action="store_true", help="save raw ESPN JSON in build/raw to debug field names")
args = ap.parse_args()

league = config.LEAGUES.get(args.league, args.league)
os.makedirs("build/raw", exist_ok=True)

# 1. Data. League competitions also load the whole season (saved on disk) so the league table can be built.
use_table = args.league in config.TABLE_LEAGUES and os.environ.get("TABLE", "1") != "0"
season_ms, before, official = None, [], {}
if args.season_mock:
    season_ms = load_matches(args.season_mock)
    ref = date.fromisoformat(max(m.date for m in season_ms)) + timedelta(days=2)
    matches, before = analysis.split_window(season_ms, ref, args.days)
elif args.mock:
    matches = load_matches(args.mock)
elif use_table:
    season_ms = season.fetch_season(args.league)
    matches, before = analysis.split_window(season_ms, date.today(), args.days)
    official = fetch_standings(args.league)
else:
    matches = fetch_matches(args.league, args.days, "build/raw" if args.dump else None)
if not matches:
    print(f"No finished {league} matches in the last {args.days} days. Try more days.")
    sys.exit(1)
table, table_rows = None, None
if season_ms and (use_table or args.season_mock):
    table_rows, notes = analysis.table_with_movement(season_ms, before, official)
    if len(table_rows) >= 4:
        facts, top_t, bottom_t = analysis.table_facts(table_rows, notes)
        table = {"facts": facts, "top": top_t, "bottom": bottom_t}
        print(f"League table: {len(table_rows)} teams" + (f" (official points differ for: {', '.join(n.split(' have')[0] for n in notes)})" if notes else ""))
render.set_logos(season_ms or matches)
render.set_colors(season_ms or matches)
print(f"Club crests: {len(render.LOGOS)} of {len({t for m in (season_ms or matches) for t in (m.home, m.away)})} teams have a crest link")
stats = analysis.weekly_stats(matches)
players = analysis.player_profiles(matches)
feat = render.pick_featured(players)
if feat:
    print(f"Featured player: {feat['name']} ({feat['team']}), {feat['kind']}")
has_assists = stats["assists_known"] >= 3 and len(stats["top_assists"]) >= 2
highlights = analysis.highlight_lines(stats)
print(f"{len(matches)} matches, {stats['total_goals']} goals, {stats['assists_known']} goals with a named assist")

# 2. Narration
script, plan = script_writer.make_script(league, matches, stats, has_assists, bool(highlights), table)
json.dump(script, open("script.json", "w"), indent=1)

# 3. Segments: (slide painter, narration, chapter title or None)
dates = sorted(m.date for m in matches)
span = dates[0] if dates[0] == dates[-1] else f"{dates[0]} to {dates[-1]}"
segs = [(lambda p: render.title_slide(p, league, span, featured=feat), script["intro"], "Intro")]

per = render.ROWS_PER_RESULTS_SLIDE
chunks = [matches[i:i + per] for i in range(0, len(matches), per)]
for i, ch in enumerate(chunks):
    text = ("Here are all the results. " if i == 0 else "And more results. ") + \
           " ".join(f"{m.home} {m.hs}, {m.away} {m.aws}." for m in ch)
    segs.append((lambda p, ch=ch, i=i: render.results_slide(p, league, ch, i + 1, len(chunks)), text,
                 "All results" if i == 0 else None))

for m, n in zip(matches, script["matches"]):
    segs.append((lambda p, m=m: render.match_score_slide(p, league, m), n["result"], analysis.label(m)))
    if n["analysis"].strip():
        segs.append((lambda p, m=m: render.timeline_slide(p, league, m), n["analysis"], None))

if table:
    for i in range(0, len(table_rows), 10):
        part = table_rows[i:i + 10]
        text = script["table_top"] if i == 0 else script["table_bottom"]
        segs.append((lambda p, part=part, i=i: render.table_slide(p, league, part, i // 10 + 1, (len(table_rows) + 9) // 10),
                     text or "Here is the rest of the table.", "League table" if i == 0 else None))

if script["scorers"].strip() and stats["top_scorers"]:
    segs.append((lambda p: render.leaderboard_slide(p, league, "Top scorers of the week", stats["top_scorers"], "goals"),
                 script["scorers"], "Top scorers"))
if has_assists and script["assists"].strip():
    segs.append((lambda p: render.leaderboard_slide(p, league, "Top assists of the week", stats["top_assists"], "assists"),
                 script["assists"], "Top assists"))
if highlights and script["highlights"].strip():
    segs.append((lambda p: render.highlights_slide(p, league, highlights), script["highlights"], "Highlights of the week"))
segs.append((lambda p: render.outro_slide(p, league), script["outro"], "Outro"))

# 4. Render, voice, music, files, posting text and thumbnail
import posting, thumbnail
ref_date = date.fromisoformat(max(m.date for m in matches)) if (args.mock or args.season_mock) else date.today()
parts = ["All results and every goal scorer", "Assists and top scorers of the week" if has_assists else "Top scorers of the week"]
if highlights:
    parts.append("Highlights: braces, hat-tricks, late goals and red cards")
if table:
    parts.append("League table with movement since last week")


def post(chapters, credits, uses_crests):
    return posting.make(args.league, league, "recap", ref_date, span, stats, table_rows if table else None, chapters, credits, uses_crests, parts)


pipeline.build(segs, f"{league} Weekly Recap: Results, Goals and Assists ({span})",
               f"{league} weekly recap: every result, goal scorer and assist from {span}.", dry=args.dry, post=post)
thumbnail.make("thumbnail.jpg", args.league, league, "recap", posting.matchweek(table_rows) if table else None,
               posting.nice_span(span), feat, matches)
print("Posting files: video.mp4, thumbnail.jpg, title.txt, title_options.txt, description.txt, tags.txt, chapters.txt")

if args.upload and not args.dry:
    import youtube_upload
    youtube_upload.upload_outputs(prefix="")
