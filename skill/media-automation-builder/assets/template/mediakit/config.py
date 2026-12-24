"""Read recipe.yaml and the item list. Every fault is collected, so the user can fix them in one pass."""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

FORMATS = {"square": (1080, 1080), "portrait": (1080, 1350), "vertical": (1080, 1920),
           "landscape": (1920, 1080), "github": (1280, 640), "link": (1200, 627)}
TEMPLATES = {"poster": "image", "carousel": "image", "intro": "video"}
STYLES = {"night": {"background": "#0B111E", "text": "#F2F5FA", "accent": "#FFB63D"},
          "paper": {"background": "#F1F3F2", "text": "#12171C", "accent": "#1F46E0"},
          "block": {"background": "#FFD02E", "text": "#14130E", "accent": "#14130E"}}
DEFAULTS = {
    "name": "", "language": "en", "items": "items.csv", "out": "out",
    "brand": {"label": "", "handle": "", "logo": None},
    "theme": {"style": "night", "background": None, "text": None, "accent": None},
    "outputs": [],
    "video": {"fps": 30, "seconds": 20, "crf": 18, "voice": "none", "voice_model": None, "captions": True,
              "music": None, "music_db": -20},
}
FIELDS = ["id", "kicker", "title", "subtitle", "points", "stat", "stat_label", "image", "clip", "fit", "cta",
          "narration", "voice_file", "captions_file", "language", "accent"]
LISTS = {"points", "narration"}
FILES = {"image", "clip", "voice_file", "captions_file"}
RESERVED = {"con", "prn", "aux", "nul", *(f"{d}{n}" for d in ("com", "lpt") for n in range(1, 10))}


class Problems(Exception):
    def __init__(self, items: list[str]):
        self.items = items
        super().__init__("\n".join(items))


@dataclass
class Recipe:
    root: Path
    data: dict

    def __getitem__(self, key):
        return self.data[key]


def _merge(default: dict, given: dict, where: str, bad: list[str]) -> dict:
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in default.items()}
    for k, v in given.items():
        name = f"{where}{k}"
        if k not in default:
            bad.append(f"recipe: unknown setting '{name}' (known: {', '.join(default)})")
        elif isinstance(default[k], dict):
            if v is None:
                continue
            if isinstance(v, dict):
                out[k] = _merge(default[k], v, name + ".", bad)
            else:
                bad.append(f"recipe: '{name}' must be a group of settings")
        elif v is not None or default[k] is None:
            out[k] = v
    return out


def hex_ok(v) -> bool:
    return isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) is not None


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio of two #rrggbb colours."""
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def theme_of(recipe: Recipe, item: dict | None = None) -> dict:
    t = recipe["theme"]
    colours = {k: t[k] or v for k, v in STYLES[t["style"]].items()}
    if item and item.get("accent"):
        colours["accent"] = item["accent"]
    colours["on_accent"] = max(("#101215", "#FFFFFF"), key=lambda c: contrast(c, colours["accent"]))
    return {"style": t["style"], **colours}


def _theme_faults(theme: dict, where: str) -> list[str]:
    out = []
    if (c := contrast(theme["text"], theme["background"])) < 4.5:
        out.append(f"{where}: text on background has contrast {c:.1f}, at least 4.5 is needed to read it")
    if (c := contrast(theme["accent"], theme["background"])) < 3:
        out.append(f"{where}: accent on background has contrast {c:.1f}, at least 3 is needed")
    return out


def load_recipe(path: Path) -> Recipe:
    path = Path(path).resolve()
    if not path.is_file():
        raise Problems([f"recipe: {path} does not exist"])
    try:
        given = yaml.safe_load(path.read_text(encoding="utf-8-sig")) or {}
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise Problems([f"recipe: not valid YAML in UTF-8: {e}"]) from e
    if not isinstance(given, dict):
        raise Problems(["recipe: must be a list of 'setting: value' lines"])
    bad: list[str] = []
    d = _merge(DEFAULTS, given, "", bad)
    root = path.parent

    if d["language"] not in ("en", "fa"):
        bad.append("recipe: 'language' must be en or fa")
    style = d["theme"]["style"]
    if style not in STYLES:
        bad.append(f"recipe: 'theme.style' must be one of {', '.join(STYLES)}")
    wrong = [k for k in ("background", "text", "accent") if d["theme"][k] is not None and not hex_ok(d["theme"][k])]
    bad += [f"recipe: 'theme.{k}' must be a quoted colour such as \"#1F46E0\"" for k in wrong]
    if style in STYLES and not wrong:
        bad += _theme_faults(theme_of(Recipe(root, d)), "recipe: theme")

    if not isinstance(d["outputs"], list) or not d["outputs"]:
        bad.append("recipe: 'outputs' needs at least one entry with 'template' and 'formats'")
        d["outputs"] = []
    seen = set()
    for i, o in enumerate(d["outputs"], 1):
        if not isinstance(o, dict) or set(o) != {"template", "formats"}:
            bad.append(f"recipe: output {i} must have exactly 'template' and 'formats'")
            continue
        if o["template"] not in TEMPLATES:
            bad.append(f"recipe: output {i}: template must be one of {', '.join(TEMPLATES)}")
        if not isinstance(o["formats"], list) or not o["formats"]:
            bad.append(f"recipe: output {i}: formats must be a list, for example [square]")
            continue
        for f in o["formats"]:
            if f not in FORMATS:
                bad.append(f"recipe: output {i}: unknown format '{f}' (known: {', '.join(FORMATS)})")
            elif (o["template"], f) in seen:
                bad.append(f"recipe: output {i}: {o['template']} {f} is listed twice")
            seen.add((o["template"], f))

    v = d["video"]
    for key, low, high in (("fps", 10, 60), ("seconds", 4, 180), ("crf", 0, 40), ("music_db", -60, 0)):
        if isinstance(v[key], bool) or not isinstance(v[key], (int, float)) or not low <= v[key] <= high:
            bad.append(f"recipe: 'video.{key}' must be a number from {low} to {high}")
    for key in ("fps", "crf"):
        if isinstance(v[key], float):
            bad.append(f"recipe: 'video.{key}' must be a whole number")
    if v["voice"] not in ("none", "file", "piper"):
        bad.append("recipe: 'video.voice' must be none, file or piper")
    if v["voice"] == "piper" and not v["voice_model"]:
        bad.append("recipe: 'video.voice_model' is needed for piper: the path of a .onnx voice you already have")
    if not isinstance(v["captions"], bool):
        bad.append("recipe: 'video.captions' must be true or false")
    for key, value in (("brand.logo", d["brand"]["logo"]), ("video.music", v["music"]), ("video.voice_model", v["voice_model"])):
        if value and not locate(root, value).is_file():
            bad.append(f"recipe: '{key}': file not found: {value}")
    out = locate(root, d["out"])
    if out == root or out in root.parents:
        bad.append("recipe: 'out' must be a folder inside the project, not the project itself")
    if bad:
        raise Problems(bad)
    return Recipe(root, d)


def locate(root: Path, value) -> Path:
    return (root / Path(str(value)).expanduser()).resolve()


def _rows(path: Path) -> list[dict]:
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise Problems([f"{path.name}: not UTF-8. In Excel choose 'Save as: CSV UTF-8'"]) from e
    if path.suffix.lower() in (".yaml", ".yml"):
        try:
            rows = yaml.safe_load(text)
        except yaml.YAMLError as e:
            raise Problems([f"{path.name}: not valid YAML: {e}"]) from e
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise Problems([f"{path.name}: must be a list of items"])
        return rows
    head = text.split("\n", 1)[0]
    delimiter = max(",;\t", key=head.count)
    rows = list(csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter))
    extra = [i for i, r in enumerate(rows, 2) if None in r]
    if extra:
        raise Problems([f"{path.name}: row {i} has more cells than the header; put text containing '{delimiter}' in quotes"
                        for i in extra])
    return [r for r in rows if any((x or "").strip() for x in r.values())]


def load_items(recipe: Recipe) -> list[dict]:
    path = locate(recipe.root, recipe["items"])
    if not path.is_file():
        raise Problems([f"list: file not found: {path}"])
    rows = _rows(path)
    if not rows:
        raise Problems([f"{path.name}: the list is empty"])
    bad, items, seen = [], [], set()
    unknown = sorted({str(k) for r in rows for k in r} - set(FIELDS))
    if unknown:
        bad.append(f"{path.name}: unknown column {', '.join(unknown)} (known: {', '.join(FIELDS)})")
    videos = any(TEMPLATES[o["template"]] == "video" for o in recipe["outputs"])
    slides = any(o["template"] == "carousel" for o in recipe["outputs"])
    for n, row in enumerate(rows, 1):
        item: dict = {}
        for f in FIELDS:
            v = row.get(f)
            if f in LISTS:
                parts = v if isinstance(v, list) else str(v or "").split("|")
                item[f] = [str(p).strip() for p in parts if str(p).strip()]
            else:
                item[f] = " ".join(str(v).split()) if v is not None else ""
        where = f"item {n}" + (f" ({item['id']})" if item["id"] else "")
        key = item["id"].lower()
        if not re.fullmatch(r"[A-Za-z0-9]+([-_][A-Za-z0-9]+)*", item["id"]) or key in RESERVED:
            bad.append(f"{where}: id is used in file names: letters, digits, - and _ only")
        elif key in seen:
            bad.append(f"{where}: this id is used twice")
        seen.add(key)
        if not item["title"]:
            bad.append(f"{where}: title is empty")
        item["language"] = item["language"] or recipe["language"]
        if item["language"] not in ("en", "fa"):
            bad.append(f"{where}: language must be en or fa")
        if item["fit"] not in ("", "crop", "whole"):
            bad.append(f"{where}: fit must be crop, whole or empty")
        if item["stat_label"] and not item["stat"]:
            bad.append(f"{where}: stat_label without stat")
        if item["accent"]:
            if hex_ok(item["accent"]):
                bad += [f for f in _theme_faults(theme_of(recipe, item), where) if "accent" in f]
            else:
                bad.append(f"{where}: accent must be a colour such as #1F46E0")
        for f in FILES:
            if item[f]:
                item[f] = locate(recipe.root, item[f])
                if not item[f].is_file():
                    bad.append(f"{where}: {f} not found: {item[f]}")
        if slides and not item["points"]:
            bad.append(f"{where}: a carousel needs points, one slide each: Heading :: text | Heading :: text")
        if videos:
            voice = recipe["video"]["voice"]
            if voice == "file" and not item["voice_file"]:
                bad.append(f"{where}: voice_file is needed because video.voice is 'file'")
            if voice == "piper" and not item["narration"]:
                bad.append(f"{where}: narration is needed because video.voice is 'piper'")
            from .timeline import scene_kinds
            kinds = scene_kinds(item)
            if item["narration"] and voice != "file" and len(item["narration"]) != len(kinds):
                bad.append(f"{where}: narration has {len(item['narration'])} parts, but the video has {len(kinds)} "
                           f"scenes: {', '.join(kinds)}")
        items.append(item)
    if bad:
        raise Problems(bad)
    return items
