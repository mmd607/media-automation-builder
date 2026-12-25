"""Create a project folder: python new_project.py --kind both --name repo-posters --out ./repo-posters"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets"
OUTPUTS = {"poster": ["{template: poster, formats: [portrait, github]}"],
           "carousel": ["{template: carousel, formats: [portrait]}"],
           "intro": ["{template: intro, formats: [vertical]}"]}
OUTPUTS["cinema"] = ["{template: cinema, formats: [portrait]}"]
OUTPUTS["edit"] = ["{template: edit, formats: [vertical]}"]
OUTPUTS["both"] = OUTPUTS["poster"] + OUTPUTS["intro"]

README = """# {name}

<!-- What these images or videos are for. -->

```bash
pip install -r requirements.txt
python -m mediakit check     # faults in recipe.yaml and items.csv
python -m mediakit sample    # the first item
python -m mediakit render    # everything that is new or changed
python -m mediakit sheet     # contact sheets in out/_sheets
python -m mediakit verify    # measure the finished files again
python -m pytest -q
```

Needs Edge or Chrome, and FFmpeg for videos. To make more, add rows to `items.csv` and run `render` again.

## Sources and rights

<!-- Where texts, numbers, pictures, clips, music and voice come from, and why they may be used.
Fonts: see fonts/OFL.txt, SIL Open Font License. -->
"""


def create(kind: str, name: str, out: Path) -> Path:
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise FileExistsError(f"{out} is not empty; choose another folder")
    template, clean = ASSETS / "template", shutil.ignore_patterns("__pycache__", "*.pyc")
    for folder in ("mediakit", "templates", "fonts", "tests"):
        shutil.copytree(template / folder, out / folder, ignore=clean)
    (out / "assets").mkdir()
    shutil.copyfile(template / "requirements.txt", out / "requirements.txt")
    shutil.copyfile(template / "gitignore.txt", out / ".gitignore")
    recipe = (ASSETS / "recipes" / "recipe.yaml").read_text(encoding="utf-8")
    recipe = recipe.replace("{name}", name).replace("{outputs}", "\n".join(f"  - {o}" for o in OUTPUTS[kind]))
    (out / "recipe.yaml").write_text(recipe, encoding="utf-8")
    # With a BOM, because Excel otherwise shows Persian text as rubbish.
    (out / "items.csv").write_text((ASSETS / "recipes" / "items.csv").read_text(encoding="utf-8"), encoding="utf-8-sig")
    if kind in ("cinema", "edit"):   # one real photograph (CC0, Leslie Adkin), so that the project works before yours is in
        shutil.copyfile(ASSETS / "recipes" / "example-photo.webp", out / "assets" / "example-photo.webp")
        photo = "assets/example-photo.webp"
        row = f"id,title,subtitle,image,look,grade,subject,credits\nexample,Replace / This,One plain sentence,{photo},,,,\n" if kind == "cinema" else \
            f"id,title,subtitle,shots,points,cta,credits\nexample,Replace / This,One plain sentence,{photo} @ 20 40 | {photo} | {photo} @ 80 80,,Closing line,\n"
        (out / "items.csv").write_text(row, encoding="utf-8-sig")
        recipe = recipe.replace("  fps: 30", "  fps: 24")
        (out / "recipe.yaml").write_text(recipe, encoding="utf-8")
    (out / "README.md").write_text(README.replace("{name}", name), encoding="utf-8")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kind", required=True, choices=sorted(OUTPUTS))
    ap.add_argument("--name", required=True, help="lower-case letters, digits and hyphens")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", a.name):
        ap.error("--name must use lower-case letters, digits and hyphens")
    try:
        out = create(a.kind, a.name, a.out)
    except FileExistsError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"created {out.resolve()}\nnext: edit recipe.yaml and items.csv, then `python -m mediakit check`")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
