"""Slides (1920x1080, YouTube landscape)."""
from PIL import Image, ImageDraw, ImageFont
import config
from analysis import goal_sides

W, H = 1920, 1080
BG, PANEL = (12, 20, 40), (24, 36, 66)
GOLD, WHITE, GREY, SOFT, RED = (255, 210, 60), (255, 255, 255), (150, 160, 180), (200, 210, 225), (230, 90, 90)
FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "DejaVuSans-Bold.ttf"]


def font(n):
    for p in FONT_PATHS:
        try:
            return ImageFont.truetype(p, n)
        except OSError:
            pass
    return ImageFont.load_default()


def fit(d, text, f, maxw):
    if d.textlength(text, font=f) <= maxw:
        return text
    while text and d.textlength(text + "...", font=f) > maxw:
        text = text[:-1]
    return text + "..."


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def frame(league, heading=None):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((80, 45), league, font=font(54), fill=GOLD)
    if heading:
        d.text((80, 120), heading, font=font(40), fill=SOFT)
    d.rectangle((80, 190, W - 80, 194), fill=GOLD)
    d.text((80, 1010), config.CHANNEL, font=font(32), fill=GREY)
    return img, d


def title_slide(path, league, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((100, 340), fit(d, league, font(130), W - 200), font=font(130), fill=GOLD)
    d.text((100, 540), "Weekly Recap", font=font(90), fill=WHITE)
    d.text((100, 680), subtitle, font=font(48), fill=SOFT)
    d.text((100, 960), config.CHANNEL, font=font(50), fill=GREY)
    img.save(path)


def results_slide(path, league, chunk, part, parts):
    img, d = frame(league, "All results" + (f" ({part}/{parts})" if parts > 1 else ""))
    f, fs = font(44), font(54)
    y = 235
    for m in chunk:
        home = fit(d, m.home, f, 720)
        away = fit(d, m.away, f, 720)
        d.text((880 - d.textlength(home, font=f), y), home, font=f, fill=WHITE)
        sc = f"{m.hs} - {m.aws}"
        d.text((960 - d.textlength(sc, font=fs) / 2, y - 6), sc, font=fs, fill=GOLD)
        d.text((1040, y), away, font=f, fill=WHITE)
        y += 72
    img.save(path)


def match_score_slide(path, league, m):
    img, d = frame(league, m.date)
    big, name, small = font(170), font(54), font(42)
    sc = f"{m.hs} - {m.aws}"
    d.text((960 - d.textlength(sc, font=big) / 2, 270), sc, font=big, fill=GOLD)
    for cx, team in ((440, m.home), (1480, m.away)):
        t = fit(d, team, name, 600)
        d.text((cx - d.textlength(t, font=name) / 2, 330), t, font=name, fill=WHITE)
    if not m.goals:
        t = "No goals"
        d.text((960 - d.textlength(t, font=small) / 2, 560), t, font=small, fill=SOFT)
    sides = goal_sides(m)
    y = {"home": 560, "away": 560, "mid": 560}
    centre = {"home": 440, "away": 1480, "mid": 960}
    for i, g in enumerate(m.goals[:9]):
        side = sides[i] if sides else "mid"
        tag = " (pen)" if g.kind == "pen" else " (og)" if g.kind == "og" else ""
        text = fit(d, f"{g.scorer}{tag} {g.minute}", small, 620 if side != "mid" else 1200)
        d.text((centre[side] - d.textlength(text, font=small) / 2, y[side]), text, font=small, fill=SOFT)
        y[side] += 62
    img.save(path)


def timeline_slide(path, league, m):
    img, d = frame(league, f"{m.home} {m.hs}-{m.aws} {m.away}")
    f, fs = font(46), font(36)
    y = 240
    if not m.goals and not m.reds:
        d.text((80, y), "No goals in this match", font=f, fill=SOFT)
    for g in m.goals[:9]:
        tag = " (pen)" if g.kind == "pen" else " (og)" if g.kind == "og" else ""
        d.text((80, y), g.minute, font=f, fill=GOLD)
        d.text((260, y), fit(d, f"{g.scorer}{tag}", f, 540), font=f, fill=WHITE)
        d.text((830, y + 6), fit(d, g.team, fs, 430), font=fs, fill=GREY)
        if g.assist:
            d.text((1290, y + 6), fit(d, f"Assist: {g.assist}", fs, 540), font=fs, fill=SOFT)
        y += 82
    for r in m.reds[:2]:
        d.text((80, y), r.minute, font=f, fill=RED)
        d.text((260, y), fit(d, f"Red card: {r.player} ({r.team})", f, 1500), font=f, fill=RED)
        y += 82
    img.save(path)


def leaderboard_slide(path, league, title, rows, unit):
    img, d = frame(league, title)
    f, fs = font(44), font(32)
    top = max([v for _, _, v in rows] or [1])
    y = 225
    for i, (name, team, v) in enumerate(rows[:8], 1):
        d.text((80, y), f"{i}.", font=f, fill=GOLD)
        d.text((170, y), fit(d, name, f, 620), font=f, fill=WHITE)
        d.text((170, y + 50), fit(d, team, fs, 620), font=fs, fill=GREY)
        d.rectangle((820, y + 10, 820 + int(700 * v / top), y + 56), fill=PANEL)
        d.rectangle((820, y + 10, 828, y + 56), fill=GOLD)
        d.text((1580, y + 4), f"{v} {unit}" if v != 1 else f"1 {unit[:-1]}", font=f, fill=GOLD)
        y += 88
    img.save(path)


def highlights_slide(path, league, lines):
    img, d = frame(league, "Highlights of the week")
    f = font(40)
    y = 235
    for ln in lines[:8]:
        parts = wrap(d, ln, f, 1650)[:2]
        if y + 52 * len(parts) > 960:
            break
        d.ellipse((90, y + 12, 110, y + 32), fill=GOLD)
        for part in parts:
            d.text((140, y), part, font=f, fill=WHITE)
            y += 52
        y += 22
    img.save(path)


def outro_slide(path, league):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((100, 380), "Thanks for watching", font=font(110), fill=WHITE)
    d.text((100, 560), "Subscribe for a new recap every week", font=font(60), fill=GOLD)
    d.text((100, 960), config.CHANNEL, font=font(50), fill=GREY)
    img.save(path)
