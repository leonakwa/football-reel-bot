"""Weekly statistics review (long-form YouTube video, about 8 to 10 minutes).

Season-so-far charts (top scorers, top assists) with movement since last weekend, this week's charts, spotlight players,
cards, xG, tackles, team stat leaders, goal timing. Parts without data are left out.

Usage:
  LEAGUE=eng.1 DAYS=7 GEMINI_API_KEY=... python scorer_analysis.py
  python scorer_analysis.py --mock sample_season.json --dry     # offline test
The first real run downloads the whole season (a few minutes); later runs only download what is new.
Outputs: analysis_video.mp4, analysis_chapters.txt, analysis_title.txt, analysis_description.txt, analysis_script.json
"""
import argparse, json, os, sys
from datetime import date, timedelta
import config, analysis, analysis_script, analysis_segments, pipeline, render, season
from espn import load_matches

ap = argparse.ArgumentParser()
ap.add_argument("--league", default=os.environ.get("LEAGUE") or "eng.1")
ap.add_argument("--days", type=int, default=int(os.environ.get("DAYS") or 7))
ap.add_argument("--mock", help="JSON file of a whole season of matches instead of calling ESPN")
ap.add_argument("--dry", action="store_true", help="silent audio, for offline tests")
args = ap.parse_args()

league = config.LEAGUES.get(args.league, args.league)
os.makedirs("build", exist_ok=True)

if args.mock:
    matches = load_matches(args.mock)
    ref = date.fromisoformat(max(m.date for m in matches)) + timedelta(days=2)
else:
    matches = season.fetch_season(args.league)
    ref = date.today()
week, prev = analysis.split_window(matches, ref, args.days)
if not week:
    print(f"No finished {league} matches in the last {args.days} days. Try more days.")
    sys.exit(1)
render.set_logos(matches)
render.set_colors(matches)
print(f"{len(matches)} matches this season, {len(week)} in the last {args.days} days ({sum(m.hs + m.aws for m in week)} goals)")

players_week = analysis.player_profiles(week)
feat = render.pick_featured(players_week)
if feat:
    print(f"Featured player: {feat['name']} ({feat['team']}), {feat['kind']}")

dates = sorted(m.date for m in week)
span = dates[0] if dates[0] == dates[-1] else f"{dates[0]} to {dates[-1]}"
target = int(config.TARGET_MINUTES * config.WORDS_PER_MIN)
segs = analysis_segments.build(league, matches, week, prev, feat, span, target)
print("Parts of the video:", ", ".join(s["key"] for s in segs))

texts = analysis_script.make_script(league, segs, target)
json.dump(texts, open("analysis_script.json", "w"), indent=1)

pipeline.build([(s["paint"], texts[s["key"]], s["chapter"]) for s in segs],
               f"{league} Stats Review: Season Top Scorers, Assists, Cards and More ({span})",
               f"{league} weekly stats review: season top scorers and assists with movement since last weekend, "
               f"this week's leaders, cards, player spotlights and goal timing, {span}.",
               dry=args.dry, prefix="analysis_")
