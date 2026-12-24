import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture
def project(tmp_path):
    """A project folder: recipe and list are written by the test; templates and fonts are the real ones."""
    import shutil
    shutil.copytree(ROOT / "templates", tmp_path / "templates")
    shutil.copytree(ROOT / "fonts", tmp_path / "fonts")
    (tmp_path / "assets").mkdir()
    photo = Image.effect_mandelbrot((900, 600), (-2, -1.2, 1, 1.2), 60).convert("RGB")
    ImageDraw.Draw(photo).rectangle((0, 0, 450, 600), fill="#c04020")
    photo.save(tmp_path / "assets" / "photo.jpg")
    chart = Image.new("RGB", (800, 500), "white")
    ImageDraw.Draw(chart).line((60, 440, 740, 60), fill="black", width=5)
    chart.save(tmp_path / "assets" / "chart.png")

    class Project:
        root = tmp_path

        def recipe(self, text):
            (tmp_path / "recipe.yaml").write_text(text, encoding="utf-8")
            return self

        def items(self, text, encoding="utf-8"):
            (tmp_path / "items.csv").write_bytes(text.encode(encoding))
            return self

        def run(self, *args):
            from mediakit.cli import main
            return main([*args, "--recipe", str(tmp_path / "recipe.yaml")])

        def load(self):
            from mediakit.config import load_items, load_recipe
            r = load_recipe(tmp_path / "recipe.yaml")
            return r, load_items(r)

        def ffmpeg(self, *args):
            subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, args)], check=True)
    return Project()
