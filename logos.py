"""Club crests: download once from the URL ESPN gives for each team, keep a local copy in logos/."""
import hashlib, os, requests
from PIL import Image

CACHE_DIR = "logos"
_mem = {}
failed = set()          # URLs that could not be downloaded this run


def load(url, cache=CACHE_DIR):
    """The crest as an RGBA image, or None if there is no URL or the download fails."""
    if not url:
        return None
    if url in _mem:
        return _mem[url]
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, hashlib.md5(url.encode()).hexdigest()[:16] + ".png")
    img = None
    try:
        if not os.path.exists(path):
            r = requests.get(url, timeout=20)
            if r.status_code != 200:
                raise ValueError(r.status_code)
            with open(path, "wb") as fh:
                fh.write(r.content)
        img = Image.open(path).convert("RGBA")
    except Exception:
        if os.path.exists(path):      # corrupt download: remove so the next run tries again
            os.remove(path)
        img = None
        failed.add(url)
    _mem[url] = img
    return img
