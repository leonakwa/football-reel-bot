import json, asyncio, subprocess, edge_tts
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
big = ImageFont.truetype(FONT, 90)
mid = ImageFont.truetype(FONT, 48)

data = json.load(open("results.json"))
clips = []
n = 0

async def tts(text, path):
    await edge_tts.Communicate(text, "en-US-GuyNeural").save(path)

for league, matches in data.items():
    for i in range(0, len(matches), 8):
        chunk = matches[i:i + 8]
        img = Image.new("RGB", (W, H), (12, 20, 40))
        d = ImageDraw.Draw(img)
        d.text((80, 50), league, font=big, fill=(255, 210, 60))
        y = 220
        spoken = [f"{league} results."]
        for m in chunk:
            d.text((80, y), f'{m["home"]}  {m["home_goals"]} - {m["away_goals"]}  {m["away"]}', font=mid, fill="white")
            y += 100
            spoken.append(f'{m["home"]} {m["home_goals"]}, {m["away"]} {m["away_goals"]}.')
        img.save(f"s{n}.png")
        asyncio.run(tts(" ".join(spoken), f"a{n}.mp3"))
        subprocess.run(["ffmpeg", "-y", "-loop", "1", "-i", f"s{n}.png", "-i", f"a{n}.mp3",
                        "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac",
                        "-pix_fmt", "yuv420p", "-shortest", f"c{n}.mp4"], check=True)
        clips.append(f"c{n}.mp4")
        n += 1

with open("list.txt", "w") as f:
    for c in clips:
        f.write(f"file '{c}'\n")
subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "recap.mp4"], check=True)
