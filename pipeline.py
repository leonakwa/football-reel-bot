"""Shared build step: segments -> slides, voice, clips, music, chapters, title, description."""
import os
import config, assemble, logos, render


def build(segs, headline, description, dry=False, prefix="", work="build", post=None):
    """segs = [(painter(path), narration text, chapter title or None), ...]. Returns total seconds."""
    os.makedirs(work, exist_ok=True)
    clips, chapters, t, words, used = [], [], 0.0, 0, {}
    for n, (paint, text, chapter) in enumerate(segs):
        paint(f"{work}/s{n}.png")
        words += assemble.synth(text, f"{work}/a{n}.mp3", dry=dry)
        how = assemble.make_clip(f"{work}/s{n}.png", f"{work}/a{n}.mp3", f"{work}/c{n}.mp4", index=n)
        used[how] = used.get(how, 0) + 1
        if chapter:
            chapters.append(f"{assemble.stamp(t)} {chapter}")
        t += assemble.duration(f"{work}/c{n}.mp4")
        clips.append(f"{work}/c{n}.mp4")
        print(f"segment {n + 1}/{len(segs)} done")

    print("Clip styles used:", ", ".join(f"{v} x {k}" for k, v in used.items()))
    assemble.concat(clips, f"{work}/list.txt", f"{work}/raw.mp4")
    video = f"{prefix}video.mp4"
    assemble.add_music(f"{work}/raw.mp4", "bgm.mp3", video, work)
    if os.path.exists("bgm.mp3") and not dry:
        print(f"Silent stretches (1s+) in the final audio: {assemble.count_silences(video)}")

    open(f"{prefix}chapters.txt", "w").write("\n".join(chapters) + "\n")
    if post:                                          # title options, tags and the full description, built from the data
        info = post(chapters, list(render.CREDITS), bool(render.LOGOS))
        open(f"{prefix}title.txt", "w").write(info["title"] + "\n")
        open(f"{prefix}description.txt", "w").write(info["description"])
        open(f"{prefix}title_options.txt", "w").write("\n".join(info["titles"]) + "\n\nHashtags: " + " ".join(info["hashtags"])
                                                      + "\nTags: " + ", ".join(info["tags"]) + "\n")
        open(f"{prefix}tags.txt", "w").write(", ".join(info["tags"]))
    else:
        open(f"{prefix}title.txt", "w").write(headline + "\n")
        open(f"{prefix}description.txt", "w").write(
            description + "\n\n" + "\n".join(chapters) + "\n\nSubscribe for a new video every week.\n"
            + (("\nPlayer photo credits (Wikimedia Commons):\n" + "\n".join(render.CREDITS) + "\n") if render.CREDITS else ""))

    if logos.failed:
        print(f"Note: {len(logos.failed)} club crest(s) could not be downloaded and were left out.")
    mins = t / 60
    print(f"\nVideo length: {mins:.1f} min ({t:.0f}s), {words} spoken words")
    if not dry:
        print(f"Real speaking speed: {words / mins:.0f} words/min  (config.WORDS_PER_MIN is {config.WORDS_PER_MIN})")
    if t < config.MIN_SECONDS:
        print("WARNING: shorter than 8 minutes. Use more days or tune WORDS_PER_MIN.")
    if t > config.MAX_SECONDS:
        print("WARNING: longer than 10 minutes. Use fewer days, or lower TARGET_MINUTES or WORDS_PER_MIN in config.py.")
    return t
