"""Voice, clips, chapters and final video (ffmpeg)."""
import asyncio, os, subprocess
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


def make_clip(png, mp3, out):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "25", "-i", png, "-i", mp3,
                    "-c:v", "libx264", "-tune", "stillimage", "-c:a", "aac", "-ar", "44100", "-ac", "2",
                    "-pix_fmt", "yuv420p", "-r", "25", "-shortest", out], check=True)


def concat(clips, listfile, out):
    with open(listfile, "w") as fh:
        for c in clips:
            fh.write(f"file '{os.path.abspath(c)}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listfile,
                    "-c", "copy", out], check=True)


def add_music(raw, bgm, out):
    if not os.path.exists(bgm):
        os.replace(raw, out)
        return
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-stream_loop", "-1", "-i", bgm,
                    "-filter_complex",
                    "[0:a]asplit=2[voice][sc];[1:a]volume=0.3[bg];"
                    "[bg][sc]sidechaincompress=threshold=0.02:ratio=10:attack=20:release=500[duck];"
                    "[voice][duck]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", out], check=True)


def stamp(sec):
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
