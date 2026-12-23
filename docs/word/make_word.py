"""Build the Word project guide from the Markdown notes in docs/.

Run: python docs/word/make_word.py   (needs python-docx)
"""
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

DOCS = Path(__file__).resolve().parent.parent
SOURCES = ["guide.md", "tools.md", "journal.md"]
OUT = Path(__file__).with_name("AskHandbook Project Guide.docx")
BLACK = RGBColor(0, 0, 0)
TOKEN = re.compile(r"\*\*(.+?)\*\*|\[([^\]]+)\]\(<?([^)>]+)>?\)|`([^`]+)`")


def element(tag, **attrs):
    node = OxmlElement(tag)
    for key, value in attrs.items():
        node.set(qn(f"w:{key}"), str(value))
    return node


def add_link(paragraph, text, url):
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
    run = paragraph.add_run(text)
    run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x9E)
    run.font.underline = True
    link.append(run._r)
    paragraph._p.append(link)


def add_text(paragraph, text, bold=False):
    position = 0
    for match in TOKEN.finditer(text):
        paragraph.add_run(text[position:match.start()]).bold = bold
        strong, label, url, code = match.groups()
        if strong:
            paragraph.add_run(strong).bold = True
        elif label and url.startswith("http"):
            add_link(paragraph, label, url)
        else:
            paragraph.add_run(label or code).bold = bold
        position = match.end()
    paragraph.add_run(text[position:]).bold = bold


def column_widths(rows, total=6.5):
    """Share the page width by content length, keeping short columns compact."""
    sizes = []
    for column in zip(*rows):
        plain = [TOKEN.sub(lambda m: m[1] or m[2] or m[4], cell) for cell in column]
        sizes.append(min(max(max(map(len, plain)), 12), 48))
    return [Inches(total * size / sum(sizes)) for size in sizes]


def add_table(doc, rows):
    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    borders = element("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borders.append(element(f"w:{side}", val="single", sz=4, space=0, color="D9D9D9"))
    margins = element("w:tblCellMar")
    for side, size in (("top", 80), ("left", 120), ("bottom", 80), ("right", 120)):
        margins.append(element(f"w:{side}", w=size, type="dxa"))
    table._tbl.tblPr.append(borders)
    table._tbl.tblPr.append(margins)
    widths = column_widths(rows)
    for grid, width in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        grid.set(qn("w:w"), str(int(width.inches * 1440)))
    for index, (row, cells) in enumerate(zip(table.rows, rows)):
        properties = row._tr.get_or_add_trPr()
        properties.append(element("w:cantSplit"))
        if index == 0:
            properties.append(element("w:tblHeader"))
        for cell, text, width in zip(row.cells, cells, widths):
            cell.width = width
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.keep_with_next = index < len(rows) - 1
            if text.isdigit() or text == "Step":
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            add_text(paragraph, text, bold=index == 0)
            for run in paragraph.runs:
                run.font.size = Pt(10.5)
            if index == 0:
                cell._tc.get_or_add_tcPr().append(
                    element("w:shd", val="clear", color="auto", fill="E3ECF7"))
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def set_styles(doc):
    for name, size, before, after in (
        ("Normal", 11, 0, 8), ("Title", 26, 0, 6), ("Heading 1", 18, 0, 8),
        ("Heading 2", 14, 16, 6), ("List Bullet", 11, 0, 4), ("List Number", 11, 0, 4),
    ):
        style = doc.styles[name]
        style.font.name = "Calibri"
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for key in list(fonts.attrib):
            if "Theme" in key:
                del fonts.attrib[key]
        fonts.set(qn("w:hAnsi"), "Calibri")
        style.font.size = Pt(size)
        style.font.color.rgb = BLACK
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.line_spacing = 1.15
    border = doc.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if border is not None:
        doc.styles["Title"].element.pPr.remove(border)


def add_page_number(doc):
    paragraph = doc.sections[0].footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run("AskHandbook project guide, page ")
    field = element("w:fldSimple", instr="PAGE")
    paragraph._p.append(field)


def add_markdown(doc, text, new_page):
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if line.startswith("|"):
            rows = []
            while index < len(lines) and lines[index].strip().startswith("|"):
                rows.append([c.strip() for c in lines[index].strip().strip("|").split("|")])
                index += 1
            add_table(doc, [rows[0], *rows[2:]])
            continue
        if line.startswith("# "):
            heading = doc.add_heading(line[2:], 1)
            heading.paragraph_format.page_break_before = new_page
        elif line.startswith("## "):
            doc.add_heading(line[3:], 2)
        elif line.startswith("- "):
            add_text(doc.add_paragraph(style="List Bullet"), line[2:])
        elif re.match(r"\d+\. ", line):
            add_text(doc.add_paragraph(style="List Number"), line.split(". ", 1)[1])
        elif line:
            paragraph = doc.add_paragraph()
            add_text(paragraph, line)
            following = next((x for x in lines[index + 1:] if x.strip()), "")
            if following.startswith(("- ", "|")):
                paragraph.paragraph_format.keep_with_next = True
                paragraph.paragraph_format.space_before = Pt(8)
                paragraph.paragraph_format.space_after = Pt(4)
        index += 1


def main():
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = Inches(1)
    set_styles(doc)
    doc.core_properties.title = "AskHandbook Project Guide"
    doc.core_properties.author = ""
    doc.add_paragraph("AskHandbook Project Guide", style="Title")
    add_text(doc.add_paragraph(), "This guide explains what AskHandbook does, how it works, which "
             "tools it uses and why, and what was done on each date. Start with the first "
             "section to understand the app, and use the others to look things up.")
    for number, name in enumerate(SOURCES):
        add_markdown(doc, (DOCS / name).read_text(encoding="utf-8"), new_page=number > 0)
    add_page_number(doc)
    doc.save(OUT)
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
