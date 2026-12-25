"""Prepare a photograph for the cinematic layouts: crop, film look, calm place for the title, cut-out, two-ink print."""
from __future__ import annotations

import zlib
from pathlib import Path

import numpy as np

from . import film
from .config import FORMATS
from .media import MediaError


def _numbers(text: str) -> list[float]:
    return [float(x) / 100 for x in text.replace(",", " ").split()]


def _detail(a: np.ndarray) -> np.ndarray:
    """Where the eye goes: edges and unusual colours, at 64 pixels."""
    import cv2
    s = 64 / max(a.shape[:2])
    small = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    gy, gx = np.gradient(small @ film.LUMA)
    odd = np.abs(small - np.median(small, axis=(0, 1))).sum(axis=2)
    d = np.hypot(gx, gy) * 4 + odd * 0.5
    return cv2.GaussianBlur(d.astype(np.float32), (0, 0), 1.5)


def focus_of(path: Path, given: str) -> tuple[float, float]:
    if given:
        return tuple(_numbers(given))
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((256, 256))
        d = _detail(np.asarray(im, np.float32) / 255) ** 2
    y, x = np.mgrid[0:d.shape[0], 0:d.shape[1]]
    return float((x * d).sum() / d.sum() / d.shape[1]), float((y * d).sum() / d.sum() / d.shape[0])


def _hue(a: np.ndarray) -> tuple[float, float]:
    """Main hue (0..1) of the coloured parts, and how colourful the picture is."""
    import cv2
    hsv = cv2.cvtColor(cv2.resize(a, (96, 96), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2HSV)
    w = hsv[..., 1] * hsv[..., 2]
    bins = np.bincount((hsv[..., 0] / 10).astype(int).ravel() % 36, weights=(w ** 2).ravel(), minlength=36)
    bins = bins + np.roll(bins, 1) + np.roll(bins, -1)
    return float((bins.argmax() * 10 + 5) / 360), float(w.mean())


def _colour(h: float, s: float, l: float) -> str:
    import colorsys
    return "#%02x%02x%02x" % tuple(round(c * 255) for c in colorsys.hls_to_rgb(h % 1, l, s))


def _rgb(c: str) -> np.ndarray:
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def palette(a: np.ndarray) -> dict:
    """Colours taken from the photograph itself, muted: paper, dark ink and one colour."""
    h, much = _hue(a)
    s = min(1.0, much * 4)
    if s < 0.25:      # black and white: the second ink is the printer's classic, vermilion
        h, s = 0.025, 0.8
    sheet = 0.11 if h < 0.2 or h > 0.88 else h   # warm pictures get cream paper, not pink
    return {"paper": _colour(sheet, 0.12 + 0.14 * s, 0.885), "ink": _colour(h, 0.10 + 0.22 * s, 0.085),
            "tone": _colour(h, 0.14 + 0.52 * s, 0.44)}


CLEAN_EDGE = 0.7


def _upper_edge(lab: np.ndarray, found: np.ndarray, sky: np.ndarray) -> float:
    """Share of the columns in which the cut-out begins where the background ends. The title disappears along this edge."""
    x = np.where(found.any(axis=0))[0]
    y, d = found[:, x].argmax(axis=0), 5
    ok = (y >= d) & (y < len(lab) - d)
    away = lambda p: np.min([np.linalg.norm(p - c, axis=1) for c in sky], axis=0)
    over, under = away(lab[np.maximum(y - d, 0), x]), away(lab[np.minimum(y + d, len(lab) - 1), x])
    return float((ok & (under > over + 15)).mean()) if len(x) else 0.0


def cutout(a: np.ndarray, box: str) -> np.ndarray:
    """Separate the subject inside the box (x0 y0 x1 y1 in percent of the finished picture). Returns a mask 0..1."""
    import cv2
    h, w = a.shape[:2]
    s = 480 / max(h, w)
    small = cv2.resize((a * 255).astype(np.uint8), None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    x0, y0, x1, y1 = _numbers(box)
    sh, sw = small.shape[:2]
    m = np.full((sh, sw), cv2.GC_BGD, np.uint8)
    inside = np.zeros((sh, sw), bool)
    inside[int(y0 * sh):int(np.ceil(y1 * sh)), int(x0 * sw):int(np.ceil(x1 * sw))] = True
    m[inside] = cv2.GC_PR_FGD
    lab = cv2.cvtColor(small, cv2.COLOR_RGB2LAB).astype(np.float32)
    top = lab[:max(3, sh // 30)].reshape(-1, 3)
    cv2.setRNGSeed(1)
    _, which, two = cv2.kmeans(top, 2, None, (3, 20, 0.5), 2, cv2.KMEANS_PP_CENTERS)
    if np.linalg.norm(two[0] - two[1]) > 70 and 0.1 < which.mean() < 0.9:
        raise MediaError("the subject reaches the upper edge, so there is no room for a title behind it: change 'focus', or use the look onesheet")
    tries = []
    try:
        cv2.setRNGSeed(1)
        cv2.grabCut(small, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        tries.append((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD))
    except cv2.error:
        pass
    # Subject and ground may share their colours (a dark tree over dark grass). Then take what differs from the sky above.
    cv2.setRNGSeed(1)
    centres = cv2.kmeans(lab[:max(3, int(y0 * sh))].reshape(-1, 3), 3, None, (3, 20, 0.5), 2, cv2.KMEANS_PP_CENTERS)[2]
    far = np.clip(np.min([np.linalg.norm(lab - c, axis=2) for c in centres], axis=0), 0, 255).astype(np.uint8)
    level, _ = cv2.threshold(far[inside], 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    tries.append((far > level) & inside)
    best, soft = 0.0, None
    for hard in tries:
        n, label, stats, _ = cv2.connectedComponentsWithStats(hard.astype(np.uint8))
        if n < 2 or hard.sum() < 0.12 * inside.sum():
            continue
        keep = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 0.02 * stats[1:, cv2.CC_STAT_AREA].max()]
        found = np.isin(label, keep)
        good = _upper_edge(lab, found, two)
        if good > best + 0.2:      # the first way is finer, so the second must be clearly better
            best, soft = good, found.astype(np.float32)
    if best < CLEAN_EDGE:
        raise MediaError("no subject with a clear upper edge was found inside the 'subject' box: the box is measured on the finished "
                         "picture, so each format may need its own; or use the look onesheet")
    # Follow the real edge of the full-size picture (guided filter), so leaves and hair stay fine.
    soft = cv2.resize(soft, (w, h), interpolation=cv2.INTER_LINEAR)
    g, r, eps = (a @ film.LUMA).astype(np.float32), 0.7 * min(w, h) / 100, 2e-4
    mg, ms = film._blur(g, r), film._blur(soft, r)
    k = (film._blur(g * soft, r) - mg * ms) / (film._blur(g * g, r) - mg * mg + eps)
    out = film._blur(k, r) * g + film._blur(ms - k * mg, r)
    return np.clip((out - 0.12) / 0.76, 0, 1)


def _contrast_room(a: np.ndarray) -> tuple[float, float]:
    lum = film.linear(a) @ film.LUMA
    return float(np.percentile(lum, 6)), float(np.percentile(lum, 94))


def burn(a: np.ndarray, zone: str, part: float, light: bool = False) -> tuple[np.ndarray, str]:
    """Make the title readable the way a printer would: dark letters on a bright calm sky, otherwise light letters
    on an edge that is darkened gradually and only as much as needed."""
    h = a.shape[0]
    n = int(h * part)
    area = a[:n] if zone == "top" else a[-n:]
    low, high = _contrast_room(area)
    if not light and (low + 0.05) / (0.012 + 0.05) >= 5.5:
        return a, "dark"
    need = min(1.0, (1.0 / 5.2 - 0.05) / max(high, 1e-3))          # light letters: 5.2 to 1 on the brightest parts
    if need >= 1:
        return a, "light"
    y = np.arange(h, dtype=np.float32) / h
    y = y if zone == "top" else 1 - y
    ramp = np.clip((part * 1.75 - y) / (part * 0.95), 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp)
    return film.encoded(film.linear(a) * (1 - ramp * (1 - need))[:, None, None]), "light"


def burn_middle(a: np.ndarray) -> tuple[np.ndarray, str]:
    """For a title in the middle of the frame: the whole picture is printed darker, as much as light letters need."""
    h = a.shape[0]
    low, high = _contrast_room(a[int(h * 0.3):int(h * 0.7)])
    if (low + 0.05) / 0.062 >= 5.5:
        return a, "dark"
    need = min(1.0, (1.0 / 5.2 - 0.05) / max(high, 1e-3))
    return film.encoded(film.linear(a) * need), "light"


def calm_zone(a: np.ndarray, part: float) -> str:
    d = _detail(a)
    n = max(2, int(d.shape[0] * part))
    return "top" if d[:n].mean() < d[-n:].mean() * 0.9 else "bottom"


def two_inks(a: np.ndarray, colours: dict, seed: int) -> np.ndarray:
    """A screen print: a colour plate and a dark plate with round dots, slightly out of register, on rough paper."""
    import cv2
    h, w = a.shape[:2]
    unit, rng = min(h, w) / 100, np.random.default_rng(seed)
    lum = film._blur(a @ film.LUMA, 0.12 * unit)
    lo, hi = np.percentile(lum, (2, 98))
    lum = np.clip((lum - lo) / max(hi - lo, 1e-3), 0, 1)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    def plate(cover, degrees, pitch):
        t = np.deg2rad(degrees)
        u, v = (xx * np.cos(t) + yy * np.sin(t)) / pitch, (-xx * np.sin(t) + yy * np.cos(t)) / pitch
        dot = (np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v)) / 4 + 0.5
        order = 1 - dot
        return np.clip((cover * 1.02 - order) * pitch * 0.42 + 0.5, 0, 1)
    dark = plate(np.clip(1.02 - lum * 1.75, 0, 1), 45, 0.62 * unit)
    colour = plate(np.clip(1.18 - lum * 1.18, 0, 1), 75, 0.62 * unit)
    shift = np.float32([[1, 0, 0.22 * unit], [0, 1, -0.16 * unit]])
    colour = cv2.warpAffine(colour, shift, (w, h), borderMode=cv2.BORDER_REPLICATE)
    # Ink does not cover evenly.
    wear = film._blur(rng.standard_normal((h, w)).astype(np.float32), 0.16 * unit)
    wear = np.clip(0.93 + 0.05 * wear / wear.std(), 0.55, 1)
    out = np.ones((h, w, 3), np.float32) * _rgb(colours["paper"])
    for cover, ink in ((colour, colours["tone"]), (dark, colours["ink"])):
        k = (cover * wear)[..., None]
        out = out * (1 - k) + out * (_rgb(ink) * 0.96 + 0.02) * k
    return np.clip(out, 0, 1)


def paper(size, colour: str, seed: int) -> np.ndarray:
    w, h = size
    unit, rng = min(size) / 100, np.random.default_rng(seed + 7)
    n = film._blur(rng.standard_normal((h, w)).astype(np.float32), 0.06 * unit)
    f = film._blur(rng.standard_normal((h, w)).astype(np.float32), 1.1 * unit)
    return np.clip(_rgb(colour) + (n / n.std() * 0.008 + f / f.std() * 0.004)[..., None], 0, 1)


def grid(mask: np.ndarray) -> list[list[int]]:
    import cv2
    return (cv2.resize(mask, (80, 100), interpolation=cv2.INTER_AREA) > 0.5).astype(int).tolist()


def settings(recipe, item: dict) -> dict:
    c = recipe["cinema"]
    return {"look": item["look"] or c["look"], "grade": item["grade"] or c["grade"], "grain": c["grain"]}


def prepare(recipe, item: dict, fmt: str, work: Path) -> dict:
    """Everything the template needs, with the finished pictures written to the work folder."""
    if not item["image"]:
        raise MediaError("the cinematic poster needs a photograph in the 'image' column")
    size, look = FORMATS[fmt], settings(recipe, item)
    kind, wide = look["look"], size[0] > size[1] * 1.2
    seed = zlib.crc32(item["id"].encode())
    focus = focus_of(item["image"], item["focus"])
    art = {"look": kind, "ink": "light", "zone": "bottom", "cut": "", "grid": [], "ratio": 1.0, "enlarged": 1.0}
    name = f"{item['id']}-{fmt}"

    def put(a, part, kind=".jpg"):
        return film.save(a, work / f"{name}-{part}{kind}").as_uri()

    if kind in ("onesheet", "behind"):
        raw, art["enlarged"] = film.crop(item["image"], size, focus)
        a = film.develop(raw, look["grade"], 0)
        art["colours"] = palette(a)
        if kind == "onesheet":
            part = 0.40 if not wide else 0.5
            art["zone"] = item["place"] or calm_zone(a, part)
            a, art["ink"] = burn(a, art["zone"], part)
        else:
            mask = cutout(raw, item["subject"])
            rows = np.where((mask > 0.5).mean(axis=1) > 0.02)[0]
            if not len(rows):
                raise MediaError("no subject was found inside the 'subject' box")
            art["grid"] = grid(mask)
            # The letters lie on the background and are cut by the subject, so they must stand out from both.
            lum, near = film.linear(a) @ film.LUMA, slice(rows[0], rows[0] + int(size[1] * 0.3))
            back, front = lum[near][mask[near] < 0.3], lum[near][mask[near] > 0.7]
            both = [float(np.median(x)) for x in (back, front) if len(x)]
            if min((x + 0.05) / 0.062 for x in both) > max(3.0, min(1.0 / (x + 0.05) for x in both)):
                art["ink"] = "dark"
            else:
                a, _ = burn(a, "top", 0.5, light=True)
            if item["subtitle"] or item["credits"] or item["cta"] or recipe["brand"]["handle"]:
                a, _ = burn(a, "bottom", 0.16, light=True)
        g = film.grain(a.shape[:2], seed, min(size) / 100) * look["grain"] * 0.027
        m = a.mean(axis=2, keepdims=True)
        a = np.clip(a + g * (0.35 + 2.6 * m * (1 - m)), 0, 1)
        if kind == "behind":
            art["cut"] = put(np.dstack([a, mask]), "cut", ".png")
        art["photo"] = put(a, "photo")
        return art

    from PIL import Image, ImageOps
    with Image.open(item["image"]) as im:
        w, h = ImageOps.exif_transpose(im).size
    if kind == "ink":
        window = (size[0] // 2, size[1]) if wide else (size[0], round(size[1] * 0.64))
    elif kind == "still":
        r = 2.39 if wide else max(size[0] / (size[1] * 0.6), min(1.85, w / h))
        window = (size[0], round(size[0] / r))
    else:   # quiet: the photograph as it was taken, only extreme shapes are trimmed
        r = min(max(w / h, 0.72), 1.9)
        room = (size[0] * (0.50 if wide else 0.80), size[1] * (0.74 if wide else 0.56))
        width = min(room[0], room[1] * r)
        window = (round(width), round(width / r))
    raw, art["enlarged"] = film.crop(item["image"], window, focus)
    a = film.develop(raw, "natural" if kind == "ink" else look["grade"], 0 if kind == "ink" else look["grain"], seed)
    art["colours"] = palette(raw if kind == "ink" else a)
    if kind == "ink":
        a = two_inks(a, art["colours"], seed)
    if kind == "still" and wide:
        a, _ = burn(a, "bottom", 0.3, light=True)
    art |= {"photo": put(a, "photo"), "ratio": round(window[0] / window[1], 4), "width": window[0], "height": window[1],
            "paper": put(paper(size, art["colours"]["paper"], seed), "paper"), "ink": "dark" if kind != "still" else "light"}
    return art
