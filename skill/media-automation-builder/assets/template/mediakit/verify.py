"""Measure finished files. These checks find technical faults; they do not judge whether a design is good."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from PIL import Image, ImageStat

from .media import MediaError, probe


def check_image(path: Path, size) -> list[str]:
    try:
        with Image.open(path) as im:
            im.load()
            out = [] if im.size == tuple(size) else [f"size is {im.size[0]}x{im.size[1]}, expected {size[0]}x{size[1]}"]
            if max(ImageStat.Stat(im.convert("RGB")).stddev) < 3:
                out.append("the picture is almost one flat colour")
            return out
    except Exception as e:
        return [f"cannot be opened: {e}"]


def check_video(path: Path, size, fps: float, seconds: float, sound: bool) -> list[str]:
    try:
        info = probe(path)
    except MediaError as e:
        return [str(e)]
    v, a, out = info["video"], info["audio"], []
    if not v:
        return ["has no video stream"]
    if (v["width"], v["height"]) != tuple(size):
        out.append(f"size is {v['width']}x{v['height']}, expected {size[0]}x{size[1]}")
    n, d = map(int, v["avg_frame_rate"].split("/"))
    if not d or abs(n / d - fps) > 0.05:
        out.append(f"frame rate is {v['avg_frame_rate']}, expected {fps}")
    if abs(info["seconds"] - seconds) > 0.15:
        out.append(f"lasts {info['seconds']:.2f}s, expected {seconds:.2f}s")
    if v.get("pix_fmt") != "yuv420p":
        out.append(f"pixel format {v.get('pix_fmt')} does not play everywhere; expected yuv420p")
    if sound and not a:
        out.append("has no sound")
    if a and not sound:
        out.append("has sound that was not asked for")
    # Decodes the whole file, so a damaged one fails here.
    args = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vf", "blackdetect=d=0.3:pix_th=0.02:pic_th=0.999"]
    args += ["-af", "ebur128=peak=true"] if a else []
    r = subprocess.run(args + ["-f", "null", "-"], capture_output=True)
    log = r.stderr.decode("utf-8", "replace")
    if r.returncode or re.search(r"Error while decoding|Invalid data|corrupt", log):
        out.append("cannot be decoded completely")
    out += [f"black from {m[0]}s to {m[1]}s" for m in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", log)]
    if a:
        loud = re.findall(r"\bI:\s+(-?[\d.]+|-inf) LUFS", log)
        peak = re.findall(r"Peak:\s+(-?[\d.]+|-?inf) dBFS", log)
        level = float(loud[-1]) if loud else float("-inf")
        if level < -30:
            out.append("the sound is (almost) silent")
        elif not -18 <= level <= -11:
            out.append(f"loudness is {level:.1f} LUFS, expected about -14")
        if peak and float(peak[-1]) > -0.3:
            out.append(f"the sound may clip (peak {peak[-1]} dBFS)")
    return out
