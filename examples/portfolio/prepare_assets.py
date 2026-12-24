"""Cut one readable panel out of each repository's benchmark figure (repositories next to this one)."""
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
PORTFOLIO = HERE.parents[2]
PANELS = {"nerf-from-scratch": (430, 590, 1545, 1056), "vector-search-engine": (0, 8, 752, 498),
          "conformal-uq": (735, 14, 1426, 612), "visual-inspection-ai": (60, 8, 1222, 676),
          "diffusion-models": (6, 652, 890, 1040)}

for repo, box in PANELS.items():
    im = Image.open(PORTFOLIO / repo / "docs" / "benchmark.png").convert("RGB").crop(box)
    im = im.resize((im.width * 2, im.height * 2), Image.Resampling.LANCZOS)
    im.save(HERE / "assets" / f"{repo}.png", optimize=True)
