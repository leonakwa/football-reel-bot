# football-reel-bot

Weekly long-form (8 to 10 minute) football recap videos for YouTube: all results, goal scorers with minutes,
assists, top scorers and assists of the week, and highlights (braces, hat-tricks, late goals, red cards).

## Run
1. `python check_leagues.py` confirms every league code in `config.py` returns data.
2. `LEAGUE=eng.1 DAYS=7 GEMINI_API_KEY=... python weekly_recap.py` (or run the **League Recap** workflow on GitHub).
3. Outputs: `video.mp4`, `chapters.txt`, `title.txt`, `description.txt`, `script.json`.

Offline test with fictional data: `python weekly_recap.py --mock sample_week.json --dry`

## Add a league
Add one line to `LEAGUES` in `config.py` and to the workflow's `options` list.

## Tune the length
Every run prints the real speaking speed. Set `WORDS_PER_MIN` in `config.py` to that number.
