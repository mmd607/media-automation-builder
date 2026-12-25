"""Make a real photograph look as if it was shot on film, or printed in two inks. Nothing is invented in the picture:
only exposure, colour, glow around highlights, sharpness and grain change."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

# shadows and highlights: colour they lean to; sat: saturation; contrast: slope in the middle; black: lifted black
GRADES = {
    "natural": {"shadows": (0.98, 1.00, 1.03), "highlights": (1.02, 1.00, 0.97), "sat": 1.0, "contrast": 1.10, "black": 0.018},
    "dusk": {"shadows": (0.86, 1.00, 1.14), "highlights": (1.09, 1.00, 0.86), "sat": 0.96, "contrast": 1.18, "black": 0.022},
    "tungsten": {"shadows": (0.96, 1.01, 1.02), "highlights": (1.14, 1.00, 0.76), "sat": 0.98, "contrast": 1.16, "black": 0.016},
    "faded": {"shadows": (1.02, 0.99, 1.04), "highlights": (1.04, 1.01, 0.90), "sat": 0.76, "contrast": 0.92, "black": 0.060},
    "bleach": {"shadows": (0.95, 1.00, 1.05), "highlights": (1.02, 1.00, 0.96), "sat": 0.42, "contrast": 1.38, "black": 0.010},
    "silver": {"shadows": (1.00, 1.00, 1.00), "highlights": (1.015, 1.00, 0.975), "sat": 0.0, "contrast": 1.24, "black": 0.014},
}
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)


def _blur(a: np.ndarray, sigma: float) -> np.ndarray:
    import cv2
    # Wide blurs are done small: same result, a fraction of the time.
    step = max(1, int(sigma / 4))
    if step == 1:
        return cv2.GaussianBlur(a, (0, 0), sigma)
    h, w = a.shape[:2]
    small = cv2.resize(a, (max(1, w // step), max(1, h // step)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(small, (0, 0), sigma / step), (w, h), interpolation=cv2.INTER_LINEAR)


def linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(np.float32)


def encoded(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055).astype(np.float32)


def crop(path: Path, size, focus=(0.5, 0.5)) -> tuple[np.ndarray, float]:
    """Fill the size around the focus point (0..1). Returns the picture (0..1) and how much it was enlarged."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        s = max(size[0] / im.width, size[1] / im.height)
        w, h = size[0] / s, size[1] / s
        x = min(max(focus[0] * im.width - w / 2, 0), im.width - w)
        y = min(max(focus[1] * im.height - h / 2, 0), im.height - h)
        im = im.resize(size, Image.LANCZOS, box=(max(0.0, x), max(0.0, y), min(im.width, x + w), min(im.height, y + h)))   # rounding may step outside
    return np.asarray(im, np.float32) / 255, s


def grain(shape, seed: int, unit: float, tile: bool = False) -> np.ndarray:
    """Fine and coarse noise mixed, the size following the picture and not the pixel. tile: opposite edges match."""
    rng = np.random.default_rng(seed)
    rim = 16 if tile else 0

    def noise(layers, sigma):
        n = np.pad(rng.standard_normal((*shape, layers)).astype(np.float32), ((rim, rim), (rim, rim), (0, 0)), "wrap")
        return _blur(n, sigma).reshape(*n.shape)[rim:rim + shape[0], rim:rim + shape[1]]
    fine, coarse = noise(3, 0.045 * unit), noise(1, 0.085 * unit)
    fine = fine * 0.35 + fine.mean(axis=2, keepdims=True)   # mostly brightness, a little colour
    g = fine / fine.std() + 0.6 * coarse / coarse.std()
    return g / g.std()


def colour(x: np.ndarray, grade: str) -> np.ndarray:
    """The part of the look that depends on the colour alone; linear light in and out."""
    g = GRADES[grade]
    # Characteristic curve: a straight middle, a soft toe, and a long shoulder that keeps the sky from burning out.
    c = g["contrast"]
    p = np.maximum(x, 0) ** c
    x = 1.7 * p / (p + 0.18 ** c * (1.7 / 0.17 - 1))
    lum = (x @ LUMA)[..., None]
    t = np.clip(encoded(lum), 0, 1)
    x = lum + (x - lum) * g["sat"] * (1 - 0.18 * t ** 3)     # bright colours wash out on film instead of clipping
    tint = np.array(g["shadows"], np.float32) * (1 - t) + np.array(g["highlights"], np.float32) * t
    x = x * tint / (tint @ LUMA)[..., None]
    return x


def write_cube(grade: str, path: Path, n: int = 33) -> Path:
    """The same colours as a lookup table, for clips."""
    v = np.linspace(0, 1, n, dtype=np.float32)
    b, g, r = np.meshgrid(v, v, v, indexing="ij")
    black = GRADES[grade]["black"]
    y = black + encoded(colour(linear(np.stack([r, g, b], -1)), grade)) * (1 - black)
    path.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.5f %.5f %.5f" % tuple(c) for c in y.reshape(-1, 3)) + "\n", encoding="ascii")
    return path


def develop(a: np.ndarray, grade: str, strength: float = 1.0, seed: int = 1, glow: float = 1.0) -> np.ndarray:
    """a: picture 0..1. strength: amount of grain, 0 for none."""
    g, unit = GRADES[grade], min(a.shape[:2]) / 100
    x = linear(a)
    lum = x @ LUMA
    # Bring very dark or very bright photographs a little towards the middle, never fully: night stays night.
    x = x * float(np.clip((0.13 / max(1e-3, float(np.exp(np.log(lum + 1e-3).mean())))) ** 0.35, 0.75, 1.5))
    lum = x @ LUMA
    # Light that passes through film scatters back from its base: a red-orange edge around bright parts.
    hot = np.clip((lum - 0.62) / 0.5, 0, 1)[..., None] * x
    x = x + glow * (_blur(hot, 0.75 * unit) * np.array([0.30, 0.085, 0.02], np.float32) + _blur(hot, 4.5 * unit) * 0.10)
    x = colour(x, grade)
    h, w = x.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r2 = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2) * 2
    x = x * (1 - 0.30 * r2[..., None] ** 1.3)
    y = encoded(x)
    y = _blur(y, max(0.35, 0.045 * unit))                    # a lens is never as sharp as a pixel
    y = g["black"] + y * (1 - g["black"])
    if strength:
        m = y.mean(axis=2, keepdims=True)
        y = y + grain(y.shape[:2], seed, unit) * strength * 0.027 * (0.35 + 2.6 * m * (1 - m))
    return np.clip(y, 0, 1)


def save(a: np.ndarray, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    im.save(path, quality=95, subsampling=0) if path.suffix == ".jpg" else im.save(path)
    return path
