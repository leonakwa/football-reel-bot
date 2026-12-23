"""YouTube thumbnails (1280x720): league name, matchweek, a featured player and the match of the week.
Each league has its own colours. Text is big and outlined, and the bottom-right corner is kept clear (YouTube puts the
video length there)."""
from PIL import Image, ImageChops, ImageDraw, ImageFilter
import render

W, H = 1280, 720
STYLES = {   # league slug: (background top, background bottom, accent)
    "eng.1": ((70, 0, 78), (14, 0, 24), (0, 255, 135)),
    "esp.1": ((150, 14, 28), (30, 3, 10), (255, 200, 40)),
    "ger.1": ((170, 12, 24), (26, 4, 8), (255, 255, 255)),
    "ita.1": ((0, 70, 160), (2, 12, 36), (0, 210, 255)),
    "fra.1": ((14, 36, 110), (3, 8, 28), (205, 255, 0)),
    "ksa.1": ((0, 100, 66), (2, 28, 20), (255, 214, 0)),
    "uefa.champions": ((8, 26, 100), (2, 6, 30), (190, 215, 255)),
    "eng.fa": ((150, 14, 28), (28, 4, 10), (255, 255, 255)),
    "eng.league_cup": ((0, 60, 90), (2, 12, 24), (255, 160, 40)),
}
DEFAULT = ((20, 32, 80), (4, 8, 22), (255, 205, 60))
KICKERS = {"recap": ("RECAP", "RESULTS \u2022 GOALS \u2022 TABLE"), "stats": ("STATS", "SCORERS \u2022 ASSISTS \u2022 CARDS")}


def _gradient(top, bottom):
    mask = Image.linear_gradient("L").resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), bottom), Image.new("RGB", (W, H), top), mask)


def _background(top, bottom, accent):
    img = _gradient(top, bottom).convert("RGBA")
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    d.polygon([(720, 0), (880, 0), (560, H), (400, H)], fill=accent + (34,))
    d.polygon([(900, 0), (940, 0), (720, H), (680, H)], fill=accent + (60,))
    img = Image.alpha_composite(img, over.filter(ImageFilter.GaussianBlur(2))).convert("RGB")
    vig = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(v * 0.55))
    return Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, vig)


def _text(d, xy, text, size, fill, anchor="lm", stroke=7):
    d.text(xy, text, font=render.font(size), fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=(0, 0, 0))


def _league_lines(d, name, maxw):
    """League name in capitals: one line if it fits at a good size, otherwise two balanced lines."""
    name = name.upper()
    for size in range(124, 87, -4):
        if d.textlength(name, font=render.font(size)) <= maxw:
            return [name], size
    words = name.split()
    best = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:])))) if len(words) > 1 else 0
    lines = [" ".join(words[:best]), " ".join(words[best:])] if best else [name]
    for size in range(112, 55, -4):
        if all(d.textlength(l, font=render.font(size)) <= maxw for l in lines):
            return lines, size
    return lines, 56


def _badge(img, d, name, cx, cy, size):
    """A team's crest, or when there is none a plain round badge with a three-letter code."""
    if render.paste_crest(img, name, cx, cy, size):
        return
    code = "".join(w for w in name.split() if w.lower() not in ("fc", "afc", "cf", "sc"))[:3].upper() or "?"
    r = int(size * 0.66)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(236, 239, 246))
    d.text((cx, cy), code, font=render.font(int(size * 0.46)), fill=(16, 20, 36), anchor="mm")


def _chip(img, d, m, cx, cy, w, h, crest, score_size, stacked=False):
    """The match of the week: both crests (or badges) and the score."""
    box = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle((0, 0, w - 1, h - 1), radius=26, fill=(0, 0, 0, 150))
    img.paste(box, (cx - w // 2, cy - h // 2), box)
    if stacked:
        x1, x2, cyc = cx - w // 4, cx + w // 4, cy - h // 4 + 6
        sx, sy = cx, cy + h // 4 + 10
    else:
        x1, x2, cyc = cx - w // 2 + crest // 2 + 34, cx + w // 2 - crest // 2 - 34, cy
        sx, sy = cx, cy
    _badge(img, d, m.home, x1, cyc, crest)
    _badge(img, d, m.away, x2, cyc, crest)
    _text(d, (sx, sy), f"{m.hs}-{m.aws}", score_size, (255, 255, 255), "mm", 8)


def make(path, slug, league, kind, mw, span_text, featured, matches):
    top, bottom, accent = STYLES.get(slug, DEFAULT)
    img = _background(top, bottom, accent)
    d = ImageDraw.Draw(img)
    kicker, strip = KICKERS.get(kind, KICKERS["recap"])
    # ---- left: tag, league, kicker, strip
    tag = f"MATCHWEEK {mw}" if mw else span_text.upper()
    tw = d.textlength(tag, font=render.font(46))
    d.rounded_rectangle((56, 48, 56 + tw + 56, 124), radius=18, fill=accent)
    d.text((56 + 28, 86), tag, font=render.font(46), fill=(10, 10, 20), anchor="lm")
    lines, size = _league_lines(d, league, 720)
    y = 150 + size * 0.62
    for ln in lines:
        _text(d, (60, y), ln, size, (255, 255, 255))
        y += size * 0.98
    ksize = next((k for k in range(210, 100, -6) if d.textlength(kicker, font=render.font(k)) <= 690), 100)
    _text(d, (60, y + ksize * 0.36), kicker, ksize, accent, stroke=8)
    _text(d, (60, 664), strip, 40, (255, 255, 255), stroke=6)
    # ---- right: featured player and the match of the week
    m = max(matches, key=lambda x: (abs(x.hs - x.aws), x.hs + x.aws)) if matches else None
    shown = bool(featured) and render.paste_player(img, featured["name"], featured["team"], 1010, 250, 350)
    if shown:
        _text(d, (1010, 446), featured["name"].upper().split()[-1], 46, (255, 255, 255), "mm", 6)
        if m:
            _chip(img, d, m, 1010, 560, 440, 130, 84, 76)
    elif m:
        _chip(img, d, m, 1010, 340, 440, 400, 150, 130, stacked=True)
    out = img.convert("RGB")
    for q in (90, 82, 74):
        out.save(path, "JPEG", quality=q, optimize=True)
        import os
        if os.path.getsize(path) < 1_900_000:                     # YouTube's classic limit is 2 MB
            break
    return path
