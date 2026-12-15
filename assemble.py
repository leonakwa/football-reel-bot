"""Voice, clips, chapters and final video (ffmpeg)."""
import asyncio, math, os, subprocess
import config


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", path], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


async def _tts(text, path):
    import edge_tts
    for _ in range(5):
        try:
            await edge_tts.Communicate(text, config.VOICE, rate=config.VOICE_RATE).save(path)
            return
        except Exception as ex:
            print("Voice retry:", type(ex).__name__)
            await asyncio.sleep(5)
    raise SystemExit("Voice service failed")


def synth(text, path, dry=False):
    text = (text or "").strip() or "Next up."
    if dry:    # silent audio of roughly the right length, for offline tests
        secs = max(2.0, len(text.split()) / (config.WORDS_PER_MIN / 60))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                        "-t", f"{secs:.2f}", "-q:a", "9", path], check=True)
    else:
        asyncio.run(_tts(text, path))
    return len(text.split())


def _fades(d):
    return [f"fade=t=in:st=0:d={config.FADE},fade=t=out:st={d - config.FADE:.3f}:d={config.FADE}"] if config.FADE > 0 else []


def make_clip(png, mp3, out, index=0):
    """One slide + its narration, with a slow zoom (alternating in and out) and short fades.
    Tries the smooth zoom first; if this ffmpeg can't do it, falls back to a simpler zoom, then to a still slide."""
    d = duration(mp3) + config.CLIP_PAD
    fps = str(config.FPS)
    prog = f"t/{d:.3f}"
    k = f"(1+{config.ZOOM}*{prog})" if index % 2 == 0 else f"(1+{config.ZOOM}*(1-{prog}))"
    frames = d * config.FPS
    zp = f"1+{config.ZOOM}*on/{frames:.1f}" if index % 2 == 0 else f"1+{config.ZOOM}*(1-on/{frames:.1f})"
    attempts = []
    if config.MOTION == "zoom":
        attempts.append(("smooth zoom", png, _fades(d) + [
            f"scale=w='trunc(1920*{k})':h='trunc(1080*{k})':eval=frame:flags=bicubic,crop=1920:1080", "format=yuv420p"], []))
        attempts.append(("basic zoom", png.replace(".png", "_big.png"), [
            f"zoompan=z='{zp}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps={fps}"] + _fades(d) +
            ["format=yuv420p"], []))
    attempts.append(("still slide", png, _fades(d) + ["format=yuv420p"], ["-tune", "stillimage"]))
    for name, src, vf, extra in attempts:
        if name == "basic zoom":
            from PIL import Image
            Image.open(png).resize((2304, 1296), Image.LANCZOS).save(src)
        try:
            _run(["-loop", "1", "-framerate", fps, "-i", src, "-i", mp3, "-vf", ",".join(vf),
                  "-af", f"apad=pad_dur={config.CLIP_PAD}", "-c:v", "libx264", "-preset", "veryfast", *extra,
                  "-c:a", "aac", "-ar", "44100", "-ac", "2", "-r", fps, "-t", f"{d:.3f}", out])
            if abs(duration(out) - d) < 0.6:
                return name
        except (subprocess.CalledProcessError, ValueError):
            pass
        print(f"  ({name} did not work on this device, trying the next option)")
    raise SystemExit("Could not create a video clip. Try MOTION=none FADE=0")


def concat(clips, listfile, out):
    with open(listfile, "w") as fh:
        for c in clips:
            fh.write(f"file '{os.path.abspath(c)}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listfile,
                    "-c", "copy", out], check=True)


def _run(cmd):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + cmd, check=True)


def count_silences(path, min_len=1.0, db=-50):
    """How many silent stretches of at least min_len seconds the audio has."""
    out = subprocess.run(["ffmpeg", "-i", path, "-af", f"silencedetect=noise={db}dB:d={min_len}", "-vn", "-f", "null", "-"],
                         capture_output=True, text=True)
    return out.stderr.count("silence_start")


def prep_bgm(src, out):
    """Cut every silent stretch (start, middle, end) out of the music so it can never go quiet."""
    _run(["-i", src, "-af",
          "silenceremove=start_periods=1:start_threshold=-50dB:stop_periods=-1:stop_duration=0.3:stop_threshold=-50dB",
          "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k", out])


def loop_bgm(src, need_sec, out, fade=3):
    """Repeat the music until it covers need_sec, crossfading each repeat into the next (no gap, no click)."""
    d = duration(src)
    if d <= fade * 3:                       # very short loop: plain repeat
        _run(["-stream_loop", "-1", "-i", src, "-t", f"{need_sec:.1f}", "-c:a", "aac", out])
        return
    n = max(1, math.ceil((need_sec - fade) / (d - fade)) + 1)
    if n == 1:
        os.replace(src, out)
        return
    inputs = []
    for _ in range(n):
        inputs += ["-i", src]
    graph, last = "", "[0]"
    for i in range(1, n):
        label = f"[x{i}]"
        graph += f"{last}[{i}]acrossfade=d={fade}:c1=tri:c2=tri{label};"
        last = label
    _run(inputs + ["-filter_complex", graph.rstrip(";"), "-map", last, "-c:a", "aac", "-b:a", "192k", out])


def add_music(raw, bgm, out, work="build"):
    if not os.path.exists(bgm):
        os.replace(raw, out)
        return
    total = duration(raw)
    clean, looped = f"{work}/bgm_clean.m4a", f"{work}/bgm_loop.m4a"
    prep_bgm(bgm, clean)
    print(f"Music: {duration(bgm):.0f}s original, {duration(clean):.0f}s after removing silent parts")
    loop_bgm(clean, total + 2, looped)
    # steady, quiet music under the voice, with a fade in at the start and a fade out at the end
    _run(["-i", raw, "-i", looped, "-filter_complex",
          f"[1:a]volume={config.BGM_VOLUME},afade=t=in:d=2,afade=t=out:st={max(0, total - 3):.1f}:d=3[bg];"
          "[0:a][bg]amix=inputs=2:duration=first:normalize=0[a]",
          "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out])


def stamp(sec):
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
