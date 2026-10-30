import os, json, re, time, asyncio, subprocess, requests, edge_tts
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont

def get_json(url, params=None):
    for _ in range(4):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(3)
    return {}

LEAGUES = {"eng.1": "Premier League", "uefa.champions": "Champions League",
           "esp.1": "La Liga", "ger.1": "Bundesliga", "fra.1": "Ligue 1", "ita.1": "Serie A"}
slug = os.environ["LEAGUE"]
days = int(os.environ.get("DAYS") or 3)
name = LEAGUES[slug]
base = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}"

# 1. League table
def walk(o):
    if isinstance(o, dict):
        if "entries" in o:
            yield from o["entries"]
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)

table = {}
try:
    tr = requests.get(f"https://site.api.espn.com/apis/v2/sports/soccer/{slug}/standings")
    for en in walk(tr.json()):
        tm = en.get("team", {}).get("displayName")
        if tm:
            table[tm] = {s.get("name"): s.get("displayValue") for s in en.get("stats", [])}
except Exception as ex:
    print("Standings failed:", ex)
print("Teams in table:", len(table))

def form(s, team):
    out = []
    for blk in s.get("lastFiveGames", []):
        if blk.get("team", {}).get("displayName") == team:
            for ev in blk.get("events", []):
                out.append({"date": (ev.get("gameDate") or "")[:10],
                            "res": ev.get("gameResult", "?"),
                            "opp": ev.get("opponent", {}).get("displayName", "?")})
    out.sort(key=lambda x: x["date"], reverse=True)
    return out
           
# 2. Upcoming matches
matches, seen = [], set()
for i in range(0, days + 1):
    d = (date.today() + timedelta(days=i)).strftime("%Y%m%d")
    for e in get_json(base + "/scoreboard", {"dates": d}).get("events", []):
        c = e["competitions"][0]
        if c["status"]["type"].get("state") != "pre" or e["id"] in seen:
            continue
        seen.add(e["id"])
        t = {x["homeAway"]: x["team"]["displayName"] for x in c["competitors"]}
        s = get_json(base + "/summary", {"event": e["id"]})
        m = {"home": t["home"], "away": t["away"],
             "kick": e["date"][:10] + " " + e["date"][11:16] + " UTC",
             "hf": form(s, t["home"]), "af": form(s, t["away"]),
             "ht": table.get(t["home"], {}), "at": table.get(t["away"], {})}
        print(m["home"], "v", m["away"], "| form:", [x["res"] for x in m["hf"]], [x["res"] for x in m["af"]])
        matches.append(m)

if not matches:
    print("No upcoming matches found. Try more days.")
    raise SystemExit(1)

# 3. Narration from Gemini
WORD = {"W": "won", "L": "lost", "D": "drew"}
def desc(team, tb, fm):
    f = "; ".join(f'{x["date"]} {WORD.get(x["res"], x["res"])} against {x["opp"]}' for x in fm) or "no recent form data"
    return f"{team}: table stats {json.dumps(tb)}; recent results, most recent first: {f}"

per = max(25, 600 // len(matches))
data = "\n".join(f'{i+1}. {m["home"]} (home) vs {m["away"]} (away), kickoff {m["kick"]}.\n   '
                 + desc(m["home"], m["ht"], m["hf"]) + "\n   " + desc(m["away"], m["at"], m["af"])
                 for i, m in enumerate(matches))
prompt = f"""You are the narrator of a football YouTube channel called The Football Reel.
Write a spoken preview of the upcoming {name} matches.
Return ONLY JSON like {{"intro": "...", "matches": ["...", "..."], "outro": "..."}}
with exactly {len(matches)} items in "matches", in the same order as the list below.
Each match narration is about {per} words: name the teams, weigh up the strengths of each side
using the table stats and recent form given, point out what to watch, and finish with a
cautious lean on how it might go. Use ONLY the data below. Do not invent statistics, injuries,
lineups, quotes, or head-to-head history. Recent results are listed most recent first. Describe form exactly as listed and never say a team has won, lost, or drawn a number of recent games unless the list shows exactly that. Do not mention exact scores from the form lists. If data is missing for a team, say so briefly instead
of guessing. No betting advice. Plain spoken English, no emojis, no markdown.
The intro is about 30 words. The outro is about 30 words, asks viewers to subscribe, and says
results videos follow after the games.

MATCHES:
{data}"""

script = None
for attempt in range(8):
    try:
        r = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent",
            headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
            json={"contents": [{"parts": [{"text": prompt}]}],
                  "generationConfig": {"responseMimeType": "application/json"}},
            timeout=120)
        if r.status_code == 200:
            txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            txt = re.sub(r"^```(json)?|```$", "", txt.strip()).strip()
            script = json.loads(txt)
            break
        print("Gemini error", r.status_code, r.text[:200])
    except Exception as ex:
        print("Connection problem:", type(ex).__name__)
    time.sleep(45)
if script is None:
    raise SystemExit("Gemini failed")

narr = script["matches"]
while len(narr) < len(matches):
    m = matches[len(narr)]
    narr.append(f'{m["home"]} take on {m["away"]}.')

# 4. Slides
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def fnt(n): return ImageFont.truetype(FONT, n)
W, H = 1920, 1080

def title_slide(path):
    img = Image.new("RGB", (W, H), (12, 20, 40))
    d = ImageDraw.Draw(img)
    d.text((100, 360), name, font=fnt(130), fill=(255, 210, 60))
    d.text((100, 540), "Match Preview", font=fnt(80), fill="white")
    d.text((100, 940), "THE FOOTBALL REEL", font=fnt(50), fill=(150, 160, 180))
    img.save(path)

def side(d, y, team, tb, fm):
    d.text((80, y), team, font=fnt(64), fill="white")
    pos = tb.get("rank")
    form_s = " ".join(x["res"] for x in fm) or "-"
    d.text((80, y + 90), f"Position: {pos if pos else '-'}    Form (latest first): {form_s}", font=fnt(42), fill=(200, 210, 225))
def match_slide(path, m):
    img = Image.new("RGB", (W, H), (12, 20, 40))
    d = ImageDraw.Draw(img)
    d.text((80, 50), name + " - Preview", font=fnt(54), fill=(255, 210, 60))
    d.text((80, 140), m["kick"], font=fnt(46), fill=(150, 160, 180))
    side(d, 300, m["home"], m["ht"], m["hf"])
    d.text((80, 520), "vs", font=fnt(60), fill=(255, 210, 60))
    side(d, 640, m["away"], m["at"], m["af"])
    d.text((80, 990), "THE FOOTBALL REEL", font=fnt(36), fill=(150, 160, 180))
    img.save(path)

async def tts(text, path):
    text = (text or "").strip() or "Next up."
    for attempt in range(5):
        try:
            await edge_tts.Communicate(text, "en-US-GuyNeural").save(path)
            return
        except Exception as ex:
            print("Voice retry:", type(ex).__name__)
            await asyncio.sleep(5)
    raise SystemExit("Voice service failed")
           
segments = [("title", script["intro"])] + [(m, narr[i]) for i, m in enumerate(matches)] + [("title", script["outro"])]
clips = []
for n, (kind, text) in enumerate(segments):
    if kind == "title":
        title_slide(f"s{n}.png")
    else:
        match_slide(f"s{n}.png", kind)
    asyncio.run(tts(text, f"a{n}.mp3"))
    subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", f"s{n}.png", "-i", f"a{n}.mp3",
                    "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac",
                    "-pix_fmt", "yuv420p", "-shortest", f"c{n}.mp4"], check=True)
    clips.append(f"c{n}.mp4")

with open("list.txt", "w") as fh:
    for c in clips:
        fh.write(f"file '{c}'\n")
subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "raw.mp4"], check=True)

if os.path.exists("bgm.mp3"):
    subprocess.run(["ffmpeg", "-y", "-i", "raw.mp4", "-stream_loop", "-1", "-i", "bgm.mp3",
                    "-filter_complex",
                    "[0:a]asplit=2[voice][sc];[1:a]volume=0.3[bg];"
                    "[bg][sc]sidechaincompress=threshold=0.02:ratio=10:attack=20:release=500[duck];"
                    "[voice][duck]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "video.mp4"], check=True)
else:
    os.replace("raw.mp4", "video.mp4")
