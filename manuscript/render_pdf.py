"""Offline content-review PDF renderer for the evidence-aligned manuscript.

The editable source is Markdown; Pandoc exports LaTeX for venue compilation.
This ReportLab preview does not claim to be LaTeX-compiled output.
"""
from __future__ import annotations

import html
import re
import subprocess
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                               PageTemplate, Paragraph, Spacer, Table, TableStyle)
from PIL import Image as PILImage

HERE = Path(__file__).resolve().parent
MD = HERE / "main.md"
PDF = HERE / "main.pdf"
styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="PaperTitle", fontName="Helvetica-Bold", fontSize=17,
                          leading=22, spaceAfter=13, textColor=colors.HexColor("#185a83")))
styles.add(ParagraphStyle(name="PaperH1", fontName="Helvetica-Bold", fontSize=12,
                          leading=15, spaceBefore=16, spaceAfter=6, keepWithNext=True))
styles.add(ParagraphStyle(name="PaperH2", fontName="Helvetica-Bold", fontSize=10,
                          leading=13, spaceBefore=11, spaceAfter=4, keepWithNext=True))
styles.add(ParagraphStyle(name="PaperBody", fontName="Times-Roman", fontSize=9.5,
                          leading=13, spaceAfter=7))
styles.add(ParagraphStyle(name="PaperCaption", fontName="Helvetica-Oblique", fontSize=8,
                          leading=10, spaceAfter=10))
styles.add(ParagraphStyle(name="PaperCell", fontName="Helvetica", fontSize=7,
                          leading=9))


def markup(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
    text = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", text)
    return text.replace("--", "–")


def image_block(line: str):
    match = re.match(r"!\[(.*?)\]\((figures/[^)]+\.pdf)\)", line)
    if not match:
        return []
    caption, source = match.groups()
    src = HERE / source
    dst = src.with_suffix(".png")
    if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["pdftoppm", "-f", "1", "-singlefile", "-r", "145",
                        "-png", str(src), str(dst.with_suffix(""))],
                       check=True, capture_output=True)
    with PILImage.open(dst) as raster:
        width, height = raster.size
        raster.crop((0, int(height * 8 / 260), width,
                     int(height * 250 / 260))).save(dst)
    img = Image(str(dst), width=480, height=194)
    return [KeepTogether([img, Spacer(1, 2), Paragraph(markup(caption), styles["PaperCaption"])])]


def table_block(lines):
    rows = []
    for line in lines:
        parts = [x.strip() for x in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", x) for x in parts):
            continue
        rows.append(parts)
    cols = max(map(len, rows))
    widths = [510 / cols] * cols
    cells = [[Paragraph(markup(x), styles["PaperCell"]) for x in row] for row in rows]
    t = Table(cells, colWidths=widths, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6edf3")),
                           ("LINEBELOW", (0, 0), (-1, 0), .6, colors.HexColor("#185a83")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f7f8")]),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    return t


class Paper(BaseDocTemplate):
    def __init__(self):
        super().__init__(str(PDF), pagesize=(595.28, 841.89),
                         leftMargin=42, rightMargin=42, topMargin=48, bottomMargin=48)
        frame = Frame(42, 48, 511, 746, leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0)
        self.addPageTemplates(PageTemplate(id="normal", frames=frame, onPage=self.header))

    def header(self, c, doc):
        c.setTitle("Uncertainty-Aware and Consensus-Preserving Recovery in Raft-Coordinated Federated Learning")
        c.setAuthor("Devadharshini S")
        c.setFont("Helvetica", 7)
        c.setFillColor(colors.HexColor("#5c6670"))
        c.drawString(42, 816, "OFFLINE CONTENT PREVIEW · NOT LATEX COMPILED")
        c.drawRightString(553, 29, str(doc.page))


def main():
    text = MD.read_text(encoding="utf-8")
    _, meta, body = text.split("---", 2)
    title = re.search(r'^title: "(.*)"$', meta, re.M).group(1)
    abstract = re.search(r"abstract: \|\n(.*?)(?=\nkeywords:)", meta, re.S).group(1).strip()
    story = [Paragraph(markup(title), styles["PaperTitle"]),
             Paragraph("Devadharshini S", styles["PaperH2"]),
             Paragraph("Abstract", styles["PaperH2"]),
             Paragraph(markup(abstract), styles["PaperBody"])]
    lines = body.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        if line.startswith("!["):
            story.extend(image_block(line))
            i += 1
            continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            story.extend([table_block(block), Spacer(1, 10)])
            continue
        if line.startswith("# "):
            story.append(Paragraph(markup(line[2:]), styles["PaperH1"]))
            i += 1
            continue
        if line.startswith("## "):
            story.append(Paragraph(markup(line[3:]), styles["PaperH2"]))
            i += 1
            continue
        paragraph = [line.lstrip("> ")]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].startswith(("#", "|", "![")):
            paragraph.append(lines[i].strip())
            i += 1
        story.append(Paragraph(markup(" ".join(paragraph)), styles["PaperBody"]))
    Paper().build(story)


if __name__ == "__main__":
    main()
