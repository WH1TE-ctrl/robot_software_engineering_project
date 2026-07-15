#!/usr/bin/env python3
"""Convert docs/答辩深度学习手册.md to Word (.docx)."""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
MD_IN = ROOT / "docs" / "答辩深度学习手册.md"
DOCX_OUT = ROOT / "docs" / "Booster_T1_答辩深度学习手册.docx"
DOCX_ALTS = (
    ROOT / "docs" / "Booster_T1_答辩深度学习手册_v2.docx",
    ROOT / "docs" / "Booster_T1_答辩深度学习手册_v3.docx",
)


def set_font(run, size=11, bold=False, name="宋体"):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def add_rich_text(paragraph, text: str, size=11, bold=False):
    """Parse **bold** and `code` inline markers."""
    pattern = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            run = paragraph.add_run(text[pos : m.start()])
            set_font(run, size=size, bold=bold)
        chunk = m.group(0)
        if chunk.startswith("**"):
            run = paragraph.add_run(chunk[2:-2])
            set_font(run, size=size, bold=True)
        else:
            run = paragraph.add_run(chunk[1:-1])
            set_font(run, size=size - 1, bold=False, name="Consolas")
            run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
        pos = m.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        set_font(run, size=size, bold=bold)


def add_heading(doc: Document, text: str, level: int):
    h = doc.add_heading(level=level)
    h.clear()
    run = h.add_run(text)
    run.font.name = "黑体"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    run.font.bold = True
    sizes = {1: 18, 2: 15, 3: 13}
    run.font.size = Pt(sizes.get(level, 12))


def add_paragraph(doc: Document, text: str, *, size=11, bold=False, style=None):
    p = doc.add_paragraph(style=style)
    add_rich_text(p, text, size=size, bold=bold)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    return p


def add_codeblock(doc: Document, lines: list[str]):
    for line in lines:
        p = doc.add_paragraph()
        run = p.add_run(line.rstrip("\n"))
        set_font(run, size=9, name="Consolas")
        run.font.color.rgb = RGBColor(0x1A, 0x2E, 0x44)
        p.paragraph_format.left_indent = Cm(0.6)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.15
    doc.add_paragraph()


def parse_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def is_separator_row(cells: list[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", c.replace(" ", "")) or c == "" for c in cells)


def add_table(doc: Document, rows: list[list[str]]):
    if len(rows) < 2:
        return
    headers = rows[0]
    body = rows[1:]
    table = doc.add_table(rows=1 + len(body), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        add_rich_text(p, h, size=10, bold=True)
    for ri, row in enumerate(body):
        for ci, val in enumerate(row):
            cell = table.rows[ri + 1].cells[ci]
            cell.text = ""
            p = cell.paragraphs[0]
            add_rich_text(p, val, size=10)
    doc.add_paragraph()


def convert_md_to_docx(md_path: Path, doc: Document) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue
        if stripped == "---":
            i += 1
            continue
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            i += 1
            block: list[str] = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1
            if lang and lang != "text":
                add_paragraph(doc, f"[{lang}]", size=9, bold=True)
            add_codeblock(doc, block)
            continue
        if stripped.startswith("# "):
            add_heading(doc, stripped[2:].strip(), 1)
            i += 1
            continue
        if stripped.startswith("## "):
            add_heading(doc, stripped[3:].strip(), 1)
            i += 1
            continue
        if stripped.startswith("### "):
            add_heading(doc, stripped[4:].strip(), 2)
            i += 1
            continue
        if stripped.startswith("#### "):
            add_heading(doc, stripped[5:].strip(), 3)
            i += 1
            continue
        if stripped.startswith("|"):
            table_rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = parse_table_row(lines[i])
                if not is_separator_row(cells):
                    table_rows.append(cells)
                i += 1
            add_table(doc, table_rows)
            continue
        if stripped.startswith(">"):
            quote = stripped.lstrip(">").strip()
            p = add_paragraph(doc, quote, size=10)
            p.paragraph_format.left_indent = Cm(0.5)
            i += 1
            continue
        if re.match(r"^[-*]\s+\[[ xX]\]", stripped):
            text = re.sub(r"^[-*]\s+\[[ xX]\]\s*", "", stripped)
            p = doc.add_paragraph(style="List Bullet")
            add_rich_text(p, text, size=10)
            i += 1
            continue
        if re.match(r"^[-*]\s+", stripped):
            text = re.sub(r"^[-*]\s+", "", stripped)
            p = doc.add_paragraph(style="List Bullet")
            add_rich_text(p, text, size=10)
            i += 1
            continue
        if re.match(r"^\d+\.\s+", stripped):
            text = re.sub(r"^\d+\.\s+", "", stripped)
            p = doc.add_paragraph(style="List Number")
            add_rich_text(p, text, size=10)
            i += 1
            continue
        add_paragraph(doc, stripped)
        i += 1


def build_document() -> Document:
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(2.8)
    section.right_margin = Cm(2.8)
    convert_md_to_docx(MD_IN, doc)
    return doc


def main() -> None:
    if not MD_IN.exists():
        raise SystemExit(f"Missing source: {MD_IN}")
    doc = build_document()
    for path in (DOCX_OUT, *DOCX_ALTS):
        try:
            doc.save(path)
            print(f"Saved: {path}")
            return
        except PermissionError:
            continue
    raise PermissionError("Word 文件被占用，请关闭后重试")


if __name__ == "__main__":
    main()
