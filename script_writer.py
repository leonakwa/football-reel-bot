"""Narration: Gemini writes it from the facts; a plain template is the fallback so a run never dies."""
import json, os, random, re, time, requests
import config
from analysis import label, highlight_lines


def goal_str(g):
    s = f"{g.minute} {g.scorer}"
    if g.team and g.kind != "og":
        s += f" ({g.team})"
    if g.kind == "pen":
        s += " penalty"
    if g.kind == "og":
        s += " own goal"
    if g.assist:
        s += f", assisted by {g.assist}"
    return s


def match_facts(matches):
    lines = []
    for i, m in enumerate(matches, 1):
        lines.append(f"{i}. {label(m)} ({m.date})")
        lines.append("   Goals: " + ("; ".join(goal_str(g) for g in m.goals) if m.goals else "none"))
        if m.tags:
            lines.append("   Notes: " + " ".join(m.tags))
    return "\n".join(lines)


def week_facts(s):
    L = [f"{s['matches']} matches, {s['total_goals']} goals ({s['avg_goals']} per match), "
         f"{s['draws']} draws, {s['clean_sheets']} clean sheets."]
    L.append("Top scorers: " + (", ".join(f"{n} ({t}) {v}" for n, t, v in s["top_scorers"]) or "none"))
    L.append("Top assists: " + (", ".join(f"{n} {v}" for n, t, v in s["top_assists"]) or "none"))
    L.append("Highlights: " + ("; ".join(highlight_lines(s)) or "none"))
    return "\n".join(L)


def word_plan(n_matches, has_assists, has_highlights, has_table=False):
    """How many words each part gets so the whole video lands near the target length."""
    target = int(config.TARGET_MINUTES * config.WORDS_PER_MIN)
    fixed = 45 + 10 * n_matches + 140 + (90 if has_assists else 0) + (150 if has_highlights else 0) + (170 if has_table else 0) + 40
    per = max(70, min(230, (target - fixed) // max(1, n_matches)))
    return {"target": target, "per_match": per, "result": int(per * 0.5), "analysis": per - int(per * 0.5)}


def build_prompt(league, matches, stats, plan, has_assists, has_highlights, table=None):
    shape_extra = ', "table_top": "...", "table_bottom": "..."' if table else ''
    table_rules = ('- "table_top" (about 100 words): the top of the league table: who leads and by how much, and which teams moved up or down this week. '
                   '"table_bottom" (about 70 words): the bottom of the table and the points gap above it. Use only the LEAGUE TABLE facts; '
                   'leave "table_bottom" empty if there are no bottom-of-the-table facts.\n') if table else ''
    table_facts_block = f"\n\nLEAGUE TABLE:\n{table['facts']}" if table else ''
    return f"""You are the narrator of a football YouTube channel called {config.CHANNEL_NAME}.
Write the spoken script of a weekly recap video for the {league}.
Return ONLY JSON in this exact shape:
{{"intro": "...", "matches": [{{"result": "...", "analysis": "..."}}], "scorers": "...", "assists": "...", "highlights": "...", "outro": "..."}}

Rules:
- "matches" has exactly {len(matches)} items, in the same order as the list below.
- "result" (about {plan['result']} words): the teams, the score, every goal scorer with the minute, and who assisted when the facts name an assister.
- "analysis" (about {plan['analysis']} words): how the match unfolded, using the Notes and the goal timing and margin. Add context only if it is in the facts.
- "intro" about 45 words, "scorers" about 140 words (the top scorers of the week and any braces or hat-tricks),
  "assists" about 90 words{'' if has_assists else ' (leave it as an empty string, assist data is missing)'},
  "highlights" about 150 words{'' if has_highlights else ' (leave it as an empty string)'}, "outro" about 40 words and asks viewers to subscribe.
{table_rules}- Use ONLY the facts below. Never invent statistics, injuries, quotes, league positions, transfers or earlier results.
  If an assist is not listed, do not name one.
- Plain spoken English. No emojis, no markdown, no stage directions. Spell out scores like "two-one".

MATCHES:
{match_facts(matches)}

WEEK FACTS:
{week_facts(stats)}{table_facts_block}"""


BUSY = {429, 500, 502, 503, 504}     # "high demand", rate limit, temporary server errors
API = "https://generativelanguage.googleapis.com/v1beta"


def _other_models(key, skip):
    """Ask Google which Gemini models this key can use, so a busy model can be swapped for another."""
    try:
        r = requests.get(f"{API}/models", headers={"x-goog-api-key": key}, params={"pageSize": 200}, timeout=30)
        found = [m["name"].split("/")[-1] for m in r.json().get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
    except Exception:
        return []
    bad = ("image", "tts", "live", "audio", "embedding", "vision", "robotics", "computer")
    ok = [n for n in found if "flash" in n and not any(w in n for w in bad) and n not in skip]
    # stable names before preview/experimental ones, newest-looking names first
    return sorted(ok, key=lambda n: ("preview" in n or "exp" in n, [-ord(c) for c in n]))[:4]


def _try_model(model, prompt, key, tries=3):
    url = f"{API}/models/{model}:generateContent"
    for i in range(tries):
        try:
            r = requests.post(url, headers={"x-goog-api-key": key}, timeout=180,
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"responseMimeType": "application/json"}})
        except requests.RequestException as ex:
            print(f"Gemini {model}: network problem ({type(ex).__name__})")
            r = None
        if r is not None and r.status_code == 200:
            try:
                script = parse_script(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            except (KeyError, IndexError, ValueError):
                script = None
            if script:
                return script
            print(f"Gemini {model}: reply was not usable JSON")
            return None
        if r is not None and r.status_code not in BUSY:
            print(f"Gemini {model}: error {r.status_code} {r.text[:150]}")
            return None                      # bad request or unknown model: no point retrying this one
        wait = min(60, 8 * 2 ** i) + random.uniform(0, 3)
        status = r.status_code if r is not None else "no reply"
        if i < tries - 1:
            print(f"Gemini {model} is busy ({status}), trying again in {wait:.0f}s")
            time.sleep(wait)
    print(f"Gemini {model} stayed busy")
    return None


def call_gemini(prompt):
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        print("No GEMINI_API_KEY, using the template narration.")
        return None
    models = [config.GEMINI_MODEL] + [m.strip() for m in os.environ.get("GEMINI_FALLBACKS", "").split(",") if m.strip()]
    tried = []
    for model in models:
        tried.append(model)
        script = _try_model(model, prompt, key)
        if script:
            return script
    for model in _other_models(key, tried):      # automatic fallback to other available models
        print(f"Switching to {model}")
        script = _try_model(model, prompt, key, tries=2)
        if script:
            return script
    print("Gemini is unavailable right now, using the template narration (shorter video).")
    return None


def parse_script(txt):
    txt = re.sub(r"^```(json)?|```$", "", txt.strip()).strip()
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def template_script(league, matches, stats, table=None):
    def goals_sentence(m):
        bits = []
        for g in m.goals:
            b = f"{g.scorer} scored in minute {g.minute_num}" if g.minute_num else f"{g.scorer} scored"
            if g.kind == "pen":
                b += " from the penalty spot"
            if g.kind == "og":
                b = f"{g.scorer} put the ball into his own net in minute {g.minute_num}"
            if g.assist:
                b += f", set up by {g.assist}"
            bits.append(b)
        return ". ".join(bits) + "." if bits else "There were no goals."
    ms = [{"result": f"{m.home} {m.hs}, {m.away} {m.aws}. {goals_sentence(m)}", "analysis": " ".join(m.tags)}
          for m in matches]
    scorers = "The top scorers this week were " + ", ".join(
        f"{n} with {v}" for n, t, v in stats["top_scorers"][:5]) + "." if stats["top_scorers"] else ""
    assists = "The top assist providers were " + ", ".join(
        f"{n} with {v}" for n, t, v in stats["top_assists"][:5]) + "." if stats["top_assists"] else ""
    return {
        "intro": f"Welcome to the {league} weekly recap. {stats['matches']} matches, "
                 f"{stats['total_goals']} goals. Here is everything that happened.",
        "matches": ms, "scorers": scorers, "assists": assists,
        "highlights": ". ".join(highlight_lines(stats)) + "." if highlight_lines(stats) else "",
        "table_top": table["top"] if table else "", "table_bottom": table["bottom"] if table else "",
        "outro": "Thanks for watching. Subscribe for a new recap every week."}


def make_script(league, matches, stats, has_assists, has_highlights, table=None):
    plan = word_plan(len(matches), has_assists, has_highlights, bool(table))
    script = call_gemini(build_prompt(league, matches, stats, plan, has_assists, has_highlights, table))
    base = template_script(league, matches, stats, table)
    if not script:
        return base, plan
    out = {k: (script.get(k) or "").strip() if isinstance(script.get(k), str) else base[k]
           for k in ("intro", "scorers", "assists", "highlights", "table_top", "table_bottom", "outro")}
    for k in out:
        out[k] = out[k] or base[k]
    ms = script.get("matches") if isinstance(script.get("matches"), list) else []
    out["matches"] = []
    for i, b in enumerate(base["matches"]):          # missing or broken items fall back per match
        g = ms[i] if i < len(ms) and isinstance(ms[i], dict) else {}
        out["matches"].append({"result": str(g.get("result") or b["result"]),
                               "analysis": str(g.get("analysis") or b["analysis"])})
    return out, plan
