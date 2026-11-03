import os, json, re, time, asyncio, subprocess, requests, edge_tts
from datetime import date, timedelta
from PIL import Image, ImageDraw, ImageFont

LEAGUES = {"eng.1": "Premier League", "uefa.champions": "Champions League",
           "esp.1": "La Liga", "ger.1": "Bundesliga", "fra.1": "Ligue 1", "ita.1": "Serie A"}
slug = os.environ["LEAGUE"]
days = int(os.environ.get("DAYS") or 4)
name = LEAGUES[slug]
base = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}"

# 1. Collect finished matches
matches, seen = [], set()
for i in range(days, -1, -1):
    d = (date.today() - timedelta(days=i)).strftime("%Y%m%d")
    r = requests.get(base + "/scoreboard", params={"dates": d})
    if r.status_code != 200:
        continue
    for e in r.json().get("events", []):
        c = e["competitions"][0]
        if not c["status"]["type"]["completed"] or e["id"] in seen:
            continue
        seen.add(e["id"])
        t = {x["homeAway"]: x for x in c["competitors"]}
        goals = []
        for x in c.get("details", []):
            if x.get("scoringPlay"):
                who = (x.get("athletesInvolved") or [{}])[0].get("displayName", "?")
                ty = x.get("type", {}).get("text", "")
                tag = " (og)" if "Own" in ty else " (pen)" if "Penalty" in ty else ""
                goals.append(f'{x.get("clock", {}).get("displayValue", "")} {who}{tag}')
        s = requests.get(base + "/summary", params={"event": e["id"]}).json()
        facts = [k.get("text") or k.get("shortText", "") for k in s.get("keyEvents", []) if k.get("scoringPlay")]
        matches.append({"home": t["home"]["team"]["displayName"], "away": t["away"]["team"]["displayName"],
                        "hs": t["home"]["score"], "as": t["away"]["score"],
                        "date": d, "goals": goals, "facts": facts})

if not matches:
    print("No finished matches found. Try more days.")
    raise SystemExit(1)
print(len(matches), "matches found")

# 2. Ask Gemini for the narration
per = max(25, 600 // len(matches))
data = "\n".join(
    f'{i+1}. {m["home"]} {m["hs"]}-{m["as"]} {m["away"]} ({m["date"]}). '
    + (" ".join(m["facts"]) if m["facts"] else "No goals.")
    for i, m in enumerate(matches))
prompt = f"""You are the narrator of a football YouTube channel called The Football Reel.
Write a spoken weekend recap of the {name}.
Return ONLY JSON like {{"intro": "...", "matches": ["...", "..."], "outro": "..."}}
with exactly {len(matches)} items in "matches", in the same order as the list below.
Each match narration is about {per} words: say the teams and score, name the goal scorers
with the minutes, mention who assisted, then give a short analysis (turning points, timing
of the goals, margin of victory). Use ONLY the facts below. Do not invent statistics,
injuries, quotes, or league positions. Plain spoken English, no emojis, no markdown.
The intro is about 30 words. The outro is about 30 words and asks viewers to subscribe.

MATCHES:
{data}"""

script = None
for attempt in range(4):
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
    narr.append(f'{m["home"]} {m["hs"]}, {m["away"]} {m["as"]}.')

# 3. Slides
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def fnt(n): return ImageFont.truetype(FONT, n)
W, H = 1920, 1080

def title_slide(path):
    img = Image.new("RGB", (W, H), (12, 20, 40))
    d = ImageDraw.Draw(img)
    d.text((100, 360), name, font=fnt(130), fill=(255, 210, 60))
    d.text((100, 540), "Weekend Results", font=fnt(80), fill="white")
    d.text((100, 940), "THE FOOTBALL REEL", font=fnt(50), fill=(150, 160, 180))
    img.save(path)

def match_slide(path, m):
    img = Image.new("RGB", (W, H), (12, 20, 40))
    d = ImageDraw.Draw(img)
    d.text((80, 50), name, font=fnt(54), fill=(255, 210, 60))
    d.text((80, 200), m["home"], font=fnt(70), fill="white")
    d.text((1700, 200), str(m["hs"]), font=fnt(70), fill=(255, 210, 60))
    d.text((80, 300), m["away"], font=fnt(70), fill="white")
    d.text((1700, 300), str(m["as"]), font=fnt(70), fill=(255, 210, 60))
    y = 470
    for g in m["goals"][:9]:
        d.text((80, y), "⚽ " if False else "Goal: " + g, font=fnt(46), fill=(200, 210, 225))
        y += 70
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
           
segments = [("title", script["intro"])]
segments += [(m, narr[i]) for i, m in enumerate(matches)]
segments += [("title", script["outro"])]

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
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", "video.mp4"], check=True)
else:
    os.replace("raw.mp4", "video.mp4")
