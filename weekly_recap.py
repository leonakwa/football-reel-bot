"""Weekly league recap (long-form YouTube video, about 8 to 10 minutes).

Usage:
  LEAGUE=eng.1 DAYS=7 GEMINI_API_KEY=... python weekly_recap.py
  python weekly_recap.py --league eng.1 --days 7
  python weekly_recap.py --mock sample_week.json --dry     # offline test, no network, silent audio
Outputs: video.mp4, chapters.txt, title.txt, description.txt, script.json
"""
import argparse, json, os, sys
import config, analysis, pipeline, render, script_writer
from espn import fetch_matches, load_matches

ap = argparse.ArgumentParser()
ap.add_argument("--league", default=os.environ.get("LEAGUE") or "eng.1")
ap.add_argument("--days", type=int, default=int(os.environ.get("DAYS") or 7))
ap.add_argument("--mock", help="JSON file of matches instead of calling ESPN")
ap.add_argument("--dry", action="store_true", help="silent audio, for offline tests")
ap.add_argument("--dump", action="store_true", help="save raw ESPN JSON in build/raw to debug field names")
args = ap.parse_args()

league = config.LEAGUES.get(args.league, args.league)
os.makedirs("build/raw", exist_ok=True)

# 1. Data
matches = load_matches(args.mock) if args.mock else fetch_matches(args.league, args.days, "build/raw" if args.dump else None)
if not matches:
    print(f"No finished {league} matches in the last {args.days} days. Try more days.")
    sys.exit(1)
render.set_logos(matches)
render.set_colors(matches)
print(f"Club crests: {len(render.LOGOS)} of {len({t for m in matches for t in (m.home, m.away)})} teams have a crest link")
stats = analysis.weekly_stats(matches)
players = analysis.player_profiles(matches)
feat = render.pick_featured(players)
if feat:
    print(f"Featured player: {feat['name']} ({feat['team']}), {feat['kind']}")
has_assists = stats["assists_known"] >= 3 and len(stats["top_assists"]) >= 2
highlights = analysis.highlight_lines(stats)
print(f"{len(matches)} matches, {stats['total_goals']} goals, {stats['assists_known']} goals with a named assist")

# 2. Narration
script, plan = script_writer.make_script(league, matches, stats, has_assists, bool(highlights))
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

if script["scorers"].strip() and stats["top_scorers"]:
    segs.append((lambda p: render.leaderboard_slide(p, league, "Top scorers of the week", stats["top_scorers"], "goals"),
                 script["scorers"], "Top scorers"))
if has_assists and script["assists"].strip():
    segs.append((lambda p: render.leaderboard_slide(p, league, "Top assists of the week", stats["top_assists"], "assists"),
                 script["assists"], "Top assists"))
if highlights and script["highlights"].strip():
    segs.append((lambda p: render.highlights_slide(p, league, highlights), script["highlights"], "Highlights of the week"))
segs.append((lambda p: render.outro_slide(p, league), script["outro"], "Outro"))

# 4. Render, voice, music, files
pipeline.build(segs, f"{league} Weekly Recap: Results, Goals and Assists ({span})",
               f"{league} weekly recap: every result, goal scorer and assist from {span}.", dry=args.dry)
