"""Slides (1920x1080, YouTube landscape). Text is sized for phone screens."""
import os
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import config
from analysis import goal_sides

W, H = 1920, 1080
BG, PANEL = (12, 20, 40), (30, 44, 80)
GOLD, WHITE, GREY, SOFT, RED = (255, 210, 60), (255, 255, 255), (165, 175, 195), (210, 220, 235), (240, 100, 100)
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATHS = [os.path.join(HERE, "DejaVuSans-Bold.ttf"),   # bundled, works on Termux too
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
ROWS_PER_RESULTS_SLIDE = 7


@lru_cache(maxsize=None)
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


def sized(d, text, size, maxw, min_size=40):
    """Largest font (down to min_size) that fits the width; truncates only as a last resort."""
    while size > min_size:
        if d.textlength(text, font=font(size)) <= maxw:
            return font(size), text
        size -= 4
    f = font(min_size)
    return f, fit(d, text, f, maxw)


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
    d.text((80, 30), league, font=font(74), fill=GOLD)
    if heading:
        f, t = sized(d, heading, 50, W - 160, 34)
        d.text((80, 118), t, font=f, fill=SOFT)
    d.rectangle((80, 190, W - 80, 195), fill=GOLD)
    d.text((80, 1022), config.CHANNEL, font=font(38), fill=GREY)
    return img, d


def title_slide(path, league, subtitle):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    f, t = sized(d, league, 150, W - 200, 80)
    d.text((100, 320), t, font=f, fill=GOLD)
    d.text((100, 520), "Weekly Recap", font=font(110), fill=WHITE)
    d.text((100, 680), subtitle, font=font(60), fill=SOFT)
    d.text((100, 950), config.CHANNEL, font=font(54), fill=GREY)
    img.save(path)


def results_slide(path, league, chunk, part, parts):
    img, d = frame(league, "All results" + (f" ({part}/{parts})" if parts > 1 else ""))
    y = 255
    for m in chunk:
        fh, home = sized(d, m.home, 60, 760, 38)
        fa, away = sized(d, m.away, 60, 760, 38)
        d.text((850, y), home, font=fh, fill=WHITE, anchor="rm")
        d.text((960, y), f"{m.hs} - {m.aws}", font=font(76), fill=GOLD, anchor="mm")
        d.text((1070, y), away, font=fa, fill=WHITE, anchor="lm")
        y += 104
    img.save(path)


def match_score_slide(path, league, m):
    img, d = frame(league, m.date)
    for cx, team in ((480, m.home), (1440, m.away)):
        f, t = sized(d, team, 84, 880, 46)
        d.text((cx, 300), t, font=f, fill=WHITE, anchor="mm")
    d.text((960, 470), f"{m.hs} - {m.aws}", font=font(250), fill=GOLD, anchor="mm")
    small = font(52)
    if not m.goals:
        d.text((960, 700), "No goals", font=small, fill=SOFT, anchor="mm")
    sides = goal_sides(m)
    cols = {"home": [], "away": [], "mid": []}
    for i, g in enumerate(m.goals):
        cols[sides[i] if sides else "mid"].append(g)
    centre = {"home": 480, "away": 1440, "mid": 960}
    for side, goals in cols.items():
        extra = max(0, len(goals) - 5)
        for k, g in enumerate(goals[:5]):
            tag = " (pen)" if g.kind == "pen" else " (og)" if g.kind == "og" else ""
            text = f"{g.scorer}{tag} {g.minute}"
            if k == 4 and extra:
                text = f"+{extra + 1} more goals"
            f, t = sized(d, text, 52, 880 if side != "mid" else 1500, 36)
            d.text((centre[side], 640 + k * 68), t, font=f, fill=SOFT, anchor="mm")
    img.save(path)


def timeline_slide(path, league, m):
    img, d = frame(league, f"{m.home} {m.hs}-{m.aws} {m.away}")
    reds = m.reds[:2]
    goals = m.goals[:7 - len(reds)]
    y = 270
    if not goals and not reds:
        d.text((80, y), "No goals in this match", font=font(60), fill=SOFT, anchor="lm")
    for g in goals:
        tag = " (pen)" if g.kind == "pen" else " (og)" if g.kind == "og" else ""
        d.text((80, y), g.minute, font=font(56), fill=GOLD, anchor="lm")
        f, t = sized(d, f"{g.scorer}{tag}", 58, 800, 40)
        d.text((290, y - 16), t, font=f, fill=WHITE, anchor="lm")
        d.text((290, y + 34), fit(d, g.team, font(36), 800), font=font(36), fill=GREY, anchor="lm")
        if g.assist:
            f, t = sized(d, f"Assist: {g.assist}", 46, 740, 32)
            d.text((1130, y), t, font=f, fill=SOFT, anchor="lm")
        y += 104
    for r in reds:
        d.text((80, y), r.minute, font=font(56), fill=RED, anchor="lm")
        f, t = sized(d, f"Red card: {r.player} ({r.team})", 52, 1500, 34)
        d.text((290, y), t, font=f, fill=RED, anchor="lm")
        y += 104
    img.save(path)


def leaderboard_slide(path, league, title, rows, unit):
    img, d = frame(league, title)
    rows = rows[:7]
    top = max([v for _, _, v in rows] or [1])
    y = 275
    for i, (name, team, v) in enumerate(rows, 1):
        d.text((80, y), f"{i}.", font=font(58), fill=GOLD, anchor="lm")
        f, t = sized(d, name, 58, 640, 38)
        d.text((190, y - 18), t, font=f, fill=WHITE, anchor="lm")
        d.text((190, y + 34), fit(d, team, font(38), 640), font=font(38), fill=GREY, anchor="lm")
        d.rectangle((860, y - 28, 860 + int(620 * v / top), y + 28), fill=PANEL)
        d.rectangle((860, y - 28, 870, y + 28), fill=GOLD)
        d.text((1570, y), f"{v} {unit}" if v != 1 else f"1 {unit[:-1]}", font=font(56), fill=GOLD, anchor="lm")
        y += 104
    img.save(path)


def highlights_slide(path, league, lines):
    img, d = frame(league, "Highlights of the week")
    f = font(52)
    y = 240
    for ln in lines[:8]:
        parts = wrap(d, ln, f, 1650)[:2]
        if y + 64 * len(parts) > 985:
            break
        d.ellipse((90, y + 14, 116, y + 40), fill=GOLD)
        for part in parts:
            d.text((150, y), part, font=f, fill=WHITE)
            y += 64
        y += 30
    img.save(path)


def outro_slide(path, league):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((100, 360), "Thanks for watching", font=font(130), fill=WHITE)
    d.text((100, 570), "Subscribe for a new recap every week", font=font(70), fill=GOLD)
    d.text((100, 950), config.CHANNEL, font=font(54), fill=GREY)
    img.save(path)
