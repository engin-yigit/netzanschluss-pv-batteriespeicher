"""Fixed-page technical reports with embedded fonts and overflow checks."""

import calendar
from datetime import date
import json
import os
from pathlib import Path
from xml.sax.saxutils import escape

from matplotlib import get_data_path
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph

INK = "#142F45"
TEAL = "#006F71"
BLUE = "#38596C"
PALE = "#E8F4F2"
W, H = A4
M = 42
WIDTH = W - 2 * M
STUDY_DATE = json.loads(
    (Path(__file__).resolve().parents[1] / "config" / "study.json").read_text(encoding="utf-8")
)["study_date"]
for name, suffix in [("Body", ""), ("Strong", "-Bold")]:
    pdfmetrics.registerFont(
        TTFont(name, str(Path(get_data_path()) / "fonts" / "ttf" / f"DejaVuSans{suffix}.ttf"))
    )


class Report:
    def __init__(self, path, subject, kind, total, footer=("Stand", "Seite")):
        os.environ["SOURCE_DATE_EPOCH"] = str(
            calendar.timegm(date.fromisoformat(STUDY_DATE).timetuple())
        )
        self.c = Canvas(str(path), pagesize=A4, invariant=1)
        self.c.setAuthor("Engin Yiğit")
        self.c.setTitle(subject + " | " + kind)
        self.c.setSubject(subject)
        self.c.setCreator("Engin Yiğit")
        self.subject, self.kind = subject, kind
        self.total, self.footer = total, footer
        self.n = 0

    def label(self, x, y, s, size=9, color=INK, font="Body", right=False):
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        (self.c.drawRightString if right else self.c.drawString)(x, y, s)

    def box(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, y, w, h, fill=1, stroke=0)

    def page(self, title):
        if self.n:
            self.finish()
        self.n += 1
        self.box(0, H - 8, W, 8, TEAL)
        self.label(M, H - 42, self.subject, 10, TEAL, "Strong")
        self.label(W - M, H - 42, self.kind, 9, BLUE, right=True)
        self.y = H - 62
        self.text(title, 21, INK, "Strong", 12)

    def text(self, s, size=10, color=INK, font="Body", gap=10):
        p = Paragraph(
            escape(str(s)),
            ParagraphStyle(
                "text", fontName=font, fontSize=size, leading=size * 1.43, textColor=HexColor(color)
            ),
        )
        _, height = p.wrap(WIDTH, H)
        self.y -= height
        p.drawOn(self.c, M, self.y)
        self.y -= gap

    def caption(self, s, after=False):
        """Numbered caption above a table or below a figure."""
        if after:
            self.y += 6
        self.text(s, 8.5, BLUE, "Body", 8 if after else 4)

    def sub(self, s):
        self.y -= 4
        self.text(s, 12, TEAL, "Strong", 5)

    def table(self, rows, widths, size=9):
        assert abs(sum(widths) - 1) < 1e-6
        for i, row in enumerate(rows):
            assert len(row) == len(widths)
            cells = []
            for j, (value, part) in enumerate(zip(row, widths)):
                p = Paragraph(
                    escape(str(value)),
                    ParagraphStyle(
                        "cell",
                        fontName="Strong" if not i else "Body",
                        fontSize=size,
                        leading=size * 1.38,
                        textColor=HexColor("#FFFFFF" if not i else INK),
                    ),
                )
                cells.append((p, part * WIDTH, p.wrap(WIDTH * part - 14, H)[1]))
            h = max(c[2] for c in cells) + 12
            self.y -= h
            self.box(M, self.y, WIDTH, h, INK if not i else (PALE if i % 2 else "#F4F7F9"))
            x = M
            for p, w, ph in cells:
                p.drawOn(self.c, x + 7, self.y + (h - ph) / 2)
                x += w
        self.y -= 14

    def image(self, path, height):
        self.y -= height
        self.c.drawImage(
            ImageReader(str(path)), M, self.y, width=WIDTH, height=height, preserveAspectRatio=True
        )
        self.y -= 12

    def finish(self):
        if self.y < 46:
            raise ValueError(f"Page {self.n} overflow: {self.y}")
        self.box(M, 45, WIDTH, 1, "#C6D9DD")
        self.label(M, 27, "Engin Yiğit", 9, BLUE, "Strong")
        stand, page = self.footer
        day = date.fromisoformat(STUDY_DATE).strftime("%d.%m.%Y")
        footer = f"{self.kind} | {stand} {day} | {page} {self.n}/{self.total}"
        self.label(W - M, 27, footer, 9, BLUE, right=True)
        self.c.showPage()

    def save(self):
        self.finish()
        if self.n != self.total:
            raise ValueError(f"{self.n} pages instead of {self.total}")
        self.c.save()
