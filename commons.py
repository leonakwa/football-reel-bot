"""Player photos from Wikimedia Commons, used only when the licence allows it.

Finds the player on Wikidata (the footballer whose club matches), reads the photo's licence on Commons, and accepts
only CC0, public domain and CC BY (CC BY-SA too if ALLOW_SA=1). NonCommercial and NoDerivatives are never used.
Returns None when nothing safe is found, and the caller draws a designed card instead."""
import hashlib, html, json, os, re, time, unicodedata
import requests
import config

UA = {"User-Agent": "football-reel-bot/1.0 (https://github.com/leonakwa/football-reel-bot)"}
WIKIDATA = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
CACHE_DIR = "photos"
INDEX = os.path.join(CACHE_DIR, "index.json")
FOOTBALLER = "Q937857"                 # association football player
KEEP_NEGATIVE_DAYS = 30
_index = None
_failures = 0                           # lookups that failed in a row; after 3 we stop trying (no network)
_errors = 0                             # every failed request, so a network problem is never remembered as 'no photo'


def _get(url, params):
    global _failures, _errors
    if _failures >= 3:
        _errors += 1
        return {}
    params = {**params, "format": "json"}
    for i in range(3):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=25)
            if r.status_code == 200:
                _failures = 0
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(3 * (i + 1))
                continue
            _errors += 1
            return {}
        except (requests.RequestException, ValueError):
            time.sleep(2)
    _failures += 1
    _errors += 1
    return {}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)).lower())


_NOISE = {"fc", "afc", "cf", "sc", "ac", "as", "the", "club", "football", "de", "calcio", "sv", "fk", "bk", "sk"}


def _tokens(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return {t for t in re.findall(r"[a-z0-9]+", s) if t not in _NOISE}


def team_match(a, b):
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb and (ta <= tb or tb <= ta))


def license_ok(meta, allow_sa=False):
    """True only for CC0, public domain, CC BY (and CC BY-SA when allowed). Never NC or ND."""
    short = (meta.get("LicenseShortName") or {}).get("value", "").lower()
    lic = (meta.get("License") or {}).get("value", "").lower()
    if lic.startswith(("pd", "cc0", "cc-zero")) or "public domain" in short or short.startswith("cc0"):
        return True
    m = re.match(r"cc-((?:by|sa|nc|nd)(?:-(?:sa|nc|nd))*)-\d", lic)
    if not m:
        return False
    parts = set(m.group(1).split("-"))
    if "nc" in parts or "nd" in parts or "by" not in parts:
        return False
    return "sa" not in parts or allow_sa


def _strip_html(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


def _claim_ids(entity, prop):
    out = []
    for c in (entity.get("claims") or {}).get(prop, []):
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, dict) and v.get("id"):
            out.append(v["id"])
    return out


def _candidates(name):
    found = _get(WIKIDATA, {"action": "wbsearchentities", "search": name, "language": "en", "type": "item", "limit": 8})
    ids = [x["id"] for x in found.get("search", []) if x.get("id")]
    if not ids:
        return {}
    ents = _get(WIKIDATA, {"action": "wbgetentities", "ids": "|".join(ids), "props": "claims|labels|aliases",
                           "languages": "en"}).get("entities", {})
    want = norm(name)
    out = {}
    for qid, e in ents.items():
        if FOOTBALLER not in _claim_ids(e, "P106"):
            continue                                       # not an association footballer
        names = [((e.get("labels") or {}).get("en") or {}).get("value", "")]
        names += [a.get("value", "") for a in (e.get("aliases") or {}).get("en", [])]
        if want in {norm(n) for n in names}:
            out[qid] = e
    return out


def _club_names(entity):
    ids = _claim_ids(entity, "P54")
    if not ids:
        return []
    ents = _get(WIKIDATA, {"action": "wbgetentities", "ids": "|".join(ids[:40]), "props": "labels",
                           "languages": "en"}).get("entities", {})
    return [((e.get("labels") or {}).get("en") or {}).get("value", "") for e in ents.values()]


def _choose(name, team):
    """The one Wikidata footballer that is this player, or None. Needs a matching club, so namesakes are skipped."""
    cands = _candidates(name)
    ok = []
    for qid, e in cands.items():
        if team and any(team_match(team, c) for c in _club_names(e)):
            ok.append(e)
    return ok[0] if len(ok) == 1 else None


def _image_file(entity):
    claims = (entity.get("claims") or {}).get("P18", [])
    claims = sorted(claims, key=lambda c: 0 if c.get("rank") == "preferred" else 1)
    for c in claims:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, str) and v:
            return v
    return None


def _lookup(name, team, allow_sa):
    e = _choose(name, team)
    fname = _image_file(e) if e else None
    if not fname:
        return None
    pages = _get(COMMONS, {"action": "query", "titles": "File:" + fname, "prop": "imageinfo",
                           "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 700}).get("query", {}).get("pages", {})
    info = next(iter(pages.values()), {}).get("imageinfo", [{}])[0]
    meta = info.get("extmetadata") or {}
    if not info.get("thumburl") or not license_ok(meta, allow_sa):
        return None
    if info.get("mime") not in ("image/jpeg", "image/png", "image/webp") or (info.get("width") or 0) < 300:
        return None
    try:
        r = requests.get(info["thumburl"], headers=UA, timeout=30)
        if r.status_code != 200:
            return None
    except requests.RequestException:
        return None
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = os.path.join(CACHE_DIR, hashlib.md5(info["thumburl"].encode()).hexdigest()[:16] + ".img")
    with open(path, "wb") as fh:
        fh.write(r.content)
    lic = (meta.get("LicenseShortName") or {}).get("value", "").strip() or "see licence"
    who = _strip_html((meta.get("Artist") or {}).get("value", "")) or _strip_html((meta.get("Credit") or {}).get("value", "")) or "unknown author"
    who = who[:70]
    return {"path": path, "licence": lic, "author": who, "page": info.get("descriptionurl", ""),
            "licence_url": (meta.get("LicenseUrl") or {}).get("value", ""),
            "short": f"Photo: {who}, {lic}, Wikimedia Commons",
            "full": f"{name}: photo by {who}, {lic}"
                    + (f" ({(meta.get('LicenseUrl') or {}).get('value', '')})" if (meta.get("LicenseUrl") or {}).get("value") else "")
                    + f", via Wikimedia Commons {info.get('descriptionurl', '')}, cropped"}


def _load_index():
    global _index
    if _index is None:
        try:
            _index = json.load(open(INDEX))
        except (OSError, ValueError):
            _index = {}
    return _index


def find_photo(name, team, allow_sa=None):
    """A licence-checked photo record for this player, or None. Results (including 'nothing found') are cached."""
    allow_sa = config.ALLOW_SA if allow_sa is None else allow_sa
    key = f"{norm(name)}|{norm(team)}|{'sa' if allow_sa else 'nosa'}"
    idx = _load_index()
    hit = idx.get(key)
    if hit is not None:
        if hit.get("none") and time.time() - hit.get("at", 0) > KEEP_NEGATIVE_DAYS * 86400:
            pass                                          # old 'nothing found': try again
        elif hit.get("none"):
            return None
        elif os.path.exists(hit.get("path", "")):
            return hit
    before = _errors
    try:
        res = _lookup(name, team, allow_sa)
    except Exception:
        return None                                       # never let a lookup problem stop a video
    if not res and _errors > before:
        return None                                       # a network or server problem is not proof that no photo exists
    idx[key] = res if res else {"none": True, "at": time.time()}
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(INDEX, "w") as fh:
        json.dump(idx, fh)
    time.sleep(0.2)
    return res
