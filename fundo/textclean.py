"""Clean model output for printed documents."""
import re

_LATEX = {r"\times": "×", r"\div": "÷", r"\pm": "±", r"\leq": "≤", r"\geq": "≥", r"\neq": "≠", r"\approx": "≈", r"\pi": "π", r"\theta": "θ",
          r"\alpha": "α", r"\beta": "β", r"\gamma": "γ", r"\delta": "δ", r"\Delta": "Δ", r"\mu": "μ", r"\lambda": "λ", r"\sigma": "σ",
          r"\omega": "ω", r"\Omega": "Ω", r"\infty": "∞", r"\sqrt": "√", r"\rightarrow": "→", r"\to": "→", r"\degree": "°", r"\circ": "°",
          r"\cdot": "·", r"\ldots": "…", r"\sum": "Σ", r"\%": "%"}
_SUP = str.maketrans("0123456789+-n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ")
_SUB = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")


def latex_to_unicode(t: str) -> str:
    t = re.sub(r"\$\$?(.+?)\$\$?", lambda m: m.group(1) if (re.search(r"[\\^_{}]", m.group(1)) or (m.group(1) == m.group(1).strip() and not re.fullmatch(r"\d[\d,.]*", m.group(1)))) else m.group(0), t, flags=re.S)   # "$5 and $20" stays money
    t = re.sub(r"\\\((.+?)\\\)|\\\[(.+?)\\\]", lambda m: m.group(1) or m.group(2), t, flags=re.S)
    t = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", t)
    t = re.sub(r"\\text\{([^{}]*)\}|\\mathrm\{([^{}]*)\}", lambda m: m.group(1) or m.group(2), t)
    for k in sorted(_LATEX, key=len, reverse=True):
        t = t.replace(k, _LATEX[k])
    t = re.sub(r"\^\{([0-9+\-n]+)\}", lambda m: m.group(1).translate(_SUP), t)
    t = re.sub(r"\^([0-9n])", lambda m: m.group(1).translate(_SUP), t)
    t = re.sub(r"_\{([0-9+\-]+)\}", lambda m: m.group(1).translate(_SUB), t)
    t = re.sub(r"_([0-9])", lambda m: m.group(1).translate(_SUB), t)
    return t.replace("{", "").replace("}", "") if "\\" not in t else t


def plain(t: str) -> str:
    """Markdown-ish -> plain text (used for voice and captions)."""
    t = latex_to_unicode(t)
    t = re.sub(r"```.*?```", "", t, flags=re.S)
    t = re.sub(r"^[ \t]*#{1,6}[ \t]*", "", t, flags=re.M)
    t = re.sub(r"(\*\*|__|\*|_|`)", "", t)
    t = re.sub(r"^[ \t]*[-*•][ \t]+", "", t, flags=re.M)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()
