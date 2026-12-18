"""Slides (1920x1080, YouTube landscape). Text is sized for phone screens."""
import os, random
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageOps
import config, commons, logos, themes
from analysis import goal_sides

W, H = 1920, 1080
BG, PANEL = (12, 20, 40), (30, 44, 80)
THEME = "stadium"
GOLD, WHITE, GREY, SOFT, RED = (255, 210, 60), (255, 255, 255), (165, 175, 195), (210, 220, 235), (240, 100, 100)
PALETTES = {   # accent colour and panel colour that go with each background
    "stadium": {"accent": (255, 205, 60), "panel": (30, 44, 80)},
    "pitch": {"accent": (200, 255, 100), "panel": (14, 74, 54)},
    "neon": {"accent": (80, 230, 255), "panel": (48, 28, 90)},
    "broadcast": {"accent": (255, 205, 60), "panel": (42, 47, 66)},
}
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_PATHS = [os.path.join(HERE, "DejaVuSans-Bold.ttf"),   # bundled, works on Termux too
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
ROWS_PER_RESULTS_SLIDE = 7


def set_theme(name):
    global THEME, GOLD, PANEL
    THEME = name if name in PALETTES else "stadium"
    GOLD, PANEL = PALETTES[THEME]["accent"], PALETTES[THEME]["panel"]


LOGOS = {}          # team name -> crest URL
_plates = {}


def set_logos(matches):
    LOGOS.clear()
    if not config.CRESTS:
        return
    for m in matches:
        if m.home_logo:
            LOGOS[m.home] = m.home_logo
        if m.away_logo:
            LOGOS[m.away] = m.away_logo


COLORS = {}         # team name -> (r, g, b), already made bright enough to see on a dark slide


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lum(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _visible(c, minimum=95):
    """Lighten a colour that is too dark to show on a dark background."""
    l = _lum(c)
    if l >= minimum:
        return c
    k = (minimum - l) / (255 - l)
    return tuple(int(v + (255 - v) * k) for v in c)


def _pick(primary, alt):
    if not primary:
        return None
    p = _rgb(primary)
    if alt and _lum(p) < 60 and _lum(_rgb(alt)) > _lum(p):      # primary is near black: the secondary colour shows better
        p = _rgb(alt)
    return _visible(p)


def _dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def set_colors(matches):
    COLORS.clear()
    if not config.TEAM_COLORS:
        return
    for m in matches:
        h, a = _pick(m.home_color, m.home_alt), _pick(m.away_color, m.away_alt)
        if h and a and _dist(h, a) < 70 and m.away_alt:          # two near-identical colours: give the away side its secondary
            a2 = _visible(_rgb(m.away_alt))
            if _dist(h, a2) >= 70:
                a = a2
        if h:
            COLORS.setdefault(m.home, h)
        if a:
            COLORS.setdefault(m.away, a)


def team_color(name):
    return COLORS.get(name)


def _wash_mask(strength, left):
    g = Image.linear_gradient("L").rotate(90).resize((960, 1080))       # black on the left -> white on the right
    if left:
        g = ImageOps.mirror(g)
    return g.point(lambda v: int(v * strength))


def apply_wash(img, home, away):
    """Soft colour wash behind each half of the slide, strongest at the outer edges."""
    for col, left in ((home, True), (away, False)):
        if col:
            s = 0.20 if _lum(col) > 190 else 0.30
            img.paste(col, (0 if left else 960, 0), _wash_mask(s, left))
    return img


IMAGES = {}         # (player, team) -> (PIL photo, credit record) from Wikimedia Commons, or None
CREDITS = []        # credit lines for every photo actually used in this video (goes into the description)


def _commons_image(name, team):
    key = (name, team)
    if key not in IMAGES:
        info = commons.find_photo(name, team) if config.PLAYER_IMAGES == "commons" else None
        img = None
        if info:
            try:
                img = Image.open(info["path"]).convert("RGBA")
            except Exception:
                img = None
        IMAGES[key] = (img, info) if img else None
    return IMAGES[key]


def pick_featured(players):
    """A random scorer of the week for the title slide. Prefers one with a licence-checked photo."""
    if config.PLAYER_IMAGES == "off":
        return None
    cands = [p for p in players if p["goals"] > 0]
    if not cands:
        return None
    random.shuffle(cands)
    if config.PLAYER_IMAGES == "commons":
        for p in cands[:8]:
            if _commons_image(p["name"], p["team"]):
                return {"name": p["name"], "team": p["team"], "goals": p["goals"], "kind": "photo"}
    p = cands[0]
    return {"name": p["name"], "team": p["team"], "goals": p["goals"], "kind": "card"}


def _circle_mask(size):
    big = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(big).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    return big.resize((size, size), Image.LANCZOS)


def _ring(img, cx, cy, size, ring):
    ImageDraw.Draw(img).ellipse((cx - size // 2 - 5, cy - size // 2 - 5, cx + size // 2 + 5, cy + size // 2 + 5),
                                outline=ring, width=8)


def _initials(name):
    parts = name.split()
    return ((parts[0][0] + (parts[-1][0] if len(parts) > 1 else "")) if parts else "?").upper()


def _photo_disc(img, ph, cx, cy, size, ring):
    disc = Image.new("RGB", (size, size), tuple(int(c * 0.35) for c in ring))
    k = max(size / ph.width, size / ph.height)                 # fill the circle, keep the head near the top
    p2 = ph.resize((max(1, int(ph.width * k)), max(1, int(ph.height * k))), Image.LANCZOS)
    disc.paste(p2, ((size - p2.width) // 2, 0 if p2.height >= size else size - p2.height), p2)
    img.paste(disc, (cx - size // 2, cy - size // 2), _circle_mask(size))
    _ring(img, cx, cy, size, ring)


def _card_disc(img, name, team, cx, cy, size, ring):
    """Designed card for a player with no usable photo: team-colour disc, initials, club crest."""
    glow = Image.radial_gradient("L").resize((size, size))                # 0 in the centre -> 255 at the edge
    disc = Image.composite(Image.new("RGB", (size, size), tuple(int(c * 0.30) for c in ring)),
                           Image.new("RGB", (size, size), tuple(int(c * 0.75) for c in ring)), glow)
    ink = (20, 24, 36) if _lum(ring) > 190 else WHITE
    ImageDraw.Draw(disc).text((size // 2, size // 2), _initials(name), font=font(int(size * 0.42)), fill=ink, anchor="mm")
    img.paste(disc, (cx - size // 2, cy - size // 2), _circle_mask(size))
    _ring(img, cx, cy, size, ring)
    paste_crest(img, team, cx + int(size * 0.36), cy + int(size * 0.36), int(size * 0.30))


def paste_player(img, name, team, cx, cy, size):
    """The player's licence-checked photo in a circle (with its credit), or a designed card. None if switched off."""
    if config.PLAYER_IMAGES == "off":
        return None
    ring = team_color(team) or GOLD
    got = _commons_image(name, team) if config.PLAYER_IMAGES == "commons" else None
    if got:
        ph, info = got
        _photo_disc(img, ph, cx, cy, size, ring)
        if info["full"] not in CREDITS:
            CREDITS.append(info["full"])
        d = ImageDraw.Draw(img)
        d.text((W - 80, 1004), fit(d, info["short"], font(28), 1150), font=font(28), fill=GREY, anchor="rm")
        return "photo"
    _card_disc(img, name, team, cx, cy, size, ring)
    return "card"


def _crest(name):
    return logos.load(LOGOS.get(name)) if name in LOGOS else None


def has_crest(name):
    return _crest(name) is not None


def paste_crest(img, name, cx, cy, size):
    """Crest on a soft light disc (so dark crests stay visible on a dark background), centred at cx, cy."""
    c = _crest(name)
    if c is None:
        return False
    r = int(size * 0.66)
    if r not in _plates:
        big = Image.new("L", (r * 8, r * 8), 0)
        ImageDraw.Draw(big).ellipse((0, 0, r * 8 - 1, r * 8 - 1), fill=232)
        _plates[r] = big.resize((r * 2, r * 2), Image.LANCZOS)
    img.paste((246, 248, 253), (cx - r, cy - r), _plates[r])
    c = c.copy()
    c.thumbnail((size, size), Image.LANCZOS)
    img.paste(c, (cx - c.width // 2, cy - c.height // 2), c)
    return True


def canvas():
    return themes.background(THEME)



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


def frame(league, heading=None, wash=None):
    img = canvas()
    if wash:
        apply_wash(img, *wash)
    d = ImageDraw.Draw(img)
    d.text((80, 30), league, font=font(74), fill=GOLD)
    if heading:
        f, t = sized(d, heading, 50, W - 160, 34)
        d.text((80, 118), t, font=f, fill=SOFT)
    d.rectangle((80, 190, W - 80, 195), fill=GOLD)
    d.text((80, 1000), config.CHANNEL, font=font(38), fill=GREY)
    return img, d


def title_slide(path, league, subtitle, kicker="Weekly Recap", featured=None):
    img = canvas()
    d = ImageDraw.Draw(img)
    f, t = sized(d, league, 150, 1150 if featured else W - 200, 80)
    d.text((100, 320), t, font=f, fill=GOLD)
    d.text((100, 520), kicker, font=font(110), fill=WHITE)
    d.text((100, 680), subtitle, font=font(60), fill=SOFT)
    d.text((100, 950), config.CHANNEL, font=font(54), fill=GREY)
    if featured and paste_player(img, featured["name"], featured["team"], 1570, 400, 380):
        f2, t2 = sized(d, featured["name"], 56, 640, 36)
        d.text((1570, 660), t2, font=f2, fill=WHITE, anchor="mm")
        d.text((1570, 725), featured["team"] or "", font=font(40), fill=GREY, anchor="mm")
        n = featured["goals"]
        d.text((1570, 790), f"Featured scorer: {n} goal{'s' if n != 1 else ''}", font=font(36), fill=SOFT, anchor="mm")
    img.save(path)


def results_slide(path, league, chunk, part, parts):
    img, d = frame(league, "All results" + (f" ({part}/{parts})" if parts > 1 else ""))
    y = 255
    for m in chunk:
        hc, ac = has_crest(m.home), has_crest(m.away)
        fh, home = sized(d, m.home, 60, 660 if hc else 770, 38)
        fa, away = sized(d, m.away, 60, 660 if ac else 770, 38)
        d.text((750 if hc else 850, y), home, font=fh, fill=WHITE, anchor="rm")
        d.text((960, y), f"{m.hs} - {m.aws}", font=font(76), fill=GOLD, anchor="mm")
        d.text((1170 if ac else 1070, y), away, font=fa, fill=WHITE, anchor="lm")
        paste_crest(img, m.home, 810, y, 72)
        paste_crest(img, m.away, 1110, y, 72)
        y += 104
    img.save(path)


def match_score_slide(path, league, m):
    hc, ac = team_color(m.home), team_color(m.away)
    img, d = frame(league, m.date, wash=(hc, ac))
    for col, x0 in ((hc, 0), (ac, 960)):
        if col:
            d.rectangle((x0, 0, x0 + 959, 12), fill=col)
    for cx, team in ((480, m.home), (1440, m.away)):
        paste_crest(img, team, cx, 285, 140)
        f, t = sized(d, team, 76, 880, 44)
        d.text((cx, 425), t, font=f, fill=WHITE, anchor="mm")
    d.text((960, 565), f"{m.hs} - {m.aws}", font=font(210), fill=GOLD, anchor="mm")
    small = font(48)
    if not m.goals:
        d.text((960, 760), "No goals", font=small, fill=SOFT, anchor="mm")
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
            f, t = sized(d, text, 48, 880 if side != "mid" else 1500, 34)
            d.text((centre[side], 715 + k * 62), t, font=f, fill=SOFT, anchor="mm")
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
        col = team_color(g.team)
        if col:
            d.rounded_rectangle((52, y - 38, 62, y + 38), radius=4, fill=col)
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


def leaderboard_slide(path, league, title, rows, unit, moves=None, ranks=None):
    img, d = frame(league, title)
    rows = rows[:7]
    top = max([v for _, _, v in rows] or [1]) or 1
    bar_w, val_x = (440, 1370) if moves else (620, 1570)
    y = 275
    for i, (name, team, v) in enumerate(rows, 1):
        d.text((80, y), f"{ranks[i - 1] if ranks else i}.", font=font(58), fill=GOLD, anchor="lm")
        if paste_crest(img, name, 215, y, 62):          # team rows (e.g. highest scoring teams)
            f, t = sized(d, name, 58, 520, 38)
            d.text((285, y), t, font=f, fill=WHITE, anchor="lm")
        else:
            f, t = sized(d, name, 58, 640, 38)
            d.text((190, y - 18), t, font=f, fill=WHITE, anchor="lm")
            tx = 190
            if team and paste_crest(img, team, 212, y + 34, 30):
                tx = 242
            d.text((tx, y + 34), fit(d, team, font(38), 620), font=font(38), fill=GREY, anchor="lm")
        col = team_color(team) or team_color(name)
        d.rectangle((860, y - 28, 860 + int(bar_w * v / top), y + 28), fill=col or PANEL)
        d.rectangle((860, y - 28, 870, y + 28), fill=(255, 255, 255) if col else GOLD)
        label = f"{v:g} {unit}" if (v != 1 or not unit.endswith("s")) else f"1 {unit[:-1]}"
        d.text((val_x, y), label, font=font(56), fill=GOLD, anchor="lm")
        if moves:
            mv = moves[i - 1]
            colr = (110, 225, 130) if mv.startswith("▲") else (240, 100, 100) if mv.startswith("▼") else GOLD if mv == "NEW" else GREY
            d.text((1735, y), mv, font=font(50), fill=colr, anchor="lm")
        y += 104
    if moves:
        d.text((1735, 232), "vs last week", font=font(26), fill=GREY, anchor="lm")
    img.save(path)


def table_slide(path, league, rows, part, parts):
    """League table, up to 10 rows per slide: position, movement, crest, team, P W D L GD Pts."""
    img, d = frame(league, "League table" + (f" ({part}/{parts})" if parts > 1 else ""))
    for x, t in ((1010, "P"), (1100, "W"), (1190, "D"), (1280, "L"), (1430, "GD"), (1670, "Pts")):
        d.text((x, 232), t, font=font(34), fill=GREY, anchor="mm")
    y = 300
    for k, r in enumerate(rows):
        if k % 2 == 0:
            d.rounded_rectangle((60, y - 34, W - 60, y + 34), radius=14, fill=PANEL)
        d.text((130, y), str(r["pos"]), font=font(46), fill=GOLD if r["pos"] == 1 else WHITE, anchor="mm")
        mv = r.get("move", "")
        if mv:
            colr = (110, 225, 130) if mv.startswith("▲") else (240, 100, 100) if mv.startswith("▼") else GREY
            d.text((225, y), mv, font=font(36), fill=colr, anchor="mm")
        crest = paste_crest(img, r["team"], 320, y, 50)
        f, t = sized(d, r["team"], 46, 560 if crest else 610, 30)
        d.text((385 if crest else 300, y), t, font=f, fill=WHITE, anchor="lm")
        for x, v in ((1010, r["p"]), (1100, r["w"]), (1190, r["d"]), (1280, r["l"])):
            d.text((x, y), str(v), font=font(44), fill=SOFT, anchor="mm")
        d.text((1430, y), f"{r['gd']:+d}" if r["gd"] else "0", font=font(44), fill=SOFT, anchor="mm")
        d.text((1670, y), str(r["pts"]), font=font(52), fill=GOLD, anchor="mm")
        y += 70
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
    img = canvas()
    d = ImageDraw.Draw(img)
    d.text((100, 360), "Thanks for watching", font=font(130), fill=WHITE)
    d.text((100, 570), "Subscribe for a new recap every week", font=font(70), fill=GOLD)
    d.text((100, 950), config.CHANNEL, font=font(54), fill=GREY)
    img.save(path)


def spotlight_slide(path, league, p, rank):
    from analysis import opponent
    img, d = frame(league, f"Player spotlight  #{rank}")
    has_photo = paste_player(img, p["name"], p["team"], 1740, 308, 220)
    f, t = sized(d, p["name"], 100, 1450 if has_photo else W - 160, 60)
    d.text((80, 285), t, font=f, fill=WHITE, anchor="lm")
    tx = 80
    if p["team"] and paste_crest(img, p["team"], 118, 365, 56):
        tx = 175
    d.text((tx, 365), p["team"] or "", font=font(52), fill=GREY, anchor="lm")
    col = team_color(p["team"])
    if col:
        d.rounded_rectangle((80, 402, 80 + 460, 414), radius=6, fill=col)
    boxes = [("GOALS", p["goals"]), ("ASSISTS", p["assists"]), ("PENALTIES", p["pens"])]
    for i, (lab, val) in enumerate(boxes):
        x = 80 + i * 590
        d.rounded_rectangle((x, 430, x + 540, 640), radius=24, fill=PANEL)
        d.text((x + 270, 520), str(val), font=font(120), fill=GOLD, anchor="mm")
        d.text((x + 270, 603), lab, font=font(38), fill=SOFT, anchor="mm")
    y = 700
    lines = []
    for m, g in p["goal_events"]:
        lines.append(("Goal", g.minute, opponent(m, g.team), f"{m.hs}-{m.aws}"))
    for m, g in p["assist_events"]:
        lines.append(("Assist", g.minute, opponent(m, g.team), f"{m.hs}-{m.aws}"))
    for kind, minute, opp, score in lines[:5]:
        txt = f"{kind} {minute}  v {opp}  ({score})" if opp else f"{kind} {minute}"
        f2, t2 = sized(d, txt, 46, W - 200, 32)
        d.text((100, y), t2, font=f2, fill=SOFT, anchor="lm")
        y += 62
    img.save(path)


def timing_slide(path, league, buckets):
    img, d = frame(league, "When the goals came")
    top = max([v for _, v in buckets] or [1]) or 1
    base, height = 880, 520
    for i, (lab, v) in enumerate(buckets):
        x = 130 + i * 280
        h = int(height * v / top)
        d.rectangle((x, base - h, x + 220, base), fill=GOLD if v == top else (90, 120, 190))
        d.text((x + 110, base - h - 40), str(v), font=font(64), fill=WHITE, anchor="mm")
        d.text((x + 110, base + 50), lab, font=font(46), fill=SOFT, anchor="mm")
    d.text((960, 975), "minute of the match", font=font(34), fill=GREY, anchor="mm")
    img.save(path)


def breakdown_slide(path, league, title, items):
    """Big-number boxes. A label may hold two lines separated by '|' (e.g. 'Most shots|Northgate FC')."""
    img, d = frame(league, title)
    for i, (lab, val) in enumerate(items[:6]):
        x, y = 80 + (i % 3) * 600, 250 + (i // 3) * 360
        d.rounded_rectangle((x, y, x + 560, y + 320), radius=28, fill=PANEL)
        if "|" in lab:
            l1, l2 = lab.split("|", 1)
            d.text((x + 280, y + 105), str(val), font=font(130), fill=GOLD, anchor="mm")
            f, t = sized(d, l1, 42, 520, 30)
            d.text((x + 280, y + 215), t, font=f, fill=SOFT, anchor="mm")
            f, t = sized(d, l2, 40, 520, 26)
            d.text((x + 280, y + 272), t, font=f, fill=WHITE, anchor="mm")
        else:
            d.text((x + 280, y + 120), str(val), font=font(150), fill=GOLD, anchor="mm")
            f, t = sized(d, lab, 46, 520, 30)
            d.text((x + 280, y + 255), t, font=f, fill=SOFT, anchor="mm")
    img.save(path)



set_theme(config.THEME)
