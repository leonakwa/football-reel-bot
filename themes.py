"""Procedural slide backgrounds: drawn in code, so no image files and nothing to license."""
import random
from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 1920, 1080
_cache = {}


def _gradient(top, bottom):
    mask = Image.linear_gradient("L").resize((W, H))
    return Image.composite(Image.new("RGB", (W, H), bottom), Image.new("RGB", (W, H), top), mask)


def _glow(draw_fn, blur):
    """Draw on a quarter-size canvas, blur it, scale up: soft light, cheap to compute."""
    small = Image.new("RGB", (W // 4, H // 4), (0, 0, 0))
    draw_fn(ImageDraw.Draw(small))
    return small.filter(ImageFilter.GaussianBlur(blur)).resize((W, H), Image.BILINEAR)


def _vignette(img, strength):
    m = Image.radial_gradient("L").resize((W, H)).point(lambda v: int(v * strength))
    return Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, m)


def stadium():
    bg = _gradient((10, 18, 44), (2, 5, 14))
    bg = ImageChops.add(bg, _glow(lambda d: (d.ellipse((-90, -130, 210, 70), fill=(80, 100, 150)),
                                             d.ellipse((270, -130, 570, 70), fill=(80, 100, 150))), 26))
    rnd = random.Random(7)

    def dots(d):
        for _ in range(30):
            x, y, r = rnd.randint(0, 480), rnd.randint(100, 270), rnd.randint(4, 12)
            d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([(30, 40, 70), (42, 36, 64), (36, 54, 86)]))
    return _vignette(ImageChops.add(bg, _glow(dots, 3)), 0.55)


def pitch():
    bg = _gradient((8, 56, 40), (3, 18, 14))
    stripes = Image.new("RGB", (W, H), (0, 0, 0))
    ds = ImageDraw.Draw(stripes)
    for x in range(0, W, 240):
        ds.rectangle((x, 0, x + 120, H), fill=(7, 16, 11))
    lines = Image.new("RGB", (W, H), (0, 0, 0))
    d, c, w = ImageDraw.Draw(lines), (40, 100, 76), 5
    d.rectangle((70, 70, W - 70, H - 70), outline=c, width=w)
    d.line((W // 2, 70, W // 2, H - 70), fill=c, width=w)
    d.ellipse((W // 2 - 200, H // 2 - 200, W // 2 + 200, H // 2 + 200), outline=c, width=w)
    d.rectangle((70, H // 2 - 260, 330, H // 2 + 260), outline=c, width=w)
    d.rectangle((W - 330, H // 2 - 260, W - 70, H // 2 + 260), outline=c, width=w)
    bg = ImageChops.add(ImageChops.add(bg, stripes), lines.filter(ImageFilter.GaussianBlur(1)))
    return _vignette(bg, 0.7)


def neon():
    bg = _gradient((20, 8, 44), (3, 2, 12))

    def bands(d):
        d.polygon([(300, 300), (420, -30), (470, -30), (350, 300)], fill=(130, 26, 140))
        d.polygon([(345, 300), (462, -30), (482, -30), (402, 300)], fill=(20, 130, 160))
        d.polygon([(-20, 250), (60, -10), (82, -10), (2, 260)], fill=(20, 110, 140))
    return _vignette(ImageChops.add(bg, _glow(bands, 2)), 0.5)


def broadcast():
    bg = _gradient((26, 29, 40), (9, 10, 16))
    d = ImageDraw.Draw(bg)
    d.polygon([(W - 260, 0), (W, 0), (W, 260)], fill=(150, 22, 44))
    d.polygon([(W - 120, 0), (W, 0), (W, 120)], fill=(215, 38, 62))
    d.rectangle((0, H - 12, W, H), fill=(215, 38, 62))
    d.rectangle((0, H - 18, W, H - 15), fill=(235, 235, 240))
    return _vignette(bg, 0.45)


BUILDERS = {"stadium": stadium, "pitch": pitch, "neon": neon, "broadcast": broadcast}


def background(name):
    if name not in _cache:
        _cache[name] = BUILDERS.get(name, stadium)()
    return _cache[name].copy()
