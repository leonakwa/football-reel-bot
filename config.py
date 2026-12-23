"""Settings for the weekly recap bot. Add a league by adding one line to LEAGUES."""
import os

CHANNEL_NAME = os.environ.get("CHANNEL_NAME", "Goal Sphere Global")   # your channel; change it here or with CHANNEL_NAME=...
CHANNEL = CHANNEL_NAME.upper()                                        # how it appears on the slides

# ESPN league slugs. Run `python check_leagues.py` to confirm each one returns data.
LEAGUES = {
    "eng.1": "Premier League",
    "esp.1": "La Liga",
    "ger.1": "Bundesliga",
    "ita.1": "Serie A",
    "fra.1": "Ligue 1",
    "uefa.champions": "Champions League",
    "ksa.1": "Saudi Pro League",
    "eng.fa": "FA Cup",
    "eng.league_cup": "Carabao Cup",
    "esp.copa_del_rey": "Copa del Rey",
    "ger.dfb_pokal": "DFB Pokal",
    "fra.coupe_de_france": "Coupe de France",
    "ita.coppa_italia": "Coppa Italia",
}

# Length target: aim for the middle of 8 to 10 minutes.
TARGET_MINUTES = 9.0
WORDS_PER_MIN = 155      # speaking speed of the voice; every run prints the real value, tune this
MIN_SECONDS = 480
MAX_SECONDS = 600

VOICE = os.environ.get("VOICE", "en-US-GuyNeural")
VOICE_RATE = os.environ.get("VOICE_RATE", "+0%")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")

# Background music level under the voice (0.10 quiet, 0.20 louder). Steady level, no ducking.
BGM_VOLUME = float(os.environ.get("BGM_VOLUME", "0.15"))

# Slide look: stadium, pitch, neon or broadcast (see themes.py)
THEME = os.environ.get("THEME", "stadium")

# Club crests next to team names (set CRESTS=0 to turn off)
CRESTS = os.environ.get("CRESTS", "1") != "0"

# Motion: slow zoom on every slide (alternating in and out) and short fades between slides.
MOTION = os.environ.get("MOTION", "zoom")        # "zoom" or "none"
ZOOM = float(os.environ.get("ZOOM", "0.04"))     # 0.04 = 4% closer by the end of a slide
FADE = float(os.environ.get("FADE", "0.25"))     # seconds of fade at each end of a slide (0 = no fades)
CLIP_PAD = 0.3                                   # short pause after each narration
FPS = int(os.environ.get("FPS", "15"))                # 15 renders fast and the slow zoom still looks smooth; 25 is smoother but slower

# Team colours as accents (set TEAM_COLORS=0 to turn off)
TEAM_COLORS = os.environ.get("TEAM_COLORS", "1") != "0"

# Player pictures: "commons" = licence-checked Wikimedia Commons photo, or a designed card when none is usable;
#                  "card" = always a designed card; "off" = no player on the title slide.
PLAYER_IMAGES = os.environ.get("PLAYER_IMAGES", "commons")
# Also accept CC BY-SA photos (they carry share-alike conditions). Default: only CC0, public domain and CC BY.
ALLOW_SA = os.environ.get("ALLOW_SA", "0") == "1"

# Competitions with a normal league table. Cups and the Champions League are not listed, so they get no table.
TABLE_LEAGUES = {"eng.1", "esp.1", "ger.1", "ita.1", "fra.1", "ksa.1"}

# Credit line for your background music, shown in the video description. Example: "Track name by Artist (licence, link)"
MUSIC_CREDIT = os.environ.get("MUSIC_CREDIT", "")
