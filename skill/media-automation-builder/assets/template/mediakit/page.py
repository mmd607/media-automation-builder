"""Fill the HTML templates and draw them with the browser that is already installed."""
from __future__ import annotations

import base64
import os
import re
from pathlib import Path

import jinja2
from markupsafe import Markup, escape

from .config import FORMATS, locate, theme_of
from .timeline import FADE


class LayoutError(Exception):
    def __init__(self, faults: list[str]):
        self.faults = faults
        super().__init__("; ".join(faults))


def _em(inner: str, length: int) -> str:
    """A short highlighted phrase stays on one line."""
    return f'<em class="keep">{inner}</em>' if length <= 14 else f"<em>{inner}</em>"


def mark(text: str) -> Markup:
    """*word* becomes the highlighted word; everything else is plain text."""
    return Markup(re.sub(r"\*(\S(?:[^*]*\S)?)\*", lambda m: _em(m[1], len(m[1])), str(escape(text))))


def words(text: str) -> Markup:
    """Like mark(), with every word (never a letter: Persian letters are joined) in its own span for the entrance."""
    out, i = [], 0
    for part in re.split(r"(\*\S(?:[^*]*\S)?\*)", text):
        lit = len(part) > 2 and part[0] == part[-1] == "*"
        spans = []
        for w in (part[1:-1] if lit else part).split():
            spans.append(f'<span class="word" style="--i:{i}">{escape(f"{w}")}</span>')
            i += 1
        joined = " ".join(spans)
        if lit:
            joined = _em(joined, len(part) - 2)
        elif joined:
            joined = (" " if part[0].isspace() else "") + joined + (" " if part[-1].isspace() else "")
        else:
            joined = " " if part.isspace() else ""
        out.append(joined)
    return Markup("".join(out))


def split_points(item: dict, field: str = "points") -> list[dict]:
    out = []
    for p in item[field]:
        head, _, body = p.partition("::")
        out.append({"head": head.strip(), "body": body.strip()})
    return out


def slides(item: dict) -> list[dict]:
    pages = [{"kind": "cover"}]
    if item["image"]:
        pages.append({"kind": "picture"})
    pages += [{"kind": "point", **p} for p in split_points(item)]
    if item["stat"]:
        pages.append({"kind": "stat-slide"})
    if item["cta"]:
        pages.append({"kind": "close"})
    digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹") if item["language"] == "fa" else {}
    for i, p in enumerate(pages, 1):
        p["counter"] = (f"{i} از {len(pages)}" if item["language"] == "fa" else f"{i} / {len(pages)}").translate(digits)
    return pages


class Pages:
    def __init__(self, recipe):
        self.recipe, self.folder = recipe, recipe.root / "templates"
        self.env = jinja2.Environment(loader=jinja2.FileSystemLoader(self.folder), autoescape=True,
                                      undefined=jinja2.StrictUndefined, trim_blocks=True)
        self.env.filters.update(mark=mark, words=words)

    def html(self, template: str, fmt: str, item: dict, **extra) -> str:
        w, h = FORMATS[fmt]
        brand = self.recipe["brand"]
        logo = (self.recipe.root / brand["logo"]).resolve().as_uri() if brand["logo"] else ""
        own = self.recipe["cinema"]["title_font"]
        values = {"art": None, "people": split_points(item, "credits"), "title_font": locate(self.recipe.root, own).as_uri() if own else "",
                  "media": None, "slide": None, "scenes": [], "captions": [], "fps": self.recipe["video"]["fps"], **extra}
        return self.env.get_template(f"{template}.html").render(
            item=item, points=split_points(item), brand=brand, logo=logo, theme=theme_of(self.recipe, item),
            width=w, height=h, format=fmt, shape="wide" if w > h * 1.2 else "tall", fade=FADE, lang=item["language"],
            dir="rtl" if item["language"] == "fa" else "ltr",
            fonts=(self.recipe.root / "fonts").as_uri(), **values)


class Browser:
    """An installed Edge or Chrome, without network access."""

    def __init__(self):
        from playwright.sync_api import Error, sync_playwright
        self._pw = sync_playwright().start()
        wanted = os.environ.get("MEDIAKIT_BROWSER")
        tries = [{"executable_path": wanted}] if wanted else [{"channel": "msedge"}, {"channel": "chrome"}, {}]
        errors = []
        for options in tries:
            try:
                self.app = self._pw.chromium.launch(**options)
                return
            except Error as e:
                errors.append(str(e).strip().splitlines()[0])
        self._pw.stop()
        raise RuntimeError("no usable browser; install Edge or Chrome, or set MEDIAKIT_BROWSER to its path\n" + "\n".join(errors))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.app.close()
        self._pw.stop()

    def _open(self, html: str, size, work: Path):
        work.parent.mkdir(parents=True, exist_ok=True)
        work.write_text(html, encoding="utf-8")
        context = self.app.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=1, offline=True)
        page = context.new_page()
        page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("file:", "data:")) else r.abort())
        page.goto(work.as_uri())
        faults = page.evaluate("setup()")
        if faults:
            context.close()
            raise LayoutError(faults)
        return context, page

    def still(self, html: str, size, out: Path, work: Path) -> None:
        context, page = self._open(html, size, work)
        page.screenshot(path=str(out), type="png")
        context.close()

    def frames(self, html: str, size, times, work: Path):
        """Yield one JPEG per time. A frame in which nothing moved is not drawn again."""
        context, page = self._open(html, size, work)
        try:
            cdp = context.new_cdp_session(page)
            last, data = None, b""
            for t in times:
                state = page.evaluate("t => seek(t)", t)
                if state != last:
                    shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 96, "optimizeForSpeed": True})
                    last, data = state, base64.b64decode(shot["data"])
                yield data
        finally:
            context.close()
