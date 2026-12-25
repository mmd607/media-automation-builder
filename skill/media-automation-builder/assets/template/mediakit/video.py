"""Make one video: timeline, sound, frames, encode."""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from . import audio
from .config import FORMATS, locate
from .media import MediaError, clip_frames, picture, probe
from .timeline import build_scenes, caption_times, crowded, read_srt, write_srt


def plan(recipe, item: dict, work: Path) -> dict:
    """Everything that is the same for all formats of one item."""
    v = recipe["video"]
    voices, captions, notes = [], [], []
    if v["voice"] == "piper":
        work.mkdir(parents=True, exist_ok=True)
        files = [work / f"voice{i}.wav" for i in range(len(item["narration"]))]
        lengths = [audio.speak(t, locate(recipe.root, v["voice_model"]), f) for t, f in zip(item["narration"], files)]
        scenes = build_scenes(item, v["seconds"], spoken=lengths)
        voices = [(f, s.start + 0.25) for f, s in zip(files, scenes)]
        for s, n in zip(scenes, lengths):
            captions += caption_times(s.text.replace("*", ""), s.start + 0.25, n)
    elif v["voice"] == "file":
        total = probe(item["voice_file"])["seconds"]
        scenes = build_scenes(item, v["seconds"], total=total + 0.5)
        voices = [(item["voice_file"], 0.0)]
    else:
        scenes = build_scenes(item, v["seconds"])
        for s in scenes:
            if s.text:
                captions += caption_times(s.text.replace("*", ""), s.start + 0.3, s.end - s.start - 0.3)
    if item["captions_file"]:
        captions = read_srt(item["captions_file"])
        if captions[-1][1] > scenes[-1].end + 0.5:
            notes.append(f"captions run to {captions[-1][1]:.1f}s, but the video ends at {scenes[-1].end:.1f}s")
    notes += crowded(item, scenes)
    if v["voice"] != "file" and scenes[-1].end > v["seconds"] + 0.5:
        why = "the narration is that long" if v["voice"] == "piper" else "there is that much to read"
        notes.append(f"lasts {scenes[-1].end:.0f}s instead of {v['seconds']}s, because {why}; shorten the text to reach {v['seconds']}s")
    seconds = round(scenes[-1].end * v["fps"]) / v["fps"]
    return {"scenes": scenes, "voices": voices, "captions": captions, "seconds": seconds, "notes": notes}


def media_for(recipe, item: dict, scenes, size, work: Path) -> dict | None:
    s = next((s for s in scenes if s.kind == "media"), None)
    if not s:
        return None
    if item["clip"]:
        fps = recipe["video"]["fps"]
        n = clip_frames(item["clip"], work / "clip", s.end - s.start + 0.6, fps, max(size))
        return {"frames": n, "fps": fps, "folder": (work / "clip").as_uri(), "start": s.start,
                **picture(work / "clip" / "000001.jpg", item["fit"])}
    return {"src": item["image"].as_uri(), "frames": 0, **picture(item["image"], item["fit"])}


def encode(frames, seconds: float, fps: int, crf: int, sound: Path | None, out: Path, limit: str = "") -> None:
    args = ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-c:v", "mjpeg", "-framerate", str(fps), "-i", "-"]
    args += ["-i", str(sound), "-c:a", "aac", "-b:a", "192k"] if sound else []
    args += ["-vf", "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p",
             "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), *(["-maxrate", limit, "-bufsize", limit] if limit else []), "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart", "-t", f"{seconds:.4f}", "-f", "mp4", str(out)]
    # stderr goes to a file: a full pipe would block FFmpeg while we are still writing frames.
    with tempfile.TemporaryFile() as log:
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stderr=log)
        try:
            for f in frames:
                p.stdin.write(f)
        except OSError:
            pass  # FFmpeg stopped; its own message is reported below
        except BaseException:
            p.kill()
            p.wait()
            raise
        try:
            p.stdin.close()
        except OSError:
            pass
        if p.wait():
            log.seek(0)
            raise MediaError(f"ffmpeg failed: {log.read().decode('utf-8', 'replace').strip()[-600:]}")


def make(recipe, pages, browser, item: dict, fmt: str, shared: dict, out: Path, work: Path) -> None:
    v, size = recipe["video"], FORMATS[fmt]
    media = media_for(recipe, item, shared["scenes"], size, work)
    shown = shared["captions"] if v["captions"] else []
    html = pages.html("intro", fmt, item, scenes=shared["scenes"], captions=shown, media=media)
    work.mkdir(parents=True, exist_ok=True)
    sound = audio.mix(shared["voices"], locate(recipe.root, v["music"]) if v["music"] else None, v["music_db"],
                      shared["seconds"], work / "sound.wav")
    count = round(shared["seconds"] * v["fps"])
    frames = browser.frames(html, size, (i / v["fps"] for i in range(count)), work / "page.html")
    encode(frames, shared["seconds"], v["fps"], v["crf"], sound, out)
    if shared["captions"]:
        write_srt(shared["captions"], out.with_name(out.name.split(".")[0] + ".srt"))
