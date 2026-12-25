"""A cinematic edit: several photographs or clips, cut in a rhythm (on the beat of the music if there is any)."""
from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np

from . import audio, cinema, film
from .config import FORMATS, locate
from .media import PICTURES, clip_frames, probe, run
from .timeline import READ

ROOM = 1.12                                    # pictures are made larger, so the camera can move without empty edges
MOVES = ("in", "left", "out", "right", "up")
RHYTHM = (0.75, 0.5, 0.5, 1.0, 0.6, 0.45, 0.45, 0.9)      # long and short alternate; equal lengths look like a slide show


def beats(path: Path, seconds: float) -> list[float]:
    """Beat times of a recording: steady tempo and phase from where the sound gets louder. Empty if there is no clear beat."""
    rate, hop = 11025, 256
    raw = run(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", path, "-t", f"{seconds:.3f}", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"]).stdout
    x = np.frombuffer(raw, np.float32)
    n = (len(x) - 1024) // hop
    if n < 80:
        return []
    frames = np.lib.stride_tricks.sliding_window_view(x, 1024)[::hop][:n] * np.hanning(1024)
    spec = np.log1p(20 * np.abs(np.fft.rfft(frames, axis=1)))
    rise = np.maximum(0, np.diff(spec, axis=0)).sum(axis=1)
    rise = rise - np.convolve(rise, np.ones(43) / 43, "same")
    if rise.std() < 1e-6:
        return []
    rise, per = rise / rise.std(), rate / hop
    best = (0.0, 0.0, 0.0)
    at = np.arange(len(rise))
    for bpm in np.arange(70, 160, 0.5):
        step = per * 60 / bpm
        for phase in np.arange(0, step, 1.0):
            hits = np.arange(phase, len(rise) - 1, step)
            score = np.interp(hits, at, rise).mean()
            if score > best[0]:
                best = (score, step, phase)
    if best[0] < 0.9:
        return []
    lead = 512 / rate + 1 / per                # centre of the analysis window; a difference belongs to its later frame
    return [float(t / per + lead) for t in np.arange(best[2], len(rise), best[1])]


def plan(recipe, item: dict) -> dict:
    v = recipe["video"]
    shots, notes = item["shots"], []
    words = lambda text: len(text.replace("::", " ").split())
    hold = max(2.4, 1.3 + words(item["title"] + " " + item["subtitle"]) / READ)
    closing = max(2.0, 1.2 + words(" ".join([item["cta"], *item["credits"]])) / READ) if item["cta"] or item["credits"] else 0.0
    # Opening (one or two shots), title, montage, a last long shot, closing card.
    opening = min(2, len(shots) - 2)
    lengths = [1.5, 1.0][:opening] + [hold]
    middle = len(shots) - opening - 2
    lengths += [RHYTHM[i % len(RHYTHM)] * 1.5 for i in range(middle)] + [1.9]
    free = [i for i in range(len(lengths)) if i != opening]
    left = v["seconds"] - closing - hold
    scale = left / sum(lengths[i] for i in free)
    low, high = 0.42 / min(lengths[i] for i in free), 1.9
    used = min(max(scale, low), high)
    for i in free:
        lengths[i] *= used
    times = np.cumsum([0, *lengths])
    if v["music"]:
        found = beats(locate(recipe.root, v["music"]), v["seconds"] + 4)
        if found:
            grid = np.array(sorted({*found, *[(a + b) / 2 for a, b in zip(found, found[1:])]}))
            moved = [0.0]
            for t in times[1:]:
                later = grid[grid > moved[-1] + 0.36]
                moved.append(float(later[np.abs(later - t).argmin()]) if len(later) else float(max(t, moved[-1] + 0.4)))
            times = np.array(moved)
        else:
            notes.append("no clear beat was found in the music; the cuts follow their own rhythm")
    times = [round(round(t * v["fps"]) / v["fps"], 4) for t in times]
    total = times[-1] + round(closing * v["fps"]) / v["fps"]
    if abs(total - v["seconds"]) > 1.5:
        notes.append(f"lasts {total:.0f}s instead of {v['seconds']}s: " + ("add shots" if total < v["seconds"] else "use fewer shots or fewer words"))
    cuts = [{"file": f, "start": a, "end": b, "move": MOVES[i % len(MOVES)], "title": i == opening}
            for i, (f, a, b) in enumerate(zip(shots, times, times[1:]))]
    # Short lines run over the montage; each stays as long as it takes to read, over as many cuts as that needs.
    lines, start, end = [], times[opening + 1], times[-1]
    if item["points"]:
        each = (end - start) / len(item["points"])
        for i, p in enumerate(item["points"]):
            text = p.replace("::", " ").split()
            lines.append({"text": " ".join(text), "start": round(start + i * each + 0.12, 3), "end": round(start + (i + 1) * each - 0.1, 3)})
            if each < 0.5 + len(text) / READ:
                notes.append(f"the line '{' '.join(text)[:40]}' lasts {each:.1f}s, too short to read; use fewer or shorter points")
    for c, f in zip(cuts, item["shots_focus"]):
        c |= {"focus": f, "line": any(n["start"] < c["end"] and n["end"] > c["start"] for n in lines)}
    return {"cuts": cuts, "lines": lines, "closing": times[-1], "seconds": total, "notes": notes, "captions": []}


def _shots(recipe, item: dict, fmt: str, shared: dict, work: Path) -> list[dict]:
    size, look, fps = FORMATS[fmt], cinema.settings(recipe, item), recipe["video"]["fps"]
    big, out = tuple(round(s * ROOM / 2) * 2 for s in size), []
    for i, c in enumerate(shared["cuts"]):
        s = {k: c[k] for k in ("start", "end", "move", "title", "line")} | {"ink": "light"}
        if c["file"].suffix.lower() in PICTURES:
            raw, _ = film.crop(c["file"], big, cinema.focus_of(c["file"], c["focus"]))
            a = film.develop(raw, look["grade"], 0)
            if c["title"]:
                a, s["ink"] = cinema.burn_middle(a)
            elif c["line"]:
                a, _ = cinema.burn(a, "bottom", 0.34, light=True)
            s |= {"src": film.save(a, work / f"shot{i}.jpg").as_uri(), "frames": 0}
        else:
            cube = film.write_cube(look["grade"], work / "grade.cube")
            grade = (f"scale={big[0]}:{big[1]}:force_original_aspect_ratio=increase,crop={big[0]}:{big[1]},lut3d=file=grade.cube"
                     + (",eq=brightness=-0.12" if c["title"] else ""))
            n = clip_frames(c["file"], work / f"clip{i}", c["end"] - c["start"] + 0.2, fps, max(big), grade, cube.parent)
            s |= {"src": (work / f"clip{i}" / "000001.jpg").as_uri(), "folder": (work / f"clip{i}").as_uri(), "frames": n}
        out.append(s)
    return out


def make(recipe, pages, browser, item: dict, fmt: str, shared: dict, out: Path, work: Path) -> None:
    from .video import encode
    v, size = recipe["video"], FORMATS[fmt]
    work.mkdir(parents=True, exist_ok=True)
    shots = _shots(recipe, item, fmt, shared, work)
    tiles, seed, side = [], zlib.crc32(item["id"].encode()), 540
    for i in range(8):
        g = film.grain((side, side), seed + i, min(size) / 100, tile=True)
        tiles.append(film.save(np.clip(0.5 + g * 0.05 * recipe["cinema"]["grain"], 0, 1), work / f"grain{i}.png").as_uri())
    html = pages.html("edit", fmt, item, shots=shots, lines=shared["lines"], closing=shared["closing"], seconds=shared["seconds"],
                      grain=tiles, room=ROOM)
    sound = audio.mix([], locate(recipe.root, v["music"]) if v["music"] else None, v["music_db"], shared["seconds"], work / "sound.wav")
    frames = browser.frames(html, size, (i / v["fps"] for i in range(round(shared["seconds"] * v["fps"]))), work / "page.html")
    encode(frames, shared["seconds"], v["fps"], v["crf"], sound, out, limit="12M")   # film grain would otherwise make files of 100 MB and more
