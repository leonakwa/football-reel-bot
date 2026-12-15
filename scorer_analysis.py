"""Weekly goal-scorer analysis (long-form YouTube video, about 8 to 10 minutes).

Usage:
  LEAGUE=eng.1 DAYS=7 GEMINI_API_KEY=... python scorer_analysis.py
  python scorer_analysis.py --mock sample_week.json --dry     # offline test
Outputs: analysis_video.mp4, analysis_chapters.txt, analysis_title.txt, analysis_description.txt, analysis_script.json
"""
import argparse, json, os, sys
import config, analysis, analysis_script, pipeline, render
from espn import fetch_matches, load_matches

ap = argparse.ArgumentParser()
ap.add_argument("--league", default=os.environ.get("LEAGUE") or "eng.1")
ap.add_argument("--days", type=int, default=int(os.environ.get("DAYS") or 7))
ap.add_argument("--mock", help="JSON file of matches instead of calling ESPN")
ap.add_argument("--dry", action="store_true", help="silent audio, for offline tests")
args = ap.parse_args()

league = config.LEAGUES.get(args.league, args.league)
os.makedirs("build", exist_ok=True)

matches = load_matches(args.mock) if args.mock else fetch_matches(args.league, args.days)
if not matches:
    print(f"No finished {league} matches in the last {args.days} days. Try more days.")
    sys.exit(1)
render.set_logos(matches)
render.set_colors(matches)
print(f"Club crests: {len(render.LOGOS)} of {len({t for m in matches for t in (m.home, m.away)})} teams have a crest link")
stats = analysis.weekly_stats(matches)
players = analysis.player_profiles(matches)
scorers = sorted([p for p in players if p["goals"]], key=lambda p: (-p["goals"], -p["assists"], p["name"]))
if stats["total_goals"] < 5 or len(scorers) < 3:
    print("WARNING: very few goals or scorers, so this analysis will be thin. Use more days.")
feat = render.pick_featured(players)
if feat:
    print(f"Featured player: {feat['name']} ({feat['team']}), {feat['kind']}")
spot = players[:5]
buckets = analysis.timing_buckets(matches)
brk = analysis.goal_breakdown(matches)
teams = analysis.team_attacks(matches)
has_assists = stats["assists_known"] >= 3 and len(stats["top_assists"]) >= 2
involv = [(p["name"], p["team"], p["goals"] + p["assists"]) for p in players[:7]]
has_invol = len(players) >= 3
print(f"{len(matches)} matches, {stats['total_goals']} goals, {len(players)} players involved")

script, plan = analysis_script.make_script(league, stats, players, spot, buckets, brk, teams, has_assists, has_invol)
json.dump(script, open("analysis_script.json", "w"), indent=1)

dates = sorted(m.date for m in matches)
span = dates[0] if dates[0] == dates[-1] else f"{dates[0]} to {dates[-1]}"
segs = [(lambda p: render.title_slide(p, league, span, "Goal Analysis", featured=feat), script["intro"], "Intro")]
segs.append((lambda p: render.leaderboard_slide(p, league, "Top scorers of the week",
                                                [(x["name"], x["team"], x["goals"]) for x in scorers[:7]], "goals"),
             script["scorers"], "Top scorers"))
for i, (p, text) in enumerate(zip(spot, script["spotlights"]), 1):
    segs.append((lambda path, p=p, i=i: render.spotlight_slide(path, league, p, i), text, f"Spotlight: {p['name']}"))
if has_assists and script["assists"]:
    segs.append((lambda p: render.leaderboard_slide(p, league, "Top assists of the week", stats["top_assists"], "assists"),
                 script["assists"], "Top assists"))
if has_invol and script["involvements"]:
    segs.append((lambda p: render.leaderboard_slide(p, league, "Goal involvements (goals + assists)", involv, "G+A"),
                 script["involvements"], "Goal involvements"))
segs.append((lambda p: render.timing_slide(p, league, buckets), script["timing"], "When the goals came"))
items = [("Open-play goals", brk["open_play"]), ("Penalties", brk["penalties"]), ("Own goals", brk["own_goals"]),
         ("Late goals (80+ min)", brk["late"]), ("Braces or hat-tricks", len(stats["multi_goal"])),
         ("Goals per match", stats["avg_goals"])]
segs.append((lambda p: render.breakdown_slide(p, league, "How the goals came", items), script["breakdown"],
             "How the goals came"))
segs.append((lambda p: render.leaderboard_slide(p, league, "Highest scoring teams", teams, "goals"),
             script["teams"], "Team attacks"))
segs.append((lambda p: render.outro_slide(p, league), script["outro"], "Outro"))

pipeline.build(segs, f"{league} Goal Analysis: Top Scorers, Assists and Goal Timing ({span})",
               f"{league} weekly goal analysis: top scorers, assists, player spotlights and when the goals came, {span}.",
               dry=args.dry, prefix="analysis_")
