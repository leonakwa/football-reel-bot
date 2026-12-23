"""Upload a finished video to YouTube (title, description with chapters, thumbnail). Uses only the 'requests' package.

Credentials: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN in the environment, or the file saved by youtube_auth.py.
The refresh token is exchanged for a short-lived access token on every run, so nothing needs renewing by hand.

  python youtube_upload.py --check                       # test the credentials
  python youtube_upload.py video.mp4 --title-file title.txt --desc-file description.txt --privacy private
"""
import argparse, json, os, sys, time
import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CHUNK = 8 * 1024 * 1024                    # must be a multiple of 256 KB
SAVE_PATH = os.path.expanduser("~/.football_reel_youtube.json")


def credentials():
    c = {k: os.environ.get(f"YT_{k.upper()}") for k in ("client_id", "client_secret", "refresh_token")}
    if not all(c.values()):
        try:
            c = json.load(open(SAVE_PATH))
        except (OSError, ValueError):
            pass
    if not all(c.get(k) for k in ("client_id", "client_secret", "refresh_token")):
        raise SystemExit("No YouTube credentials. Run youtube_auth.py once, or set YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN.")
    return c


def access_token(c):
    """Exchange the long-lived refresh token for a one-hour access token. Returns (token, response)."""
    r = requests.post(TOKEN_URL, data={"client_id": c["client_id"], "client_secret": c["client_secret"],
                                        "refresh_token": c["refresh_token"], "grant_type": "refresh_token"}, timeout=30)
    if r.status_code != 200:
        if "invalid_grant" in r.text:
            raise SystemExit("Google says the refresh token is expired or revoked (invalid_grant).\n"
                             "Most common cause: your Google app is still in 'Testing' mode, where tokens last 7 days.\n"
                             "Fix: set Publishing status to 'In production' in the Google Cloud console, then run youtube_auth.py again.")
        raise SystemExit(f"Could not get an access token ({r.status_code}): {r.text[:300]}")
    j = r.json()
    return j["access_token"], j


def _clean(s, limit):
    return s.replace("<", "(").replace(">", ")")[:limit]       # YouTube rejects angle brackets in titles and descriptions


def _init_session(tok, meta, size, with_ppp=True):
    body = dict(meta)
    part = "snippet,status"
    if with_ppp:
        body["paidProductPlacementDetails"] = {"hasPaidProductPlacement": False}
        part += ",paidProductPlacementDetails"
    return requests.post(UPLOAD_URL, params={"uploadType": "resumable", "part": part}, timeout=60,
                         headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                                  "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
                         data=json.dumps(body))


def upload(video, title, description, tags=None, privacy="private", publish_at=None, category="17", thumbnail=None, say=print):
    """Upload `video`. privacy: private, unlisted or public. publish_at: RFC 3339 time (video stays private until then).
    Returns the video id."""
    c = credentials()
    tok, _ = access_token(c)
    size = os.path.getsize(video)
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}
    if publish_at:
        status.update(privacyStatus="private", publishAt=publish_at)
    meta = {"snippet": {"title": _clean(title, 100), "description": _clean(description, 4900), "categoryId": category,
                        **({"tags": tags} if tags else {})}, "status": status}
    r = _init_session(tok, meta, size)
    if r.status_code == 400:                                    # older API behaviour: unknown extra part. Try without it.
        r = _init_session(tok, meta, size, with_ppp=False)
    if r.status_code != 200 or "Location" not in r.headers:
        raise SystemExit(f"YouTube refused the upload ({r.status_code}): {r.text[:400]}")
    session = r.headers["Location"]
    say(f"Uploading {size / 1e6:.0f} MB ...")
    sent, fails = 0, 0
    with open(video, "rb") as fh:
        while True:
            fh.seek(sent)
            chunk = fh.read(CHUNK)
            end = sent + len(chunk) - 1
            try:
                r = requests.put(session, data=chunk, timeout=300, headers={
                    "Content-Length": str(len(chunk)), "Content-Range": f"bytes {sent}-{end}/{size}"})
                code = r.status_code
            except requests.RequestException:
                code = 0
            if code in (200, 201):
                vid = r.json()["id"]
                break
            if code == 308:                                     # chunk accepted, send the next one
                rng = r.headers.get("Range", "")
                sent = int(rng.split("-")[1]) + 1 if "-" in rng else sent + len(chunk)
                fails = 0
                say(f"  {min(100, sent * 100 // size)}%")
                continue
            fails += 1
            if code in (0, 500, 502, 503, 504) and fails <= 8:  # temporary problem: ask how much arrived, then resume
                time.sleep(min(60, 2 ** fails))
                try:
                    q = requests.put(session, headers={"Content-Length": "0", "Content-Range": f"bytes */{size}"}, timeout=60)
                    if q.status_code == 308 and "Range" in q.headers:
                        sent = int(q.headers["Range"].split("-")[1]) + 1
                    elif q.status_code in (200, 201):
                        vid = q.json()["id"]
                        break
                    elif q.status_code == 308:
                        sent = 0
                except requests.RequestException:
                    pass
                continue
            raise SystemExit(f"Upload failed ({code}): {getattr(r, 'text', '')[:300]}")
    say(f"Uploaded: https://youtu.be/{vid}  ({'scheduled for ' + publish_at if publish_at else privacy})")
    if thumbnail and os.path.exists(thumbnail):
        try:
            tr = requests.post(THUMB_URL, params={"videoId": vid}, timeout=60,
                               headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}, data=open(thumbnail, "rb").read())
            say("Thumbnail set." if tr.status_code == 200 else
                f"Thumbnail not set ({tr.status_code}). Custom thumbnails need a phone-verified channel; the video itself is fine.")
        except requests.RequestException:
            say("Thumbnail not set (network problem). The video itself is fine.")
    return vid


def make_thumbnail(png, out):
    from PIL import Image
    Image.open(png).convert("RGB").resize((1280, 720), Image.LANCZOS).save(out, "JPEG", quality=90)
    return out


def upload_outputs(prefix="", tags=None, say=print):
    """Upload what the video scripts just made: <prefix>video.mp4, title.txt, description.txt, tags.txt, thumbnail.jpg."""
    video = f"{prefix}video.mp4"
    title = open(f"{prefix}title.txt").read().strip()
    desc = open(f"{prefix}description.txt").read()
    if tags is None and os.path.exists(f"{prefix}tags.txt"):
        tags = [t.strip() for t in open(f"{prefix}tags.txt").read().split(",") if t.strip()]
    thumb = f"{prefix}thumbnail.jpg" if os.path.exists(f"{prefix}thumbnail.jpg") else None
    if not thumb and os.path.exists("build/s0.png"):
        thumb = make_thumbnail("build/s0.png", f"build/{prefix}thumb.jpg")
    return upload(video, title, desc, tags=tags, privacy=os.environ.get("YT_PRIVACY", "private"),
                  publish_at=os.environ.get("YT_PUBLISH_AT") or None, thumbnail=thumb, say=say)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--check", action="store_true", help="test the credentials without uploading")
    ap.add_argument("--title-file", default="title.txt")
    ap.add_argument("--desc-file", default="description.txt")
    ap.add_argument("--privacy", default=os.environ.get("YT_PRIVACY", "private"), choices=["private", "unlisted", "public"])
    ap.add_argument("--publish-at", default=os.environ.get("YT_PUBLISH_AT"), help="e.g. 2026-12-21T09:00:00Z")
    ap.add_argument("--thumb")
    a = ap.parse_args()
    if a.check:
        tok, j = access_token(credentials())
        print("OK: Google accepted your credentials.")
        if j.get("refresh_token_expires_in"):
            print(f"WARNING: this refresh token expires in about {int(j['refresh_token_expires_in']) // 86400} days "
                  "(your Google app is probably in 'Testing' mode). Publish the app and run youtube_auth.py again.")
        else:
            print("No expiry reported for this token.")
        return
    if not a.video:
        ap.error("give a video file, or use --check")
    upload(a.video, open(a.title_file).read().strip(), open(a.desc_file).read(), privacy=a.privacy,
           publish_at=a.publish_at, thumbnail=a.thumb)


if __name__ == "__main__":
    main()
