"""python -m mediakit check | looks | sample | render | verify | sheet"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from jinja2 import TemplateError
from PIL import Image, JpegImagePlugin  # noqa: F401  (the PDF writer needs the JPEG one loaded)

from . import __version__, cinema, cut, page, sheet, verify, video
from .config import FIELDS, FILES, FORMATS, GRADE_NAMES, LOOKS, TEMPLATES, Problems, load_items, load_recipe, locate
from .media import PICTURES, MediaError, picture, probe
from .timeline import read_srt


def jobs(recipe, items):
    for item in items:
        for o in recipe["outputs"]:
            for f in o["formats"]:
                yield item, o["template"], f, f"{item['id']}-{o['template']}-{f}"


def media_faults(recipe, items) -> tuple[list[str], list[str]]:
    """Open every picture, clip and recording once: (faults, warnings)."""
    bad, warn = [], []
    largest = max(FORMATS[f][0] for o in recipe["outputs"] for f in o["formats"])
    for item in items:
        try:
            if item["image"]:
                w, _ = picture(item["image"])["size"]
                if w < largest * 0.5:
                    warn.append(f"{item['id']}: image is only {w} px wide and will look soft at {largest} px")
            if item["clip"] and not probe(item["clip"])["video"]:
                bad.append(f"{item['id']}: clip has no video in it")
            if item["voice_file"] and not probe(item["voice_file"])["audio"]:
                bad.append(f"{item['id']}: voice_file has no sound in it")
            for s in item["shots"]:
                if s.suffix.lower() in PICTURES:
                    picture(s)
                elif not probe(s)["video"]:
                    bad.append(f"{item['id']}: {s.name} has no pictures in it")
            if item["captions_file"]:
                read_srt(item["captions_file"])
        except (MediaError, ValueError, UnicodeDecodeError) as e:
            bad.append(f"{item['id']}: {e}")
    if recipe["video"]["music"]:
        try:
            sound = probe(locate(recipe.root, recipe["video"]["music"]))
            if not sound["audio"] or sound["seconds"] < 1:     # looping an empty file would never end
                bad.append("recipe: video.music has no sound in it")
        except (MediaError, ValueError) as e:
            bad.append(f"recipe: video.music: {e}")
    if recipe["brand"]["logo"]:
        try:
            picture(locate(recipe.root, recipe["brand"]["logo"]))
        except MediaError as e:
            bad.append(f"recipe: brand.logo: {e}")
    return bad, warn


def _digest(paths) -> str:
    h = hashlib.sha256()
    for p in paths:
        h.update(Path(p).name.encode())
        with open(p, "rb") as f:
            while block := f.read(1 << 20):
                h.update(block)
    return h.hexdigest()


def fingerprint(recipe, item, template, fmt, cache: dict) -> str:
    """Changes whenever the result could change."""
    root = recipe.root
    if "code" not in cache:
        cache["code"] = _digest(sorted([*(root / "templates").iterdir(), *(root / "fonts").iterdir(),
                                        *Path(__file__).parent.glob("*.py")]))
    used = [item[f] for f in FILES if item[f]] + item["shots"] + [locate(root, p) for p in (recipe["brand"]["logo"], recipe["video"]["music"], recipe["cinema"]["title_font"]) if p]
    for p in used:
        if p not in cache:
            cache[p] = _digest([p])
    text = json.dumps([__version__, cache["code"], [cache[p] for p in used], template, fmt, recipe["brand"], recipe["theme"], recipe["cinema"],
                       recipe["video"] if TEMPLATES[template] == "video" else None, {k: str(item[k]) for k in [*FIELDS, "shots_focus"]}],
                      ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def write_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def make_images(recipe, pages, browser, item, template, fmt, folder: Path, name: str, work: Path) -> list[Path]:
    media = {"src": item["image"].as_uri(), "frames": 0, **picture(item["image"], item["fit"])} if item["image"] else None
    art = cinema.prepare(recipe, item, fmt, work) if template == "cinema" else None
    wanted = page.slides(item) if template == "carousel" else [None]
    temp, final = [], []
    for i, slide in enumerate(wanted, 1):
        file = folder / (f"{name}-{i:02}.png" if slide else f"{name}.png")
        part = file.with_suffix(".part.png")
        browser.still(pages.html(template, fmt, item, media=media, slide=slide, art=art), FORMATS[fmt], part, work / f"{name}-{i}.html")
        temp.append(part)
        final.append(file)
    for a, b in zip(temp, final):
        os.replace(a, b)
    if template == "carousel":  # LinkedIn takes a carousel as one PDF
        pdf = folder / f"{name}.pdf"
        first, *rest = [Image.open(f).convert("RGB") for f in final]
        first.save(pdf, save_all=True, append_images=rest, resolution=144, quality=95)
        final.append(pdf)
    return final


def measure(files, template, fmt, entry, recipe) -> list[str]:
    bad = []
    for f in files:
        if f.suffix == ".png":
            bad += [f"{f.name}: {x}" for x in verify.check_image(f, FORMATS[fmt])]
        elif f.suffix == ".mp4":
            bad += [f"{f.name}: {x}" for x in verify.check_video(f, FORMATS[fmt], entry["fps"], entry["seconds"], entry["sound"])]
        elif not f.is_file():
            bad.append(f"{f.name}: missing")
    return bad


def render(recipe, items, force=False) -> int:
    out = locate(recipe.root, recipe["out"])
    out.mkdir(parents=True, exist_ok=True)
    path = out / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    work, cache, failed, todo = recipe.root / ".cache" / out.name, {}, 0, []
    for item, template, fmt, name in jobs(recipe, items):
        key = fingerprint(recipe, item, template, fmt, cache)
        old = manifest.get(name, {})
        if not force and old.get("hash") == key and old.get("ok") and all((out / f).is_file() for f in old["files"]):
            print(f"unchanged  {name}")
        else:
            todo.append((item, template, fmt, name, key))
    if not todo:
        return 0
    pages, plans = page.Pages(recipe), {}
    with page.Browser() as browser:
        for n, (item, template, fmt, name, key) in enumerate(todo, 1):
            folder, began, notes = out / item["id"], time.time(), []
            folder.mkdir(exist_ok=True)
            entry = {"hash": key, "template": template, "format": fmt, "ok": False, "files": []}
            try:
                if TEMPLATES[template] == "video":
                    kind = cut if template == "edit" else video
                    if (item["id"], kind) not in plans:
                        plans[item["id"], kind] = cut.plan(recipe, item) if kind is cut else video.plan(recipe, item, work / item["id"])
                    shared = plans[item["id"], kind]
                    notes = shared["notes"]
                    part, final = folder / f"{name}.part.mp4", folder / f"{name}.mp4"
                    kind.make(recipe, pages, browser, item, fmt, shared, part, work / name)
                    os.replace(part, final)
                    files = [final] + ([final.with_suffix(".srt")] if shared["captions"] else [])
                    entry |= {"seconds": shared["seconds"], "fps": recipe["video"]["fps"],
                              "sound": bool(shared.get("voices") or recipe["video"]["music"])}
                else:
                    files = make_images(recipe, pages, browser, item, template, fmt, folder, name, work / "pages")
                entry["files"] = [f.relative_to(out).as_posix() for f in files]
                faults = measure(files, template, fmt, entry, recipe)
            except (page.LayoutError, MediaError) as e:
                faults = getattr(e, "faults", [str(e)])
            for left in folder.glob(f"{name}*.part.*"):
                left.unlink()
            entry |= {"ok": not faults, "faults": faults, "notes": notes}
            # A shorter carousel must not leave old slides behind. Only files this program wrote are removed.
            if not faults:
                for f in set(manifest.get(name, {}).get("files", [])) - set(entry["files"]):
                    (out / f).unlink(missing_ok=True)
            elif not entry["files"]:
                entry["files"] = [f for f in manifest.get(name, {}).get("files", []) if (out / f).is_file()]
            manifest[name] = entry
            write_json(path, manifest)
            failed += bool(faults)
            print(f"{'FAILED' if faults else 'ok':9}  {name}  ({n}/{len(todo)}, {time.time() - began:.0f}s)", flush=True)
            for f in faults:
                print(f"           {f}")
            for f in notes:
                print(f"           note: {f}")
    print(f"\n{len(todo) - failed} finished, {failed} failed. Files are in {out}")
    return 1 if failed else 0


def looks(recipe, item) -> Path:
    """One photograph in every look and every grade on a single sheet, so that the choice costs one picture."""
    folder = locate(recipe.root, recipe["out"]) / "_looks"
    work, tiles = folder.parent.parent / ".cache" / "looks", []
    folder.mkdir(parents=True, exist_ok=True)
    base = {**item, "image": item["image"] or next((s for s in item["shots"] if s.suffix.lower() in PICTURES), "")}
    first = cinema.settings(recipe, item)
    wanted = [(k, first["grade"]) for k in LOOKS if k != "behind" or item["subject"]]
    wanted += [("onesheet", g) for g in GRADE_NAMES if g != first["grade"]]
    pages = page.Pages(recipe)
    with page.Browser() as browser:
        for look, grade in wanted:
            one, file = {**base, "look": look, "grade": grade}, work / f"{item['id']}-{look}-{grade}.png"
            try:
                art = cinema.prepare(recipe, one, "portrait", work)
                browser.still(pages.html("cinema", "portrait", one, art=art), FORMATS["portrait"], file, work / "page.html")
                tiles.append((f"{look} / {grade}", file))
            except (page.LayoutError, MediaError) as e:
                print(f"left out: {look} / {grade}: {e}")
    if not tiles:
        raise MediaError("no look could be made; see the messages above")
    return sheet.grid(tiles, folder / f"{item['id']}.jpg")


def recheck(recipe, items) -> int:
    out = locate(recipe.root, recipe["out"])
    path = out / "manifest.json"
    if not path.is_file():
        print("nothing has been rendered yet")
        return 1
    manifest, bad = json.loads(path.read_text(encoding="utf-8")), 0
    names = set()
    for item, template, fmt, name in jobs(recipe, items):
        names.add(name)
        e = manifest.get(name)
        faults = ["not rendered yet"] if not e else e["faults"] or measure([out / f for f in e["files"]], template, fmt, e, recipe)
        bad += bool(faults)
        print(f"{'FAILED' if faults else 'ok':9}  {name}")
        for f in faults:
            print(f"           {f}")
    for name in sorted(set(manifest) - names):
        print(f"extra      {name} is no longer in the recipe or list; its files were left alone")
    return 1 if bad else 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="mediakit", description=__doc__)
    ap.add_argument("command", choices=["check", "looks", "sample", "render", "verify", "sheet"])
    ap.add_argument("--recipe", type=Path, default=Path("recipe.yaml"))
    ap.add_argument("--only", help="ids, separated by commas")
    ap.add_argument("--force", action="store_true", help="render again even if nothing changed")
    a = ap.parse_args(argv)
    try:
        recipe = load_recipe(a.recipe)
        items = load_items(recipe)
        if a.only:
            ids = {x.strip().lower() for x in a.only.split(",")}
            if missing := ids - {i["id"].lower() for i in items}:
                raise Problems([f"--only: not in the list: {', '.join(sorted(missing))}"])
            items = [i for i in items if i["id"].lower() in ids]
        elif a.command in ("sample", "looks"):
            items = items[:1]
        if a.command in ("check", "looks", "sample", "render"):
            bad, warn = media_faults(recipe, items)
            for w in warn:
                print(f"note: {w}")
            if bad:
                raise Problems(bad)
        if a.command == "check":
            count = len(list(jobs(recipe, items)))
            print(f"ok: {len(items)} items, {count} outputs: "
                  + ", ".join(f"{o['template']} ({', '.join(o['formats'])})" for o in recipe["outputs"]))
            return 0
        if a.command == "looks":
            for item in items:
                print(looks(recipe, item))
            return 0
        if a.command == "verify":
            return recheck(recipe, items)
        if a.command == "sheet":
            for f in sheet.make(recipe, [j[3] for j in jobs(recipe, items)]):
                print(f)
            return 0
        return render(recipe, items, a.force)
    except Problems as e:
        print(f"{len(e.items)} problem(s):", file=sys.stderr)
        for line in e.items:
            print(f"  - {line}", file=sys.stderr)
        return 2
    except TemplateError as e:
        print(f"error: template {getattr(e, 'filename', None) or ''}: {e}", file=sys.stderr)
        return 2
    except (RuntimeError, MediaError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
