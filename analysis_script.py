"""Narration for the analysis video: Gemini writes it from the facts; each part falls back to its plain text."""
import config
import script_writer


def allocate(segs, target):
    """Words per part, scaled so the whole video lands near the target length."""
    base = sum(s["base"] for s in segs) or 1
    k = max(0.8, min(1.7, target / base))
    for s in segs:
        s["words"] = max(20, int(round(s["base"] * k / 5) * 5))
    return k


def build_prompt(league, segs):
    shape = "{" + ", ".join(f'"{s["key"]}": "..."' for s in segs) + "}"
    body = "\n\n".join(f"### {s['key']} (about {s['words']} words)\n{s['facts']}" for s in segs)
    return f"""You are the narrator of a football YouTube channel called {config.CHANNEL_NAME}.
Write the spoken script of a weekly statistics review video for the {league}.
Return ONLY JSON in this exact shape, one text for each part:
{shape}

Rules:
- Each part has about the number of words shown next to its name, and uses only the facts listed under that part.
- Where the facts give movement against last weekend's table, say who moved up, who moved down and who stayed put, and who leads the chart.
- Never invent statistics, injuries, quotes, positions, transfers, results or earlier weeks. If something is not in the facts, leave it out.
- Season totals are season totals and week numbers are week numbers; never mix them up.
- The first part welcomes viewers; the last part asks them to subscribe.
- Plain spoken English. No emojis, no markdown, no stage directions.

{body}"""


def make_script(league, segs, target_words):
    """Returns {key: narration text}. Parts the model skips or breaks use their plain fallback text."""
    allocate(segs, target_words)
    got = script_writer.call_gemini(build_prompt(league, segs)) or {}
    out = {}
    for s in segs:
        v = got.get(s["key"])
        out[s["key"]] = v.strip() if isinstance(v, str) and v.strip() else s["template"]
    return out
