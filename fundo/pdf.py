"""Fundo-branded PDFs (reportlab): navy/gold cover, clean body, page footer. Takes light markdown from the model."""
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

from . import mathimg, theme
from .textclean import latex_to_unicode

ASSETS = Path(__file__).parent / "assets"
_FONT_DIRS = ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu", "/usr/share/fonts/TTF", "/Library/Fonts", "C:/Windows/Fonts"]
_fonts: dict | None = None


def fonts() -> dict:
    """-> {'r','b','i'} font names. DejaVu Sans when installed (full Unicode: ×, ², Greek), else built-in Helvetica."""
    global _fonts
    if _fonts:
        return _fonts
    for d in _FONT_DIRS:
        reg, bold, ital = Path(d) / "DejaVuSans.ttf", Path(d) / "DejaVuSans-Bold.ttf", Path(d) / "DejaVuSans-Oblique.ttf"
        if reg.is_file():
            pdfmetrics.registerFont(TTFont("FD", str(reg)))
            pdfmetrics.registerFont(TTFont("FD-B", str(bold if bold.is_file() else reg)))
            pdfmetrics.registerFont(TTFont("FD-I", str(ital if ital.is_file() else reg)))
            pdfmetrics.registerFontFamily("FD", normal="FD", bold="FD-B", italic="FD-I", boldItalic="FD-B")
            _fonts = {"r": "FD", "b": "FD-B", "i": "FD-I", "unicode": True}
            return _fonts
    _fonts = {"r": "Helvetica", "b": "Helvetica-Bold", "i": "Helvetica-Oblique", "unicode": False}
    return _fonts


def _safe(t: str) -> str:
    t = latex_to_unicode(t)
    if not fonts()["unicode"]:  # Helvetica only does latin-1
        t = t.encode("latin-1", "replace").decode("latin-1")
    return t


def _inline(t: str, size: float = 11) -> str:
    """Markdown-ish text -> ReportLab markup. Maths between $...$ becomes typeset images; stray LaTeX falls back to Unicode."""
    spans: list[str] = []

    def stash(m):
        expr = m.group(1) if m.group(1) is not None else m.group(2)
        if expr is None or mathimg._is_money(expr):
            return m.group(0)
        img = mathimg.inline_img(expr, size)
        spans.append(img if img else "<i>" + escape(_safe(expr)) + "</i>")
        return f"\x00{len(spans) - 1}\x00"
    t = mathimg.DISPLAY.sub(lambda m: _disp_inline(m, spans, size), t)
    t = mathimg.INLINE.sub(stash, t)
    t = escape(_safe(t))
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    t = re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", t)
    return re.sub(r"\x00(\d+)\x00", lambda m: spans[int(m.group(1))], t)


def _disp_inline(m, spans, size):
    expr = m.group(1) or m.group(2)
    img = mathimg.inline_img(expr, size)
    spans.append(img if img else "<i>" + escape(_safe(expr)) + "</i>")
    return f"\x00{len(spans) - 1}\x00"


def styles() -> dict:
    f = fonts()
    ink = colors.HexColor(theme.INK)
    return {
        "body": ParagraphStyle("body", fontName=f["r"], fontSize=10.2, leading=15, textColor=ink, spaceAfter=5),
        "h1": ParagraphStyle("h1", fontName=f["b"], fontSize=16, leading=20, textColor=colors.HexColor(theme.NAVY), spaceBefore=12, spaceAfter=6),
        "h2": ParagraphStyle("h2", fontName=f["b"], fontSize=13, leading=17, textColor=colors.HexColor(theme.BLUE), spaceBefore=9, spaceAfter=4),
        "h3": ParagraphStyle("h3", fontName=f["b"], fontSize=11, leading=15, textColor=colors.HexColor(theme.BLUE), spaceBefore=6, spaceAfter=3),
        "li": ParagraphStyle("li", fontName=f["r"], fontSize=10.2, leading=14.5, textColor=ink, leftIndent=14, bulletIndent=3, spaceAfter=2),
        "cell": ParagraphStyle("cell", fontName=f["r"], fontSize=9, leading=12, textColor=ink),
        "cellb": ParagraphStyle("cellb", fontName=f["b"], fontSize=9, leading=12, textColor=colors.white),
        "callout": ParagraphStyle("callout", fontName=f["r"], fontSize=10, leading=14.5, textColor=ink),
        "bannertxt": ParagraphStyle("bannertxt", fontName=f["b"], fontSize=13, leading=17, textColor=colors.HexColor(theme.GOLD)),
        "q": ParagraphStyle("q", fontName=f["r"], fontSize=10.5, leading=15.5, textColor=ink, leftIndent=0, spaceAfter=3),
        "qopt": ParagraphStyle("qopt", fontName=f["r"], fontSize=10.2, leading=14, textColor=ink, leftIndent=22, spaceAfter=1),
        "cap": ParagraphStyle("cap", fontName=f["i"], fontSize=8.5, leading=11, textColor=colors.HexColor(theme.MUTED), alignment=TA_CENTER),
    }


def banner(text: str, st: dict, right: str = "") -> Table:
    """Navy section bar with gold text (used for chapter / stage headings)."""
    cells = [[Paragraph(_inline(text), st["bannertxt"]), Paragraph(escape(right), ParagraphStyle("br", parent=st["bannertxt"], alignment=2, fontSize=9.5))]]
    t = Table(cells, colWidths=[FULL - 40 * mm, 40 * mm]) if right else Table([[cells[0][0]]], colWidths=[FULL])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(theme.NAVY)), ("LINEBELOW", (0, 0), (-1, -1), 2, colors.HexColor(theme.GOLD)),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


_CALLOUT = re.compile(r"^(?:⚡|💡|📌|⚠️|(?:Exam tip|Tip|Note|Key term|Remember|Important)\b[:\s])", re.I)
FULL = A4[0] - 36 * mm


def callout(text: str, st: dict) -> Table:
    t = Table([[Paragraph(_inline(text), st["callout"])]], colWidths=[FULL])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fbf6e6")), ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(theme.GOLD)),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return KeepTogether([Spacer(1, 3), t, Spacer(1, 5)])


class NumberedCanvas(_canvas.Canvas):
    """Draws 'Page x of y' on every body page (page 1 is the cover and gets nothing)."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self.setFont(fonts()["r"], 8)
                self.setFillColor(colors.HexColor(theme.MUTED))
                self.drawRightString(A4[0] - 18 * mm, 9.5 * mm, f"Page {self._pageNumber - 1} of {total - 1}")
            super().showPage()
        super().save()


def markdown_flow(text: str, st: dict | None = None) -> list:
    """Light markdown -> flowables: # headings, - bullets, 1. lists, | tables |, **bold**, blank-line paragraphs."""
    st = st or styles()
    out, para = [], []
    text = text.replace("\r", "")
    blocks: list[str] = []

    def hold(m):                                    # display equations on their own: centred images, never inside a paragraph
        blocks.append(m.group(1) or m.group(2))
        return f"\n@@MATH{len(blocks) - 1}@@\n"
    text = re.sub(r"(?:^|\n)[ \t]*(?:\$\$(.+?)\$\$|\\\[(.+?)\\\])[ \t]*(?=\n|$)", hold, text, flags=re.S)
    lines = text.split("\n")

    def flush():
        if para:
            joined = " ".join(para)
            out.append(callout(joined, st) if _CALLOUT.match(joined) else Paragraph(_inline(joined), st["body"]))
            para.clear()

    i = 0
    while i < len(lines):
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s:
            flush()
        elif re.match(r"^#{1,6}\s", s):
            flush()
            lvl = min(len(s) - len(s.lstrip("#")), 3)
            out.append(banner(s.lstrip("#").strip(), st) if lvl == 1 else Paragraph(_inline(s.lstrip("#").strip()), st[f"h{lvl}"]))
        elif s.startswith("|") and s.count("|") >= 2:
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            i -= 1
            if rows:
                n = max(len(r) for r in rows)
                data = [[Paragraph(_inline(c), st["cellb"] if ri == 0 else st["cell"]) for c in r + [""] * (n - len(r))] for ri, r in enumerate(rows)]
                t = Table(data, repeatRows=1, hAlign="LEFT")
                t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(theme.NAVY)), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor(theme.LINE)),
                                       ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                       ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
                out += [t, Spacer(1, 6)]
        elif re.fullmatch(r"@@MATH\d+@@", s):
            flush()
            expr = blocks[int(s[6:-2])]
            imgs = mathimg.display_imgs(expr)
            if imgs:
                for p_ in imgs:
                    w, h = mathimg.size_pt(p_)
                    out.append(Image(str(p_), width=w, height=h, hAlign="CENTER"))
                out.append(Spacer(1, 4))
            else:
                out.append(Paragraph("<i>" + escape(_safe(expr)) + "</i>", st["body"]))
        elif _CALLOUT.match(s):
            flush()
            out.append(callout(s, st))
        elif re.match(r"^[-*•]\s+", s):
            flush()
            out.append(Paragraph(_inline(re.sub(r"^[-*•]\s+", "", s)), st["li"], bulletText="•"))
        elif re.match(r"^\d+[.)]\s+", s):
            flush()
            num = re.match(r"^(\d+[.)])\s+", s).group(1)
            out.append(Paragraph(_inline(re.sub(r"^\d+[.)]\s+", "", s)), st["li"], bulletText=num))
        elif re.fullmatch(r"[-=_*]{3,}", s):
            flush()
            out.append(Spacer(1, 4))
        else:
            para.append(s)
        i += 1
    flush()
    return out


def build(path: Path, title: str, subtitle: str = "", meta: list[str] | None = None, body: list | str = "", cover_note: str = "",
          cover_image: Path | None = None) -> Path:
    """Write a branded PDF. `body` is markdown text or a list of (heading, markdown) sections. Returns the path."""
    f, st = fonts(), styles()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    navy, gold, sky = colors.HexColor(theme.NAVY), colors.HexColor(theme.GOLD), colors.HexColor(theme.SKY)
    W, H = A4

    def cover(c, d):
        c.saveState()
        c.setFillColor(navy)
        c.rect(0, 0, W, H, stroke=0, fill=1)
        c.setFillColor(colors.HexColor(theme.BLUE))
        c.rect(0, H - 70 * mm, W, 70 * mm, stroke=0, fill=1)
        c.setFillColor(gold)
        c.rect(0, H - 71.5 * mm, W, 1.5 * mm, stroke=0, fill=1)
        c.setFillColor(gold)
        c.setFont(f["b"], 26)
        c.drawString(20 * mm, H - 35 * mm, theme.NAME.upper())
        c.setFillColor(sky)
        c.setFont(f["r"], 9.5)
        c.drawString(20 * mm, H - 44 * mm, "POWERED BY ARTIFICIAL INTELLIGENCE")
        c.drawString(20 * mm, H - 52 * mm, theme.TAGLINE)
        logo = ASSETS / "logo.png"
        if logo.is_file():
            try:
                c.drawImage(str(logo), W - 52 * mm, H - 60 * mm, 32 * mm, 32 * mm, mask="auto", preserveAspectRatio=True)
            except Exception:  # noqa: BLE001
                pass
        c.restoreState()

    def page(c, d):
        c.saveState()
        c.setStrokeColor(gold)
        c.setLineWidth(0.8)
        c.line(18 * mm, 14 * mm, W - 18 * mm, 14 * mm)
        c.setFont(f["r"], 8)
        c.setFillColor(colors.HexColor(theme.MUTED))
        c.drawString(18 * mm, 9.5 * mm, theme.FOOTER_PDF)
        c.setFillColor(colors.HexColor(theme.NAVY))
        c.rect(0, H - 9 * mm, W, 9 * mm, stroke=0, fill=1)
        c.setFillColor(colors.HexColor(theme.GOLD))
        c.setFont(f["b"], 8)
        c.drawString(18 * mm, H - 6 * mm, theme.NAME.upper())
        c.setFillColor(colors.HexColor(theme.SKY))
        c.setFont(f["r"], 8)
        c.drawRightString(W - 18 * mm, H - 6 * mm, title[:70])
        c.restoreState()

    doc = BaseDocTemplate(str(path), pagesize=A4, title=title, author=theme.NAME, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=20 * mm)
    cover_frame = Frame(20 * mm, 25 * mm, W - 40 * mm, H - 115 * mm, id="cover", showBoundary=0)
    body_frame = Frame(18 * mm, 20 * mm, W - 36 * mm, H - 42 * mm, id="body")
    doc.addPageTemplates([PageTemplate("cover", frames=[cover_frame], onPage=cover), PageTemplate("body", frames=[body_frame], onPage=page)])

    ts = ParagraphStyle("ct", fontName=f["b"], fontSize=24, leading=30, textColor=colors.white, spaceAfter=8)
    ss = ParagraphStyle("cs", fontName=f["r"], fontSize=12.5, leading=17, textColor=gold, spaceAfter=14)
    ms = ParagraphStyle("cm", fontName=f["r"], fontSize=10.5, leading=16, textColor=sky)
    flow = [Spacer(1, 8 * mm), Paragraph(escape(_safe(title)), ts)]
    if subtitle:
        flow.append(Paragraph(escape(_safe(subtitle)), ss))
    for m in meta or []:
        flow.append(Paragraph(escape(_safe(m)), ms))
    if cover_note:
        flow += [Spacer(1, 10 * mm), Paragraph(escape(_safe(cover_note)), ParagraphStyle("cn", parent=ms, fontSize=9, textColor=sky))]
    if cover_image and Path(cover_image).is_file():
        try:
            flow += [Spacer(1, 8 * mm), Image(str(cover_image), width=110 * mm, height=110 * mm, kind="proportional")]
        except Exception:  # noqa: BLE001
            pass
    from reportlab.platypus import NextPageTemplate
    flow += [NextPageTemplate("body"), PageBreak()]
    sections = body if isinstance(body, list) else [("", body)]
    for heading, md in sections:
        if heading:
            flow += [Spacer(1, 4), banner(heading, st), Spacer(1, 6)]
        flow += markdown_flow(md, st)
    doc.build(flow, canvasmaker=NumberedCanvas)
    return path


def _lines(n: int, width: float) -> Table:
    t = Table([[""]] * n, colWidths=[width], rowHeights=[7.2 * mm] * n)
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.35, colors.HexColor("#94a3b8"))]))
    return t


def build_exam(path: Path, board: str, level: str, subject: str, paper: str, duration: str, total: int, questions: list[dict], student: str = "",
               scheme: bool = False, instructions: list[str] | None = None) -> Path:
    """Examination-style paper (or its marking scheme): header block, candidate boxes, instructions, numbered questions with
    [marks] on the right and ruled answer space. questions: [{n, text, marks, qtype, options, answer, source}]."""
    f, st = fonts(), styles()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    W, H = A4
    navy, gold = colors.HexColor(theme.NAVY), colors.HexColor(theme.GOLD)
    title = f"{subject} — {paper}" + ("  (MARKING SCHEME)" if scheme else "")

    def page(c, d):
        c.saveState()
        c.setFillColor(navy)
        c.rect(0, H - 9 * mm, W, 9 * mm, stroke=0, fill=1)
        c.setFillColor(gold)
        c.setFont(f["b"], 8)
        c.drawString(18 * mm, H - 6 * mm, theme.NAME.upper())
        c.setFillColor(colors.HexColor(theme.SKY))
        c.setFont(f["r"], 8)
        c.drawRightString(W - 18 * mm, H - 6 * mm, f"{board} · {level} · {subject}")
        c.setStrokeColor(gold)
        c.line(18 * mm, 14 * mm, W - 18 * mm, 14 * mm)
        c.setFillColor(colors.HexColor(theme.MUTED))
        c.drawString(18 * mm, 9.5 * mm, theme.FOOTER_PDF + "  ·  Practice paper, not an official exam")
        c.restoreState()

    doc = BaseDocTemplate(str(path), pagesize=A4, title=title, author=theme.NAME, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=20 * mm, bottomMargin=20 * mm)
    doc.addPageTemplates([PageTemplate("p", frames=[Frame(18 * mm, 20 * mm, W - 36 * mm, H - 42 * mm, id="f")], onPage=page)])
    head = ParagraphStyle("eh", fontName=f["b"], fontSize=17, leading=22, textColor=colors.white)
    sub = ParagraphStyle("es", fontName=f["r"], fontSize=10, leading=14, textColor=colors.HexColor(theme.SKY))
    box = Table([[Paragraph(escape(_safe(title)), head)], [Paragraph(escape(_safe(f"{board} {level}  ·  Time allowed: {duration or '—'}  ·  Total marks: {total}")), sub)]], colWidths=[FULL])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), navy), ("LINEBELOW", (0, -1), (-1, -1), 2.5, gold), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                             ("TOPPADDING", (0, 0), (-1, 0), 9), ("BOTTOMPADDING", (0, -1), (-1, -1), 9)]))
    flow = [box, Spacer(1, 6)]
    if not scheme:
        cand = Table([[Paragraph("Candidate name:", st["cell"]), Paragraph(escape(_safe(student)) or "", st["cell"]), Paragraph("Centre / School:", st["cell"]), ""],
                      [Paragraph("Candidate number:", st["cell"]), "", Paragraph("Date:", st["cell"]), ""]], colWidths=[34 * mm, 52 * mm, 32 * mm, FULL - 118 * mm], rowHeights=[8 * mm, 8 * mm])
        cand.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, navy), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#94a3b8")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        flow += [cand, Spacer(1, 8), Paragraph("<b>INSTRUCTIONS TO CANDIDATES</b>", st["h3"])]
        for ins in instructions or ["Answer all questions.", "Write your answers in the spaces provided.", "The marks for each question are shown in brackets [ ].",
                                    "Show all working; calculators may be used where the subject allows."]:
            flow.append(Paragraph(escape(_safe(ins)), st["li"], bulletText="•"))
        flow.append(Spacer(1, 8))
    qw = W - 36 * mm
    for q in questions:
        marks = Paragraph(f"<b>[{q['marks']}]</b>", ParagraphStyle("m", parent=st["q"], alignment=2))
        text = Paragraph(f"<b>{q['n']}.</b>&nbsp; " + _inline(q["text"]).replace("\n", "<br/>"), st["q"])
        row = Table([[text, marks]], colWidths=[qw - 16 * mm, 16 * mm])
        row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
        block = [row]
        if scheme:
            block.append(callout("Answer / marking points: " + (q.get("answer") or "—"), st))
        else:
            for i, o in enumerate(q.get("options") or []):
                block.append(Paragraph(f"<b>{'ABCD'[i]}.</b>&nbsp; {_inline(o)}", st["qopt"]))
            if not q.get("options"):
                block += [Spacer(1, 2), _lines(max(1, min(q["marks"], 8)), qw)]
        block.append(Spacer(1, 7))
        flow.append(KeepTogether(block[:3]) if len(block) > 3 else KeepTogether(block))
        flow += block[3:] if len(block) > 3 else []
    flow += [Spacer(1, 6), Paragraph("<b>— END OF PAPER —</b>", ParagraphStyle("end", parent=st["body"], alignment=TA_CENTER))]
    doc.build(flow)
    return path
