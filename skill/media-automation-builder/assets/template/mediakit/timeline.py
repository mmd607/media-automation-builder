"""Decide which scenes a video has, how long each lasts, and when captions appear."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

READ = 3.0          # words per second a viewer can read comfortably
SETTLE = 1.4        # time for the entrance and a short hold
FADE = 0.55         # overlap in which the next scene wipes in


@dataclass
class Scene:
    kind: str
    start: float
    end: float
    text: str = ""
    captions: list = field(default_factory=list)


def scene_kinds(item: dict) -> list[str]:
    kinds = ["title"]
    if item["image"] or item["clip"]:
        kinds.append("media")
    if item["points"]:
        kinds.append("points")
    if item["stat"]:
        kinds.append("stat")
    return kinds + (["end"] if item["cta"] else [])


def _words(item: dict, kind: str) -> int:
    text = {"title": [item["title"], item["subtitle"]], "media": [], "points": item["points"],
            "stat": [item["stat"], item["stat_label"]], "end": [item["cta"]]}[kind]
    return len(" ".join(text).replace("::", " ").split())


def build_scenes(item: dict, seconds: float, spoken: list[float] | None = None, total: float | None = None) -> list[Scene]:
    """spoken: length of the narration of each scene. total: exact length to fill (one recording for the whole video)."""
    kinds = scene_kinds(item)
    need = [max(4.0 if k == "media" else 2.2, SETTLE + _words(item, k) / READ) for k in kinds]
    if spoken:
        length = [max(n, s + 0.6) for n, s in zip(need, spoken)]
        target = max(sum(length), 0 if total is None else total)
    else:
        length = need
        target = total if total is not None else max(seconds, sum(need))
    # Longer: share the extra time in proportion. Shorter (a recording): squeeze everything equally.
    length = [x * target / sum(length) for x in length]
    scenes, t = [], 0.0
    for i, (k, d) in enumerate(zip(kinds, length)):
        text = item["narration"][i] if item["narration"] and len(item["narration"]) == len(kinds) else ""
        scenes.append(Scene(k, round(t, 3), round(t + d, 3), text))
        t += d
    return scenes


def crowded(item: dict, scenes: list[Scene]) -> list[str]:
    """Scenes that go by faster than they can be read."""
    out = []
    for s in scenes:
        need = _words(item, s.kind) / READ
        if s.end - s.start < need:
            out.append(f"scene '{s.kind}' lasts {s.end - s.start:.1f}s but needs {need:.1f}s to read")
    return out


def split_caption(text: str, limit: int = 42) -> list[str]:
    """Break after punctuation, then cut long phrases into parts of similar length; never inside a word."""
    phrases = re.split(r"(?<=[.!?؟،,;؛:])\s+", " ".join(text.split()))
    joined: list[str] = []
    for p in phrases:
        if joined and len(joined[-1]) + 1 + len(p) <= limit:
            joined[-1] += " " + p
        else:
            joined.append(p)
    out = []
    for p in joined:
        parts = -(-len(p) // limit)
        line, goal = "", len(p) / parts
        for w in p.split():
            longer = f"{line} {w}".strip()
            if line and (len(longer) > limit or len(longer) - goal > goal - len(line)):
                out.append(line)
                line = w
            else:
                line = longer
        out.append(line)
    return [x for x in out if x]


def caption_times(text: str, start: float, length: float) -> list[tuple[float, float, str]]:
    """Spread the phrases over the speech by their number of letters. An estimate, not word timing."""
    parts = split_caption(text)
    total = sum(len(p) for p in parts) or 1
    out, t = [], start
    for p in parts:
        d = length * len(p) / total
        out.append((round(t, 3), round(t + d, 3), p))
        t += d
    return out


def _stamp(t: float) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def write_srt(captions, path: Path) -> None:
    path.write_text("".join(f"{i}\n{_stamp(a)} --> {_stamp(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(captions, 1)),
                    encoding="utf-8")


def read_srt(path: Path) -> list[tuple[float, float, str]]:
    text = Path(path).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    pattern = r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)[^\n]*\n(.*?)(?=\n\s*\n|\Z)"
    out = []
    for m in re.finditer(pattern, text, re.S):
        h1, m1, s1, f1, h2, m2, s2, f2, body = m.groups()
        a = int(h1) * 3600 + int(m1) * 60 + int(s1) + float(f"0.{f1}")
        b = int(h2) * 3600 + int(m2) * 60 + int(s2) + float(f"0.{f2}")
        body = " ".join(re.sub(r"<[^>]+>", "", body).split())
        if body and b > a:
            out.append((a, b, body))
    if not out:
        raise ValueError(f"{path}: no captions found; is it an .srt file?")
    return out
