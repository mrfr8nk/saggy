"""LaTeX maths in PDFs. Formulas between $...$, $$...$$, \\(...\\) and \\[...\\] are typeset into crisp images (matplotlib's mathtext engine:
fractions, roots, sums, integrals, Greek, vectors, sub/superscripts, \\text, \\left/\\right, aligned rows, simple \\ce{} chemistry) and embedded.
Anything the engine cannot parse falls back to readable Unicode instead of breaking the PDF. (KaTeX itself needs a browser; this needs none.)"""
import hashlib
import io
import re
import threading
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import mathtext  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from PIL import Image  # noqa: E402

from settings import DATA_DIR  # noqa: E402

matplotlib.rcParams["mathtext.fontset"] = "stix"
CACHE = DATA_DIR / "mathcache"
_lock = threading.Lock()
DPI = 300

INLINE = re.compile(r"\\\((.+?)\\\)|(?<![\\$\w])\$(?![\s$])([^$\n]+?)(?<![\s\\])\$(?![\w$])", re.S)
DISPLAY = re.compile(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]", re.S)


def _is_money(s: str) -> bool:
    return bool(re.fullmatch(r"\d[\d,.]*(\s*(million|billion|k|m|bn|per|a|each|only|and))?", s.strip(), re.I))


def _ce(m: re.Match) -> str:
    t = m.group(1)
    t = re.sub(r"(?<=[A-Za-z\)])(\d+)", r"_{\1}", t)
    t = re.sub(r"\^(\d*[+-])", r"^{\1}", t)
    t = t.replace("->", r"\rightarrow ").replace("<=>", r"\rightleftharpoons ").replace("<->", r"\leftrightarrow ")
    t = re.sub(r"\(aq\)|\(s\)|\(l\)|\(g\)", lambda x: r"\,\mathrm{" + x.group(0) + "}", t)
    return r"\mathrm{" + t.replace(" ", r"\ ") + "}"


def sanitize(e: str) -> str:
    e = e.strip()
    e = re.sub(r"\\ce\{([^{}]*)\}", _ce, e)
    e = re.sub(r"\\(dfrac|tfrac)", r"\\frac", e)
    e = re.sub(r"\\(displaystyle|textstyle|limits|nolimits|big|Big|bigg|Bigg)\b", "", e)
    e = re.sub(r"\\(textbf|textit|mathbf\{\\text)\b", r"\\text", e)
    e = e.replace(r"\boldsymbol", r"\mathbf").replace(r"\degree", r"^\circ").replace(r"\le ", r"\leq ").replace(r"\ge ", r"\geq ").replace(r"\to ", r"\rightarrow ")
    e = e.replace(r"\dots", r"\ldots").replace(r"\lbrace", r"\{").replace(r"\rbrace", r"\}").replace(r"\dag", "+").replace("\n", " ")
    e = re.sub(r"\\(operatorname|mathrm|text)\{([^{}]*)\}", lambda m: r"\mathrm{" + m.group(2).replace(" ", r"\ ") + "}", e)
    return e


def _rows(expr: str) -> list[str]:
    """aligned/cases/array environments -> separate lines (& alignment markers dropped)."""
    expr = re.sub(r"\\(begin|end)\{(aligned|align\*?|gather\*?|split|array|cases|matrix|pmatrix|bmatrix)\}(\{[^}]*\})?", "", expr)
    return [r.replace("&", " ").strip() for r in re.split(r"\\\\", expr) if r.strip()] or [expr]


def _png(expr: str, size: float, color: str) -> Path | None:
    key = hashlib.sha1(f"{expr}|{size}|{color}".encode()).hexdigest()[:20]
    out = CACHE / f"{key}.png"
    if out.is_file():
        return out
    CACHE.mkdir(parents=True, exist_ok=True)
    for cand in (expr, re.sub(r"\\(left|right)\s*([.|()\[\]])", r"\2", expr), re.sub(r"\\[a-zA-Z]+", " ", expr)):
        try:
            with _lock:
                buf = io.BytesIO()
                mathtext.math_to_image(f"${cand}$", buf, prop=FontProperties(size=size), dpi=DPI, format="png", color=color)
            out.write_bytes(buf.getvalue())
            return out
        except Exception:  # noqa: BLE001 - mathtext raises many error types for unsupported input
            continue
    return None


def size_pt(path: Path) -> tuple[float, float]:
    with Image.open(path) as im:
        return im.width * 72 / DPI, im.height * 72 / DPI


def inline_img(expr: str, size: float = 10.5, color: str = "#1a202c") -> str | None:
    """ReportLab <img/> markup for an inline formula, or None to fall back to Unicode."""
    e = sanitize(expr)
    if "\\begin" in e:
        e = " ; ".join(_rows(e))
    p = _png(e, size, color)
    if not p:
        return None
    w, h = size_pt(p)
    return f'<img src="{p}" width="{w:.1f}" height="{h:.1f}" valign="middle"/>'


def display_imgs(expr: str, size: float = 13, color: str = "#1a202c") -> list[Path]:
    """One image per row of a display equation (aligned environments become stacked lines). Empty list = fall back."""
    out = []
    for row in _rows(sanitize(expr)):
        p = _png(row, size, color)
        if not p:
            return []
        out.append(p)
    return out
