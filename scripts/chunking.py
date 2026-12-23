"""Turn the handbook's lines into chunks: one per section, with its pages and footnotes.

The handbook marks its structure with font size and weight, so each line keeps both:
18 pt is a chapter title, 11.5 pt is body text, 9 pt is a footnote, and letters on their own
under 8 pt (or 10 pt in a title) are footnote markers.
"""

import re
from dataclasses import dataclass, field, replace

from app.index import Chunk

PAGE_OFFSET = 10  # printed page = PDF page - 10
MAX_CHARS = 2500  # longest section kept in one chunk, before its footnotes
MAX_PAGES = 2

BODY_SIZE = 11.5
TITLE_SIZE = 15  # anything larger is a chapter title
FOOTNOTE_SIZE = 10  # any line that starts smaller is a footnote
MARKER_SIZE = 8

MARKER = re.compile(r"([a-z])\1{0,2}")  # a, b ... aa, bb ... aaa, bbb
NOTE = re.compile(r"\s*\[note ([a-z]+)\]")
SECTION = re.compile(r"[A-Z]\.\s+\S")  # "D. Computation"
CONTACT = "For questions regarding"
WRAPPED_HEADING = 65  # a heading this long may continue on the next line
MAIN_ITEM = re.compile(r"\d+\.\s|“")
SUB_ITEM = re.compile(r"\d\.\d\s|\(?[a-z]\)\s|[a-z]+\.\s|•")


@dataclass(frozen=True)
class Line:
    text: str
    pdf_page: int
    size: float = BODY_SIZE
    bold: bool = False


@dataclass(frozen=True)
class Skip:
    """Leave out the lines from the one starting with `first` to the one starting with `last`."""

    pdf_page: int
    first: str
    last: str
    reason: str


@dataclass(frozen=True)
class Correction:
    """Put back the multiplication sign that the PDF lost between `before` and `after`."""

    pdf_page: int
    before: str
    after: str
    reason: str


@dataclass(frozen=True)
class EditorNote:
    """Our own warning about a rule, placed after the line that says `after`."""

    pdf_page: int
    after: str
    text: str


@dataclass
class Section:
    heading: str
    pdf_page: int  # where the heading is
    lines: list[Line] = field(default_factory=list)


# --- Cleaning lines -------------------------------------------------------------------------


def spans_to_lines(spans, pdf_page: int) -> list[Line]:
    """Join (text, font size, bold) spans into lines, and separate the footnote markers.

    A marker is fused to the word before it ("Holidaysr"), so it becomes "Holidays [note r]".
    """
    lines, text, size, bold = [], "", None, False
    for span, span_size, span_bold in spans:
        in_title = (size or 0) > TITLE_SIZE > span_size
        if (span_size < MARKER_SIZE or in_title) and MARKER.fullmatch(span.strip()):
            span = span.replace(span.strip(), f" [note {span.strip()}]")
        for part in re.split(r"(\n)", span):
            if part == "\n":
                lines.append(Line(" ".join(text.split()), pdf_page, size or BODY_SIZE, bold))
                text, size, bold = "", None, False
                continue
            if size is None and part.strip():
                size, bold = span_size, span_bold
            text += part
    lines.append(Line(" ".join(text.split()), pdf_page, size or BODY_SIZE, bold))
    return [line for line in lines if line.text]


def remove_page_number(lines: list[Line]) -> list[Line]:
    """Drop the page number at the top, and check that the page is the one we expect."""
    expected = str(lines[0].pdf_page - PAGE_OFFSET)
    if lines[0].text != expected:
        raise ValueError(f"PDF page {lines[0].pdf_page} does not start with page {expected}")
    return lines[1:]


def remove_skipped(lines: list[Line], skips: list[Skip]) -> list[Line]:
    for skip in skips:
        on_page = [i for i, line in enumerate(lines) if line.pdf_page == skip.pdf_page]
        start = next((i for i in on_page if lines[i].text.startswith(skip.first)), None)
        end = next((i for i in on_page if start is not None and i >= start
                    and lines[i].text.startswith(skip.last)), None)
        if end is None:
            raise ValueError(f"Nothing to skip on PDF page {skip.pdf_page}: {skip.first!r}")
        lines = lines[:start] + lines[end + 1:]
    return lines


def correct(lines: list[Line], corrections: list[Correction]) -> list[Line]:
    """Apply each correction, which must match exactly once on its page."""
    lines = list(lines)
    for fix in corrections:
        on_page = [i for i, line in enumerate(lines) if line.pdf_page == fix.pdf_page]
        text = "\n".join(lines[i].text for i in on_page)
        # \s also matches the end of a line, which stays where it is.
        pattern = rf"(?<!\w)({re.escape(fix.before)})(\s{re.escape(fix.after)})"
        text, count = re.subn(pattern, r"\1 x\2", text)
        if count != 1:
            raise ValueError(f"PDF page {fix.pdf_page}: expected one {fix.before!r} "
                             f"{fix.after!r}, found {count}")
        for i, line_text in zip(on_page, text.split("\n"), strict=True):
            lines[i] = replace(lines[i], text=line_text)
    return lines


def add_editor_notes(lines: list[Line], notes: list[EditorNote]) -> list[Line]:
    lines = list(lines)
    for note in notes:
        found = [i for i, line in enumerate(lines)
                 if line.pdf_page == note.pdf_page and line.text == note.after]
        if len(found) != 1:
            raise ValueError(f"PDF page {note.pdf_page}: expected one {note.after!r}")
        lines.insert(found[0] + 1, Line(f"[editor: {note.text}]", note.pdf_page))
    return lines


def join_hyphenated(lines: list[Line]) -> list[Line]:
    """Join "thirteenth-" + "month pay" by moving the first word of the next line up.

    The handbook only breaks lines at real hyphens, so the hyphen stays.
    """
    lines = list(lines)
    for i in range(len(lines) - 1):
        if lines[i].text.endswith("-"):
            word, _, rest = lines[i + 1].text.partition(" ")
            lines[i] = replace(lines[i], text=lines[i].text + word)
            lines[i + 1] = replace(lines[i + 1], text=rest)
    return [line for line in lines if line.text]


# --- Building chunks ------------------------------------------------------------------------


def split_footnotes(lines: list[Line]) -> tuple[list[Line], dict[str, Line]]:
    """Separate the footnotes from the body. Each marker is used once in the whole handbook."""
    body, notes, marker = [], {}, ""
    for line in lines:
        if line.size >= FOOTNOTE_SIZE:
            body.append(line)
            continue
        if start := NOTE.match(line.text):
            marker = start[1]
            notes[marker] = replace(line, text=line.text[start.end():].strip())
        else:
            notes[marker] = replace(line, text=f"{notes[marker].text} {line.text}")
    return body, notes


def split_sections(lines: list[Line]) -> list[Section]:
    sections, chapter = [], ""
    previous = None  # what the line before was: "chapter", "heading" or None
    for line in lines:
        if line.size >= TITLE_SIZE:
            if previous != "chapter":
                chapter = f"{line.text}." if line.text.isdigit() else line.text
                sections.append(Section(chapter, line.pdf_page))
            else:
                chapter += f" {line.text}"
                sections[-1].heading = chapter
            previous = "chapter"
        elif line.text.startswith(CONTACT) or (line.bold and SECTION.match(line.text)):
            title = "Contact details" if line.text.startswith(CONTACT) else line.text
            before = sections[-1]
            section = Section(f"{chapter} > {title}", line.pdf_page)
            if before.heading == chapter and all(is_law_reference(x) for x in before.lines):
                # Only "(Article 94)" stands between the title and section A: keep it with A.
                section.lines = sections.pop().lines
                # Later headings should not repeat a footnote marker from the chapter title.
                chapter = NOTE.sub("", chapter)
            if title == "Contact details":
                section.lines.append(line)
            sections.append(section)
            previous = "heading" if len(line.text) >= WRAPPED_HEADING else None
        elif previous == "heading" and line.bold:
            sections[-1].heading += f" {line.text}"
            previous = None
        else:
            sections[-1].lines.append(line)
            previous = None
    return sections


def is_law_reference(line: Line) -> bool:
    return line.bold and line.text.startswith("(") and line.text.endswith(")")


def find_cut(lines: list[Line], first_page: int) -> int:
    """Return how many lines fit in one chunk, ending where a list item or sentence ends."""
    limit, size = 0, 0
    for line in lines:
        size += len(line.text) + 1
        if size > MAX_CHARS or line.pdf_page >= first_page + MAX_PAGES:
            break
        limit += 1
    if limit == len(lines):
        return limit
    main = [i for i in range(1, limit + 1) if MAIN_ITEM.match(lines[i].text)]
    if main and main[-1] >= limit / 3:
        return main[-1]
    ends = [i for i in range(1, limit + 1)
            if SUB_ITEM.match(lines[i].text) or lines[i - 1].text.endswith((".", ";", ":"))]
    return ends[-1] if ends else max(limit, 1)


def make_chunks(lines: list[Line]) -> list[Chunk]:
    body, notes = split_footnotes(lines)
    chunks = []
    for section in split_sections(join_hyphenated(body)):
        markers = NOTE.findall(section.heading)
        first_page = section.pdf_page  # the heading may be at the bottom of the page before
        rest = section.lines
        while rest:
            cut = find_cut(rest, first_page)
            part, rest = rest[:cut], rest[cut:]
            text = "\n".join(line.text for line in part)
            markers += NOTE.findall(text)
            # A marker inside a formula could be read as part of it.
            text = "\n".join(NOTE.sub("", row) if " = " in row else row
                             for row in text.split("\n"))
            for marker in markers:
                text += f"\nNote {marker}: {notes[marker].text}"
            pages = {first_page, *(line.pdf_page for line in part),
                     *(notes[marker].pdf_page for marker in markers)}
            if len(pages) > MAX_PAGES:
                raise ValueError(f"{section.heading!r} has a chunk on pages {sorted(pages)}")
            chunks.append(Chunk(
                id=f"c{len(chunks) + 1:03}",
                heading=NOTE.sub("", section.heading),
                text=text,
                pages=[{"printed_page": page - PAGE_OFFSET, "pdf_page": page}
                       for page in sorted(pages)],
            ))
            markers = []
            first_page = rest[0].pdf_page if rest else None
    return chunks
