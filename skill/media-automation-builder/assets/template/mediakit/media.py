"""Facts about the user's pictures and clips, and small FFmpeg helpers."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageOps

PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


class MediaError(Exception):
    pass


def run(args: list, **kw) -> subprocess.CompletedProcess:
    if not shutil.which(args[0]):
        raise MediaError(f"{args[0]} is not installed or not on PATH")
    r = subprocess.run([str(a) for a in args], capture_output=True, **kw)
    if r.returncode:
        raise MediaError(f"{args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()[-600:]}")
    return r


def picture(path: Path, fit: str = "") -> dict:
    """Size, and whether to crop (photo) or show whole on a matching mat (chart, screenshot)."""
    if path.suffix.lower() not in PICTURES:
        raise MediaError(f"{path.name}: use one of {', '.join(sorted(PICTURES))}")
    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im)
            size = im.size
            im = im.convert("RGBA")
            transparent = im.getchannel("A").getextrema()[0] < 250
            im.thumbnail((200, 200))
            flat = Image.alpha_composite(Image.new("RGBA", im.size, "white"), im).convert("RGB")
    except Exception as e:  # Pillow raises many types for damaged files
        raise MediaError(f"{path.name}: the picture cannot be read ({e})") from e
    w, h = flat.size
    px = flat.load()
    edge = [px[x, y] for x in range(w) for y in (0, h - 1)] + [px[x, y] for y in range(h) for x in (0, w - 1)]
    mid = tuple(sorted(c[i] for c in edge)[len(edge) // 2] for i in range(3))
    same = sum(max(abs(a - b) for a, b in zip(c, mid)) < 14 for c in edge) / len(edge)
    whole = fit == "whole" or (not fit and (transparent or same > 0.93))
    return {"size": size, "fit": "contain" if whole else "cover", "ratio": round(size[0] / size[1], 4), "mat": "#%02x%02x%02x" % mid}


def probe(path: Path) -> dict:
    r = json.loads(run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path]).stdout)
    video = next((s for s in r["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in r["streams"] if s["codec_type"] == "audio"), None)
    seconds = float(r["format"].get("duration") or (audio or video or {}).get("duration") or 0)
    return {"seconds": seconds, "video": video, "audio": audio}


def clip_frames(path: Path, folder: Path, seconds: float, fps: int, side: int,
                look: str = "", cwd: Path | None = None) -> int:
    """Extract the first seconds of a clip as numbered pictures; returns how many there are."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    scale = f"fps={fps},scale='if(gt(iw,ih),-2,min(iw,{side}))':'if(gt(iw,ih),min(ih,{side}),-2)'"
    scale = f"fps={fps},{look}" if look else scale
    run(["ffmpeg", "-v", "error", "-t", f"{seconds:.3f}", "-i", path, "-an", "-vf", scale, "-q:v", "2", folder / "%06d.jpg"], cwd=cwd)
    n = len(list(folder.glob("*.jpg")))
    if not n:
        raise MediaError(f"{path.name}: no pictures could be read from this clip")
    return n
