"""Contact sheets: many results on a few pictures, so that somebody can really look at all of them."""
from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image, ImageDraw

from .config import locate
from .media import run

CELL, GAP, PER_SHEET = 420, 16, 12


def thumbs(path: Path, seconds: float | None):
    if path.suffix == ".png":
        with Image.open(path) as im:
            yield path.stem, im.convert("RGB")
    elif path.suffix == ".mp4":
        for i in range(6):
            t = seconds * (i + 0.6) / 6
            data = run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1", "-f", "image2pipe", "-c:v", "png", "-"]).stdout
            yield f"{path.stem} {t:.1f}s", Image.open(io.BytesIO(data)).convert("RGB")


def make(recipe, names: list[str]) -> list[Path]:
    out = locate(recipe.root, recipe["out"])
    path = out / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    folder, cells, written = out / "_sheets", [], []
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("sheet-*.jpg"):
        old.unlink()

    def flush():
        if not cells:
            return
        columns = min(4 if len(cells) <= 8 else 6, len(cells))
        rows = [cells[i:i + columns] for i in range(0, len(cells), columns)]
        heights = [max(im.height for _, im in r) + 24 for r in rows]
        board = Image.new("RGB", (columns * (CELL + GAP) + GAP, sum(heights) + GAP * (len(rows) + 1)), "#6b6f76")
        draw, y = ImageDraw.Draw(board), GAP
        for row, h in zip(rows, heights):
            for i, (label, im) in enumerate(row):
                x = GAP + i * (CELL + GAP)
                draw.text((x, y + 4), label, fill="white")
                board.paste(im, (x, y + 24))
            y += h + GAP
        file = folder / f"sheet-{len(written) + 1:02}.jpg"
        board.save(file, quality=90)
        written.append(file)
        cells.clear()

    for name in names:
        e = manifest.get(name)
        for f in e["files"] if e else []:
            for label, im in thumbs(out / f, e.get("seconds")):
                im.thumbnail((CELL, 620))
                cells.append((label, im))
                if len(cells) == PER_SHEET:
                    flush()
    flush()
    return written


def grid(tiles: list[tuple[str, Path]], out: Path, columns: int = 5, width: int = 300) -> Path:
    from PIL import ImageDraw
    rows = -(-len(tiles) // columns)
    high = round(width * 1.25)
    page = Image.new("RGB", (columns * (width + 12) + 12, rows * (high + 34) + 8), "#6f7277")
    pen = ImageDraw.Draw(page)
    for i, (name, file) in enumerate(tiles):
        x, y = 12 + i % columns * (width + 12), 26 + i // columns * (high + 34)
        with Image.open(file) as im:
            page.paste(im.convert("RGB").resize((width, high), Image.LANCZOS), (x, y))
        pen.text((x, y - 16), name, fill="white")
    page.save(out, quality=90)
    return out
