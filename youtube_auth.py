"""One-time sign-in that gives you a YouTube refresh token. Run it ONCE per channel, after publishing your Google app.

  export YT_CLIENT_ID="..."  YT_CLIENT_SECRET="..."
  python youtube_auth.py

It opens Google's consent page, catches the answer on a local address (127.0.0.1) and prints the refresh token.
Uses only the 'requests' package (works in Termux)."""
import base64, hashlib, http.server, json, os, secrets, shutil, stat, sys, threading, time, urllib.parse
import requests

SCOPE = "https://www.googleapis.com/auth/youtube.upload"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
SAVE_PATH = os.path.expanduser("~/.football_reel_youtube.json")      # outside the repo, so it is never committed


def pkce_pair():
    verifier = secrets.token_urlsafe(64)[:96]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return verifier, challenge


def auth_url(client_id, redirect, state, challenge):
    q = {"client_id": client_id, "redirect_uri": redirect, "response_type": "code", "scope": SCOPE,
         "access_type": "offline", "prompt": "consent", "state": state,
         "code_challenge": challenge, "code_challenge_method": "S256"}
    return AUTH_URL + "?" + urllib.parse.urlencode(q)


def wait_for_code(port, state, timeout=240):
    """Listen on 127.0.0.1 for Google's redirect. Returns the code, or None on timeout."""
    box = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state and "code" in q:
                box["code"] = q["code"][0]
                msg = "Done. You can close this tab and go back to Termux."
            else:
                box["error"] = q.get("error", ["unexpected request"])[0]
                msg = "Something went wrong. Go back to Termux."
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(f"<html><body style='font-family:sans-serif;font-size:22px;padding:30px'>{msg}</body></html>".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", port), H)
    srv.timeout = 2
    end = time.time() + timeout
    try:
        while time.time() < end and "code" not in box and "error" not in box:
            srv.handle_request()
    finally:
        srv.server_close()
    if "error" in box:
        raise SystemExit(f"Google answered with an error: {box['error']}")
    return box.get("code")


def exchange(code, client_id, client_secret, redirect, verifier):
    r = requests.post(TOKEN_URL, data={"code": code, "client_id": client_id, "client_secret": client_secret,
                                        "redirect_uri": redirect, "grant_type": "authorization_code",
                                        "code_verifier": verifier}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"Google refused the code ({r.status_code}): {r.text[:300]}")
    return r.json()


def save(client_id, client_secret, refresh_token):
    with open(SAVE_PATH, "w") as fh:
        json.dump({"client_id": client_id, "client_secret": client_secret, "refresh_token": refresh_token}, fh)
    os.chmod(SAVE_PATH, stat.S_IRUSR | stat.S_IWUSR)


def main():
    cid, secret = os.environ.get("YT_CLIENT_ID"), os.environ.get("YT_CLIENT_SECRET")
    if not cid or not secret:
        raise SystemExit('Set your Google client first:\n  export YT_CLIENT_ID="..."\n  export YT_CLIENT_SECRET="..."')
    port = int(os.environ.get("YT_AUTH_PORT", "8080"))
    redirect = f"http://127.0.0.1:{port}"
    state, (verifier, challenge) = secrets.token_urlsafe(16), pkce_pair()
    url = auth_url(cid, redirect, state, challenge)
    print("Open this link in your browser and approve access to your YouTube channel:\n")
    print(url + "\n")
    if shutil.which("termux-open-url"):
        os.system(f'termux-open-url "{url}" >/dev/null 2>&1')
    print("Waiting for Google (up to 4 minutes)...")
    code = wait_for_code(port, state)
    if not code:
        pasted = input("Nothing arrived. Paste the full address your browser ended on, then press Enter:\n").strip()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(pasted).query)
        code = (q.get("code") or [None])[0]
        if not code:
            raise SystemExit("No code found in that address.")
    tok = exchange(code, cid, secret, redirect, verifier)
    rt = tok.get("refresh_token")
    if not rt:
        raise SystemExit("Google did not return a refresh token. Remove this app at https://myaccount.google.com/permissions "
                         "and run this again.")
    print("\nSUCCESS. Your refresh token (keep it secret):\n")
    print(rt + "\n")
    exp = tok.get("refresh_token_expires_in")
    if exp:
        print(f"WARNING: this token expires in about {int(exp) // 86400} days. That means your Google app is still in 'Testing' mode.")
        print("Set 'Publishing status' to 'In production' in the Google Cloud console, then run this again.\n")
    save(cid, secret, rt)
    print(f"Also saved to {SAVE_PATH} (only you can read it), so local runs need no setup.")
    print("For GitHub, add three repository secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.")


if __name__ == "__main__":
    main()
