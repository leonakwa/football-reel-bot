# football-reel-bot

Weekly long-form (8 to 10 minute) football recap videos for YouTube: all results, goal scorers with minutes,
assists, top scorers and assists of the week, and highlights (braces, hat-tricks, late goals, red cards).

## Two videos
- `weekly_recap.py`: all results, match-by-match goals and assists, top scorers, highlights.
- `scorer_analysis.py`: weekly stats review: season-so-far top scorers and assists with movement since last weekend, this week's leaders, player spotlights, cards, xG, tackles, team stat leaders, goal timing. Parts without data are left out.
Both read `LEAGUE` and `DAYS`; the second writes `analysis_video.mp4`, `analysis_chapters.txt` and so on.

## Run
1. `python check_leagues.py` confirms every league code in `config.py` returns data.
2. `LEAGUE=eng.1 DAYS=7 GEMINI_API_KEY=... python weekly_recap.py` (or run the **League Recap** workflow on GitHub).
3. Outputs: `video.mp4`, `chapters.txt`, `title.txt`, `description.txt`, `script.json`.

Offline test with fictional data: `python weekly_recap.py --mock sample_week.json --dry`

## Add a league
Add one line to `LEAGUES` in `config.py` and to the workflow's `options` list.

## Tune the length
Every run prints the real speaking speed. Set `WORDS_PER_MIN` in `config.py` to that number.

## Termux (Android)
```
pkg update && pkg upgrade
pkg install python python-pillow ffmpeg unzip
pip install requests edge-tts
termux-setup-storage
cp ~/storage/downloads/football-reel-bot-rewrite.zip ~ && mkdir football-reel-bot && cd football-reel-bot && unzip ../football-reel-bot-rewrite.zip
export GEMINI_API_KEY="your key"
termux-wake-lock
python check_leagues.py
python weekly_recap.py --league eng.1 --days 7
cp video.mp4 ~/storage/movies/
```

## Look
Choose the slide style with `THEME=stadium|pitch|neon|broadcast` (default stadium), e.g. `THEME=pitch python weekly_recap.py`.
Backgrounds are drawn in `themes.py`, no image files needed.

## Club crests
Crests are downloaded once from the link ESPN gives for each team and kept in `logos/`. A crest that can't be downloaded is simply left out. Turn them off with `CRESTS=0`.

## Motion
Every slide has a slow zoom (alternating in and out) and short fades. Settings (environment variables):
- `MOTION=none` turns the zoom off (fastest, good for quick tests); `FADE=0` turns the fades off.
- `ZOOM=0.04` is how much closer a slide gets (0.04 = 4%); `FPS=15` is the frame rate (25 is smoother but slower).
If this device's ffmpeg can't do the smooth zoom, the bot automatically falls back to a simpler zoom, then to plain slides.

## Team colours
Each team's colours come from ESPN and appear as a soft wash and top bars on match slides, bars in the leaderboards and stripes on the timeline and player slides. Colours that are too dark to see are swapped for the team's secondary colour or lightened. Turn off with `TEAM_COLORS=0`.

## Player pictures
A random scorer of the week appears on the title slide, and the top players get a picture on their spotlight slide (analysis video).
- `PLAYER_IMAGES=commons` (default): a licence-checked photo from Wikimedia Commons when one exists, otherwise a designed card (team-colour disc, initials, club crest).
- `PLAYER_IMAGES=card`: always the designed card. `PLAYER_IMAGES=off`: no player on the slides.
- Only CC0, public domain and CC BY photos are used. NonCommercial and NoDerivatives are never used. CC BY-SA is used only with `ALLOW_SA=1`.
- The player must match by name and by club (so namesakes are skipped), otherwise the card is used.
- Used photos are credited on the slide and in `description.txt` ("Player photo credits"). Paste that block into the YouTube description.
- `python check_commons.py eng.1 5` shows how many recent scorers have a usable photo.

## Stats review (scorer_analysis.py)
- The first real run downloads every finished match of the season (a few minutes). They are saved in `cache/`, so later runs only download new matches.
- `DAYS=7` is "this week". "Last weekend's table" is everything before that window, which is how the movement arrows are worked out.
- Run `python check_stats.py eng.1` to see which statistics ESPN provides (xG, tackles, cards...). Parts whose data is missing are skipped, and extra player spotlights fill the time.
- `SEASON_START=2026-08-15` overrides the detected start of the season.

## League table (weekly recap)
League competitions (Premier League, La Liga, Bundesliga, Serie A, Ligue 1, Saudi Pro League) get league table slides, with movement arrows against the table before this week. Cups and the Champions League have no table.
- The table is built from the season's results (3 points for a win, 1 for a draw; ties broken by goal difference, then goals scored). If ESPN's official table shows different points (a points deduction), the official points are used and the narration says so.
- The recap now loads the whole season (saved in `cache/`, shared with the stats review). The first run per league is slow; later runs only download what is new.
- `TABLE=0` turns the table off and gives the old fast recap. Add a league to `TABLE_LEAGUES` in `config.py` to give it a table.
- Offline test: `python weekly_recap.py --season-mock sample_season.json --dry`

## YouTube upload (no more weekly token chores)
A refresh token is a long-lived key. Every run swaps it for a one-hour access token by itself, so nothing needs renewing by hand.
It only expires after 7 days when your Google app is in **Testing** mode. Fix that once:
1. Google Cloud console: create a project, enable **YouTube Data API v3**.
2. Google Auth Platform / OAuth consent screen: user type **External**, add the scope `youtube.upload`, then set **Publishing status to "In production"** (not Testing). An unverified app is fine for your own channel; you click "Advanced > Go to app" once.
3. Credentials: create an **OAuth client ID** of type **Desktop app**. Copy the client ID and secret.
4. Only now (after publishing) get the token, once: `export YT_CLIENT_ID=... YT_CLIENT_SECRET=...` then `python youtube_auth.py`. A token created while in Testing keeps its 7-day limit, so get it after step 2.
5. GitHub: add secrets `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`.
6. Check: `python youtube_upload.py --check` (it warns if the token has an expiry).
7. Use: add `--upload` to either video script, or tick "upload" in the GitHub workflow. `YT_PRIVACY` is private by default; `YT_PUBLISH_AT=2026-12-21T09:00:00Z` schedules the release.
The default allowance is 100 uploads per day per Google project.

## Posting package (made for every video)
Each run writes everything you need to post by hand: `video.mp4`, `thumbnail.jpg`, `title.txt` (best title), `title_options.txt` (3 titles, hashtags and tags),
`description.txt` (summary, chapters, this week's story, credits and sources, hashtags) and `tags.txt`. The analysis video uses the `analysis_` prefix.
- Credits are filled in from what the video really used: ESPN data, club crests (only if crests were used), Wikimedia Commons photographers and licences, and your music.
- Set `MUSIC_CREDIT="Track by Artist (licence, link)"` so the music credit appears. If you leave it empty, add the line yourself.
- Hashtags: YouTube shows the first three above the title and ignores all hashtags if a video has more than 15.
- Thumbnails (1280x720, under 2 MB) use each league's colours, the league name, the matchweek, the featured player and the match of the week.

## Channel name
Set once in `config.py` (`CHANNEL_NAME`, default "Goal Sphere Global") or per run with `CHANNEL_NAME="My Channel"`. It appears in the slide footers, the outro, the narrator prompt and the description. Each YouTube channel needs its own token: when `youtube_auth.py` asks you to approve, choose that channel, and keep one set of `YT_` secrets per channel.
