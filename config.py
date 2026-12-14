"""Settings for the weekly recap bot. Add a league by adding one line to LEAGUES."""
import os

CHANNEL = "THE FOOTBALL REEL"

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
